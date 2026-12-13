#!/usr/bin/env python3
"""
Automated Playwright + functional + visual verification for Scripture Pixels Overview & Ecosystem page (Phase 2).
Tests the self-contained artifact:
  /home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/74d9606d-6e13-4a54-b63a-0003d32cd7fc/scripture_pixels_overview.html
and dist build:
  /home/antigravity/scripture-pixels/site/dist/index.html
"""

import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ARTIFACT_PATH = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/74d9606d-6e13-4a54-b63a-0003d32cd7fc/scripture_pixels_overview.html"
)
DIST_PATH = Path("/home/antigravity/scripture-pixels/site/dist/index.html")
PILOT_METRICS_PATH = Path("/home/antigravity/scripture-pixels/data/pilot_1john/pilot_metrics.json")
SCREENSHOT_DIR = Path("/home/antigravity/scripture-pixels/tests/screenshots")
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)


def assert_self_contained(html_path: Path) -> None:
    text = html_path.read_text(encoding="utf-8")
    assert len(text) > 500_000, f"{html_path} suspiciously small ({len(text)} bytes)"
    assert "INLINE_CSS_PLACEHOLDER" not in text, "Unreplaced CSS placeholder"
    assert "INLINE_DATA_PLACEHOLDER" not in text, "Unreplaced DATA placeholder"
    assert "INLINE_JS_PLACEHOLDER" not in text, "Unreplaced JS placeholder"
    assert 'src="app.js"' not in text and 'src="src/app.js"' not in text
    assert 'href="styles.css"' not in text and 'href="src/styles.css"' not in text
    assert "data:image/" in text, "Expected base64 embedded overlay images"
    print(f"[PASS] Self-contained check: {html_path.name} ({len(text) / 1024:.1f} KB)")


