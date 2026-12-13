# Scripture Pixels — QA, Visual & UX Verification Report

**Verdict:** **PASS — Ship Ready** (0 `P0` Blockers, 0 `P1` High Friction issues across all 4 tracks)

---

## 1. Track-by-Track Functional & Data Verification

### Track 1: Schema & Multi-Standard Exporters (`spec/`, `exporters/`)
- `spec/schema.json`: Validated cleanly against **JSON Schema Draft 2020-12** (`jsonschema.Draft202012Validator.check_schema`); covers split `regions[]`, Clear-Bible MACULA BCVWW IDs (`^[on][0-9]{11,13}$`), textual `relation` enum, `scribe_hand` enum, and `flagged_unmatchable` + `flag_reason` escape hatches.
- `exporters/test_exporters.py`: **8/8 tests passed** (`OK` in 0.506s), including Python (`export_all.py`) ↔ Browser ES module (`browser_exporters.js`) parity.
- Exported formats (W3C Web Annotation JSON-LD, Scripture Burrito JSON, TEI P5 XML) parse cleanly and preserve word IDs, `@facs`/`<zone>` links, and normalized `[0, 1]` coordinates.

### Track 2: Forced-Alignment Pipeline & Real Manuscripts (`pipeline/`, `data/`)
- Reproducibility check: `python3 pipeline/align_manuscript.py` ran deterministically on raw manuscript scans.
- Schema validation: Both `data/leningrad_gen_1_1_5.spix.json` and `data/vaticanus_jhn_1_1_8.spix.json` validate with **0 errors** against both `spec/schema.json` (Draft 2020-12) and `exporters/export_all.py`.
- All 6 exports in `data/exports/` (`*.w3c.jsonld`, `*.burrito.json`, `*.tei.xml`) parse cleanly.
- Visual overlay inspection (`data/debug_overlay_leningrad.png`, `data/debug_overlay_vaticanus.png`, plus `*_full.png`):
  - **Leningrad Codex (B 19a, fol. 1v — Genesis 1:1–5, Hebrew OT RTL):** 45 graphic tokens covering 78 MACULA morpheme IDs (`o010010010011`..`o010010050131`), 13 lines (mean confidence `0.964`, `7` `human_verified`). Initial visual audit caught 2 RTL boundary shifts on Line 2 (`len_gen_005`/`006`) and Line 5 (`len_gen_017`/`018`); both were fixed and visually re-verified.
  - **Codex Vaticanus (Vat.gr.1209, p. 1349 — John 1:1–8, Greek NT LTR):** 94 graphic tokens covering 94 MACULA IDs (`n43001001001`..`n43001008011`), 22 lines (mean confidence `0.920`, `17` `human_verified`, `7` line-wrapped split words, `4` *nomina sacra*, `2` `corrector_1` marginalia, `2` `approximate` over stain).

### Track 3: Scripture Pixels Studio (`app/`, `scripture_pixels_studio.html`)
- Automated suite (`tests/verify_studio.py`) against `/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/74d9606d-6e13-4a54-b63a-0003d32cd7fc/scripture_pixels_studio.html` (2,172.9 KB self-contained) and `/home/antigravity/scripture-pixels/app/dist/index.html`:
  - **0 console errors**, **0 uncaught page errors**, **0 broken images** (`1600×1835` Leningrad, `1600×1705` Vaticanus), **0 horizontal overflow** at `1440×900` desktop and `390×844` mobile.
  - Interactive checks passed: rail click -> polygon sync, polygon click -> rail sync (fixed initial `setPointerCapture` `P0` bug), witness switching, split-word curved connector rendering, vertex drag + `Confirm Verified` (`17/94` -> `18/94`), `Can't match / Flag` escape hatch (`flagged_unmatchable` + `damage`), live Export drawer (`W3C`, `Burrito`, `TEI XML`, `GitHub PR Patch`) reflecting edits, and layered `Escape` key dismissal.

### Track 4: Scripture Pixels Overview (`site/`, `scripture_pixels_overview.html`)
- Automated suite (`tests/verify_overview.py`) against `/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/74d9606d-6e13-4a54-b63a-0003d32cd7fc/scripture_pixels_overview.html` (480.3 KB self-contained) and `/home/antigravity/scripture-pixels/site/dist/index.html`:
  - **0 console errors**, **0 uncaught page errors**, **0 broken images**, **0 horizontal overflow** at `1440×900` desktop and `390×844` mobile.
  - Interactive checks passed: 2026 Landscape domain filter + granularity matrix + dossier panel, 5-layer Architecture Explorer + real schema/export code tabs, PoC witness switcher, viewport-anchored lightbox + `Escape` dismissal, and mobile nav drawer + `Escape` dismissal.

---

## 2. UX Audit Scorecard (`ux-auditor` P1–P9)

| Principle | Studio | Overview | Evidence |
| :--- | :---: | :---: | :--- |
| **P1** Earn Every Control & Section | `Pass` | `Pass` | Studio uses single 52px topbar + unified canvas toolbar; Overview has 4 nav links and zero filler charts/badges. |
| **P2** Linear CTA Funnels & Context-Scoped Controls | `Pass` | `Pass` | Studio edit bar appears only in edit mode; Overview guides Hero -> Landscape -> Architecture -> Flywheel -> Anchor Roadmap. |
| **P3** Unified High-Leverage Affordances | `Pass` | `Pass` | Studio unifies word/gloss/verse/MACULA search; groups overlay mode + camera controls in one floating bar. |
| **P4** Zero Boilerplate, Zero Hype & Layered Depth | `Pass` | `Pass` | Missing optional fields omitted cleanly; scholarly/technical JSON sits behind `<details>` and Architecture tabs; zero promotional clichés. |
| **P5** Above-the-Fold Focus & Viewport-Anchored Overlays | `Pass` | `Pass` | Studio canvas fills 71.5% width above the fold; drawers/modals portal to `document.body` / fixed viewport. |
| **P6** Deterministic State & Exact Deep Links | `Pass` | `Pass` | Rail/polygon bidirectional selection, search jump, and landscape filter transitions resolve deterministically. |
| **P7** Honest Escape Hatches & Zero-Friction Defaults | `Pass` | `Pass` | Loads immediately with real scans; Studio offers equal-weight `Can't match / Flag` (`lacuna`, `damage`, `variant_omission`, `unclear_ink`, `other`). |
| **P8** Visual Precision, Iconographic Clarity & Quiet Chrome | `Pass` | `Pass` | Warm archival vellum/ink palette; crisp word polygons; `.canvas-legend` contrast & toast positioning verified in screenshots. |
| **P9** Interactive Guidance & Standard Ergonomics | `Pass` | `Pass` | Dismissible canvas cue, keyboard shortcuts modal, and layered `Escape` dismissal verified on modals, drawers, edit mode, and mobile nav. |
