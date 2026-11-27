import io
import os
from pathlib import Path

from PIL import Image
from sqlalchemy import select

from app.config import settings
from app.models import CommunityReport
from tests.helpers import REPORT, jpeg_with_exif, png_bytes


def submit(c, data=None, file=None, name="shot.png", ctype="image/png"):
    d = {**REPORT, **(data or {}), "csrf_token": c.csrf()}
    files = {"evidence": (name, file, ctype)} if file is not None else None
    return c.post("/report", data=d, files=files, follow_redirects=False)


def test_report_requires_login(client):
    assert client.get("/report", follow_redirects=False).status_code == 303
    assert client.post_form("/report", REPORT).status_code == 303


def test_submit_with_evidence_and_listing(client, db):
    client.login("consumer")
    r = submit(client, file=png_bytes())
    assert r.status_code == 200 and "FM-R-1" in r.text and "not verified" in r.text
    rep = db.scalar(select(CommunityReport))
    assert (
        rep.status == "pending" and rep.evidence_path and rep.price_minor == 78000 and rep.currency == "KES"
    )
    page = client.get("/community").text
    assert "Community-reported, not verified" in page and "FM-R-1" in page


def test_validation_errors(client):
    client.login("consumer")
    for bad, _field in [
        ({"description": "short"}, "description"),
        ({"price": "-5"}, "price"),
        ({"price": "12.345"}, "price"),
        ({"price": "abc"}, "price"),
        ({"observed_on": "2099-01-01"}, "observed_on"),
        ({"observed_on": "2020-01-01"}, "observed_on"),
        ({"provider": "nope"}, "provider"),
        ({"consent": ""}, "consent"),
        ({"description": "see http://spam.example for deals now"}, "description"),
    ]:
        r = submit(client, bad)
        assert r.status_code == 422, (bad, r.status_code)


def test_honeypot_stores_nothing(client, db):
    client.login("consumer")
    r = submit(client, {"website": "http://bot.example"})
    assert r.status_code == 303
    assert db.scalar(select(CommunityReport)) is None


def test_exact_duplicate_by_same_user_rejected_and_cross_user_flagged(make_client, db):
    a, b = make_client().login("consumer"), make_client().login("contributor")
    assert submit(a).status_code == 200
    assert submit(a).status_code == 409
    assert submit(b).status_code == 200
    rows = list(db.scalars(select(CommunityReport).order_by(CommunityReport.id)))
    assert rows[1].possible_duplicate_of == rows[0].id


def test_duplicate_evidence_hash_flagged(make_client, db):
    a, b = make_client().login("consumer"), make_client().login("contributor")
    img = png_bytes((64, 64), (1, 2, 3))
    submit(a, file=img)
    submit(b, {"description": "A different description of the same screenshot", "price": "790"}, file=img)
    rows = list(db.scalars(select(CommunityReport).order_by(CommunityReport.id)))
    assert rows[1].possible_duplicate_of == rows[0].id


def test_pending_cap_for_new_users(client):
    client.login("consumer")
    for i in range(5):
        assert submit(client, {"price": str(700 + i)}).status_code == 200
    assert submit(client, {"price": "900"}).status_code == 422


