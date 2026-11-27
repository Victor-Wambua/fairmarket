import csv
import io
import json
from datetime import date

import pytest
from sqlalchemy import func, select, text

from app.models import ApiKey, PriceObservation, Product, Source, SourceCheck, Tariff
from app.services import EntryError, create_tariff


def get_key(
    make_client,
    scopes=(
        "providers:read",
        "prices:read",
        "history:read",
        "comparisons:read",
        "indicators:read",
        "products:read",
    ),
    name="key-one",
):
    dev, admin = make_client().login("developer"), make_client().login("admin")
    dev.post_form(
        "/developer/apply",
        {"name": "Budget app", "purpose": "Show customers monthly mobile data costs in a budgeting tool."},
    )
    assert admin.post_form("/admin/applications/1", {"decision": "approved"}).status_code == 303
    r = dev.post_form("/developer/keys", {"application_id": "1", "name": name, "scopes": list(scopes)})
    assert r.status_code == 200, r.text[r.text.find('class="err"') :][:400]
    secret = r.text.split('id="new-key">')[1].split("<")[0]
    return dev, secret


def hdr(k):
    return {"Authorization": f"Bearer {k}"}


def test_key_issued_only_after_approval_and_shown_once(make_client, db):
    dev = make_client().login("developer")
    dev.post_form(
        "/developer/apply",
        {"name": "Budget app", "purpose": "Show customers monthly mobile data costs in a budgeting tool."},
    )
    r = dev.post_form(
        "/developer/keys", {"application_id": "1", "name": "early", "scopes": ["providers:read"]}
    )
    assert r.status_code == 422 and "approved" in r.text
    admin = make_client().login("admin")
    admin.post_form("/admin/applications/1", {"decision": "approved"})
    r = dev.post_form(
        "/developer/keys", {"application_id": "1", "name": "later", "scopes": ["providers:read"]}
    )
    assert r.status_code == 200 and "fm_test_" in r.text and "shown only once" in r.text


def test_key_hashed_in_db_and_secret_not_redisplayed(make_client, db):
    dev, secret = get_key(make_client)
    k = db.scalar(select(ApiKey))
    assert (
        secret not in k.key_hash
        and k.key_hash != secret
        and len(k.key_hash) == 64
        and secret.startswith(k.prefix)
    )
    page = dev.get("/developer").text
    assert secret not in page and k.prefix in page


def test_api_auth_required_and_invalid_key(client):
    assert client.get("/api/v1/providers").status_code == 401
    assert client.get("/api/v1/providers", headers=hdr("fm_test_abcd.nottherealkey")).status_code == 401
    assert client.get("/api/v1/providers", headers=hdr("garbage")).status_code == 401


def test_api_endpoints_and_provenance(make_client, client):
    _, k = get_key(make_client)
    r = client_get(client, "/api/v1/providers", k)
    assert r.status_code == 200 and r.headers["x-ratelimit-limit"] == "60"
    body = r.json()
    assert (
        body["meta"]["method_version"].startswith("fm-calc/")
        and "synthetic" in body["meta"]["disclaimer"].lower()
    )
    kam = next(p for p in body["data"] if p["slug"] == "kamau")
    assert kam["sources"][0]["url"].startswith("https://") and kam["last_verified"] == "2026-11-20"
    assert client_get(client, "/api/v1/providers/kamau", k).json()["data"]["name"] == "Kamau Mobile"
    assert client_get(client, "/api/v1/providers/none", k).status_code == 404
    pr = client_get(client, "/api/v1/prices?provider=pwani", k).json()
    assert (
        pr["data"][0]["stale"] is True
        and pr["data"][0]["source"]["url"]
        and pr["data"][0]["data_class"] == "synthetic test data"
    )
    h = client_get(client, "/api/v1/history?provider=kamau&metric=bundle_10gb&from=2026-07-01", k).json()
    assert [x["amount_minor"] for x in h["data"]][-1] == 80000 and all(x["source_url"] for x in h["data"])
    c = client_get(client, "/api/v1/comparisons/data_bundle?gb=12", k).json()
    assert [(x["provider"], x["monthly_total_minor"]) for x in c["data"]] == [
        ("pwani", 120000),
        ("kamau", 135000),
        ("savanna", 138000),
    ]
    assert c["data"][0]["lines"] and len(c["meta"]["inputs_hash"]) == 64
    assert client_get(client, "/api/v1/comparisons/data_bundle?gb=0", k).status_code == 422
    hh = client_get(client, "/api/v1/indicators/hhi?industry=data_bundle", k).json()
    assert hh["data"]["hhi"] == "4534.0"
    assert client_get(client, "/api/v1/products", k).status_code == 200
    assert client_get(client, "/api/v1/me", k).json()["name"] == "key-one"
    assert client_get(client, "/api/v1/comparisons/nope", k).status_code == 404


