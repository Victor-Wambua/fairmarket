"""SQLAlchemy 2 models. Portable (SQLite dev/test, PostgreSQL staging): no vendor-specific types."""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    event,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

DATA_CLASSES = (
    "verified live",
    "verified historical",
    "user-submitted",
    "officially published",
    "synthetic test data",
    "mock integration",
)
ROLES = ("consumer", "contributor", "editor", "researcher", "developer", "admin")
MFA_ROLES = {"editor", "admin"}


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)  # naive UTC, portable across SQLite/PG


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    display: Mapped[str] = mapped_column(String(60), default="")
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20), default="consumer")
    totp_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_totp_step: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    mfa_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    user: Mapped[User] = relationship()


class Provider(Base):
    __tablename__ = "providers"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    industry: Mapped[str] = mapped_column(String(30), index=True)  # a PRODUCT kind key
    services: Mapped[list] = mapped_column(JSON, default=list)
    market: Mapped[str] = mapped_column(String(80), default="Kenya")
    coverage: Mapped[str] = mapped_column(String(300), default="")
    website: Mapped[str] = mapped_column(String(300), default="")
    data_class: Mapped[str] = mapped_column(String(30), default="synthetic test data")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    products: Mapped[list[Product]] = relationship(back_populates="provider")
    sources: Mapped[list[Source]] = relationship(back_populates="provider")


class Source(Base):
    __tablename__ = "sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int | None] = mapped_column(ForeignKey("providers.id"), nullable=True, index=True)
    label: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(String(500))
    retrieved_on: Mapped[date] = mapped_column(Date)
    method: Mapped[str] = mapped_column(String(20), default="manual")  # manual | importer
    licence_note: Mapped[str] = mapped_column(String(300), default="")
    data_class: Mapped[str] = mapped_column(String(30), default="synthetic test data")
    snapshot_ref: Mapped[str] = mapped_column(String(200), default="")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    provider: Mapped[Provider | None] = relationship(back_populates="sources")
    checks: Mapped[list[SourceCheck]] = relationship(
        back_populates="source", order_by="SourceCheck.checked_on"
    )


class SourceCheck(Base):
    """Append-only log of re-verifications of a source (resets staleness without a new tariff)."""

    __tablename__ = "source_checks"
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), index=True)
    checked_on: Mapped[date] = mapped_column(Date)
    outcome: Mapped[str] = mapped_column(String(20))  # unchanged | changed
    note: Mapped[str] = mapped_column(String(300), default="")
    checked_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    source: Mapped[Source] = relationship(back_populates="checks")


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id"), index=True)
    kind: Mapped[str] = mapped_column(String(30), index=True)
    name: Mapped[str] = mapped_column(String(160))
    currency: Mapped[str] = mapped_column(String(3), default="KES")
    equivalence_group: Mapped[str] = mapped_column(String(60), default="")  # products compared together
    provider: Mapped[Provider] = relationship(back_populates="products")
    tariffs: Mapped[list[Tariff]] = relationship(back_populates="product", order_by="Tariff.version")


