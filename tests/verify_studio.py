#!/usr/bin/env python3
"""
Automated Playwright + functional + visual verification for Scripture Pixels Studio (Phase 2).
Tests the self-contained artifact:
  /home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/74d9606d-6e13-4a54-b63a-0003d32cd7fc/scripture_pixels_studio.html
and dist build:
  /home/antigravity/scripture-pixels/app/dist/index.html
"""

import json
import xml.etree.ElementTree as ET
from pathlib import Path
from playwright.sync_api import sync_playwright

ARTIFACT_PATH = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/74d9606d-6e13-4a54-b63a-0003d32cd7fc/scripture_pixels_studio.html"
)
DIST_PATH = Path("/home/antigravity/scripture-pixels/app/dist/index.html")
PILOT_METRICS_PATH = Path("/home/antigravity/scripture-pixels/data/pilot_1john/pilot_metrics.json")
SCREENSHOT_DIR = Path("/home/antigravity/scripture-pixels/tests/screenshots")
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)


def assert_self_contained(html_path: Path) -> None:
    text = html_path.read_text(encoding="utf-8")
    assert len(text) > 1_000_000, f"{html_path} suspiciously small ({len(text)} bytes)"
    assert 'src="studio.js"' not in text, "External studio.js reference still present"
    assert 'src="studio_data.js"' not in text, "External studio_data.js reference still present"
    assert 'src="browser_exporters.js"' not in text, "External browser_exporters.js reference still present"
    assert 'href="styles.css"' not in text, "External styles.css link still present"
    assert "data:image/" in text, "Expected base64 embedded manuscript images"
    print(f"[PASS] Self-contained check: {html_path.name} ({len(text) / 1024:.1f} KB)")