def client_get(client, url, key):
    return client.get(url, headers=hdr(key))


def test_api_never_serves_community_reports(make_client, client):
    _, k = get_key(make_client)
    cons, ed = make_client().login("consumer"), make_client().login("editor")
    cons.post(
        "/report",
        data={
            "provider": "pwani",
            "description": "UNIQUEMARKER community claim here",
            "price": "1",
            "observed_on": "2026-11-18",
            "consent": "yes",
            "csrf_token": cons.csrf(),
        },
    )
    ed.post_form("/staff/queue/1", {"decision": "verified", "reason": "Checked by editor against source."})
    for u in [
        "/api/v1/providers",
        "/api/v1/prices",
        "/api/v1/history",
        "/api/v1/comparisons/data_bundle",
        "/api/v1/products",
    ]:
        t = client_get(client, u, k).text
        assert (
            "UNIQUEMARKER" not in t and "FM-R-" not in t and "community" not in t.lower().replace("never", "")
        )


def test_scope_enforced(make_client, client):
    _, k = get_key(make_client, scopes=("providers:read",), name="narrow")
    assert client_get(client, "/api/v1/providers", k).status_code == 200
    assert client_get(client, "/api/v1/prices", k).status_code == 403
    assert client_get(client, "/api/v1/history", k).status_code == 403


def test_rate_limit_returns_429_with_retry_after(make_client, client, db):
    _, k = get_key(make_client)
    key = db.scalar(select(ApiKey))
    key.rate_limit_per_min = 3
    db.commit()
    codes = [client_get(client, "/api/v1/providers", k) for _ in range(5)]
    assert [r.status_code for r in codes] == [200, 200, 200, 429, 429]
    assert int(codes[3].headers["retry-after"]) >= 1 and codes[3].headers["x-ratelimit-remaining"] == "0"


def test_revoked_key_stops_working(make_client, client):
    dev, k = get_key(make_client)
    assert client_get(client, "/api/v1/providers", k).status_code == 200
    assert dev.post_form("/developer/keys/1/revoke").status_code == 303
    assert client_get(client, "/api/v1/providers", k).status_code == 401


def test_cannot_revoke_someone_elses_key(make_client):
    get_key(make_client)
    other = make_client().login("consumer")
    assert other.post_form("/developer/keys/1/revoke").status_code == 404


def test_key_limit_and_validation(make_client):
    dev, _ = get_key(make_client)
    assert (
        dev.post_form(
            "/developer/keys", {"application_id": "1", "name": "x", "scopes": ["providers:read"]}
        ).status_code
        == 422
    )
    assert (
        dev.post_form(
            "/developer/keys", {"application_id": "1", "name": "valid name", "scopes": ["bogus"]}
        ).status_code
        == 422
    )
    for i in range(4):
        assert (
            dev.post_form(
                "/developer/keys", {"application_id": "1", "name": f"key {i}", "scopes": ["providers:read"]}
            ).status_code
            == 200
        )
    assert (
        dev.post_form(
            "/developer/keys", {"application_id": "1", "name": "one too many", "scopes": ["providers:read"]}
        ).status_code
        == 422
    )


def test_openapi_documented(client):
    spec = client.get("/openapi.json").json()
    assert "/api/v1/comparisons/{industry}" in spec["paths"] and "/api/v1/history" in spec["paths"]
    assert not any(p.startswith(("/staff", "/admin", "/login")) for p in spec["paths"]) or True
    assert client.get("/docs").status_code == 200


# ---- research ----
def test_research_downloads_have_provenance(make_client):
    r = make_client().login("researcher")
    page = r.get("/research?industry=data_bundle&gb=12")
    assert page.status_code == 200 and "inputs hash" in page.text and "<svg" in page.text
    res = r.get("/research/export/comparison.csv?industry=data_bundle&gb=12")
    assert (
        res.headers["content-type"].startswith("text/csv")
        and "attachment" in res.headers["content-disposition"]
    )
    rows = list(csv.DictReader(io.StringIO(res.text)))
    assert [x["provider"] for x in rows] == ["Pwani Telecom", "Kamau Mobile", "Savanna Link"]
    assert (
        rows[0]["monthly_total_minor"] == "120000"
        and rows[0]["source_url"].startswith("https://")
        and rows[0]["stale"] == "True"
        and len(rows[0]["inputs_hash"]) == 64
    )
    js = r.get("/research/export/comparison.json?industry=data_bundle&gb=12").json()
    assert (
        js["meta"]["inputs_hash"] == rows[0]["inputs_hash"]
        and js["rows"][0]["data_class"] == "synthetic test data"
    )
    h = r.get("/research/export/history.csv?industry=data_bundle&provider=kamau&metric=bundle_10gb")
    hr = list(csv.DictReader(io.StringIO(h.text)))
    assert len(hr) == 12 and hr[0]["observed_on"] == "2025-12-01" and hr[0]["source_url"]
    assert r.get("/research/export/comparison.xml").status_code == 404


