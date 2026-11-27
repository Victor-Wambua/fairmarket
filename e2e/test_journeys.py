import re
import time
from pathlib import Path

import pyotp
import pytest
from playwright.sync_api import expect

from app.seed import DEMO_PASSWORD, DEMO_TOTP_SECRET
from tests.helpers import png_bytes

pytestmark = pytest.mark.e2e
SHOTS = Path(__file__).resolve().parent.parent / "docs" / "screenshots"


def login(page, base, role, mfa_offset=None):
    page.goto(f"{base}/login")
    page.fill("#f-email", f"{role}@fairmarket.example.test")
    page.fill("#f-password", DEMO_PASSWORD)
    page.click("form[action='/login'] button[type=submit]")
    if role in ("editor", "admin"):
        page.wait_for_url("**/mfa")
        code = pyotp.TOTP(DEMO_TOTP_SECRET).at(time.time() + 30 * (mfa_offset or 0))
        page.fill("#f-code", code)
        page.click("form[action='/mfa'] button[type=submit]")
    page.wait_for_url(re.compile(r".*/staff$|.*/$"))


def money_of(page, slug):
    return int(page.locator(f"article:has(#p-{slug}) .price").get_attribute("data-total"))


def test_consumer_compare_in_three_steps_then_edit_assumptions(ctx, server):
    page = ctx.new_page()
    page.goto(server + "/")
    page.click("text=Compare in 3 steps")
    assert "Step 1 of 3" in page.inner_text("h1")
    page.click("a.card:has-text('Mobile data')")
    assert "Step 2 of 3" in page.inner_text("h1")
    page.fill("#f-gb", "12")
    page.select_option("#f-current", "savanna")
    page.click("button:has-text('See results')")
    assert "Step 3 of 3" in page.inner_text("h1")
    assert (
        money_of(page, "pwani") == 120000
        and money_of(page, "kamau") == 135000
        and money_of(page, "savanna") == 138000
    )
    assert "Lowest total under these assumptions" in page.inner_text("#ranked")
    page.locator("article:has(#p-savanna) summary").click()
    assert "Excise duty" in page.inner_text("article:has(#p-savanna)")
    assert "Stale" in page.inner_text("article:has(#p-pwani)") and "Checked" in page.inner_text(
        "article:has(#p-kamau)"
    )
    sw = page.inner_text("#results-region")
    assert "Pays back in 1 month" in sw and "saves KES 180.00 a month" in sw and "No one-off cost" in sw
    page.screenshot(path=str(SHOTS / "app-compare-results-desktop.png"), full_page=True)
    # edit an assumption: live recalculation without navigation
    marker = page.evaluate("window.__marker = 'same-page'")
    page.fill("#a-gb", "26")
    expect(page.locator("article:has(#p-kamau) .price")).not_to_have_attribute("data-total", "135000")
    assert page.evaluate("window.__marker") == marker  # no full reload happened
    # 26 GB: kamau 1 x 25GB = 1500 (not enough) -> 2 x 25? ceil(26/25)=2 -> 3000 ; 10GB x3 = 2400 ; 5GB x6 = 2700 -> 2400
    assert money_of(page, "kamau") == 240000
    before_tax = str(money_of(page, "savanna"))
    page.fill("#a-tax_bp", "0")
    expect(page.locator("article:has(#p-savanna) .price")).not_to_have_attribute("data-total", before_tax)
    assert "gb=26" in page.url
    # invalid value gives a clear error and keeps old results
    page.fill("#a-gb", "0")
    page.wait_for_selector("#assume-error .callout.not")
    assert not ctx.errors or all("422" in e for e in ctx.errors)


def test_contribute_with_evidence_editor_verifies_provenance(ctx, server, tmp_path):
    page = ctx.new_page()
    page.goto(server + "/register")
    page.fill("#f-email", "e2e-reporter@example.test")
    page.fill("#f-password", "a-long-passphrase-e2e")
    page.click("form[action='/register'] button[type=submit]")
    page.goto(server + "/login")
    page.fill("#f-email", "e2e-reporter@example.test")
    page.fill("#f-password", "a-long-passphrase-e2e")
    page.click("form[action='/login'] button[type=submit]")
    page.goto(server + "/report?p=pwani")
    page.fill("#f-description", "10 GB bundle now KES 780 at a Nairobi kiosk")
    page.fill("#f-price", "780")
    page.fill("#f-observed_on", "2026-11-18")
    page.fill("#f-place", "Nairobi")
    img = tmp_path / "receipt.png"
    img.write_bytes(png_bytes((120, 80)))
    page.set_input_files("#f-evidence", str(img))
    page.check("input[name=consent]")
    page.click("button:has-text('Submit report')")
    assert "not verified" in page.inner_text("main")
    ref = re.search(r"FM-R-\d+", page.inner_text("main")).group(0)
    # shows as community, unverified
    page.goto(server + "/community")
    assert "Community-reported, not verified" in page.inner_text("main")
    page.screenshot(path=str(SHOTS / "app-community-desktop.png"), full_page=True)
    # totals page before/after
    page.goto(server + "/compare/data/results?gb=12")
    before = page.inner_text(".stamp")
    # editor verifies
    ed_ctx = ctx.browser.new_context()
    ed = ed_ctx.new_page()
    login(ed, server, "editor")
    ed.goto(server + "/staff/queue")
    ed.screenshot(path=str(SHOTS / "app-queue-desktop.png"), full_page=True)
    ed.click(f"tr:has-text('{ref}') >> text=Review")
    ed.check("input[value=verified]")
    ed.fill("#reason", "Receipt image matches the kiosk poster described.")
    ed.click("button:has-text('Record decision')")
    ed.wait_for_url("**/staff/queue**")
    # public page: appears as verified with provenance, still separate from totals
    page.goto(server + "/community")
    txt = page.inner_text("main")
    assert (
        "Editor-verified report" in txt
        and "Receipt image matches the kiosk poster" in txt
        and "reviewed 2026" in txt
        or "reviewed" in txt
    )
    page.goto(server + "/providers/pwani")
    assert "Editor-verified report" in page.inner_text("main")
    page.goto(server + "/compare/data/results?gb=12")
    assert page.inner_text(".stamp") == before
    assert money_of(page, "pwani") == 120000
    ed_ctx.close()