def run_studio_checks() -> None:
    assert ARTIFACT_PATH.exists(), f"Missing artifact: {ARTIFACT_PATH}"
    assert DIST_PATH.exists(), f"Missing dist: {DIST_PATH}"
    assert PILOT_METRICS_PATH.exists(), f"Missing pilot metrics: {PILOT_METRICS_PATH}"
    assert_self_contained(ARTIFACT_PATH)
    assert_self_contained(DIST_PATH)

    pilot_metrics = json.loads(PILOT_METRICS_PATH.read_text(encoding="utf-8"))
    expected_exceptions = pilot_metrics["consensus_summary"]["total_exceptions_count"]

    url = ARTIFACT_PATH.as_uri()
    console_errors = []
    page_errors = []

    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ------------------------------------------------------------------
        # 1. Desktop (1440x900)
        # ------------------------------------------------------------------
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        page.goto(url, wait_until="domcontentloaded")
        page.evaluate("() => localStorage.clear()")
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("#manuscriptImg")
        page.wait_for_function(
            "() => { const img = document.getElementById('manuscriptImg'); return img && img.complete && img.naturalWidth > 0; }"
        )
        page.wait_for_selector(".word-poly")
        page.wait_for_timeout(400)

        # Find witness indices dynamically by option label
        witness_opts = page.evaluate(
            """() => Array.from(document.querySelectorAll('#witnessSelect option')).map(o => ({ value: o.value, text: o.textContent }))"""
        )
        print("[WITNESSES]", witness_opts)
        idx_1jn = next(o["value"] for o in witness_opts if "1 John" in o["text"])
        idx_len = next(o["value"] for o in witness_opts if "Leningrad" in o["text"])
        idx_jhn = next(o["value"] for o in witness_opts if "John 1:1" in o["text"])

        # Switch to 1 John Complete Book if not already active
        page.select_option("#witnessSelect", idx_1jn)
        page.wait_for_function(
            "() => document.querySelectorAll('#chapterPills button').length === 5 && document.getElementById('manuscriptImg').naturalWidth > 0"
        )
        page.wait_for_timeout(350)

        layout = page.evaluate(
            """() => {
            const topbar = document.querySelector('.topbar').getBoundingClientRect();
            const stage = document.getElementById('canvasStage').getBoundingClientRect();
            const img = document.getElementById('manuscriptImg');
            return {
                topbarHeight: topbar.height,
                stageWidthPct: stage.width / window.innerWidth,
                imgNaturalWidth: img.naturalWidth,
                imgNaturalHeight: img.naturalHeight,
                scrollWidth: document.documentElement.scrollWidth,
                innerWidth: window.innerWidth,
                chapterBtns: document.querySelectorAll('#chapterPills button').length,
                folioOpts: document.querySelectorAll('#folioSelect option').length,
                bookNavVisible: getComputedStyle(document.getElementById('bookNavBar')).display !== 'none',
                exceptionsCount: document.getElementById('exceptionsCount')?.textContent || '',
                progress: document.getElementById('progressLabel')?.textContent || ''
            };
        }"""
        )
        print("[DESKTOP 1 JOHN]", json.dumps(layout))
        assert layout["topbarHeight"] <= 60, f"Topbar too tall: {layout['topbarHeight']}"
        assert layout["stageWidthPct"] >= 0.62, f"Canvas stage width pct too small: {layout['stageWidthPct']}"
        assert layout["imgNaturalWidth"] > 0 and layout["imgNaturalHeight"] > 0
        assert layout["scrollWidth"] <= layout["innerWidth"], "Desktop horizontal overflow"
        assert layout["chapterBtns"] == 5, f"Expected 5 chapter pills, got {layout['chapterBtns']}"
        assert layout["folioOpts"] == 6, f"Expected 6 folio options, got {layout['folioOpts']}"
        assert layout["bookNavVisible"], "Book nav bar must be visible for 1 John"
        assert f"({expected_exceptions})" in layout["exceptionsCount"], f"Exception count mismatch: {layout['exceptionsCount']} vs {expected_exceptions}"

        page.screenshot(path=str(SCREENSHOT_DIR / "studio_desktop_1john_ch1.png"))

        # Jump Ch 1 -> Ch 3 -> Ch 5 and verify canvas swaps to exact folio image & highlights polygon
        img_ch1 = page.evaluate("() => document.getElementById('manuscriptImg').src")
        folio_ch1 = page.evaluate("() => document.getElementById('folioSelect').value")

        page.locator('#chapterPills button', has_text='Ch 3').click()
        page.wait_for_timeout(350)
        ch3_state = page.evaluate(
            """() => ({
            imgSrc: document.getElementById('manuscriptImg').src,
            imgW: document.getElementById('manuscriptImg').naturalWidth,
            folio: document.getElementById('folioSelect').value,
            selectedPoly: document.querySelector('.word-poly.is-selected')?.getAttribute('data-word-id'),
            caption: document.getElementById('captionFolio').textContent
        })"""
        )
        assert ch3_state["imgW"] > 0 and ch3_state["imgSrc"] != img_ch1, "Ch 3 jump did not swap manuscript folio image"
        assert ch3_state["folio"] != folio_ch1 and ch3_state["selectedPoly"], ch3_state

        page.locator('#chapterPills button', has_text='Ch 5').click()
        page.wait_for_timeout(350)
        ch5_state = page.evaluate(
            """() => {
            const rs = document.getElementById('readingScroll').getBoundingClientRect();
            const tok = document.querySelector('.word-token.is-selected');
            const tr = tok ? tok.getBoundingClientRect() : null;
            const fs = document.getElementById('folioSelect');
            const folioLabel = fs && fs.selectedOptions[0] ? fs.selectedOptions[0].textContent : '';
            return {
                imgSrc: document.getElementById('manuscriptImg').src,
                imgW: document.getElementById('manuscriptImg').naturalWidth,
                folio: fs ? fs.value : '',
                folioLabel,
                selectedPoly: document.querySelector('.word-poly.is-selected')?.getAttribute('data-word-id'),
                tokInView: !!(tr && tr.top >= rs.top - 4 && tr.bottom <= rs.bottom + 4),
                inspectorVerse: document.querySelector('.inspector-scroll')?.textContent || ''
            };
        }"""
        )
        assert ch5_state["imgW"] > 0 and ch5_state["imgSrc"] != ch3_state["imgSrc"], "Ch 5 jump did not swap manuscript folio image"
        assert ch5_state["selectedPoly"], "Ch 5 jump did not highlight selected polygon"
        assert ch5_state["tokInView"], f"Ch 5 jump did not land reading rail on selected token: {ch5_state}"
        assert "1JN 5:1" in ch5_state["inspectorVerse"], ch5_state["inspectorVerse"]
        assert "p1445" in ch5_state["folioLabel"], ch5_state["folioLabel"]
        page.screenshot(path=str(SCREENSHOT_DIR / "studio_desktop_1john_ch5.png"))
        print(f"[PASS] Chapter/Folio jumper verified: {folio_ch1} -> {ch3_state['folio']} -> {ch5_state['folio']} ({ch5_state['folioLabel']})")

        # Direct click on a visible canvas polygon -> selects its word in rail & inspector
        some_poly_id = page.evaluate(
            """() => {
            const stage = document.getElementById('canvasStage').getBoundingClientRect();
            const sel = document.querySelector('.word-poly.is-selected')?.getAttribute('data-word-id');
            const polys = Array.from(document.querySelectorAll('.word-poly'));
            const visible = polys.find(el => {
                if (el.getAttribute('data-word-id') === sel) return false;
                const r = el.getBoundingClientRect();
                return r.width > 4 && r.height > 4 && r.left >= stage.left + 10 && r.right <= stage.right - 10 && r.top >= stage.top + 10 && r.bottom <= stage.bottom - 10;
            });
            return visible ? visible.getAttribute('data-word-id') : sel;
        }"""
        )
        page.click(f'.word-poly[data-word-id="{some_poly_id}"]', force=True)
        page.wait_for_timeout(200)
        synced_token = page.evaluate("() => document.querySelector('.word-token.is-selected')?.getAttribute('data-word-id')")
        assert synced_token == some_poly_id, f"Polygon click sync failed: clicked {some_poly_id}, got {synced_token}"
        print(f"[PASS] Direct canvas polygon click sync verified ({some_poly_id})")

        # Toggle Exceptions Only queue & step Next Exception
        page.click("#filterExceptionsBtn")
        page.wait_for_timeout(250)
        exc_tokens = page.locator(".word-token").count()
        assert exc_tokens == expected_exceptions, f"Expected {expected_exceptions} exception tokens in rail, got {exc_tokens}"
        first_exc_id = page.evaluate("() => document.querySelector('.word-token.is-selected')?.getAttribute('data-word-id')")
        page.click("#nextExceptionBtn")
        page.wait_for_timeout(250)
        second_exc_id = page.evaluate("() => document.querySelector('.word-token.is-selected')?.getAttribute('data-word-id')")
        assert second_exc_id and second_exc_id != first_exc_id, f"Next Exception failed: {first_exc_id} -> {second_exc_id}"

        # Expand collapsible MoE Expert Audit panel
        page.locator("details.moe-disclosure summary").click()
        page.wait_for_timeout(150)
        moe_open = page.evaluate("() => document.querySelector('details.moe-disclosure')?.open")
        moe_text = page.locator("details.moe-disclosure").text_content() or ""
        assert moe_open and ("Expert 1" in moe_text or "Ink SNR" in moe_text) and ("Expert 3" in moe_text or "Blind" in moe_text), moe_text
        page.screenshot(path=str(SCREENSHOT_DIR / "studio_desktop_1john_exceptions.png"))
        print(f"[PASS] Exceptions Only queue ({exc_tokens}) + Next Exception + MoE Expert Audit verified")

        # Test Can't match / Flag escape hatch on an exception token
        flagged_id = second_exc_id
        page.click("#startFlagBtn")
        page.wait_for_selector("#flagReasonsGroup")
        page.click('input[name="flagReason"][value="damage"]')
        page.fill("#flagNoteInput", "Verifier test flag on parchment ink")
        page.click("#submitFlagBtn")
        page.wait_for_timeout(200)
        assert page.locator(".status-chip").get_attribute("data-status") == "flagged_unmatchable"
        print(f"[PASS] Escape hatch flag verified on {flagged_id}")

        # Toggle back to All, find a moe_consensus word with Approve Clean Line button, and test 1-Click Approve Clean Line
        page.click("#filterAllBtn")
        page.wait_for_timeout(250)
        # Click a moe_consensus token in the rail
        moe_tok_id = page.evaluate(
            """() => document.querySelector('.word-token[data-status="moe_consensus"], .word-token.status-moe_consensus')?.getAttribute('data-word-id')
                   || Array.from(document.querySelectorAll('.word-token')).find(el => !el.classList.contains('is-exception') && !el.classList.contains('is-verified'))?.getAttribute('data-word-id')"""
        )
        if moe_tok_id:
            page.click(f'.word-token[data-word-id="{moe_tok_id}"]')
            page.wait_for_timeout(200)
        # Step next word until approveLineBtn is visible if needed
        for _ in range(10):
            if page.locator("#approveLineBtn").count() > 0:
                break
            page.click("#nextWordBtn")
            page.wait_for_timeout(120)
        assert page.locator("#approveLineBtn").count() > 0, "Could not locate #approveLineBtn on a moe_consensus line"
        approve_label = page.locator("#approveLineBtn").text_content()
        page.click("#approveLineBtn")
        page.wait_for_timeout(200)
        assert page.locator(".status-chip").get_attribute("data-status") == "human_verified", "Approve Clean Line did not upgrade status"
        print(f"[PASS] 1-Click Approve Clean Line verified ({approve_label})")

        # Open Export drawer -> confirm live v1.1.0 W3C / Burrito / TEI / PR-Patch reflect edits
        page.click("#openExportBtn")
        page.wait_for_selector("#exportBackdrop.is-open")
        page.wait_for_timeout(350)

        w3c_text = page.locator("#exportCodeOutput").text_content() or ""
        w3c_json = json.loads(w3c_text)
        assert w3c_json["type"] == "AnnotationPage"
        assert flagged_id in w3c_text and "flagged_unmatchable" in w3c_text

        page.click('.drawer-tab[data-export-format="burrito"]')
        page.wait_for_timeout(250)
        burrito_json = json.loads(page.locator("#exportCodeOutput").text_content() or "{}")
        assert burrito_json["format"] == "scripture-burrito-alignment"
        assert len(burrito_json["records"]) == 2137

        page.click('.drawer-tab[data-export-format="tei"]')
        page.wait_for_timeout(250)
        tei_text = page.locator("#exportCodeOutput").text_content() or ""
        ET.fromstring(tei_text)
        assert tei_text.count("<surface ") == 6, f"Expected 6 <surface> blocks in TEI XML, got {tei_text.count('<surface ')}"

        page.click('.drawer-tab[data-export-format="patch"]')
        page.wait_for_timeout(200)
        patch_json = json.loads(page.locator("#exportCodeOutput").text_content() or "{}")
        assert patch_json["edits_count"] >= 2, f"Expected >= 2 edits in PR patch, got {patch_json}"
        page.screenshot(path=str(SCREENSHOT_DIR / "studio_desktop_export.png"))
        print("[PASS] Live v1.1.0 multi-folio W3C/Burrito/TEI/PR-Patch exports verified")

        # Escape key dismisses export drawer
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        assert not page.evaluate("() => document.getElementById('exportBackdrop').classList.contains('is-open')"), "Escape failed on Export drawer"

        # Guide modal + Escape
        page.click("#openGuideBtn")
        page.wait_for_selector("#guideBackdrop.is-open")
        page.wait_for_timeout(150)
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        assert not page.evaluate("() => document.getElementById('guideBackdrop').classList.contains('is-open')"), "Escape failed on Guide modal"
        print("[PASS] Escape key dismissal verified")

        # Switch to Leningrad & Vaticanus John 1 -> verify context-scoped bookNavBar hides (UX P2)
        page.select_option("#witnessSelect", idx_len)
        page.wait_for_timeout(300)
        len_check = page.evaluate(
            """() => ({
            tokens: document.querySelectorAll('.word-token').length,
            polys: document.querySelectorAll('.word-poly').length,
            bookNavHidden: getComputedStyle(document.getElementById('bookNavBar')).display === 'none',
            imgW: document.getElementById('manuscriptImg').naturalWidth
        })"""
        )
        assert len_check["tokens"] == 45 and len_check["imgW"] > 0 and len_check["bookNavHidden"], len_check

        page.select_option("#witnessSelect", idx_jhn)
        page.wait_for_timeout(300)
        jhn_check = page.evaluate(
            """() => ({
            tokens: document.querySelectorAll('.word-token').length,
            polys: document.querySelectorAll('.word-poly').length,
            bookNavHidden: getComputedStyle(document.getElementById('bookNavBar')).display === 'none',
            imgW: document.getElementById('manuscriptImg').naturalWidth
        })"""
        )
        assert jhn_check["tokens"] == 94 and jhn_check["imgW"] > 0 and jhn_check["bookNavHidden"], jhn_check

        # Verify vertex drag edit + Confirm Verified on Vaticanus John 1
        page.click('.word-token[data-word-id="vat_jhn_028"]')
        page.wait_for_timeout(450)
        page.click("#startEditBtn")
        page.wait_for_selector(".edit-vertex")
        page.wait_for_timeout(150)
        page.screenshot(path=str(SCREENSHOT_DIR / "studio_desktop_adjust.png"))
        before_pts = page.locator(".word-poly.is-selected").first.get_attribute("points")
        vbox = page.locator(".edit-vertex").first.bounding_box()
        assert vbox is not None
        cx, cy = vbox["x"] + vbox["width"] / 2, vbox["y"] + vbox["height"] / 2
        page.mouse.move(cx, cy)
        page.mouse.down()
        page.mouse.move(cx + 14, cy + 10, steps=5)
        page.mouse.up()
        page.wait_for_timeout(150)
        assert page.locator(".word-poly.is-selected").first.get_attribute("points") != before_pts
        page.click("#confirmVerifyBtn")
        page.wait_for_timeout(200)
        assert page.locator(".status-chip").get_attribute("data-status") == "human_verified"
        print("[PASS] Leningrad + Vaticanus John 1 context-scoped nav & vertex drag verified")

        page.evaluate("() => localStorage.clear()")
        context.close()

        # ------------------------------------------------------------------
        # 2. Mobile (390x844)
        # ------------------------------------------------------------------
        m_ctx = browser.new_context(viewport={"width": 390, "height": 844})
        mpage = m_ctx.new_page()
        mpage.on(
            "console",
            lambda msg: console_errors.append(f"[mobile] {msg.text}") if msg.type == "error" else None,
        )
        mpage.on("pageerror", lambda err: page_errors.append(f"[mobile] {err}"))

        mpage.goto(url, wait_until="domcontentloaded")
        mpage.wait_for_function(
            "() => { const img = document.getElementById('manuscriptImg'); return img && img.complete && img.naturalWidth > 0; }"
        )
        mpage.wait_for_timeout(400)
        m_layout = mpage.evaluate(
            """() => ({
            scrollWidth: document.documentElement.scrollWidth,
            innerWidth: window.innerWidth,
            stageHeight: document.getElementById('canvasStage').getBoundingClientRect().height,
            railHeight: document.getElementById('sideRail').getBoundingClientRect().height
        })"""
        )
        print("[MOBILE INITIAL]", json.dumps(m_layout))
        assert m_layout["scrollWidth"] <= m_layout["innerWidth"], f"Mobile horizontal overflow: {m_layout}"
        mpage.screenshot(path=str(SCREENSHOT_DIR / "studio_mobile_1john.png"))

        mpage.click('.mobile-rail-tab[data-mobile-panel="inspector"]')
        mpage.wait_for_timeout(200)
        mpage.screenshot(path=str(SCREENSHOT_DIR / "studio_mobile_inspector.png"))

        m_ctx.close()
        browser.close()

    assert not console_errors, f"Console errors detected: {console_errors}"
    assert not page_errors, f"Uncaught page errors detected: {page_errors}"
    print("[PASS] 0 console errors, 0 uncaught page errors!")


if __name__ == "__main__":
    run_studio_checks()