def run_overview_checks() -> None:
    assert ARTIFACT_PATH.exists(), f"Missing artifact: {ARTIFACT_PATH}"
    assert DIST_PATH.exists(), f"Missing dist: {DIST_PATH}"
    assert PILOT_METRICS_PATH.exists(), f"Missing pilot metrics: {PILOT_METRICS_PATH}"
    assert_self_contained(ARTIFACT_PATH)
    assert_self_contained(DIST_PATH)

    pilot_metrics = json.loads(PILOT_METRICS_PATH.read_text(encoding="utf-8"))
    expected_clean_pct = f"{pilot_metrics['consensus_summary']['consensus_rate_pct']:.1f}%"
    expected_rev_pct = f"{pilot_metrics['consensus_summary']['exception_rate_pct']:.1f}%"
    expected_words = f"{pilot_metrics['pilot_scope']['total_words']:,}"
    expected_cost = f"${pilot_metrics['gemini_telemetry']['batch_api_cost_usd_50pct_discount']:.4f}"

    url = ARTIFACT_PATH.as_uri()
    console_errors = []
    page_errors = []

    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ------------------------------------------------------------------
        # 1. Desktop (1440x900)
        # ------------------------------------------------------------------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_function(
            """() => {
                const hero = document.getElementById('hero-plate-img');
                const poc = document.getElementById('poc-plate-img');
                return hero && poc && hero.complete && poc.complete && hero.naturalWidth > 0 && poc.naturalWidth > 0;
            }"""
        )
        page.wait_for_timeout(350)

        desktop_metrics = page.evaluate(
            """() => {
            const header = document.querySelector('.site-header').getBoundingClientRect();
            const navLinks = Array.from(document.querySelectorAll('#primary-nav a')).length;
            const imgs = Array.from(document.querySelectorAll('img')).map(i => ({
                id: i.id,
                w: i.naturalWidth,
                h: i.naturalHeight
            }));
            return {
                headerHeight: header.height,
                navLinks,
                scrollWidth: document.documentElement.scrollWidth,
                innerWidth: window.innerWidth,
                imgs,
                spectrumRows: document.querySelectorAll('.spectrum-row').length,
                archNodes: document.querySelectorAll('.arch-node').length,
                pocTabCount: document.querySelectorAll('#poc-witness-tabs button').length,
                expertNodes: document.querySelectorAll('.moe-expert-node').length
            };
        }"""
        )
        print("[DESKTOP OVERVIEW]", json.dumps(desktop_metrics))
        assert desktop_metrics["headerHeight"] <= 70
        assert desktop_metrics["navLinks"] <= 4
        assert desktop_metrics["scrollWidth"] <= desktop_metrics["innerWidth"], "Desktop horizontal overflow"
        assert desktop_metrics["spectrumRows"] == 7
        assert desktop_metrics["archNodes"] == 5
        assert desktop_metrics["pocTabCount"] == 3, f"Expected 3 witness tabs, got {desktop_metrics['pocTabCount']}"
        assert desktop_metrics["expertNodes"] == 4, f"Expected 4 MoE expert nodes, got {desktop_metrics['expertNodes']}"

        page.screenshot(path=str(SCREENSHOT_DIR / "overview_desktop_hero.png"))

        # Test Landscape Filter & Row click
        page.locator('#landscape').scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        page.click('.segmented-btn[data-filter="paleo"]')
        paleo_count = page.locator('.spectrum-row').count()
        assert paleo_count == 6, f"Expected 5 paleo + 1 bridge = 6 rows, got {paleo_count}"
        page.click('.segmented-btn[data-filter="all"]')
        page.locator('.spectrum-row', has_text='Masoretica').click()
        assert "Masoretica" in (page.locator('#dossier-title').text_content() or "")
        print("[PASS] Landscape filter & dossier interaction verified")

        # Test Architecture Explorer v1.1.0 Layer 3 & Layer 5 tabs
        page.locator('#architecture').scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        page.locator('.arch-node').nth(2).click()
        page.wait_for_timeout(150)
        l3_code = page.locator('#code-content').text_content() or ""
        assert "experts" in l3_code or "moe_consensus" in l3_code, "Layer 3 missing v1.1.0 MoE snippet"
        page.locator('.arch-node').nth(4).click()
        page.wait_for_timeout(150)
        assert "Dual-Bridge" in (page.locator('#arch-detail-title').text_content() or "")
        page.locator('.code-tab-btn', has_text='Scripture Burrito').click()
        assert "scripture-burrito-alignment" in (page.locator('#code-content').text_content() or "")
        page.locator('.code-tab-btn', has_text='TEI XML').click()
        assert "<TEI" in (page.locator('#code-content').text_content() or "")
        page.screenshot(path=str(SCREENSHOT_DIR / "overview_desktop_architecture.png"))
        print("[PASS] Architecture Explorer v1.1.0 5 layers + real snippets verified")

        # Test PoC Witness Switcher -> 1 John Complete-Book MoE Pilot + Folio Tabs
        page.locator('#flywheel').scroll_into_view_if_needed()
        page.wait_for_timeout(250)
        # Click the 1 John tab (whichever index contains "1 John")
        one_john_tab = page.locator('#poc-witness-tabs button', has_text='1 John')
        assert one_john_tab.count() == 1, "Missing 1 John tab in PoC witness switcher"
        one_john_tab.click()
        page.wait_for_timeout(300)

        poc_check = page.evaluate(
            """() => ({
            name: document.getElementById('poc-witness-name')?.textContent || '',
            method: document.getElementById('poc-pipeline-method')?.textContent || '',
            folioTabs: document.querySelectorAll('#poc-folio-tabs button').length,
            moeHidden: document.getElementById('poc-moe-panel')?.hidden,
            moeSplit: document.getElementById('poc-moe-split')?.textContent || '',
            anomalies: document.querySelectorAll('#poc-anomaly-list li').length,
            imgW: document.getElementById('poc-plate-img')?.naturalWidth || 0
        })"""
        )
        print("[1 JOHN POC]", json.dumps(poc_check))
        assert "1 John" in poc_check["name"], poc_check
        assert poc_check["folioTabs"] == 6, f"Expected 6 folio tabs (p1441-p1446), got {poc_check['folioTabs']}"
        assert not poc_check["moeHidden"], "MoE telemetry panel should be visible on 1 John"
        assert expected_clean_pct in poc_check["moeSplit"], f"Expected {expected_clean_pct} in {poc_check['moeSplit']}"
        assert expected_rev_pct in poc_check["moeSplit"], f"Expected {expected_rev_pct} in {poc_check['moeSplit']}"
        assert poc_check["anomalies"] >= 2, "Expected concrete Expert 3/4 anomaly examples"
        assert poc_check["imgW"] > 0, "1 John folio image broken"

        # Switch folio plate to p1446 (end of 1 John 5:21)
        page.locator('#poc-folio-tabs button').nth(5).click()
        page.wait_for_timeout(200)
        p1446_w = page.evaluate("() => document.getElementById('poc-plate-img').naturalWidth")
        assert p1446_w > 0, "p1446 folio image broken"
        page.screenshot(path=str(SCREENSHOT_DIR / "overview_desktop_poc_1john.png"))
        print("[PASS] 1 John Complete-Book MoE Pilot witness + 6 folio plates verified")

        # Open lightbox modal & dismiss with Escape
        page.click('#poc-plate-trigger')
        page.wait_for_timeout(200)
        assert not page.evaluate("() => document.getElementById('plate-lightbox').hidden"), "Lightbox failed to open"
        assert page.evaluate("() => document.getElementById('lightbox-img').naturalWidth") > 0, "Lightbox image broken"
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        assert page.evaluate("() => document.getElementById('plate-lightbox').hidden"), "Escape failed to dismiss lightbox"
        print("[PASS] Lightbox + Escape dismissal verified")

        # Check 4-Expert MoE & Consensus Gate section
        page.locator('#moe-consensus').scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        gate_check = page.evaluate(
            """() => ({
            cleanPct: document.getElementById('gate-consensus-pct')?.textContent || '',
            revPct: document.getElementById('gate-review-pct')?.textContent || '',
            note: document.getElementById('consensus-card-note')?.textContent || ''
        })"""
        )
        assert gate_check["cleanPct"] == expected_clean_pct, f"Gate mismatch: {gate_check} vs {expected_clean_pct}"
        assert gate_check["revPct"] == expected_rev_pct, f"Gate mismatch: {gate_check} vs {expected_rev_pct}"
        page.screenshot(path=str(SCREENSHOT_DIR / "overview_desktop_moe_gate.png"))
        print("[PASS] 4-Expert MoE Consensus Gate verified")

        # Check Full-Bible Economics Table
        page.locator('#batch-economics').scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        econ_check = page.evaluate(
            """() => {
            const tbl = document.querySelector('.economics-table');
            const rows = Array.from(document.querySelectorAll('#economics-tbody tr')).map(r => r.textContent);
            return {
                rowCount: rows.length,
                text: rows.join(' | '),
                tblWidth: tbl.getBoundingClientRect().width,
                parentWidth: tbl.parentElement.getBoundingClientRect().width
            };
        }"""
        )
        print("[ECONOMICS TABLE]", json.dumps(econ_check))
        assert econ_check["rowCount"] >= 3, "Expected >= 3 rows in economics table"
        assert expected_words in econ_check["text"], f"Expected {expected_words} in economics table"
        assert expected_cost in econ_check["text"], f"Expected {expected_cost} in economics table"
        assert "$36.45" in econ_check["text"], "Expected $36.45 Full-Bible projection"
        page.screenshot(path=str(SCREENSHOT_DIR / "overview_desktop_economics.png"))
        print("[PASS] Full-Bible Economics table verified")

        ctx.close()

        # ------------------------------------------------------------------
        # 2. Mobile (390x844)
        # ------------------------------------------------------------------
        m_ctx = browser.new_context(viewport={"width": 390, "height": 844})
        mpage = m_ctx.new_page()
        mpage.on("console", lambda m: console_errors.append(f"[mobile] {m.text}") if m.type == "error" else None)
        mpage.on("pageerror", lambda err: page_errors.append(f"[mobile] {err}"))

        mpage.goto(url, wait_until="domcontentloaded")
        mpage.wait_for_function(
            "() => { const imgs = Array.from(document.querySelectorAll('img')); return imgs.every(i => !i.getAttribute('src') || (i.complete && i.naturalWidth > 0)); }"
        )
        mpage.wait_for_timeout(350)
        m_metrics = mpage.evaluate(
            """() => ({
            scrollWidth: document.documentElement.scrollWidth,
            innerWidth: window.innerWidth,
            headerHeight: document.querySelector('.site-header').getBoundingClientRect().height
        })"""
        )
        print("[MOBILE OVERVIEW]", json.dumps(m_metrics))
        assert m_metrics["scrollWidth"] <= m_metrics["innerWidth"], f"Mobile horizontal overflow: {m_metrics}"
        mpage.screenshot(path=str(SCREENSHOT_DIR / "overview_mobile_hero.png"))

        # Test mobile nav drawer + Escape
        mpage.click('#nav-toggle')
        mpage.wait_for_timeout(150)
        assert mpage.evaluate("() => document.getElementById('primary-nav').classList.contains('is-open')")
        mpage.keyboard.press("Escape")
        mpage.wait_for_timeout(150)
        assert not mpage.evaluate("() => document.getElementById('primary-nav').classList.contains('is-open')")
        print("[PASS] Mobile layout & nav drawer Escape verified")

        # Scroll to MoE Gate & Economics on mobile
        mpage.locator('#moe-consensus').scroll_into_view_if_needed()
        mpage.wait_for_timeout(200)
        mpage.screenshot(path=str(SCREENSHOT_DIR / "overview_mobile_moe_gate.png"))

        mpage.locator('#batch-economics').scroll_into_view_if_needed()
        mpage.wait_for_timeout(200)
        mpage.screenshot(path=str(SCREENSHOT_DIR / "overview_mobile_economics.png"))

        m_scroll = mpage.evaluate("() => document.documentElement.scrollWidth")
        assert m_scroll <= 390, f"Mobile overflow after scroll: {m_scroll}"

        m_ctx.close()
        browser.close()

    assert not console_errors, f"Console errors: {console_errors}"
    assert not page_errors, f"Page errors: {page_errors}"
    print("[PASS] 0 console errors, 0 uncaught page errors!")


if __name__ == "__main__":
    run_overview_checks()
