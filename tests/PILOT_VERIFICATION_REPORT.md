# Scripture Pixels — Phase 2 Complete-Book 1 John MoE Pilot Verification Report

**Verdict:** **PASS — Ship Ready** (`0` `P0` Blockers, `0` `P1` High Friction issues across all 4 Phase 2 tracks)

---

## 1. Track-by-Track Verification Summary

### Track 1: Schema v1.1.0 & Multi-Standard Exporters (`spec/`, `exporters/`)
- `spec/schema.json`: Validated cleanly against **JSON Schema Draft 2020-12** (`jsonschema.Draft202012Validator.check_schema`), supporting both `1.0.0` and `1.1.0`, `provenance.status` (`moe_consensus`, `needs_review`), `provenance.method` (`moe_consensus_v1`, `hybrid_ctc_vlm_batch`), `provenance.experts` (`ProvenanceExperts`), root `batch_metrics` (`BatchMetrics`), and multi-folio `surfaces[]` + `regions[].surface_id` / `words[].surface_id`.
- `exporters/test_exporters.py`: **12/12 tests passed** (`OK` in `1.716s`), covering v1.0.0 backward compatibility (`data/leningrad_gen_1_1_5.spix.json`, `data/vaticanus_jhn_1_1_8.spix.json`), v1.1.0 MoE fields, multi-folio W3C/Burrito/TEI exports, and Python (`export_all.py`) ↔ Browser JS (`browser_exporters.js`) exact parity.

### Track 2: Complete-Book 1 John 4-Expert MoE Pilot (`pipeline/`, `data/pilot_1john/`)
- **Complete-Book Integrity:** `data/pilot_1john/vaticanus_1jn_complete.spix.json` contains **all 5 chapters and all 105 verses** of 1 John (`1JN 1:1` through `1JN 5:21`), **2,137 graphic words** (`88` *nomina sacra*, `257` line-wrapped split words) across **6 official Codex Vaticanus (`Vat.gr.1209`, pp. 1437–1442 / IIIF canvases `p1441`–`p1446`) folios**, `14` columns, `573` physical lines.
- **Schema & Export Validation:** `vaticanus_1jn_complete.spix.json`, `data/leningrad_gen_1_1_5.spix.json`, and `data/vaticanus_jhn_1_1_8.spix.json` all validate with **0 errors** against both `spec/schema.json` (Draft 2020-12) and `exporters/export_all.py`. All 3 exports in `data/pilot_1john/exports/` (`vaticanus_1jn_complete.w3c.jsonld`, `*.burrito.json`, `*.tei.xml`) parse cleanly with exact `2,137`-word parity.
- **Genuine Live MoE Execution & Security Check:**
  - `data/pilot_1john/pilot_metrics.json`: **`1,916` `moe_consensus` (`89.66%`, `tier1_consensus`)** vs **`221` `needs_review` (`10.34%`: `62` `tier2_anomaly` + `159` `tier3_philological`)**.
  - Live `gemini-3.1-flash-lite` telemetry: `150` Pass-1 Blind strips + `115` Pass-2 Judge strips (`953,550` input tokens, `101,460` output tokens, mean strip latency `2.007s`, p95 `3.114s`, wall-clock `25.33s`; `$0.1953` Batch API cost at 50% discount).
  - Real `vlm_blind_text` populated across `2,101 / 2,137` tokens; `data/pilot_1john/gemini_batch_requests.jsonl` contains `150` valid Google Batch API JSONL requests.
  - **Security scan:** `0` leaked API keys (`$GEMINI_API_KEY` or `AIzaSy...` patterns) anywhere in `pipeline/` or `data/`.
- **Visual Folio Overlay Inspection (`view_file` on all 6 `debug_overlay_p1441..p1446.png`):**
  - `p1441` (Col 3, 1JN 1:1–1:7): Every line locks cleanly onto the ink down to line 42 (`ΤΟΥ ΥΙΟΥ ΑΥΤΟΥ ΚΑΘΑ`); *nomina sacra* (`ΙΥ ΧΥ`, `ΘΣ`, `ΙΥ`) highlighted cleanly. Minor ekthesis drop-cap `Ο` on `1JN 1:1` is already flagged `needs_review`.
  - `p1442` (Cols 1–3, 1JN 1:7–2:20): All 3 × 42-line columns sit accurately on the Greek majuscule ink with zero vertical pitch drift.
  - `p1443` (Cols 1–3, 1JN 2:20–3:15): All 3 × 42-line columns aligned cleanly on ink; *nomina sacra* (`ΘΥ`, `ΘΣ`) accurately boxed.
  - `p1444` (Cols 1–3, 1JN 3:15–4:13): All 3 × 42-line columns aligned cleanly on ink.
  - `p1445` (Cols 1–3, 1JN 4:13–5:16): All 3 × 42-line columns aligned cleanly on ink.
  - `p1446` (Col 1 lines 0–26, 1JN 5:16–5:21): Terminates cleanly at `ΑΥΤΑ ΑΠΟ ΤΩΝ ΕΙΔΩΛΩΝ` above the `ΙΩΑΝΟΥ Α` colophon without bleeding into 2 John (Col 2).

