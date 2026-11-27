"""Dataset adapters for officially published data (CSV). NOT connected to any live endpoint.

Policy (docs/DATA-SOURCES.md): every import batch requires a source URL, a retrieval date and (where known) a licence note.
The column layouts below are FairMarket-defined import formats; they have not been validated against any real
publisher's file. Sources whose terms forbid reuse must not be imported.
"""

from __future__ import annotations

import csv
import hashlib
import io
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ImportBatch, IndicatorInput, PriceObservation, Product, Provider, Source, User

MAX_ROWS = 5000


@dataclass
class ParsedRow:
    line: int
    data: dict


@dataclass
class ParseResult:
    rows: list[ParsedRow]
    errors: list[str]


def _reader(text: str, required: list[str]) -> tuple[csv.DictReader | None, list[str]]:
    r = csv.DictReader(io.StringIO(text))
    missing = [c for c in required if c not in (r.fieldnames or [])]
    if missing:
        return None, [f"Missing column(s): {', '.join(missing)}"]
    return r, []


def _bp_from_percent(s: str) -> int:
    d = Decimal(s.strip())
    if d < 0 or d > 100:
        raise InvalidOperation
    return int((d * 100).to_integral_value())


class Adapter:
    name = ""
    description = ""
    columns: list[str] = []
    live_connection = "none (file upload only)"

    def parse(self, text: str, db: Session) -> ParseResult:  # pragma: no cover - interface
        raise NotImplementedError

    def commit(
        self, db: Session, parsed: ParseResult, source: Source, batch: ImportBatch, user: User | None
    ) -> int:  # pragma: no cover
        raise NotImplementedError


class PriceCsvAdapter(Adapter):
    name = "price_csv"
    description = "Price observations: provider_slug, metric, label, amount_minor, unit (minor|bp), observed_on (ISO date)."
    columns = ["provider_slug", "metric", "label", "amount_minor", "unit", "observed_on"]

    def parse(self, text: str, db: Session) -> ParseResult:
        r, errs = _reader(text, self.columns)
        if r is None:
            return ParseResult([], errs)
        rows: list[ParsedRow] = []
        for i, row in enumerate(r, start=2):
            if len(rows) + len(errs) >= MAX_ROWS:
                errs.append(f"Stopped at {MAX_ROWS} rows.")
                break
            try:
                prov = db.scalar(
                    select(Provider).where(Provider.slug == (row["provider_slug"] or "").strip())
                )
                if not prov or not prov.products:
                    raise ValueError("unknown provider_slug")
                unit = row["unit"].strip()
                if unit not in ("minor", "bp"):
                    raise ValueError("unit must be minor or bp")
                amt = int(row["amount_minor"])
                if amt < 0:
                    raise ValueError("amount must not be negative")
                rows.append(
                    ParsedRow(
                        i,
                        {
                            "product_id": prov.products[0].id,
                            "metric": row["metric"].strip()[:60],
                            "label": row["label"].strip()[:160],
                            "amount_minor": amt,
                            "unit": unit,
                            "currency": prov.products[0].currency,
                            "observed_on": date.fromisoformat(row["observed_on"].strip()),
                        },
                    )
                )
            except (ValueError, KeyError, TypeError) as e:
                errs.append(f"line {i}: {e}")
        return ParseResult(rows, errs)

    def commit(
        self, db: Session, parsed: ParseResult, source: Source, batch: ImportBatch, user: User | None
    ) -> int:
        for pr in parsed.rows:
            db.add(
                PriceObservation(
                    **pr.data,
                    source_id=source.id,
                    data_class=source.data_class,
                    recorded_by=user.id if user else None,
                    import_batch_id=batch.id,
                    note="imported",
                )
            )
        return len(parsed.rows)


