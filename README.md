# Scripture Pixels (`.spix.json`)

**Open word-level biblical manuscript alignment, 4-Expert MoE verification, and standoff cultural-heritage interchange.**

[![CI](https://github.com/joeyspinny/scripture-pixels/actions/workflows/ci.yml/badge.svg)](https://github.com/joeyspinny/scripture-pixels/actions/workflows/ci.yml)
[![Pages](https://github.com/joeyspinny/scripture-pixels/actions/workflows/pages.yml/badge.svg)](https://joeyspinny.github.io/scripture-pixels/)
[![Spec v1.1.0](https://img.shields.io/badge/spix.json-v1.1.0-1f4e78)](spec/SPEC.md)
[![Code License: MIT](https://img.shields.io/badge/Code-MIT-blue.svg)](LICENSE)
[![Data License: CC0-1.0](https://img.shields.io/badge/Alignment%20Data-CC0--1.0-green.svg)](LICENSE-DATA)

- **Live Overview & Pilot Showcase:** [https://joeyspinny.github.io/scripture-pixels/](https://joeyspinny.github.io/scripture-pixels/)
- **Live Interactive Studio:** [https://joeyspinny.github.io/scripture-pixels/studio/](https://joeyspinny.github.io/scripture-pixels/studio/)
- **Specification:** [`spec/SPEC.md`](spec/SPEC.md) · [`spec/schema.json`](spec/schema.json)
- **SOURCES Bible Integration:** Native word-level manuscript overlay & community verification flywheel for [`joeyspinny/SOURCES-Bible-Web`](https://github.com/joeyspinny/SOURCES-Bible-Web)

---

## What Is Scripture Pixels?

Scholarly biblical manuscripts (Codex Vaticanus `Vat.gr.1209`, Leningrad Codex `B 19a`, Codex Sinaiticus, Papyrus 66) and canonical linguistic databases (Clear-Bible MACULA `BCVWW` IDs, Scripture Burrito) have historically lived in separate ecosystems. Mapping every manuscript word to pixel-accurate polygons by hand takes 15–45 minutes per folio.

**Scripture Pixels** solves this with:

1. **Copyright-Safe Standoff Schema (`.spix.json` v1.1.0):** Stores resolution-independent `[0.0, 1.0]` word polygons, diplomatic transcriptions, Clear-Bible MACULA `BCVWW` pointers, and MoE provenance—never institutional raster scans. Images remain hosted on holding-library IIIF servers (`surface.iiif_manifest`, `surface.iiif_canvas`, `surface.iiif_image_service`) while alignment coordinates ship freely under `CC0-1.0`.
2. **4-Expert Mixture-of-Experts (MoE) + Kraken CTC Alignment:**
   - **Expert 1 — Layout & Ink SNR:** Sauvola adaptive binarization, ruling-lattice column/line detection, per-token ink signal-to-noise ratio.
   - **Expert 2 — Kraken 7.3 Neural CTC + Viterbi WFST (`kraken_ctc_wfst_v1`):** Genuine neural character posterior alignment (`small-models-for-glam/kraken-ppocrv6-small`, PyTorch 2.14) fused with script-aware WFST branches (*nomina sacra*, movable-$\nu$, itacisms, line-wrap split words, Hebrew *niqqud*/*maqqef*/Masoretic *custodes* fillers) and ink-valley snapping.
   - **Expert 3 — Blind Diplomatic VLM Reader (`gemini-3.1-flash-lite`):** Reads multi-line column strips strictly from ink without canonical prompting.
   - **Expert 4 — Guided Anomaly Judge & Consensus Gate:** High-confidence agreement ships automatically as `moe_consensus` (`tier1_consensus`); boundary shifts (`tier2_anomaly`) and philological variants/lacunae (`tier3_philological`) route to a focused **Exceptions Queue** (`needs_review`).
3. **Interactive Studio & 1-Click Open-Standard Exports:** Browser-based & standalone Studio with bidirectional Word ↔ Ink sync, **Exceptions Only** triage, **1-Click Approve Clean Line**, **Adjust Word Box**, honest **Can't match / Flag**, and exact Python↔JS parity exports to **W3C Web Annotation JSON-LD**, **Scripture Burrito JSON**, and **TEI P5 XML**.

---

## Verified 2-Book Kraken CTC + 4-Expert MoE Pilot (OT + NT)

Both complete canonical books below were aligned end-to-end across all consecutive manuscript folios with live Kraken CTC neural alignment + Gemini `gemini-3.1-flash-lite` 2-pass audit (zero schema errors via [`exporters/export_all.py`](exporters/export_all.py)):

| Witness & Scope | Folios / Cols / Lines | Coverage | Words / MACULA IDs | MoE Consensus (`tier1`) | Exceptions (`tier2` / `tier3`) | Mean Aligner Score / Conf | Gemini Tokens (In / Out) | Gemini Batch Cost (50% off) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **OT: Book of Jonah** (`Leningrad B 19a`, fols. 312b–313b, RTL Hebrew) | 3 / 7 / 156 | **4/4 ch., 48/48 vv.** | 688 graphic words / 1,081 morphemes | **98.26%** (676) | **12** (3 / 9) | `0.9465` / `0.9698` | 131,617 / 22,462 | **\$0.0333** |
| **NT: 1 John** (`Codex Vaticanus Vat.gr.1209`, p1441–p1446, LTR Greek) | 6 / 14 / 573 | **5/5 ch., 105/105 vv.** | 2,137 words (90 *nomina sacra*, 257 line-splits) | **91.02%** (1,945) | **192** (58 / 134) | `0.9198` / `0.9224` | 948,782 / 99,085 | **\$0.1929** |
| **Combined 2-Book Pilot** | **9 / 21 / 729** | **153 / 153 vv.** | **2,825 words** | **92.78%** (2,621) | **204** (61 / 143) | — | **1,080,399 / 121,547** | **\$0.2262** |

Plus single-folio proof-of-concept excerpts included in the bundle:
- **Leningrad Codex (`B 19a`, fol. 1v) — Genesis 1:1–5** (`45` words, RTL Hebrew)
- **Codex Vaticanus (`Vat.gr.1209`, p. 1349) — John 1:1–8** (`94` words, LTR Greek *scriptio continua*)

### Before vs. After Kraken CTC Upgrade (1 John, 2,137 Words)

Replacing the Phase 2 classical DP aligner (`script_specialist_viterbi_dp_v1`) with genuine Kraken 7.3 neural CTC + Viterbi WFST (`kraken_ctc_wfst_v1`) produced measurable gains across all 6 Vaticanus folios:

| Metric (1 John Complete, 573 Lines) | Before (Classical DP) | After (Kraken CTC WFST) | Delta |
| :--- | :---: | :---: | :---: |
| **MoE Consensus Rate (`tier1_consensus`)** | 89.66% (1,916 words) | **91.02%** (1,945 words) | **+1.36 pct pts (+29 words)** |
| **Exceptions Routed (`needs_review` + `approximate`)** | 221 (10.34%) | **192** (8.98%) | **-29 exceptions** |
| **Mean Expert 2 Aligner Score** | `0.8549` | **`0.9198`** | **`+0.0649`** |
| **Mean Overall Token Confidence** | `0.8880` | **`0.9224`** | **`+0.0344`** |

---

## Full 66-Book Bible Scaling & Cost Projection

Empirical measurements from the 2-book pilot (`0.289 s/line` Hebrew, `0.350 s/line` Greek on 2 vCPUs) scale across all **66 canonical books (1,189 chapters, ~1,205 folios, ~97,605 lines, ~443,000 words)** via [`pipeline/bible_manifest_66.json`](pipeline/bible_manifest_66.json) and [`pipeline/full_bible_runner.py`](pipeline/full_bible_runner.py):

- **Estimated Auto-Shipped Words (`moe_consensus`):** ~411,010 words (~92.8%)
- **Focused Scholar Exceptions (`needs_review`):** ~31,990 words (~7.2%)
- **Kraken CTC Compute:** **8.95 hours** on a 2-vCPU machine (resumable), or **~0.33 hours (20 minutes)** on a single GPU (`--device cuda`)
- **Gemini 3.1 Flash-Lite Batch API Cost (50% batch discount):** **~\$30.29 total** for the entire 66-book Bible

```bash
# Inspect the 66-book execution plan & cost/runtime estimate
python3 pipeline/full_bible_runner.py --dry-run

# Run a single canonical book (resumable, CPU or CUDA GPU)
python3 pipeline/full_bible_runner.py --book JON --device cpu --resume
python3 pipeline/full_bible_runner.py --book 1JN --device cuda --batch-size 64 --resume

# Stage & submit Gemini Batch API JSONL (reads GEMINI_API_KEY from environment)
python3 pipeline/full_bible_runner.py --testament NT --prepare-only --submit-gemini-batch
```

---

## Repository Structure

```text
scripture-pixels/
├── spec/                  # Formal .spix.json v1.1.0 JSON Schema & specification
├── exporters/             # Python & browser JS exporters (W3C JSON-LD, Burrito, TEI P5 XML) + tests
├── pipeline/              # Kraken 7.3 CTC aligner, 4-Expert MoE pipeline, 66-book manifest & runner
├── data/
│   ├── pilot_jonah/       # Complete OT Book of Jonah (Ch. 1–4, 48 vv.) .spix.json, exports, web_images
│   ├── pilot_1john/       # Complete NT 1 John (Ch. 1–5, 105 vv.) .spix.json, exports, web_images
│   ├── exports/           # Single-folio Gen 1:1–5 & John 1:1–8 open-standard exports
│   ├── pilot_2book_metrics.json
│   └── studio_bundle.json # 4-witness bundle powering Scripture Pixels Studio
├── app/                   # Scripture Pixels Studio source & standalone/Pages builders
├── site/                  # Overview & Ecosystem site source & builders
├── docs/                  # Published GitHub Pages bundle (/ Overview, /studio/ Studio, /data/ downloads)
├── research/              # Computational paleography research & Gemini prompting benchmarks
├── LICENSE                # MIT License (code)
├── LICENSE-DATA           # CC0-1.0 / CC-BY-4.0 standoff data & institutional IIIF attribution
├── CITATION.cff           # Machine-readable academic citation metadata
└── CONTRIBUTING.md        # Scholarly verification, PR patch, and pipeline contribution guide
```

---

## Quickstart: Validate, Export & Run Locally

Requirements: Python 3.12+ (and Node.js 22+ for Python↔JS exporter parity tests). Exporters use Python standard library only.

```bash
# 1. Run exporter unit & Python↔JS parity tests
python3 -m unittest exporters/test_exporters.py -v

# 2. Validate & export any .spix.json dataset to W3C Web Annotation, Scripture Burrito, and TEI P5 XML
python3 exporters/export_all.py data/pilot_jonah/leningrad_jonah_complete.spix.json --out-dir /tmp/spix-exports
python3 exporters/export_all.py data/pilot_1john/vaticanus_1jn_complete.spix.json --out-dir /tmp/spix-exports

# 3. Preview the GitHub Pages site locally
python3 -m http.server 8080 --directory docs
```

To run the neural Kraken CTC alignment pipeline locally, install CPU PyTorch and Kraken:

```bash
pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch torchvision
pip install --no-cache-dir kraken huggingface_hub numpy pillow
```

---

## Copyright-Safe Standoff Licensing & Attribution

- **Code (`pipeline/`, `exporters/`, `app/`, `site/`):** [MIT License](LICENSE).
- **Standoff Alignment Coordinates (`data/**/*.spix.json`, `exports/`):** [CC0 1.0 Universal](LICENSE-DATA) (or `CC-BY-4.0` where specified).
- **Canonical Word Identifiers:** Aligned to Clear-Bible [MACULA Hebrew](https://github.com/Clear-Bible/macula-hebrew) & [MACULA Greek](https://github.com/Clear-Bible/macula-greek) (`CC BY 4.0`).
- **Institutional Manuscript Scans:**
  - **Codex Vaticanus (`Vat.gr.1209`):** IIIF Manifest & Folio Scans served by Biblioteca Apostolica Vaticana ([DigiVatLib](https://digi.vatlib.it/view/MSS_Vat.gr.1209)); copyright remains with Biblioteca Apostolica Vaticana.
  - **Leningrad Codex (`Firkovich B 19a`):** Public-domain archival photography via Wikimedia Commons.
