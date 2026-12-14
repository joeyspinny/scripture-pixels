#!/usr/bin/env python3
"""
Automated Playwright + functional + visual verification for Scripture Pixels Overview (Phase 3).
Tests:
  1. Standalone artifact: scripture_pixels_overview.html
  2. Dist single-file: site/dist/index.html
  3. GitHub Pages staged site (`docs/`): / and /studio/ over HTTP!
Across Desktop (1440x900) and Mobile (390x844), verifying:
  - 4-witness PoC switcher (Jonah OT complete, 1 John NT complete, Gen 1, John 1)
  - Embedded overlay plates from BOTH Jonah (3 folios) and 1 John (6 folios)
  - Before (Classical DP) vs After (Kraken CTC WFST) metrics hydrated from pilot_2book_metrics.json
  - Measured 2-vCPU vs Projected 1xGPU throughput & 66-book scaling roadmap
  - Launch Interactive Studio link -> ./studio/ works with 0 errors in docs/
  - Lightbox + mobile nav Escape dismissal
"""

import http.server
import json
import threading
from functools import partial
from pathlib import Path
from playwright.sync_api import sync_playwright

ARTIFACT_PATH = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/74d9606d-6e13-4a54-b63a-0003d32cd7fc/scripture_pixels_overview.html"
)
DIST_PATH = Path("/home/antigravity/scripture-pixels/site/dist/index.html")
DOCS_DIR = Path("/home/antigravity/scripture-pixels/docs")
METRICS_2BOOK_PATH = Path("/home/antigravity/scripture-pixels/data/pilot_2book_metrics.json")
SCREENSHOT_DIR = Path("/home/antigravity/scripture-pixels/tests/screenshots")
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_static_server(directory: Path):
    handler = partial(QuietHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}/"


def assert_self_contained(html_path: Path) -> None:
    text = html_path.read_text(encoding="utf-8")
    assert len(text) > 500_000, f"{html_path} too small ({len(text)} bytes)"
    assert "INLINE_CSS_PLACEHOLDER" not in text
    assert "INLINE_DATA_PLACEHOLDER" not in text
    assert "INLINE_JS_PLACEHOLDER" not in text
    assert "data:image/" in text
    print(f"[PASS] Self-contained: {html_path.name} ({len(text) / 1024:.1f} KB)")