class MarketShareCsvAdapter(Adapter):
    name = "market_share_csv"
    description = "Published market shares (e.g. regulator sector statistics): industry, period, provider_slug, share_percent (0-100, up to 2 decimals)."
    columns = ["industry", "period", "provider_slug", "share_percent"]

    def parse(self, text: str, db: Session) -> ParseResult:
        r, errs = _reader(text, self.columns)
        if r is None:
            return ParseResult([], errs)
        rows: list[ParsedRow] = []
        tot: dict[tuple[str, str], int] = {}
        for i, row in enumerate(r, start=2):
            try:
                prov = db.scalar(select(Provider).where(Provider.slug == row["provider_slug"].strip()))
                if not prov:
                    raise ValueError("unknown provider_slug")
                bp = _bp_from_percent(row["share_percent"])
                if bp == 0:
                    raise ValueError("share must be above 0")
                key = (row["industry"].strip(), row["period"].strip())
                tot[key] = tot.get(key, 0) + bp
                rows.append(
                    ParsedRow(
                        i, {"industry": key[0], "period": key[1][:20], "provider_id": prov.id, "value": bp}
                    )
                )
            except (ValueError, InvalidOperation, KeyError, AttributeError):
                errs.append(f"line {i}: invalid row (check provider_slug and share_percent 0-100)")
        for k, v in tot.items():
            if v > 10_000:
                errs.append(f"shares for {k[0]} {k[1]} add to more than 100%")
        return ParseResult(rows if not errs else [], errs)

    def commit(
        self, db: Session, parsed: ParseResult, source: Source, batch: ImportBatch, user: User | None
    ) -> int:
        for pr in parsed.rows:
            db.add(
                IndicatorInput(
                    kind="share_bp",
                    market="Kenya",
                    unit="basis points",
                    source_id=source.id,
                    data_class=source.data_class,
                    **pr.data,
                )
            )
        return len(parsed.rows)


class RemittanceCorridorAdapter(PriceCsvAdapter):
    """Shape modelled on corridor price datasets such as the World Bank Remittance Prices Worldwide download.

    NOT connected and NOT validated against the real file layout (the publisher site blocked automated reading
    during research). Treat as a documented import format until checked against a real download and its licence.
    """

    name = "remittance_corridor_csv"
    description = "Corridor total cost: provider_slug, period (YYYY-MM-DD), total_cost_percent (e.g. 3.85)."
    columns = ["provider_slug", "period", "total_cost_percent"]

    def parse(self, text: str, db: Session) -> ParseResult:
        r, errs = _reader(text, self.columns)
        if r is None:
            return ParseResult([], errs)
        rows: list[ParsedRow] = []
        for i, row in enumerate(r, start=2):
            try:
                prov = db.scalar(select(Provider).where(Provider.slug == row["provider_slug"].strip()))
                if not prov or not prov.products:
                    raise ValueError("unknown provider_slug")
                rows.append(
                    ParsedRow(
                        i,
                        {
                            "product_id": prov.products[0].id,
                            "metric": "total_cost_bp",
                            "label": "Total cost of sending (corridor dataset)",
                            "amount_minor": _bp_from_percent(row["total_cost_percent"]),
                            "unit": "bp",
                            "currency": prov.products[0].currency,
                            "observed_on": date.fromisoformat(row["period"].strip()),
                        },
                    )
                )
            except (ValueError, InvalidOperation, KeyError):
                errs.append(f"line {i}: invalid row")
        return ParseResult(rows, errs)


ADAPTERS: dict[str, Adapter] = {
    a.name: a for a in (PriceCsvAdapter(), MarketShareCsvAdapter(), RemittanceCorridorAdapter())
}
DATA_CLASSES_IMPORT = ("officially published", "synthetic test data", "mock integration")


def run_import(
    db: Session,
    adapter_name: str,
    raw: bytes,
    filename: str,
    *,
    source_url: str,
    retrieved_on: date,
    licence_note: str,
    data_class: str,
    user: User | None,
    commit: bool,
    today: date,
) -> tuple[ParseResult, ImportBatch | None]:
    from app.services import EntryError, validate_source_fields

    ad = ADAPTERS.get(adapter_name)
    if ad is None:
        raise EntryError("Unknown adapter")
    validate_source_fields(source_url, retrieved_on, today)
    if data_class not in DATA_CLASSES_IMPORT:
        raise EntryError("Invalid data class for an import")
    if len(raw) > 2 * 1024 * 1024:
        raise EntryError("File too large (2 MB max)")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise EntryError("File must be UTF-8 CSV") from e
    parsed = ad.parse(text, db)
    if not commit:
        return parsed, None
    if parsed.errors:
        raise EntryError("Fix the errors before committing: nothing was imported.")
    src = Source(
        label=f"Import: {filename}"[:200],
        url=source_url,
        retrieved_on=retrieved_on,
        method="importer",
        licence_note=licence_note[:300],
        data_class=data_class,
        created_by=user.id if user else None,
    )
    db.add(src)
    db.flush()
    batch = ImportBatch(
        adapter=ad.name,
        filename=filename[:200],
        sha256=hashlib.sha256(raw).hexdigest(),
        created_by=user.id if user else None,
    )
    db.add(batch)
    db.flush()
    batch.rows_ok = ad.commit(db, parsed, src, batch, user)
    db.commit()
    return parsed, batch


__all__ = ["ADAPTERS", "run_import", "Product"]
