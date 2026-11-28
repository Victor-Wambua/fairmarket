"""Automated accessibility sweep (axe-core, DEV-only dependency installed under tools/) and keyboard-only journeys.

Every reachable screen is scanned per role at 375px and 1280px, light and dark. Serious/critical violations fail the test.
Run `npm ci --prefix tools` first; the sweep is skipped with a clear reason if axe-core is not installed.
"""

import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

from app.seed import DEMO_PASSWORD
from e2e.test_journeys import login

AXE = Path(__file__).resolve().parent.parent / "tools" / "node_modules" / "axe-core" / "axe.min.js"
pytestmark = pytest.mark.e2e

PUBLIC = [
    "/",
    "/compare",
    "/compare/data",
    "/compare/data/results?gb=12",
    "/compare/bank/results",
    "/providers",
    "/providers/pwani",
    "/indicators",
    "/indicators/hhi",
    "/indicators/dispersion",
    "/methodology",
    "/data-sources",
    "/community",
    "/report?p=pwani",
    "/correction",
    "/login",
    "/register",
    "/docs",
    "/nope-404",
]
ROLE_PAGES = {
    "consumer": ["/account", "/developer"],
    "editor": [
        "/staff",
        "/staff/queue",
        "/staff/queue/1",
        "/staff/sources/1/verify",
        "/staff/sources",
        "/staff/providers",
        "/staff/providers/new",
        "/staff/tariffs/new",
        "/staff/import",
        "/staff/corrections",
        "/account",
        "/developer",
    ],
    "researcher": ["/research?industry=data_bundle&gb=12", "/research/reports/1", "/account", "/developer"],
    "developer": ["/developer", "/account"],
    "admin": ["/admin", "/staff", "/account", "/research", "/developer", "/mfa/setup"],
}


def scan(page):
    page.add_script_tag(path=str(AXE))
    res = page.evaluate(
        "axe.run(document, {resultTypes:['violations']}).then(r => r.violations.map(v => ({id:v.id, impact:v.impact, n:v.nodes.length, t:v.nodes[0].target.join(' ')})))"
    )
    return [v for v in res if v["impact"] in ("serious", "critical")]


def sweep(browser, base, role, pages):
    found = []
    for size, mobile in (({"width": 375, "height": 812}, True), ({"width": 1280, "height": 800}, False)):
        for scheme in ("light", "dark"):
            c = browser.new_context(viewport=size, color_scheme=scheme, is_mobile=mobile, bypass_csp=True)
            c.add_init_script(f"try{{localStorage.setItem('fm-theme','{scheme}')}}catch(e){{}}")
            pg = c.new_page()
            if role:
                if role == "consumer":
                    pg.goto(f"{base}/login")
                    pg.fill("#f-email", "consumer@fairmarket.example.test")
                    pg.fill("#f-password", DEMO_PASSWORD)
                    pg.click("form[action='/login'] button[type=submit]")
                    pg.wait_for_url(re.compile(r".*/$"))
                else:
                    login(pg, base, role)
                if role == "researcher":  # make sure a saved report exists to scan
                    pg.goto(f"{base}/research?industry=data_bundle&gb=12")
                    pg.click("#make-report")
            for u in pages:
                pg.goto(base + u)
                if "/docs" == u:
                    pg.wait_for_load_state("networkidle")
                for v in scan(pg):
                    found.append(
                        f"{role or 'anon'} {size['width']} {scheme} {u}: {v['id']} {v['impact']} x{v['n']} {v['t']}"
                    )
            c.close()
    return found


@pytest.mark.skipif(not AXE.exists(), reason="axe-core not installed (npm ci --prefix tools)")
@pytest.mark.parametrize("role", [None, *ROLE_PAGES])
def test_axe_no_serious_or_critical(browser, server, role):
    found = sweep(browser, server, role, PUBLIC if role is None else ROLE_PAGES[role])
    print(json.dumps(found, indent=1))
    assert not found, "\n".join(found)


# ---------------- keyboard-only walkthroughs (Tab / Shift+Tab / Enter / Space only) ----------------
FOCUS_JS = """() => { const e = document.activeElement; if (!e || e === document.body) return null;
  const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
  return {tag: e.tagName, id: e.id, cls: e.className && e.className.baseVal === undefined ? e.className : '', text: (e.innerText || e.value || e.getAttribute('aria-label') || '').slice(0, 40),
          outline: parseFloat(cs.outlineWidth) > 0 && cs.outlineStyle !== 'none', shadow: cs.boxShadow !== 'none', visible: r.width > 0 && r.height > 0, main: !!e.closest('main'), href: e.getAttribute('href')} }"""