class Tariff(Base):
    """A versioned price structure. New version on any change; old versions are retained."""

    __tablename__ = "tariffs"
    __table_args__ = (UniqueConstraint("product_id", "version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    params: Mapped[dict] = mapped_column(JSON)
    effective_from: Mapped[date] = mapped_column(Date)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    contract_months: Mapped[int] = mapped_column(Integer, default=0)
    early_termination_minor: Mapped[int] = mapped_column(Integer, default=0)
    one_off_switching_minor: Mapped[int] = mapped_column(Integer, default=0)
    porting_free: Mapped[bool] = mapped_column(Boolean, default=True)
    in_person_required: Mapped[bool] = mapped_column(Boolean, default=False)
    switching_note: Mapped[str] = mapped_column(String(400), default="")
    eligibility: Mapped[str] = mapped_column(String(300), default="")
    limitations: Mapped[str] = mapped_column(String(400), default="")
    data_class: Mapped[str] = mapped_column(String(30), default="synthetic test data")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    product: Mapped[Product] = relationship(back_populates="tariffs")
    source: Mapped[Source] = relationship()


class PriceObservation(Base):
    """APPEND-ONLY. Headline price points over time (ORM guard + DB trigger forbid UPDATE/DELETE)."""

    __tablename__ = "price_observations"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    metric: Mapped[str] = mapped_column(String(60), index=True)
    label: Mapped[str] = mapped_column(String(160), default="")
    amount_minor: Mapped[int] = mapped_column(Integer)
    unit: Mapped[str] = mapped_column(String(10), default="minor")  # minor | bp
    currency: Mapped[str] = mapped_column(String(3), default="KES")
    observed_on: Mapped[date] = mapped_column(Date, index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    data_class: Mapped[str] = mapped_column(String(30))
    note: Mapped[str] = mapped_column(String(200), default="")
    recorded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id"), nullable=True)
    product: Mapped[Product] = relationship()
    source: Mapped[Source] = relationship()


@event.listens_for(PriceObservation, "before_update")
def _no_update(*_):
    raise RuntimeError("price_observations is append-only")


@event.listens_for(PriceObservation, "before_delete")
def _no_delete(*_):
    raise RuntimeError("price_observations is append-only")


class IndicatorInput(Base):
    """Published inputs to indicators: shares (bp), subscribers, complaints, availability, entry barriers."""

    __tablename__ = "indicator_inputs"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(
        String(30), index=True
    )  # share_bp|customers|complaints|availability|entry_barrier
    industry: Mapped[str] = mapped_column(String(30), index=True)
    market: Mapped[str] = mapped_column(String(80), default="Kenya")
    period: Mapped[str] = mapped_column(String(20))
    provider_id: Mapped[int | None] = mapped_column(ForeignKey("providers.id"), nullable=True)
    value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unit: Mapped[str] = mapped_column(String(30), default="")
    note: Mapped[str] = mapped_column(String(400), default="")
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    data_class: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    provider: Mapped[Provider | None] = relationship()
    source: Mapped[Source] = relationship()


class CommunityReport(Base):
    __tablename__ = "community_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id"), index=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    description: Mapped[str] = mapped_column(String(1000))
    price_minor: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="KES")
    observed_on: Mapped[date] = mapped_column(Date)
    place: Mapped[str] = mapped_column(String(120), default="")
    evidence_path: Mapped[str | None] = mapped_column(String(200), nullable=True)
    evidence_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    # pending | needs_evidence | verified | rejected | duplicate
    reason: Mapped[str] = mapped_column(String(400), default="")
    possible_duplicate_of: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    provider: Mapped[Provider] = relationship()
    reporter: Mapped[User] = relationship(foreign_keys=[reporter_id])
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewed_by])

    @property
    def ref(self) -> str:
        return f"FM-R-{self.id}"

    @property
    def reporter_label(self) -> str:
        return f"Reporter #{1000 + self.reporter_id}"


class Correction(Base):
    __tablename__ = "corrections"
    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id"))
    message: Mapped[str] = mapped_column(String(1500))
    source_url: Mapped[str] = mapped_column(String(500))
    contact_email: Mapped[str] = mapped_column(String(254), default="")
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | accepted | declined
    published_note: Mapped[str] = mapped_column(String(500), default="")
    handled_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    provider: Mapped[Provider] = relationship()


class ApiApplication(Base):
    __tablename__ = "api_applications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(100))
    purpose: Mapped[str] = mapped_column(String(600))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|approved|rejected
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    user: Mapped[User] = relationship(foreign_keys=[user_id])


class ApiKey(Base):
    __tablename__ = "api_keys"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("api_applications.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(100))
    prefix: Mapped[str] = mapped_column(String(16), index=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    scopes: Mapped[str] = mapped_column(String(200))
    rate_limit_per_min: Mapped[int] = mapped_column(Integer, default=60)
    status: Mapped[str] = mapped_column(String(10), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ResearchReport(Base):
    __tablename__ = "research_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(160))
    params: Mapped[dict] = mapped_column(JSON)
    snapshot: Mapped[dict] = mapped_column(JSON)
    inputs_hash: Mapped[str] = mapped_column(String(64))
    method_version: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class ImportBatch(Base):
    __tablename__ = "import_batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    adapter: Mapped[str] = mapped_column(String(60))
    filename: Mapped[str] = mapped_column(String(200))
    sha256: Mapped[str] = mapped_column(String(64))
    rows_ok: Mapped[int] = mapped_column(Integer, default=0)
    rows_err: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[list] = mapped_column(JSON, default=list)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class AuditLog(Base):
    """Hash-chained audit trail (each row hashes the previous row's hash)."""

    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=now)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(60), index=True)
    entity: Mapped[str] = mapped_column(String(60), default="")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64), default="")
    hash: Mapped[str] = mapped_column(String(64), default="")


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))