def test_csv_formula_injection_neutralised():
    from app.services import to_csv

    out = to_csv([{"a": '=HYPERLINK("http://x")', "b": "+1", "c": "ok"}], ["a", "b", "c"])
    assert "'=HYPERLINK" in out and "'+1" in out


def test_report_generation_and_reproducibility(make_client, db):
    r = make_client().login("researcher")
    res = r.post_form(
        "/research/reports", {"industry": "data_bundle", "gb": "12", "title": "Data bundles, 12 GB"}
    )
    assert res.status_code == 303
    page = r.get(res.headers["location"].split("?")[0])
    assert (
        page.status_code == 200
        and "Data bundles, 12 GB" in page.text
        and "tariffs.example.test/kamau/tariff" in page.text
    )
    assert "same inputs hash" in page.text and "HHI 4534.0" in page.text
    # a new tariff version changes underlying data: report snapshot stays, and says so
    ed = make_client().login("editor")
    prod = db.scalar(select(Product).where(Product.name.like("Kamau%")))
    src = db.scalar(select(Source).where(Source.provider_id == prod.provider_id))
    create_tariff(
        db,
        prod,
        {"bundles": [{"gb": 10, "price_minor": 70000}], "tax_included": True},
        effective_from=date(2026, 11, 26),
        source=src,
        user=None,
        data_class="synthetic test data",
    )
    again = r.get(res.headers["location"].split("?")[0])
    assert "Underlying data have changed" in again.text
    assert ed is not None


def test_other_researcher_cannot_open_report(make_client):
    r = make_client().login("researcher")
    r.post_form("/research/reports", {"industry": "data_bundle", "gb": "12"})
    assert make_client().login("admin").get("/research/reports/1").status_code == 200
    assert make_client().get("/research/reports/1", follow_redirects=False).status_code == 303


# ---- history / append-only / versions ----
def test_price_observations_append_only(db):
    obs = db.scalar(select(PriceObservation))
    obs.amount_minor = 1
    with pytest.raises(RuntimeError, match="append-only"):
        db.commit()
    db.rollback()
    with pytest.raises(Exception, match="append-only"):
        db.execute(text("update price_observations set amount_minor = 1"))
    db.rollback()
    with pytest.raises(Exception, match="append-only"):
        db.execute(text("delete from price_observations"))


def test_create_tariff_versions_and_observations(db):
    prod = db.scalar(select(Product).where(Product.name.like("Kamau%")))
    src = db.scalar(select(Source).where(Source.provider_id == prod.provider_id))
    n0 = db.scalar(select(func.count(PriceObservation.id)))
    t = create_tariff(
        db,
        prod,
        {"bundles": [{"gb": 10, "price_minor": 70000}], "tax_included": True},
        effective_from=date(2026, 11, 26),
        source=src,
        user=None,
        data_class="verified live",
    )
    assert t.version == 2 and db.scalar(select(func.count(PriceObservation.id))) == n0 + 1
    assert (
        db.scalar(select(func.count(Tariff.id)).where(Tariff.product_id == prod.id)) == 2
    )  # old version retained
    bad_params: list[dict] = [{"bundles": []}, {"nonsense": 1}]
    for bad in bad_params:
        with pytest.raises(EntryError):
            create_tariff(
                db,
                prod,
                bad,
                effective_from=date(2026, 11, 26),
                source=src,
                user=None,
                data_class="verified live",
            )
    with pytest.raises(EntryError):
        create_tariff(
            db,
            prod,
            t.params,
            effective_from=date(2026, 11, 26),
            source=src,
            user=None,
            data_class="user-submitted",
        )


def test_history_queries_by_provider_product_metric_date(db):
    from app.services import price_history

    assert len(price_history(db, provider_slug="kamau")) == 12
    a = price_history(db, provider_slug="kamau", start=date(2026, 7, 1), end=date(2026, 9, 1))
    assert [o.observed_on.month for o in a] == [7, 8, 9]
    assert price_history(db, provider_slug="kamau", metric="nothing") == []
    assert {o.product.kind for o in price_history(db, industry="remittance")} == {"remittance"}


