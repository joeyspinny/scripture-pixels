#!/usr/bin/env python3
"""
Automated Playwright + UX + Visual verification for SOURCES-Bible-Web
Scripture Pixels integration (Phase 3).

Runs against `npx vite preview --port 4173 --strictPort` in
/home/antigravity/sources-bible-web/ at both desktop (1440x900) and
mobile (390x844).
"""

import json
import subprocess
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

SOURCES_DIR = Path("/home/antigravity/sources-bible-web")
SCREENSHOT_DIR = Path("/home/antigravity/scripture-pixels/tests/screenshots")
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
PREVIEW_URL = "http://127.0.0.1:4173/"


def wait_for_server(url: str, timeout_s: float = 20.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.3)
    raise RuntimeError(f"Vite preview server did not become ready at {url}")


def run_sources_checks() -> None:
    proc = subprocess.Popen(
        ["npx", "vite", "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"],
        cwd=str(SOURCES_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    console_errors: list[str] = []
    page_errors: list[str] = []

    try:
        wait_for_server(PREVIEW_URL)

        with sync_playwright() as p:
            browser = p.chromium.launch()

            # --------------------------------------------------------------
            # 1. Desktop (1440x900)
            # --------------------------------------------------------------
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.on(
                "console",
                lambda m: console_errors.append(m.text) if m.type == "error" else None,
            )
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(PREVIEW_URL, wait_until="networkidle")
            page.wait_for_selector('[data-testid="nav-sources"]')
            page.wait_for_timeout(400)

            if page.locator('[data-testid="web-orientation-overlay"]').count() > 0:
                page.keyboard.press("Escape")
                page.wait_for_timeout(300)

            desktop_base = page.evaluate(
                """() => {
                    const imgs = Array.from(document.querySelectorAll('img'));
                    const broken = imgs.filter(i => i.complete && i.naturalWidth === 0).map(i => i.src);
                    return {
                        scrollWidth: document.documentElement.scrollWidth,
                        innerWidth: window.innerWidth,
                        imgCount: imgs.length,
                        brokenImgs: broken,
                    };
                }"""
            )
            print("[SOURCES DESKTOP HOME]", json.dumps(desktop_base))
            assert desktop_base["scrollWidth"] <= desktop_base["innerWidth"], "Desktop overflow on home"
            assert not desktop_base["brokenImgs"], f"Broken images on home: {desktop_base['brokenImgs']}"
            page.screenshot(path=str(SCREENSHOT_DIR / "sources_desktop_home.png"))

            # Navigate to Sources tab and open Scripture Pixels Folio Explorer drawer
            page.click('[data-testid="nav-sources"]')
            page.wait_for_selector('[data-testid="sources-open-spix-btn"]')
            page.click('[data-testid="sources-open-spix-btn"]')
            page.wait_for_selector('[data-testid="spix-folio-drawer"]')
            page.wait_for_selector('[data-testid="spix-workbench"]')
            page.wait_for_function(
                """() => {
                    const img = document.querySelector('.spix-manuscript-img');
                    return img && img.complete && img.naturalWidth > 0 && document.querySelectorAll('.spix-poly').length > 0;
                }"""
            )
            page.wait_for_timeout(350)

            # Verify all 4 datasets exist in selector & test Jonah (RTL OT)
            ds_opts = page.evaluate(
                """() => Array.from(document.querySelectorAll('[data-testid="spix-dataset-select"] option')).map(o => ({ value: o.value, text: o.textContent }))"""
            )
            print("[SOURCES DRAWER DATASETS]", ds_opts)
            assert len(ds_opts) == 4, f"Expected 4 datasets, got {ds_opts}"

            jonah_val = next(o["value"] for o in ds_opts if "Jonah" in o["text"])
            page.select_option('[data-testid="spix-dataset-select"]', jonah_val)
            page.wait_for_function(
                """() => {
                    const img = document.querySelector('.spix-manuscript-img');
                    const flow = document.querySelector('.spix-tokens-flow');
                    return img && img.complete && img.naturalWidth > 0 && flow && flow.getAttribute('dir') === 'rtl' && document.querySelectorAll('.spix-ch-pill').length === 4;
                }"""
            )
            page.wait_for_timeout(300)

            # Jump to Jonah Ch 4
            page.click('[data-testid="spix-drawer-ch-4"]')
            page.wait_for_timeout(350)
            jonah_ch4 = page.evaluate(
                """() => ({
                    imgW: document.querySelector('.spix-manuscript-img')?.naturalWidth || 0,
                    inspText: document.querySelector('[data-testid="spix-word-inspector"]')?.textContent || '',
                    macula: document.querySelector('[data-testid="spix-macula-id"]')?.textContent || '',
                    rtlDir: document.querySelector('.spix-tokens-flow')?.getAttribute('dir'),
                })"""
            )
            print("[SOURCES JONAH CH4]", json.dumps(jonah_ch4))
            assert jonah_ch4["imgW"] > 0
            assert "JON 4:" in jonah_ch4["inspText"]
            assert jonah_ch4["macula"].startswith("o32")
            assert jonah_ch4["rtlDir"] == "rtl"
            page.screenshot(path=str(SCREENSHOT_DIR / "sources_desktop_drawer_jonah.png"))

            # Switch to 1 John, test Exceptions, MoE Expert Audit, Flag escape hatch, Approve Clean Line, Export modal & layered Escape
            john_val = next(o["value"] for o in ds_opts if "1 John" in o["text"])
            page.select_option('[data-testid="spix-dataset-select"]', john_val)
            page.wait_for_function(
                """() => {
                    const img = document.querySelector('.spix-manuscript-img');
                    return img && img.complete && img.naturalWidth > 0 && document.querySelectorAll('.spix-ch-pill').length === 5;
                }"""
            )
            page.wait_for_timeout(300)

            # Expand MoE Expert Audit
            page.click('[data-testid="spix-moe-audit"] summary')
            page.wait_for_timeout(150)
            moe_txt = page.locator('[data-testid="spix-moe-audit"]').text_content() or ""
            assert "kraken_ctc_wfst_v1" in moe_txt, f"Expected kraken_ctc_wfst_v1 in MoE audit: {moe_txt}"

            # Filter Exceptions & step Next Exception
            page.click('[data-testid="spix-filter-exceptions"]')
            page.wait_for_timeout(200)
            first_tok = page.locator('[data-testid="spix-selected-token"]').get_attribute("data-spix-word-id")
            page.click('[data-testid="spix-next-exception-btn"]')
            page.wait_for_timeout(200)
            second_tok = page.locator('[data-testid="spix-selected-token"]').get_attribute("data-spix-word-id")
            assert second_tok and second_tok != first_tok

            # Test Can't match / Flag escape hatch
            page.click('[data-testid="spix-flag-btn"]')
            page.wait_for_selector('[data-testid="spix-flag-form"]')
            page.select_option('[data-testid="spix-flag-reason-select"]', "damage")
            page.click('[data-testid="spix-submit-flag-btn"]')
            page.wait_for_timeout(200)
            assert page.locator('[data-testid="spix-word-status"]').get_attribute("data-status") == "flagged_unmatchable"

            # Open Export / PR Patch modal and verify layered Escape closes Export FIRST without closing Drawer!
            page.click('[data-testid="spix-open-export-btn"]')
            page.wait_for_selector('[data-testid="spix-export-modal"]')
            page.click('[data-testid="spix-export-tab-patch"]')
            page.wait_for_timeout(150)
            patch_txt = page.locator('[data-testid="spix-export-code"]').text_content() or ""
            assert "joeyspinny/scripture-pixels" in patch_txt and "flagged_unmatchable" in patch_txt

            page.click('[data-testid="spix-export-tab-tei"]')
            page.wait_for_timeout(150)
            tei_txt = page.locator('[data-testid="spix-export-code"]').text_content() or ""
            assert "<TEI" in tei_txt

            page.screenshot(path=str(SCREENSHOT_DIR / "sources_desktop_export_modal.png"))

            # Escape #1 -> closes export modal, drawer stays open
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)
            assert page.locator('[data-testid="spix-export-modal"]').count() == 0, "Export modal did not close on Escape"
            assert page.locator('[data-testid="spix-folio-drawer"]').count() == 1, "Drawer closed prematurely on Escape #1"

            # Test Open in Verse Study deep-link from drawer!
            page.click('[data-testid="spix-open-in-study-btn"]')
            page.wait_for_timeout(500)
            assert page.locator('[data-testid="spix-folio-drawer"]').count() == 0, "Drawer should close on Open in Verse Study"
            page.wait_for_selector('[data-testid="vsf-tab-spix"]')
            page.wait_for_selector('[data-testid="spix-workbench"]')
            page.wait_for_function(
                """() => {
                    const img = document.querySelector('.spix-manuscript-img');
                    return img && img.complete && img.naturalWidth > 0;
                }"""
            )
            page.wait_for_timeout(300)
            page.screenshot(path=str(SCREENSHOT_DIR / "sources_desktop_verse_spix.png"))

            # Verify zero regression on existing SOURCES tabs (Manuscript Scroll & Witnesses)
            page.locator('.vsf-inspector-mode-tab', has_text='Manuscript Scroll').click()
            page.wait_for_timeout(300)
            page.locator('.vsf-inspector-mode-tab', has_text='Witnesses').click()
            page.wait_for_timeout(300)
            page.click('[data-testid="vsf-tab-spix"]')
            page.wait_for_timeout(200)

            ctx.close()

            # --------------------------------------------------------------
            # 2. Mobile (390x844)
            # --------------------------------------------------------------
            m_ctx = browser.new_context(viewport={"width": 390, "height": 844})
            mpage = m_ctx.new_page()
            mpage.on(
                "console",
                lambda m: console_errors.append(f"[mobile] {m.text}") if m.type == "error" else None,
            )
            mpage.on("pageerror", lambda err: page_errors.append(f"[mobile] {err}"))

            mpage.goto(PREVIEW_URL, wait_until="networkidle")
            mpage.wait_for_selector('[data-testid="nav-sources"]')
            mpage.wait_for_timeout(350)
            if mpage.locator('[data-testid="web-orientation-overlay"]').count() > 0:
                mpage.keyboard.press("Escape")
                mpage.wait_for_timeout(300)
            m_base = mpage.evaluate(
                """() => ({
                    scrollWidth: document.documentElement.scrollWidth,
                    innerWidth: window.innerWidth,
                })"""
            )
            print("[SOURCES MOBILE HOME]", json.dumps(m_base))
            assert m_base["scrollWidth"] <= m_base["innerWidth"], f"Mobile horizontal overflow: {m_base}"

            mpage.click('[data-testid="nav-sources"]')
            mpage.wait_for_selector('[data-testid="sources-open-spix-btn"]')
            mpage.click('[data-testid="sources-open-spix-btn"]')
            mpage.wait_for_selector('[data-testid="spix-folio-drawer"]')
            mpage.wait_for_function(
                """() => {
                    const img = document.querySelector('.spix-manuscript-img');
                    return img && img.complete && img.naturalWidth > 0;
                }"""
            )
            mpage.wait_for_timeout(350)
            m_drawer = mpage.evaluate(
                """() => ({
                    scrollWidth: document.documentElement.scrollWidth,
                    innerWidth: window.innerWidth,
                    imgW: document.querySelector('.spix-manuscript-img')?.naturalWidth || 0,
                })"""
            )
            print("[SOURCES MOBILE DRAWER]", json.dumps(m_drawer))
            assert m_drawer["scrollWidth"] <= m_drawer["innerWidth"], f"Mobile drawer overflow: {m_drawer}"
            assert m_drawer["imgW"] > 0
            mpage.screenshot(path=str(SCREENSHOT_DIR / "sources_mobile_drawer.png"))
            mpage.keyboard.press("Escape")
            mpage.wait_for_timeout(150)
            assert mpage.locator('[data-testid="spix-folio-drawer"]').count() == 0

            m_ctx.close()
            browser.close()

        assert not console_errors, f"Console errors: {console_errors}"
        assert not page_errors, f"Page errors: {page_errors}"
        print("[SUCCESS] All SOURCES-Bible-Web Scripture Pixels verification checks PASSED!")

    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    run_sources_checks()