def tab_until(page, matcher, limit=80, key="Tab"):
    """Press Tab until `matcher(info)` is true; every focused element on the way must show a visible focus indicator."""
    seen = []
    for _ in range(limit):
        page.keyboard.press(key)
        info = page.evaluate(FOCUS_JS)
        if info is None:
            continue
        assert info["visible"], f"focus on an invisible element: {info}"
        assert info["outline"] or info["shadow"], f"no visible focus indicator on {info}"
        seen.append(info)
        if matcher(info):
            return info
    raise AssertionError(f"never reached target; saw {[s['text'] or s['tag'] for s in seen][-8:]}")


def test_keyboard_skip_link_and_theme_toggle(ctx, server):
    page = ctx.new_page()
    page.goto(server + "/providers")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.className") == "skip"
    assert page.evaluate("getComputedStyle(document.activeElement).left") != "-999px"  # visible while focused
    page.keyboard.press("Enter")
    assert page.evaluate("location.hash") == "#main"
    page.keyboard.press("Tab")
    assert page.evaluate("!!document.activeElement.closest('main')"), (
        "skip link must land the next Tab inside main content"
    )
    # theme toggle by keyboard
    page.focus("#theme-toggle")
    page.keyboard.press("Enter")
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.keyboard.press("Space")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"


def test_keyboard_only_consumer_journey_no_trap(ctx, server):
    page = ctx.new_page()
    page.goto(server + "/compare")
    tab_until(page, lambda i: i["main"] and "Mobile data" in i["text"])
    page.keyboard.press("Enter")
    page.wait_for_url("**/compare/data")
    tab_until(page, lambda i: i["id"] == "f-gb")
    page.keyboard.type("12")
    tab_until(page, lambda i: "See results" in i["text"])
    page.keyboard.press("Enter")
    page.wait_for_url("**/results**")
    assert "Step 3 of 3" in page.inner_text("h1")
    # edit an assumption from the keyboard: live recalculation, focus stays put
    tab_until(page, lambda i: i["id"] == "a-gb")
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("26")
    expect(page.locator("article:has(#p-kamau) .price")).to_have_attribute("data-total", "240000")
    assert page.evaluate("document.activeElement.id") == "a-gb"
    # no keyboard trap: Tab reaches the footer API link, Shift+Tab walks back out again
    tab_until(page, lambda i: i["href"] == "/docs", limit=120)
    tab_until(page, lambda i: i["id"] == "a-gb", limit=120, key="Shift+Tab")


def test_keyboard_only_report_form_and_login_errors(ctx, server):
    page = ctx.new_page()
    page.goto(server + "/login")
    tab_until(page, lambda i: i["id"] == "f-email")
    page.keyboard.type("consumer@fairmarket.example.test")
    page.keyboard.press("Tab")
    page.keyboard.type("wrong-password-123")
    page.keyboard.press("Enter")
    expect(page.locator(".flash.error, .callout.not, [role=alert]:not(:empty)").first).to_be_visible()
    page.fill("#f-password", DEMO_PASSWORD)
    page.fill("#f-email", "consumer@fairmarket.example.test")
    page.click("form[action='/login'] button[type=submit]")
    page.wait_for_url(re.compile(r".*/$"))
    page.goto(server + "/report?p=pwani")
    tab_until(page, lambda i: i["id"] == "f-description")


def test_keyboard_only_staff_queue_journey(ctx, server):
    page = ctx.new_page()
    login(page, server, "editor")
    page.goto(server + "/staff/sources")
    info = tab_until(page, lambda i: i["main"] and i["text"].strip() == "Re-verify")
    assert info["href"].startswith("/staff/sources/")
    page.keyboard.press("Enter")
    page.wait_for_url("**/verify")
    tab_until(page, lambda i: i["tag"] == "INPUT" and i["main"])


# ---------------- print styles ----------------
PRINT_PAGES = [
    "/compare/data/results?gb=12",
    "/providers/pwani",
    "/indicators/hhi",
    "/indicators/dispersion",
    "/methodology",
    "/data-sources",
    "/docs",
]


