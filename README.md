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

## Complete 66-Book Bible Open Corpus (`.spix.json` v1.1.0, CC0-1.0)

Every canonical book of the Protestant Bible (**66 / 66 books**, **1,189 chapters**, **30,904 verses**, **152,451 manuscript lines**) has been aligned end-to-end **100% locally** via [`pipeline/bible_local_runner.py`](pipeline/bible_local_runner.py) using our two-tier ONNX Runtime FP32 (`kraken-ppocrv6-tiny`) → selective direct-PyTorch (`kraken-ppocrv6-small`) Kraken 7.3 neural CTC + Viterbi WFST cascade with **0 external API calls (\$0.00)** and strict schema validation across all 66 books:

| Corpus / Codex Witness | Books / Scope | Manuscript Words Aligned | Word Recognition (`moe_consensus`) | Strict Whole-Verse Recognition | External API Cost |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Open `.spix.json` Corpus** (`data/books/*.spix.json` + `index.json`, primary codex/book) | **66 / 66 books** (39 OT + 27 NT) | **457,289 words** (30,904 verses) | **97.41%** (`445,455` words) | **78.23%** (`24,177` verses) | **\$0.00** (`0` calls) |
| **SOURCES Bible Web & Mobile Sync** (`public/pixel-map/` across 1,190 chapters) | **66 / 66 books** (all 3 codices) | **599,004** `kraken-ctc-verified` boxes | Leningrad `305,467` · Vaticanus `136,439` · Sinaiticus `157,098` | Preserves all `159` `hand-verified-word` & `16,910` DSS/papyrus witnesses untouched | **\$0.00** (`0` calls) |

Representative book highlights across all three codices:
- **Leningrad Codex (OT Hebrew/Aramaic):** Obadiah **99.66%** word / **95.24%** whole-verse · Habakkuk **99.11%** / **92.86%** · Jonah **98.55%** / **83.33%** · Ruth **98.45%** / **82.35%** · Daniel **98.04%** / **76.47%** · Job **98.00%** / **88.88%** · Psalms (all 150) **97.63%** / **87.44%** · Genesis **97.45%** / **76.32%** · Isaiah **97.15%** / **77.38%**
- **Codex Vaticanus (NT Greek Uncial):** 2 Peter **99.61%** / **91.80%** · Philippians **99.40%** / **90.38%** · 1 Peter **99.31%** / **87.50%** · James **99.29%** / **89.81%** · Ephesians **99.26%** / **87.10%** · Jude **99.24%** / **84.00%** · Romans **99.11%** / **88.89%** · 1 Corinthians **99.11%** / **88.33%** · Acts **98.84%** / **83.72%** · Luke **98.54%** / **83.09%** · John **98.27%** / **85.30%** · Matthew **97.87%** / **76.17%**
- **Codex Sinaiticus (NT Greek Uncial):** Philemon **100.00%** word / **100.00%** whole-verse · Revelation **98.53%** / **86.39%** · 2 Timothy **98.13%** / **84.34%** · 1 Timothy **96.97%** / **86.73%**

```bash
# Reproduce or re-run any book(s) 100% locally with zero API keys (CPU ONNX cascade ~40-45ms/line)
GEMINI_API_KEY="" python3 pipeline/bible_local_runner.py --books RUT 2TH PHM --render-overlays

# Run all remaining uncompleted books in resumable mode
GEMINI_API_KEY="" python3 pipeline/bible_local_runner.py --all --cascade tiny_small

# Strictly validate any book's .spix.json against v1.1.0 schema (or export W3C / Burrito / TEI)
python3 exporters/export_all.py data/books/rut.spix.json --validate-only
python3 exporters/export_all.py data/books/phm.spix.json --out-dir /tmp/spix-exports
```

---

## Repository Structure

```text
scripture-pixels/
├── spec/                  # Formal .spix.json v1.1.0 JSON Schema & specification
├── exporters/             # Python & browser JS exporters (W3C JSON-LD, Burrito, TEI P5 XML) + tests
├── pipeline/              # Kraken 7.3 ONNX/PyTorch CTC aligner, paleography/TC engine, 66-book local runner
├── data/
│   ├── books/             # Complete 66-book open .spix.json corpus (gen..rev) + catalog index.json
│   ├── pilot_jonah/       # Flagship OT Jonah (Ch. 1–4, 48 vv.) with full MoE + TC annotations
│   ├── pilot_1john/       # Flagship NT 1 John (Ch. 1–5, 105 vv.) with full INTF GA 03 + MoE annotations
│   ├── pilot_jude/        # Local dual-Kraken CTC + native visual contact-sheet audit proof on Jude
│   ├── exports/           # Single-folio Gen 1:1–5 & John 1:1–8 open-standard exports
│   ├── pilot_2book_metrics.json
│   └── studio_bundle.json # Flagship multi-witness bundle powering Scripture Pixels Studio
├── app/                   # Scripture Pixels Studio source & standalone/Pages builders
├── site/                  # Overview & Ecosystem site source & builders
├── docs/                  # Published GitHub Pages bundle (/ Overview, /studio/ Studio, /data/ downloads)
├── research/              # Computational paleography research & VLM prompting benchmarks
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