def test_report_rate_limit(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_report_per_day", 3)
    client.login("contributor")
    codes = [submit(client, {"price": str(700 + i)}).status_code for i in range(5)]
    assert 429 in codes


# ---- upload abuse ----
def test_upload_rejects_non_image_disguised_as_png(client):
    client.login("consumer")
    assert submit(client, file=b"<?php system($_GET['c']); ?>", name="x.png").status_code == 422
    assert submit(client, file=b"%PDF-1.4 fake", name="x.pdf", ctype="application/pdf").status_code == 422
    assert submit(client, file=b"MZ\x90\x00 executable", name="x.png").status_code == 422


def test_upload_rejects_oversize_empty_truncated_and_bomb(client):
    client.login("consumer")
    big = png_bytes((1200, 1200))
    big += os.urandom(settings.max_upload_bytes)
    assert submit(client, file=big).status_code == 422
    assert submit(client, file=png_bytes()[:30]).status_code == 422  # truncated
    bomb = io.BytesIO()
    Image.new("1", (20000, 20000)).save(bomb, "PNG")
    assert len(bomb.getvalue()) < settings.max_upload_bytes
    assert submit(client, file=bomb.getvalue()).status_code == 422


def test_upload_strips_exif_and_trailing_payload(client, db):
    client.login("consumer")
    raw = jpeg_with_exif() + b"<script>alert(1)</script>"
    assert b"SecretCameraMaker" in raw
    assert submit(client, file=raw, name="p.jpg", ctype="image/jpeg").status_code == 200
    rep = db.scalar(select(CommunityReport))
    stored = (Path(settings.evidence_dir) / rep.evidence_path).read_bytes()
    assert (
        b"SecretCameraMaker" not in stored
        and b"<script>" not in stored
        and not Image.open(io.BytesIO(stored)).getexif()
    )
    assert (
        rep.evidence_path.endswith(".jpg") and len(rep.evidence_path) > 30
    )  # random name, client filename ignored


def test_evidence_is_private(make_client, db):
    owner, other, editor = (
        make_client().login("consumer"),
        make_client().login("contributor"),
        make_client().login("editor"),
    )
    submit(owner, file=png_bytes())
    assert make_client().get("/staff/evidence/1", follow_redirects=False).status_code == 303
    assert other.get("/staff/evidence/1").status_code == 404
    assert owner.get("/staff/evidence/1").status_code == 200
    r = editor.get("/staff/evidence/1")
    assert (
        r.status_code == 200
        and r.headers["content-type"] == "image/png"
        and "no-store" in r.headers["cache-control"]
    )
    assert "/static/" not in (db.scalar(select(CommunityReport)).evidence_path or "")


# ---- editor verification workflow and separation ----
def totals(client):
    return client.get("/compare/data/results?gb=12").text


def test_verification_workflow_and_provenance(make_client, db):
    consumer, editor = make_client().login("consumer"), make_client().login("editor")
    submit(consumer, file=png_bytes())
    page = editor.get("/staff/queue").text
    assert "FM-R-1" in page
    review = editor.get("/staff/queue/1")
    assert review.status_code == 200 and "Open evidence image" in review.text
    # reason is mandatory, decision is mandatory
    assert editor.post_form("/staff/queue/1", {"decision": "verified", "reason": ""}).status_code == 422
    assert (
        editor.post_form(
            "/staff/queue/1", {"decision": "", "reason": "checked against the shop poster photo"}
        ).status_code
        == 422
    )
    assert (
        editor.post_form(
            "/staff/queue/1",
            {"decision": "verified", "reason": "Matches the receipt photo and the kiosk poster."},
        ).status_code
        == 303
    )
    rep = db.scalar(select(CommunityReport))
    db.refresh(rep)
    assert rep.status == "verified" and rep.reviewed_by and rep.reporter.role == "contributor"
    public = consumer.get("/community").text
    assert (
        "Editor-verified report" in public
        and "Matches the receipt photo" in public
        and "reviewed 2" in public
    )
    # final decisions cannot be flipped
    assert (
        editor.post_form(
            "/staff/queue/1", {"decision": "rejected", "reason": "changed my mind later on"}
        ).status_code
        == 422
    )


def test_editor_cannot_review_own_report(make_client):
    ed = make_client().login("editor")
    submit(ed)
    assert (
        ed.post_form(
            "/staff/queue/1", {"decision": "verified", "reason": "I trust myself completely"}
        ).status_code
        == 422
    )


def test_verified_community_report_never_changes_comparisons(make_client, db):
    consumer, editor, anon = make_client().login("consumer"), make_client().login("editor"), make_client()
    before = anon.get("/compare/data/results?gb=12").text
    stamp_before = before.split("inputs hash ")[1].split("<")[0]
    submit(
        consumer,
        {"price": "1.00", "description": "Pwani 10GB bundle KES 1 (an extreme claim)"},
        file=png_bytes(),
    )
    editor.post_form(
        "/staff/queue/1", {"decision": "verified", "reason": "Checked evidence image thoroughly."}
    )
    after = anon.get("/compare/data/results?gb=12").text
    assert after.split("inputs hash ")[1].split("<")[0] == stamp_before  # identical reproducibility hash
    assert "KES 1.00" in after and "Community reports (not included in the totals)" in after
    # the report text appears only inside the community section
    sec = after.split("Community reports (not included")[1]
    assert (
        "an extreme claim" in sec
        and "an extreme claim" not in after.split("Community reports (not included")[0]
    )


def test_rejected_and_needs_evidence_states(make_client):
    consumer, editor = make_client().login("consumer"), make_client().login("editor")
    submit(consumer)
    assert (
        editor.post_form(
            "/staff/queue/1", {"decision": "needs_evidence", "reason": "Please attach a screenshot."}
        ).status_code
        == 303
    )
    assert "Evidence requested" in consumer.get("/account").text
    assert (
        editor.post_form(
            "/staff/queue/1", {"decision": "rejected", "reason": "Promotional price expired."}
        ).status_code
        == 303
    )
    assert "Not accepted" in consumer.get("/community").text


def test_xss_in_report_is_escaped(make_client):
    consumer = make_client().login("consumer")
    submit(
        consumer,
        {"description": "<script>alert(1)</script><img src=x onerror=alert(2)>", "place": "<b>x</b>"},
    )
    page = consumer.get("/community").text
    assert (
        "<script>alert(1)" not in page
        and "&lt;script&gt;" in page
        and "<img src=x" not in page
        and "<b>x</b>" not in page
    )


def test_csrf_enforced(client):
    client.login("consumer")
    assert client.post("/report", data=REPORT, follow_redirects=False).status_code == 403  # no token
    assert (
        client.post("/report", data={**REPORT, "csrf_token": "x" * 64}, follow_redirects=False).status_code
        == 403
    )
    assert client.post("/logout", follow_redirects=False).status_code == 403
    # token from a different browser id is rejected
    other = client.csrf()[::-1]
    assert client.post("/correction", data={"csrf_token": other}, follow_redirects=False).status_code == 403
    assert (
        client.post("/login", data={"email": "a", "password": "b"}, follow_redirects=False).status_code == 403
    )


def test_csrf_header_accepted(client):
    r = client.post(
        "/correction", data={"provider": "x"}, headers={"X-CSRF-Token": client.csrf()}, follow_redirects=False
    )
    assert r.status_code == 422


def test_correction_flow(make_client, db):
    anon, editor = make_client(), make_client().login("editor")
    r = anon.post_form(
        "/correction",
        {
            "provider": "kamau",
            "message": "The 10 GB price page changed on 20 Nov",
            "source_url": "https://kamau.example.test/new",
        },
    )
    assert r.status_code == 303
    assert (
        anon.post_form(
            "/correction", {"provider": "kamau", "message": "short", "source_url": "ftp://x"}
        ).status_code
        == 422
    )
    assert (
        anon.post_form(
            "/correction",
            {
                "provider": "kamau",
                "message": "bot message here ok",
                "source_url": "https://a.test/x",
                "website": "spam",
            },
        ).status_code
        == 303
    )
    assert "The 10 GB price page" in editor.get("/staff/corrections").text
    assert (
        editor.post_form(
            "/staff/corrections/1",
            {"decision": "accepted", "note": "Provider states the price changed on 20 Nov 2026."},
        ).status_code
        == 303
    )
    assert "Provider states the price changed" in anon.get("/providers/kamau").text