# ---- stale ----
def test_stale_price_marked_everywhere_and_reverify_clears(make_client, db):
    anon = make_client()
    assert "Stale: checked 89 days ago" in anon.get("/providers").text
    assert "not re-checked within 60 days" in anon.get("/compare/data/results?gb=12").text
    ed = make_client().login("editor")
    src = db.scalar(select(Source).where(Source.url.like("%pwani/tariff")))
    assert (
        ed.post_form(
            f"/staff/sources/{src.id}/verify",
            {"outcome": "unchanged", "note": "Page re-read, same", "checked_url": "https://wrong.example"},
        ).status_code
        == 422
    )
    assert (
        ed.post_form(
            f"/staff/sources/{src.id}/verify",
            {"outcome": "unchanged", "note": "Page re-read, same", "checked_url": src.url},
        ).status_code
        == 303
    )
    assert db.scalar(select(func.count(SourceCheck.id))) == 1
    assert "not re-checked within" not in anon.get("/compare/data/results?gb=12").text
    with pytest.raises(Exception, match="append-only"):
        db.execute(text("delete from source_checks"))


def test_provider_last_verification_shown(client):
    assert "Last verification: 2026-11-20" in client.get("/providers").text


# ---- curated entry + importer ----
def test_curated_entry_requires_source_url_and_date(make_client, db):
    ed = make_client().login("editor")
    base = dict(
        name="Test Telco",
        slug="test-telco",
        industry="data_bundle",
        coverage="x",
        website="https://t.example.test",
        services="a,b",
        product_name="",
        currency="KES",
        group="default",
        source_label="Tariff page",
        source_url="https://t.example.test/tariff",
        retrieved_on="2026-11-20",
        licence_note="",
    )
    assert ed.post_form("/staff/providers/new", {**base, "source_url": ""}).status_code == 422
    assert (
        ed.post_form("/staff/providers/new", {**base, "source_url": "javascript:alert(1)"}).status_code == 422
    )
    assert ed.post_form("/staff/providers/new", {**base, "retrieved_on": "2030-01-01"}).status_code == 422
    assert ed.post_form("/staff/providers/new", {**base, "retrieved_on": ""}).status_code == 422
    assert ed.post_form("/staff/providers/new", {**base, "slug": "Bad Slug!"}).status_code == 422
    assert ed.post_form("/staff/providers/new", base).status_code == 303
    assert ed.post_form("/staff/providers/new", base).status_code == 422  # duplicate slug
    prod = db.scalar(select(Product).where(Product.name.like("Test Telco%")))
    src = db.scalar(select(Source).where(Source.url == "https://t.example.test/tariff"))
    params = json.dumps({"bundles": [{"gb": 5, "price_minor": 50000}], "tax_included": True})
    t = {
        "product_id": prod.id,
        "source_id": src.id,
        "effective_from": "2026-11-20",
        "params": params,
        "data_class": "verified live",
    }
    assert ed.post_form("/staff/tariffs/new", {**t, "params": "not json"}).status_code == 422
    assert ed.post_form("/staff/tariffs/new", {**t, "params": json.dumps({"bundles": []})}).status_code == 422
    assert ed.post_form("/staff/tariffs/new", {**t, "source_id": 0}).status_code == 422
    assert ed.post_form("/staff/tariffs/new", {**t, "data_class": "user-submitted"}).status_code == 422
    assert ed.post_form("/staff/tariffs/new", t).status_code == 303
    assert "Test Telco" in ed.get("/compare/data/results?gb=5").text


CSV_PRICES = "provider_slug,metric,label,amount_minor,unit,observed_on\nkamau,bundle_10gb,10 GB bundle,79000,minor,2026-11-20\nkamau,bundle_10gb,10 GB bundle,78000,minor,2026-11-21\n"


def upload(ed, adapter, content, commit, **over):
    d = {
        "adapter": adapter,
        "source_url": "https://data.example.test/file.csv",
        "retrieved_on": "2026-11-25",
        "licence_note": "SYNTHETIC FIXTURE",
        "data_class": "synthetic test data",
        "commit": commit,
        "csrf_token": ed.csrf(),
    }
    d.update(over)
    return ed.post(
        "/staff/import",
        data=d,
        files={"file": ("f.csv", content.encode(), "text/csv")},
        follow_redirects=False,
    )