def test_print_styles_every_report_page(browser, server):
    c = browser.new_context(viewport={"width": 794, "height": 1123})  # A4 at 96 dpi
    pg = c.new_page()
    login(pg, server, "researcher")
    pg.goto(server + "/research?industry=data_bundle&gb=12")
    pg.click("#make-report")
    pg.wait_for_url("**/research/reports/*")
    pg.emulate_media(media="print")
    pages = PRINT_PAGES + [pg.url.replace(server, "")]
    for u in pages:
        pg.goto(server + u)
        r = pg.evaluate(
            """() => ({over: document.documentElement.scrollWidth - window.innerWidth,
              nav: !!document.querySelector('header.top') && getComputedStyle(document.querySelector('header.top')).display !== 'none',
              tab: !!document.querySelector('.tabbar') && getComputedStyle(document.querySelector('.tabbar')).display !== 'none',
              banner: !!document.querySelector('.syn-banner') && getComputedStyle(document.querySelector('.syn-banner')).display !== 'none',
              clipped: [...document.querySelectorAll('.tw')].filter(w => getComputedStyle(w).overflowX !== 'visible').length,
              stacked: [...document.querySelectorAll('table.stack')].filter(t => getComputedStyle(t).display === 'block').length,
              dark: getComputedStyle(document.body).backgroundColor})"""
        )
        assert r["over"] <= 1, (u, r)
        assert not r["nav"] and not r["tab"], (u, r)
        assert r["banner"], f"synthetic-data banner must print on {u}"
        assert r["clipped"] == 0, (u, r)
        assert r["dark"] == "rgb(255, 255, 255)", (u, r)
    c.close()


# ---------------- performance budget (page weight, request count, layout shift) ----------------
PERF_JS = """() => new Promise(res => { let cls = 0;
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) cls += e.value; }).observe({type: 'layout-shift', buffered: true});
  setTimeout(() => { const nav = performance.getEntriesByType('navigation')[0]; const rs = performance.getEntriesByType('resource');
    res({bytes: nav.transferSize + rs.reduce((a, r) => a + r.transferSize, 0), requests: 1 + rs.length, cls: cls}); }, 600); })"""
PERF_PAGES = [
    "/",
    "/compare/data/results?gb=12",
    "/providers",
    "/providers/pwani",
    "/indicators/hhi",
    "/indicators/dispersion",
    "/community",
    "/docs",
]


@pytest.mark.parametrize("size", [(375, 812), (1280, 800)])
def test_performance_budget(browser, server, size):
    c = browser.new_context(viewport={"width": size[0], "height": size[1]})
    pg = c.new_page()
    rows = {}
    for u in PERF_PAGES:
        pg.goto(server + u, wait_until="load")
        rows[u] = pg.evaluate(PERF_JS)
    print("PERF", size, json.dumps(rows))
    for u, r in rows.items():
        assert r["requests"] <= 8, (u, r)
        assert r["bytes"] <= 150_000, (u, r)
        assert r["cls"] < 0.02, (u, r)
    c.close()


def test_mobile_tables_are_cards_and_header_fits(browser, server):
    c = browser.new_context(viewport={"width": 375, "height": 812}, is_mobile=True)
    pg = c.new_page()
    login(pg, server, "editor")
    for u in ["/staff/sources", "/staff/providers", "/providers/pwani", "/indicators/hhi", "/developer"]:
        pg.goto(server + u)
        pg.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
        r = pg.evaluate(
            """() => ({over: document.documentElement.scrollWidth - innerWidth,
              tables: [...document.querySelectorAll('.tw > table.stack')].length,
              cards: [...document.querySelectorAll('.tw > table.stack tbody tr')].filter(t => getComputedStyle(t).display === 'block').length,
              unlabelled: [...document.querySelectorAll('.tw > table.stack td:not([colspan])')].filter(td => !td.dataset.label).length,
              signout: (() => { const b = [...document.querySelectorAll('header button')].find(x => x.textContent.includes('Sign out')); const r = b.getBoundingClientRect(); return r.right <= innerWidth && r.left >= 0; })()})"""
        )
        assert r["over"] <= 1 and r["signout"], (u, r)
        assert r["tables"] >= 1 and r["cards"] >= 1 and r["unlabelled"] <= r["cards"], (
            u,
            r,
        )  # only the unnamed action column may lack a label
    pg.goto(server + "/staff")
    assert pg.locator("aside.sidebar a").first.is_visible(), "staff navigation must be reachable on phones"
    c.close()
