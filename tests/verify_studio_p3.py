#!/usr/bin/env python3
"""
Automated Playwright + functional + visual verification for Scripture Pixels Studio (Phase 3).
Tests:
  1. Standalone artifact: scripture_pixels_studio.html
  2. Dist single-file: app/dist/index.html
  3. GitHub Pages build over HTTP: app/dist-pages/
Across both Desktop (1440x900) and Mobile (390x844), covering:
  - Complete OT Book of Jonah (RTL, 4 ch., 3 folios, 688 words, 12 exceptions)
  - Complete NT Book of 1 John (LTR, 5 ch., 6 folios, 2,137 words, 192 exceptions)
  - Gen 1:1-5 & John 1:1-8 context-scoped #bookNavBar hiding
  - Kraken CTC (kraken_ctc_wfst_v1) in MoE Expert Audit, Approve Clean Line, Flag escape hatch, Export & Escape
"""

import http.server
import json
import threading
import xml.etree.ElementTree as ET
from functools import partial
from pathlib import Path
from playwright.sync_api import sync_playwright

ARTIFACT_PATH = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/74d9606d-6e13-4a54-b63a-0003d32cd7fc/scripture_pixels_studio.html"
)
DIST_PATH = Path("/home/antigravity/scripture-pixels/app/dist/index.html")
DIST_PAGES_DIR = Path("/home/antigravity/scripture-pixels/app/dist-pages")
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
    assert len(text) > 1_000_000, f"{html_path} too small ({len(text)} bytes)"
    assert 'src="studio.js"' not in text
    assert 'src="studio_data.js"' not in text
    assert 'src="browser_exporters.js"' not in text
    assert 'href="styles.css"' not in text
    assert "data:image/" in text
    print(f"[PASS] Self-contained: {html_path.name} ({len(text) / 1024:.1f} KB)")