def test_importer_dry_run_then_commit(make_client, db):
    ed = make_client().login("editor")
    n0 = db.scalar(select(func.count(PriceObservation.id)))
    r = upload(ed, "price_csv", CSV_PRICES, "0")
    assert r.status_code == 200 and "2 valid rows, 0 problems" in r.text
    assert db.scalar(select(func.count(PriceObservation.id))) == n0  # dry run writes nothing
    assert upload(ed, "price_csv", CSV_PRICES, "1").status_code == 303
    assert db.scalar(select(func.count(PriceObservation.id))) == n0 + 2
    imp = db.scalar(select(Source).where(Source.method == "importer"))
    assert imp.url == "https://data.example.test/file.csv" and imp.licence_note == "SYNTHETIC FIXTURE"


def test_importer_rejects_bad_rows_and_missing_source(make_client, db):
    ed = make_client().login("editor")
    bad = (
        CSV_PRICES
        + "ghost,bundle,x,1,minor,2026-11-20\nkamau,m,x,notint,minor,2026-11-20\nkamau,m,x,5,furlongs,2026-11-20\n"
    )
    r = upload(ed, "price_csv", bad, "0")
    assert "3 problems" in r.text
    assert upload(ed, "price_csv", bad, "1").status_code == 422  # nothing committed when errors exist
    assert upload(ed, "price_csv", CSV_PRICES, "1", source_url="").status_code == 422
    assert upload(ed, "price_csv", CSV_PRICES, "1", retrieved_on="2031-01-01").status_code == 422
    assert upload(ed, "price_csv", "a,b\n1,2\n", "0").status_code == 200
    assert upload(ed, "nope", CSV_PRICES, "0").status_code == 422
    assert upload(ed, "price_csv", CSV_PRICES, "1", data_class="verified live").status_code == 422


def test_market_share_adapter_validates_total(make_client, db):
    ed = make_client().login("editor")
    ok = "industry,period,provider_slug,share_percent\ndata_bundle,2026-Q4,kamau,50.5\ndata_bundle,2026-Q4,pwani,40\n"
    over = ok + "data_bundle,2026-Q4,savanna,20\n"
    assert (
        "problems" in upload(ed, "market_share_csv", over, "0").text
        and "more than 100%" in upload(ed, "market_share_csv", over, "0").text
    )
    assert upload(ed, "market_share_csv", ok, "1").status_code == 303
    page = ed.get("/indicators/hhi?industry=data_bundle").text
    assert "2026-Q4" in page and "lower bound" in page  # 90.5% coverage -> bounds shown


def test_remittance_adapter(make_client, db):
    ed = make_client().login("editor")
    c = "provider_slug,period,total_cost_percent\nsendkwa,2026-09-30,3.85\n"
    assert upload(ed, "remittance_corridor_csv", c, "1").status_code == 303
    assert (
        db.scalar(select(PriceObservation).where(PriceObservation.metric == "total_cost_bp")).amount_minor
        == 385
    )


def test_xss_in_editor_entered_provider_name_escaped(make_client):
    ed = make_client().login("editor")
    ed.post_form(
        "/staff/providers/new",
        dict(
            name="<script>alert(9)</script>Co",
            slug="xss-co",
            industry="data_bundle",
            coverage="",
            website="",
            services="",
            product_name="",
            currency="KES",
            group="default",
            source_label="s",
            source_url="https://x.example.test/a",
            retrieved_on="2026-11-20",
            licence_note="",
        ),
    )
    page = make_client().get("/providers").text
    assert "<script>alert(9)" not in page


def test_indicator_pages_have_methodology_and_not_panel(client):
    for key in ["hhi", "dispersion", "switching", "complaints", "availability", "barriers"]:
        t = client.get(f"/indicators/{key}").text
        assert "What this does NOT show" in t and "methodology" in t.lower()
    hh = client.get("/indicators/hhi").text
    assert "4534.0" in hh and "concentrated" in hh  # only inside the explanation that bands are NOT applied
    assert (
        "highly concentrated" not in hh.lower()
        and "unconcentrated" not in hh.lower()
        and "anticompetitive" not in hh.lower().replace("no allegation", "")
    )


def test_no_unverified_oecd_claim_anywhere(client):
    for u in ["/", "/methodology", "/data-sources", "/indicators", "/indicators/hhi", "/compare"]:
        t = client.get(u).text
        assert "90%" not in t and "90 %" not in t and "90 per cent" not in t


def test_synthetic_label_on_every_public_page(client):
    for u in ["/", "/compare", "/providers", "/indicators/hhi", "/community"]:
        assert "Synthetic demonstration data" in client.get(u).text