def run_overview_checks() -> None:
    assert ARTIFACT_PATH.exists(), f"Missing {ARTIFACT_PATH}"
    assert DIST_PATH.exists(), f"Missing {DIST_PATH}"
    assert DOCS_DIR.exists(), f"Missing {DOCS_DIR}"
    assert METRICS_2BOOK_PATH.exists(), f"Missing {METRICS_2BOOK_PATH}"
    assert_self_contained(ARTIFACT_PATH)
    assert_self_contained(DIST_PATH)

    m2 = json.loads(METRICS_2BOOK_PATH.read_text(encoding="utf-8"))
    comb_pct = f"{m2['combined_2book_summary']['combined_consensus_rate_pct']:.1f}%"
    before_pct = f"{m2['nt_1john_before_vs_after_kraken_ctc']['before_dp']['consensus_rate_pct']:.2f}%"
    after_pct = f"{m2['nt_1john_before_vs_after_kraken_ctc']['after_kraken_ctc']['consensus_rate_pct']:.2f}%"

    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ------------------------------------------------------------------
        # 1. Standalone Artifact Desktop (1440x900)
        # ------------------------------------------------------------------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        page.goto(ARTIFACT_PATH.as_uri(), wait_until="domcontentloaded")
        page.wait_for_function(
            "() => { const h = document.getElementById('hero-plate-img'); const p = document.getElementById('poc-plate-img'); return h && p && h.complete && p.complete && h.naturalWidth > 0 && p.naturalWidth > 0; }"
        )
        page.wait_for_timeout(350)

        d_metrics = page.evaluate(
            """() => ({
                headerHeight: document.querySelector('.site-header').getBoundingClientRect().height,
                navLinks: document.querySelectorAll('#primary-nav a').length,
                scrollWidth: document.documentElement.scrollWidth,
                innerWidth: window.innerWidth,
                pocTabCount: document.querySelectorAll('#poc-witness-tabs button').length,
                expertNodes: document.querySelectorAll('.moe-expert-node').length,
                repoLinks: Array.from(document.querySelectorAll('a[href*="github.com/joeyspinny/scripture-pixels"]')).length,
            })"""
        )
        print("[OVERVIEW DESKTOP]", json.dumps(d_metrics))
        assert d_metrics["headerHeight"] <= 70
        assert d_metrics["navLinks"] <= 4
        assert d_metrics["scrollWidth"] <= d_metrics["innerWidth"]
        assert d_metrics["pocTabCount"] == 4, f"Expected 4 PoC tabs, got {d_metrics['pocTabCount']}"
        assert d_metrics["expertNodes"] == 4
        assert d_metrics["repoLinks"] >= 1
        page.screenshot(path=str(SCREENSHOT_DIR / "p3_overview_desktop_hero.png"))

        # Check Jonah OT PoC tab (3 folio plates)
        page.locator('#flywheel').scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        jonah_tab = page.locator('#poc-witness-tabs button', has_text='Jonah')
        assert jonah_tab.count() == 1
        jonah_tab.click()
        page.wait_for_timeout(300)
        jonah_poc = page.evaluate(
            """() => ({
                name: document.getElementById('poc-witness-name')?.textContent || '',
                method: document.getElementById('poc-pipeline-method')?.textContent || '',
                folioTabs: document.querySelectorAll('#poc-folio-tabs button').length,
                imgW: document.getElementById('poc-plate-img')?.naturalWidth || 0,
                moeSplit: document.getElementById('poc-moe-split')?.textContent || '',
            })"""
        )
        print("[OVERVIEW JONAH POC]", json.dumps(jonah_poc))
        assert "Jonah" in jonah_poc["name"] and jonah_poc["folioTabs"] == 3 and jonah_poc["imgW"] > 0
        assert "hybrid_ctc_vlm_batch" in jonah_poc["method"]
        page.screenshot(path=str(SCREENSHOT_DIR / "p3_overview_desktop_poc_jonah.png"))

        # Check 1 John NT PoC tab (6 folio plates)
        john_tab = page.locator('#poc-witness-tabs button', has_text='1 John')
        assert john_tab.count() == 1
        john_tab.click()
        page.wait_for_timeout(300)
        john_poc = page.evaluate(
            """() => ({
                name: document.getElementById('poc-witness-name')?.textContent || '',
                folioTabs: document.querySelectorAll('#poc-folio-tabs button').length,
                imgW: document.getElementById('poc-plate-img')?.naturalWidth || 0,
            })"""
        )
        assert "1 John" in john_poc["name"] and john_poc["folioTabs"] == 6 and john_poc["imgW"] > 0

        # Check Lightbox + Escape
        page.click('#poc-plate-trigger')
        page.wait_for_timeout(200)
        assert not page.evaluate("() => document.getElementById('plate-lightbox').hidden")
        assert page.evaluate("() => document.getElementById('lightbox-img').naturalWidth") > 0
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        assert page.evaluate("() => document.getElementById('plate-lightbox').hidden")

        # Check Before vs After Kraken CTC Impact + Gate Split
        page.locator('#moe-consensus').scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        kraken_block = page.evaluate(
            """() => ({
                hidden: document.getElementById('kraken-impact-block')?.hidden,
                compareText: document.getElementById('kraken-compare-tbody')?.textContent || '',
                throughputText: document.getElementById('kraken-throughput-dl')?.textContent || '',
                gateClean: document.getElementById('gate-consensus-pct')?.textContent || '',
            })"""
        )
        print("[OVERVIEW KRAKEN IMPACT]", json.dumps(kraken_block))
        assert not kraken_block["hidden"], "Kraken impact block is hidden"
        assert before_pct in kraken_block["compareText"] or "89.7" in kraken_block["compareText"]
        assert after_pct in kraken_block["compareText"] or "91.0" in kraken_block["compareText"]
        assert comb_pct in kraken_block["gateClean"] or "92.8" in kraken_block["gateClean"]
        page.screenshot(path=str(SCREENSHOT_DIR / "p3_overview_desktop_kraken_impact.png"))

        # Check Economics Table (2-book combined + 66-book extrapolation)
        page.locator('#batch-economics').scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        econ_txt = page.locator('#economics-tbody').text_content() or ""
        j_cost = f"${m2['ot_jonah_complete']['gemini_telemetry']['batch_api_cost_usd_50pct_discount']:.4f}"
        o_cost = f"${m2['nt_1john_complete']['gemini_telemetry']['batch_api_cost_usd_50pct_discount']:.4f}"
        assert all(s in econ_txt for s in ("688", "2,137", j_cost, o_cost)), f"Unexpected economics text: {econ_txt}"

        ctx.close()

        # ------------------------------------------------------------------
        # 2. Mobile (390x844) on Artifact
        # ------------------------------------------------------------------
        m_ctx = browser.new_context(viewport={"width": 390, "height": 844})
        mpage = m_ctx.new_page()
        mpage.on("console", lambda m: console_errors.append(f"[mobile] {m.text}") if m.type == "error" else None)
        mpage.on("pageerror", lambda err: page_errors.append(f"[mobile] {err}"))
        mpage.goto(ARTIFACT_PATH.as_uri(), wait_until="domcontentloaded")
        mpage.wait_for_function(
            "() => Array.from(document.querySelectorAll('img')).every(i => !i.getAttribute('src') || (i.complete && i.naturalWidth > 0))"
        )
        mpage.wait_for_timeout(300)
        assert mpage.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"), "Mobile horizontal overflow"
        mpage.screenshot(path=str(SCREENSHOT_DIR / "p3_overview_mobile_hero.png"))
        mpage.click('#nav-toggle')
        mpage.wait_for_timeout(150)
        assert mpage.evaluate("() => document.getElementById('primary-nav').classList.contains('is-open')")
        mpage.keyboard.press("Escape")
        mpage.wait_for_timeout(150)
        assert not mpage.evaluate("() => document.getElementById('primary-nav').classList.contains('is-open')")
        m_ctx.close()

        # ------------------------------------------------------------------
        # 3. Staged GitHub Pages (`docs/` -> `/` and `./studio/`) over HTTP
        # ------------------------------------------------------------------
        srv, docs_url = start_static_server(DOCS_DIR)
        try:
            d_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            dpage = d_ctx.new_page()
            dpage.on("console", lambda m: console_errors.append(f"[docs] {m.text}") if m.type == "error" else None)
            dpage.on("pageerror", lambda err: page_errors.append(f"[docs] {err}"))
            dpage.goto(docs_url, wait_until="networkidle")
            dpage.wait_for_function(
                "() => document.getElementById('hero-plate-img')?.naturalWidth > 0 && document.getElementById('poc-plate-img')?.naturalWidth > 0"
            )
            studio_href = dpage.locator('#hero-studio-link').get_attribute('href')
            assert studio_href == './studio/', f"Expected ./studio/ in docs/, got {studio_href}"
            dpage.click('#hero-studio-link')
            dpage.wait_for_url("**/studio/**")
            dpage.wait_for_function(
                "() => document.getElementById('manuscriptImg')?.naturalWidth > 0 && document.querySelectorAll('.word-poly').length > 0"
            )
            print("[DOCS PAGES] / -> ./studio/ navigation & asset loading PASSED")
            d_ctx.close()
        finally:
            srv.shutdown()

        browser.close()

    assert not console_errors, f"Console errors: {console_errors}"
    assert not page_errors, f"Page errors: {page_errors}"
    print("[SUCCESS] All Phase 3 Overview & docs/ Pages checks PASSED!")


if __name__ == "__main__":
    run_overview_checks()