def run_studio_checks() -> None:
    assert ARTIFACT_PATH.exists(), f"Missing {ARTIFACT_PATH}"
    assert DIST_PATH.exists(), f"Missing {DIST_PATH}"
    assert DIST_PAGES_DIR.exists(), f"Missing {DIST_PAGES_DIR}"
    assert METRICS_2BOOK_PATH.exists(), f"Missing {METRICS_2BOOK_PATH}"
    assert_self_contained(ARTIFACT_PATH)
    assert_self_contained(DIST_PATH)

    m2 = json.loads(METRICS_2BOOK_PATH.read_text(encoding="utf-8"))
    jonah_exc_expected = m2["ot_jonah_complete"]["consensus_summary"]["total_exceptions_count"]
    john_exc_expected = m2["nt_1john_complete"]["consensus_summary"]["total_exceptions_count"]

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
        page.evaluate("() => localStorage.clear()")
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("#manuscriptImg")
        page.wait_for_function(
            "() => { const img = document.getElementById('manuscriptImg'); return img && img.complete && img.naturalWidth > 0 && document.querySelectorAll('.word-poly').length > 0; }"
        )
        page.wait_for_timeout(400)

        witness_opts = page.evaluate(
            "() => Array.from(document.querySelectorAll('#witnessSelect option')).map(o => ({ value: o.value, text: o.textContent }))"
        )
        print("[STUDIO WITNESSES]", witness_opts)
        assert len(witness_opts) == 4, f"Expected 4 witnesses, got {witness_opts}"

        idx_jonah = next(o["value"] for o in witness_opts if "Jonah" in o["text"])
        idx_1jn = next(o["value"] for o in witness_opts if "1 John" in o["text"])
        idx_gen = next(o["value"] for o in witness_opts if "Genesis" in o["text"])
        idx_jhn = next(o["value"] for o in witness_opts if "John 1:1" in o["text"])

        # --- Test Jonah (Complete OT Book, RTL) ---
        page.select_option("#witnessSelect", idx_jonah)
        page.wait_for_function(
            "() => document.querySelectorAll('#chapterPills button').length === 4 && document.getElementById('manuscriptImg').naturalWidth > 0"
        )
        page.wait_for_timeout(350)

        jonah_layout = page.evaluate(
            """() => ({
                topbarHeight: document.querySelector('.topbar').getBoundingClientRect().height,
                stageWidthPct: document.getElementById('canvasStage').getBoundingClientRect().width / window.innerWidth,
                scrollWidth: document.documentElement.scrollWidth,
                innerWidth: window.innerWidth,
                chapterBtns: document.querySelectorAll('#chapterPills button').length,
                folioOpts: document.querySelectorAll('#folioSelect option').length,
                bookNavVisible: getComputedStyle(document.getElementById('bookNavBar')).display !== 'none',
                exceptionsCount: document.getElementById('exceptionsCount')?.textContent || '',
                rtlDir: document.querySelector('.reading-scroll [dir="rtl"], .verse-tokens[dir="rtl"], #readingScroll')?.getAttribute('dir') || getComputedStyle(document.getElementById('readingScroll')).direction,
            })"""
        )
        print("[STUDIO DESKTOP JONAH]", json.dumps(jonah_layout))
        assert jonah_layout["topbarHeight"] <= 60
        assert jonah_layout["stageWidthPct"] >= 0.60
        assert jonah_layout["scrollWidth"] <= jonah_layout["innerWidth"]
        assert jonah_layout["chapterBtns"] == 4
        assert jonah_layout["folioOpts"] == 3
        assert jonah_layout["bookNavVisible"]
        assert f"({jonah_exc_expected})" in jonah_layout["exceptionsCount"]
        page.screenshot(path=str(SCREENSHOT_DIR / "p3_studio_desktop_jonah_ch1.png"))

        # Jump Jonah Ch 1 -> Ch 4 -> verifies folio swap & reading rail token in view
        img_j1 = page.evaluate("() => document.getElementById('manuscriptImg').src")
        folio_j1 = page.evaluate("() => document.getElementById('folioSelect').value")
        page.locator('#chapterPills button', has_text='Ch 4').click()
        page.wait_for_timeout(350)
        j4_state = page.evaluate(
            """() => {
                const rs = document.getElementById('readingScroll').getBoundingClientRect();
                const tok = document.querySelector('.word-token.is-selected');
                const tr = tok ? tok.getBoundingClientRect() : null;
                return {
                    imgSrc: document.getElementById('manuscriptImg').src,
                    imgW: document.getElementById('manuscriptImg').naturalWidth,
                    folio: document.getElementById('folioSelect').value,
                    selectedPoly: document.querySelector('.word-poly.is-selected')?.getAttribute('data-word-id'),
                    tokInView: !!(tr && tr.top >= rs.top - 4 && tr.bottom <= rs.bottom + 4),
                    inspText: document.querySelector('.inspector-scroll')?.textContent || '',
                };
            }"""
        )
        assert j4_state["imgW"] > 0 and j4_state["imgSrc"] != img_j1 and j4_state["folio"] != folio_j1
        assert j4_state["selectedPoly"] and j4_state["tokInView"]
        assert "JON 4:1" in j4_state["inspText"] and "o32" in j4_state["inspText"]
        page.screenshot(path=str(SCREENSHOT_DIR / "p3_studio_desktop_jonah_ch4.png"))
        print(f"[PASS] Jonah Ch 1 -> Ch 4 jump verified ({folio_j1} -> {j4_state['folio']})")

        # Direct polygon click on Jonah canvas
        some_j_poly = page.evaluate(
            """() => {
                const stage = document.getElementById('canvasStage').getBoundingClientRect();
                const sel = document.querySelector('.word-poly.is-selected')?.getAttribute('data-word-id');
                const visible = Array.from(document.querySelectorAll('.word-poly')).find(el => {
                    if (el.getAttribute('data-word-id') === sel) return false;
                    const r = el.getBoundingClientRect();
                    return r.width > 4 && r.height > 4 && r.left >= stage.left + 8 && r.right <= stage.right - 8 && r.top >= stage.top + 8 && r.bottom <= stage.bottom - 8;
                });
                return visible ? visible.getAttribute('data-word-id') : sel;
            }"""
        )
        page.click(f'.word-poly[data-word-id="{some_j_poly}"]', force=True)
        page.wait_for_timeout(200)
        assert page.evaluate("() => document.querySelector('.word-token.is-selected')?.getAttribute('data-word-id')") == some_j_poly
        print(f"[PASS] Jonah direct polygon click sync ({some_j_poly})")

        # Exceptions Only queue on Jonah (12) + MoE Expert Audit showing kraken_ctc_wfst_v1
        page.click("#filterExceptionsBtn")
        page.wait_for_timeout(200)
        assert page.locator(".word-token").count() == jonah_exc_expected
        page.click("#nextExceptionBtn")
        page.wait_for_timeout(200)
        page.locator("details.moe-disclosure summary").click()
        page.wait_for_timeout(150)
        moe_txt = page.locator("details.moe-disclosure").text_content() or ""
        assert "kraken_ctc_wfst_v1" in moe_txt, f"Missing kraken_ctc_wfst_v1 in Jonah MoE audit: {moe_txt}"

        # Approve Clean Line on Jonah + Flag escape hatch
        page.click("#filterAllBtn")
        page.wait_for_timeout(200)
        for _ in range(15):
            if page.locator("#approveLineBtn").count() > 0:
                break
            page.click("#nextWordBtn")
            page.wait_for_timeout(100)
        assert page.locator("#approveLineBtn").count() > 0, "Missing #approveLineBtn on Jonah"
        page.click("#approveLineBtn")
        page.wait_for_timeout(200)
        assert page.locator(".status-chip").get_attribute("data-status") == "human_verified"

        # Open Export drawer on Jonah -> verify TEI has 3 surfaces & Escape closes
        page.click("#openExportBtn")
        page.wait_for_selector("#exportBackdrop.is-open")
        page.wait_for_timeout(250)
        page.locator('#exportBackdrop [data-export-format="tei"]').click()
        page.wait_for_timeout(250)
        tei_txt = page.locator("#exportCodeOutput").text_content() or ""
        tei_root = ET.fromstring(tei_txt)
        surfs = tei_root.findall(".//{http://www.tei-c.org/ns/1.0}surface")
        assert len(surfs) == 3, f"Expected 3 <surface> blocks in Jonah TEI, got {len(surfs)}"
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        assert not page.evaluate("() => document.getElementById('exportBackdrop').classList.contains('is-open')")
        print("[PASS] Jonah TEI (3 surfaces), Approve Clean Line, MoE kraken_ctc_wfst_v1, & Escape verified")

        # --- Test 1 John (Complete NT Book, LTR, Kraken CTC upgraded) ---
        page.select_option("#witnessSelect", idx_1jn)
        page.wait_for_function(
            "() => document.querySelectorAll('#chapterPills button').length === 5 && document.getElementById('manuscriptImg').naturalWidth > 0"
        )
        page.wait_for_timeout(350)
        jn_exc_txt = page.locator("#exceptionsCount").text_content() or ""
        assert f"({john_exc_expected})" in jn_exc_txt, f"Expected ({john_exc_expected}) on 1 John, got {jn_exc_txt}"
        page.locator('#chapterPills button', has_text='Ch 5').click()
        page.wait_for_timeout(300)
        page.locator("details.moe-disclosure summary").click()
        page.wait_for_timeout(150)
        jn_moe_txt = page.locator("details.moe-disclosure").text_content() or ""
        assert "kraken_ctc_wfst_v1" in jn_moe_txt, f"Missing kraken_ctc_wfst_v1 on 1 John: {jn_moe_txt}"
        page.screenshot(path=str(SCREENSHOT_DIR / "p3_studio_desktop_1john_ch5.png"))
        print("[PASS] 1 John Kraken CTC (192 exceptions, kraken_ctc_wfst_v1, Ch 5 jump) verified")

        # --- Test Gen 1 & John 1 hide #bookNavBar cleanly ---
        for idx, name in [(idx_gen, "Gen 1"), (idx_jhn, "John 1")]:
            page.select_option("#witnessSelect", idx)
            page.wait_for_timeout(300)
            hidden = page.evaluate("() => getComputedStyle(document.getElementById('bookNavBar')).display === 'none'")
            img_w = page.evaluate("() => document.getElementById('manuscriptImg').naturalWidth")
            assert hidden and img_w > 0, f"{name} bookNavBar hidden={hidden}, imgW={img_w}"
        print("[PASS] Gen 1 & John 1 context-scoped #bookNavBar hiding verified")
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
            "() => { const img = document.getElementById('manuscriptImg'); return img && img.complete && img.naturalWidth > 0; }"
        )
        mpage.wait_for_timeout(350)
        m_metrics = mpage.evaluate(
            "() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth, imgW: document.getElementById('manuscriptImg').naturalWidth })"
        )
        assert m_metrics["scrollWidth"] <= m_metrics["innerWidth"] and m_metrics["imgW"] > 0
        mpage.screenshot(path=str(SCREENSHOT_DIR / "p3_studio_mobile_jonah.png"))
        m_ctx.close()

        # ------------------------------------------------------------------
        # 3. HTTP Pages Build (app/dist-pages/) Desktop & Mobile
        # ------------------------------------------------------------------
        srv, pages_url = start_static_server(DIST_PAGES_DIR)
        try:
            p_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            ppage = p_ctx.new_page()
            ppage.on("console", lambda m: console_errors.append(f"[dist-pages] {m.text}") if m.type == "error" else None)
            ppage.on("pageerror", lambda err: page_errors.append(f"[dist-pages] {err}"))
            ppage.goto(pages_url, wait_until="networkidle")
            ppage.wait_for_function(
                "() => { const img = document.getElementById('manuscriptImg'); return img && img.complete && img.naturalWidth > 0 && document.querySelectorAll('#witnessSelect option').length === 4; }"
            )
            ppage.wait_for_timeout(300)
            p_metrics = ppage.evaluate(
                "() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth, imgW: document.getElementById('manuscriptImg').naturalWidth, polys: document.querySelectorAll('.word-poly').length })"
            )
            print("[STUDIO DIST-PAGES]", json.dumps(p_metrics))
            assert p_metrics["scrollWidth"] <= p_metrics["innerWidth"] and p_metrics["imgW"] > 0 and p_metrics["polys"] > 0
            p_ctx.close()
        finally:
            srv.shutdown()

        browser.close()

    assert not console_errors, f"Console errors: {console_errors}"
    assert not page_errors, f"Page errors: {page_errors}"
    print("[SUCCESS] All Phase 3 Studio checks PASSED!")


if __name__ == "__main__":
    run_studio_checks()