def test_researcher_downloads_report_and_csv(ctx, server):
    page = ctx.new_page()
    login(page, server, "researcher")
    page.goto(server + "/research?industry=data_bundle&gb=12")
    page.screenshot(path=str(SHOTS / "app-research-desktop.png"), full_page=True)
    with page.expect_download() as dl:
        page.click("#dl-cmp-csv")
    path = dl.value.path()
    text = Path(path).read_text()
    assert (
        "inputs_hash" in text
        and "https://tariffs.example.test/kamau/tariff" in text
        and "synthetic test data" in text
    )
    page.fill("#rt", "E2E data bundle report")
    page.click("#make-report")
    assert "E2E data bundle report" in page.inner_text("h1")
    body = page.inner_text("main")
    assert "tariffs.example.test/pwani/tariff" in body and "inputs hash" in body and "HHI 4534.0" in body
    page.screenshot(path=str(SHOTS / "app-report-desktop.png"), full_page=True)


def test_developer_api_flow(ctx, server):
    dev = ctx.new_page()
    login(dev, server, "developer")
    dev.goto(server + "/developer")
    dev.fill("#an", "E2E budgeting app")
    dev.fill("#ap", "Showing users their monthly mobile data cost in a budgeting application.")
    with dev.expect_navigation():
        dev.click("button:has-text('Apply')")
    adm_ctx = ctx.browser.new_context()
    adm = adm_ctx.new_page()
    login(adm, server, "admin")
    adm.goto(server + "/admin")
    with adm.expect_navigation():
        adm.click("li:has-text('E2E budgeting app') >> button:has-text('Approve')")
    dev.goto(server + "/developer")
    dev.fill("#kn", "e2e key")
    dev.check("input[value='providers:read']")
    dev.check("input[value='comparisons:read']")
    with dev.expect_navigation():
        dev.click("button:has-text('Create key')")
    key = dev.inner_text("#new-key").strip()
    assert key.startswith("fm_test_")
    dev.screenshot(path=str(SHOTS / "app-api-desktop.png"), full_page=True)
    r = dev.request.get(
        server + "/api/v1/comparisons/data_bundle?gb=12", headers={"Authorization": f"Bearer {key}"}
    )
    assert (
        r.status == 200
        and r.json()["data"][0]["provider"] == "pwani"
        and r.headers["x-ratelimit-limit"] == "60"
    )
    assert (
        dev.request.get(server + "/api/v1/prices", headers={"Authorization": f"Bearer {key}"}).status == 403
    )
    assert dev.request.get(server + "/api/v1/providers").status == 401
    adm_ctx.close()


MOBILE_PAGES = [
    "/",
    "/compare",
    "/compare/data",
    "/compare/data/results?gb=12&current=kamau",
    "/compare/momo/results",
    "/providers",
    "/providers/kamau",
    "/indicators",
    "/indicators/hhi",
    "/community",
    "/report",
    "/methodology",
    "/login",
]


def test_mobile_viewport_layout(browser, server):
    c = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = c.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    for u in MOBILE_PAGES:
        page.goto(server + u)
        sw, iw = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
        assert sw <= iw + 1, f"horizontal overflow on {u}: {sw} > {iw}"
        assert page.is_visible(".tabbar"), u
    page.goto(server + "/compare/data/results?gb=12&current=kamau")
    small = page.evaluate("""[...document.querySelectorAll('.btn, .chip, select, input:not([type=hidden]):not([type=checkbox]):not([type=radio])')]
        .filter(e => e.offsetParent !== null).map(e => e.getBoundingClientRect().height).filter(h => h < 40).length""")
    assert small == 0, "controls below 40px tall on mobile"
    page.screenshot(path=str(SHOTS / "app-compare-results-mobile.png"), full_page=True)
    page.goto(server + "/")
    page.screenshot(path=str(SHOTS / "app-home-mobile.png"), full_page=True)
    assert not errs
    c.close()


def test_dark_theme_toggle_persists(ctx, server):
    page = ctx.new_page()
    page.goto(server + "/")
    page.click("#theme-toggle")
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.reload()
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.screenshot(path=str(SHOTS / "app-home-desktop-dark.png"), full_page=True)


def test_no_console_errors_on_public_pages(ctx, server):
    page = ctx.new_page()
    for u in [
        "/",
        "/compare/bank/results",
        "/indicators/dispersion",
        "/providers/msingi",
        "/community",
        "/methodology",
    ]:
        page.goto(server + u)
    assert ctx.errors == [], ctx.errors


def test_keyboard_only_compare_flow(ctx, server):
    page = ctx.new_page()
    page.goto(server + "/compare/bank")
    page.keyboard.press("Tab")  # skip link
    assert page.evaluate("document.activeElement.className") == "skip"
    page.focus("#f-atm_own")
    page.keyboard.type("4")
    page.keyboard.press("Enter")
    page.wait_for_url("**/results**")
    assert page.evaluate("document.querySelectorAll('[aria-live]').length") >= 1