### Track 3: Scripture Pixels Studio (`app/`, `scripture_pixels_studio.html`)
- **Artifacts Verified:** `/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/74d9606d-6e13-4a54-b63a-0003d32cd7fc/scripture_pixels_studio.html` (`6,774,310` bytes / `6,615.5 KB` self-contained) and `/home/antigravity/scripture-pixels/app/dist/index.html`.
- **Playwright (`tests/verify_studio.py` at `1440×900` & `390×844`):**
  - **0 console errors**, **0 uncaught page errors**, **0 broken images**, **0 horizontal overflow** (`1440/1440`, `390/390`).
  - Interactive flows verified: 1 John Complete Book witness load (`5` chapters, `6` folios, `221` exceptions); `Ch 1 → Ch 3 → Ch 5` folio swaps (`p1441 → p1443 → p1445`); direct canvas polygon click sync (`vat_1jn_1527`); `Exceptions (221)` queue + `Next Exception` stepper; collapsible `MoE Expert Audit` expansion; `Can't match / Flag` escape hatch; `1-Click Approve Clean Line` (`5 words` upgraded to `human_verified`); live v1.1.0 W3C / Burrito / TEI (`6` `<surface>` blocks) / PR-Patch exports; `Escape` dismissal on Export & Guide overlays; context-scoped hiding of `#bookNavBar` on Leningrad Gen 1 & Vaticanus John 1 + vertex drag verification.
- **Resolved During QA:**
  - Reported and verified fix for `#30` (`[P1 · P6]` competing `smooth` scrolls in `jumpToChapter` leaving rail mid-book on `Ch 5` jump, and `[P2 · P8]` `#folioSelect` option clipping `p. 1441 · p1445`). Re-tested via Playwright + `view_file` screenshot inspection (`tokInView: true`).

### Track 4: Scripture Pixels Overview (`site/`, `scripture_pixels_overview.html`)
- **Artifacts Verified:** `/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/74d9606d-6e13-4a54-b63a-0003d32cd7fc/scripture_pixels_overview.html` (`4,480,506` bytes / `4,375.5 KB` self-contained) and `/home/antigravity/scripture-pixels/site/dist/index.html`.
- **Playwright (`tests/verify_overview.py` at `1440×900` & `390×844`):**
  - **0 console errors**, **0 uncaught page errors**, **0 broken images**, **0 horizontal overflow** (`1440/1440`, `390/390`).
  - Interactive flows verified: Landscape filter & dossier; 5-layer Architecture Explorer with v1.1.0 `provenance.experts` and multi-folio exports; PoC switcher to **Codex Vaticanus — 1 John (Complete Book)** displaying all 6 interactive DigiVatLib overlay plates (`p1441`–`p1446`), live `89.7%` vs `10.3%` split, and 3 real Expert 3/4 anomalies; **4-Expert MoE & Consensus Gate** section; **Full-Bible Batch Economics** table (`$0.1953` measured → `~$4.62` Vaticanus NT → `~$36.45` Full Bible); lightbox & mobile nav `Escape` dismissal.

---

## 2. UX Audit Scorecard (`ux-auditor` P1–P9)

| Principle | Studio | Overview | Evidence |
| :--- | :---: | :---: | :--- |
| **P1** Earn Every Control & Section | `Pass` | `Pass` | Studio uses single 52px topbar + grouped canvas bar; Overview preserves 4 nav links and zero filler charts/badges. |
| **P2** Linear CTA Funnels & Context-Scoped Controls | `Pass` | `Pass` | Studio Chapter/Folio jumper appears only on multi-folio 1 John (hidden on Gen 1 & John 1); edit bar scoped to edit mode. |
| **P3** Unified High-Leverage Affordances | `Pass` | `Pass` | Studio unifies search (`Word, gloss, verse, ID`) and pairs `All | Verse | Word | Off` with zoom controls; Overview pairs PoC witness & folio plate tabs cleanly. |
| **P4** Zero Boilerplate, Zero Hype & Layered Depth | `Pass` | `Pass` | Deep `MoE Expert Audit` telemetry sits collapsed in `<details>`; Overview uses calm editorial framing and honest `89.7% / 10.3%` split. |
| **P5** Above-the-Fold Focus & Viewport-Anchored Overlays | `Pass` | `Pass` | Studio canvas occupies `71.5%` width above the fold; Export/Guide drawers & Overview lightbox anchor to viewport cleanly. |
| **P6** Deterministic State & Exact Deep Links | `Pass` | `Pass` | Post-fix `jumpToChapter` snaps deterministically (`1JN 5:1` in view), polygon clicks sync rail/inspector, and Overview metrics match `pilot_metrics.json`. |
| **P7** Honest Escape Hatches & Zero-Friction Defaults | `Pass` | `Pass` | Zero API-key walls; Studio keeps equal-weight `Can't match / Flag` (`lacuna`, `damage`, `variant_omission`, `unclear_ink`, `other`) beside `Verify / Adjust`. |
| **P8** Visual Precision, Iconographic Clarity & Quiet Chrome | `Pass` | `Pass` | Archival vellum palette, calm sage (`moe_consensus`), warm amber (`needs_review`), bold selection polygons, and crisp `p. 1441 · p1445` folio labels verified visually. |
| **P9** Interactive Guidance & Standard Ergonomics | `Pass` | `Pass` | Dismissible canvas cue, `[` / `]` exception hotkeys, keyboard guide modal, and layered `Escape` dismissal verified on both viewports. |

---

## 3. Cut List
- None remaining (`0` P0, `0` P1 items). Note: `vat_1jn_0001` ekthesis drop-cap `Ο` margin overlap on `p1441` is already surfaced as `needs_review` in the Exception Queue for human verification.

---

## 4. Verification Checks Performed
- Schema & Exporters: `python3 -m unittest exporters/test_exporters.py -v` (`12/12` OK) + `Draft202012Validator.check_schema` + `validate_spix` on all `.spix.json` files (`0` errors).
- Visual Plate Inspection: `view_file` on all 6 `data/pilot_1john/debug_overlay_p1441..p1446.png` plates and all 14 desktop (`1440×900`) & mobile (`390×844`) Playwright screenshots in `tests/screenshots/`.
- Security Scan: Verified `0` API key / secret strings in `pipeline/` and `data/`.
