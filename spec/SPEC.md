# Scripture Pixels Alignment Specification (`.spix.json`) — v1.1.0

**Schema URI:** `https://scripturepixels.org/schemas/spix/1.1.0/schema.json` (100% backward-compatible with `1.0.0`)  
**Formal Schema:** [`spec/schema.json`](./schema.json)  
**Default Alignment Data License:** `CC0-1.0` or `CC-BY-4.0` (standoff metadata only)

---

## 1. Purpose & Design Principles

**Scripture Pixels** (`.spix.json`) is an open, lightweight, copyright-safe standoff alignment specification that links physical biblical manuscript folio images to canonical Bible word identifiers at polygon precision.

It bridges two previously separate open ecosystems:

1. **Digital Paleography & Cultural Heritage:** IIIF Presentation/Image APIs, W3C Web Annotation Data Model (JSON-LD), and TEI P5 XML (`<facsimile>` / `<zone>`).
2. **Biblical Linguistics & Translation Engineering:** Clear-Bible MACULA (`BCVWW` word/morpheme IDs) and Scripture Burrito / Clear-Bible Alignments.

### Core Design Guarantees

- **Copyright-Safe Standoff Architecture:** A `.spix.json` file contains *only* geometric coordinates, transcriptions, canonical word pointers, and IIIF/image URIs—never raster image bytes. Institutional scans remain hosted by holding libraries (e.g., British Library, Vatican Library, Israel Museum, National Library of Russia) under their own terms, while the alignment layer itself is freely shareable under `CC0-1.0` or `CC-BY-4.0`.
- **Resolution-Independent Coordinates:** Every polygon and bounding box is stored in `normalized_0_1` space (`[0.0, 1.0] × [0.0, 1.0]`, origin at top-left). Coordinates remain valid across thumbnails, IIIF tiles, and ultra-high-resolution archival TIFFs, while `surface.image_width` and `surface.image_height` provide exact scaling to native pixel coordinates when exporting to TEI XML or SVG.
- **Honest Uncertainty, MoE Consensus Gate & Community Flywheel:** Every token carries structured `provenance` (`method`, `confidence`, `status`, `flag_reason`, `reviewer`, `updated_at`, and optional v1.1.0 `experts`). Multi-expert consensus tokens ship immediately as `moe_consensus` (`tier1_consensus`), anomalies route to the Exception Queue (`needs_review` / `approximate`), scholars upgrade tokens to `human_verified`, and missing/illegible ink is honestly marked `flagged_unmatchable` without fabricating polygons.

---

## 2. Document Structure

A `.spix.json` document is a UTF-8 JSON object with six required top-level fields and optional v1.1.0 multi-folio/batch fields:

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `schema_version` | `"1.0.0" \| "1.1.0"` | Yes | SemVer string (`"1.0.0"` or `"1.1.0"`). |
| `document_id` | `string` | Yes | Unique alignment document ID (e.g. `"spix-sinaiticus-jhn-1-1"`). |
| `license` | `string` | Yes | SPDX license for the standoff alignment data (e.g. `"CC0-1.0"`, `"CC-BY-4.0"`). |
| `generated_at` | `string \| null` | No | ISO-8601 UTC creation/export timestamp. |
| `generator` | `string \| null` | No | Pipeline or editor identifier (e.g. `"scripture-pixels-moe/1.1.0"`). |
| `witness` | `Witness` | Yes | Bibliographic & paleographic metadata for the manuscript. |
| `surface` | `Surface` | Yes | Primary/first folio surface metadata, IIIF URIs, dimensions, and copyright note. |
| `surfaces` | `Surface[]` | No | *(v1.1.0)* Ordered array of all folio surfaces for complete multi-folio book documents. |
| `batch_metrics` | `BatchMetrics` | No | *(v1.1.0)* Pipeline telemetry (folios, strips, consensus rate, Gemini tokens, batch cost, runtime). |
| `words` | `WordAlignment[]` | Yes | Ordered array of aligned witness word tokens across the surface(s). |

Custom non-standard extension fields at any object level MUST be prefixed with `x_` (enforced by `additionalProperties: false` + `patternProperties: { "^x_": {} }` in `schema.json`).

---

### 2.1 `witness` Object

| Field | Type | Required | Notes |
| :--- | :--- | :---: | :--- |
| `witness_id` | `string` | Yes | Canonical slug (e.g. `"codex_sinaiticus"`, `"leningrad_codex"`, `"p66"`). |
| `name` | `string` | Yes | Display name (e.g. `"Codex Sinaiticus"`). |
| `shelfmark` | `string` | Yes | Institutional call number / Gregory-Aland siglum (e.g. `"BL Add MS 43725 (GA 01)"`). |
| `tradition` | `"OT" \| "NT"` | Yes | Textual tradition (`OT` = Hebrew Bible, `NT` = Greek New Testament). |
| `language` | `string` | Yes | ISO 639-3 code (`"hbo"` Ancient Hebrew, `"grc"` Ancient Greek, `"arc"` Biblical Aramaic). |
| `script` | `string` | Yes | Lowercase snake_case paleographic script (e.g. `"square_hebrew"`, `"greek_majuscule"`, `"greek_minuscule"`, `"herodian_bookhand"`). |
| `date_range` | `string` | Yes | Scholarly date range (e.g. `"c. 330–360 CE"`, `"c. 1008 CE"`). |
| `holding_institution` | `string` | Yes | Owning library or museum. |
| `license_note` | `string` | Yes | Attribution / institutional metadata terms. |
| `reading_direction` | `"ltr" \| "rtl"` | No | Dominant script direction (`"rtl"` for Hebrew/Aramaic, `"ltr"` for Greek). |
| `catalog_uri` | `string \| null` | No | Authoritative catalog link (INTF NTVMR, NLI, Pinakes, etc.). |

---

### 2.2 `surface` Object (Copyright-Safe IIIF Standoff)

| Field | Type | Required | Notes |
| :--- | :--- | :---: | :--- |
| `surface_id` | `string` | Yes | Unique folio/surface identifier (e.g. `"sinaiticus-q79-f1r"`). |
| `folio` | `string` | Yes | Folio/page/column label (e.g. `"Quire 79, f. 1r"`, `"fol. 1r"`). |
| `iiif_manifest` | `string \| null` | Yes | IIIF Presentation v2/v3 Manifest URI, or `null`. |
| `iiif_canvas` | `string \| null` | Yes | IIIF Canvas URI — primary target in W3C Web Annotations, or `null`. |
| `iiif_image_service` | `string \| null` | Yes | IIIF Image API service base URL, or `null`. |
| `fallback_image_url` | `string \| null` | Yes | Direct open-license URL or relative path for offline demos; `null` for restricted IIIF-only scans. |
| `image_width` | `integer ≥ 1` | Yes | Full canvas/image pixel width used to normalize coordinates. |
| `image_height` | `integer ≥ 1` | Yes | Full canvas/image pixel height used to normalize coordinates. |
| `sha256` | `string \| null` | Yes | Optional 64-char hex SHA-256 hash of the canonical raster file. |
| `copyright_note` | `string` | Yes | Explicit statement separating standoff alignment license from image copyright. |
| `lines` | `LayoutRegion[]` | No | Optional detected text lines (`index`, `column_index`, `bbox`, `polygon`, `baseline`). |
| `columns` | `LayoutRegion[]` | No | Optional detected column bounds (`index`, `bbox`, `polygon`). |

---

### 2.3 `words[]` Entry (`WordAlignment`)

| Field | Type | Required | Notes |
| :--- | :--- | :---: | :--- |
| `id` | `string` | Yes | Document-unique witness token ID (recommended XML NCName e.g. `"w_0001"`). |
| `sequence_index` | `integer ≥ 0` | No | Optional 0-based reading-order index on the surface. |
| `surface_id` | `string` | No | *(v1.1.0)* Optional surface reference for multi-folio books (especially useful when `regions` is `[]`). |
| `verse_ref` | `string` | Yes | USFM (`"GEN 1:1"`, `"JHN 1:1"`) or OSIS (`"Gen.1.1"`, `"John.1.1"`) verse reference. |
| `canonical_word_ids` | `string[]` | Yes | Array of Clear-Bible MACULA BCVWW IDs matching `^[on][0-9]{11,13}$` (e.g. `["o01001001001"]`, `["o010010010011", "o010010010012"]`, `["n43001001001"]`). Empty `[]` for witness-only additions/marginalia. |
| `diplomatic_text` | `string` | Yes | Exact ink letters as written (incl. *nomina sacra* overlines, *ketiv* spelling; `""` for lacuna/omission). |
| `normalized_text` | `string` | Yes | Standardized lexical/surface form (accented Greek, pointed Hebrew, expanded *nomen sacrum*). |
| `lemma` | `string \| null` | No | Dictionary headword. |
| `gloss_en` | `string \| null` | No | Concise English gloss for interlinear display. |
| `strongs` | `string \| null` | No | Strong's number(s) (e.g. `"H7225"`, `"G2316"`, `"H9003+H7225"`). |
| `morphology` | `string \| null` | No | Morphological code (OSHM / ETCBC / Robinson / MACULA). |
| `relation` | `enum` | Yes | `"exact"` \| `"variant"` \| `"orthographic"` \| `"nomen_sacrum"` \| `"ketiv_qere"` \| `"addition"` \| `"omission"` \| `"lacuna"`. |
| `scribe_hand` | `enum` | Yes | `"original"` \| `"corrector_1"` \| `"corrector_2"` \| `"marginalia"` \| `"unknown"`. |
| `regions` | `Region[]` | Yes | Zero or more normalized polygons + bboxes on the surface. |
| `provenance` | `Provenance` | Yes | Alignment method, confidence, verification status, optional flag reason, reviewer, timestamp, and optional `experts` telemetry. |
| `notes` | `string \| null` | No | Optional textual/paleographic note. |

#### `Region` Geometry

Each object in `regions[]` contains:

- `coord_space`: Must be `"normalized_0_1"`.
- `polygon`: Array of `≥ 3` `[x, y]` vertices in `[0.0, 1.0]`.
- `bbox`: `[x, y, w, h]` axis-aligned bounding box in `[0.0, 1.0]` with `x + w ≤ 1.0` and `y + h ≤ 1.0`.
- `line_index`: 0-based line index within its column (top-to-bottom).
- `column_index`: 0-based column index in manuscript reading order (right-to-left for Hebrew, left-to-right for Greek).
- `part_index` *(optional)*: 0-based fragment index for multi-region split words.
- `surface_id` *(optional, v1.1.0)*: References a `Surface.surface_id` in `surfaces[]` (or root `surface.surface_id`) for multi-folio book documents.

#### Coordinate Conversion Formulas

Given normalized coordinates $(x, y, w, h) \in [0, 1]$ and surface dimensions $(W, H) = (\text{image\_width}, \text{image\_height})$:

- **Pixel coordinates (TEI `<zone>`, SVG `viewBox="0 0 W H"`):**
  - $x_{\text{px}} = \operatorname{round}(x \cdot W, 2)$, $y_{\text{px}} = \operatorname{round}(y \cdot H, 2)$
  - $\text{ulx} = \operatorname{round}(x \cdot W)$, $\text{uly} = \operatorname{round}(y \cdot H)$, $\text{lrx} = \operatorname{round}((x + w) \cdot W)$, $\text{lry} = \operatorname{round}((y + h) \cdot H)$
- **W3C Media Fragment (`FragmentSelector`):**
  - `xywh=percent:{x*100:.4f},{y*100:.4f},{w*100:.4f},{h*100:.4f}`

#### `Provenance` Lifecycle & v1.1.0 MoE Consensus Gate

- `method`: `"kraken_ctc_forced_align"` | `"projection_forced_align"` | `"moe_consensus_v1"` | `"hybrid_ctc_vlm_batch"` | `"human_verified"` | `"manual"`
- `confidence`: Float in `[0.0, 1.0]`
- `status`: `"auto_aligned"` | `"moe_consensus"` | `"needs_review"` | `"human_verified"` | `"flagged_unmatchable"` | `"approximate"`
- `flag_reason` *(optional / nullable)*: `"lacuna"` | `"damage"` | `"variant_omission"` | `"unclear_ink"` | `"other"` | `null`
- `reviewer` *(optional / nullable)*: ORCID URI, GitHub handle, or reviewer identifier
- `updated_at`: ISO-8601 UTC timestamp (e.g. `"2026-12-13T18:00:00Z"`)
- `experts` *(optional, v1.1.0)*: 4-Expert Mixture-of-Experts telemetry (`ProvenanceExperts`):
  - `layout_snr` (`number`, `0..100` or normalized `0..1`): Expert 1 Sauvola ink-contrast SNR / layout score.
  - `aligner_score` (`number`, `0..1`) & `aligner_method` (`string`): Expert 2 forced-aligner confidence and engine.
  - `vlm_blind_text` (`string | null`), `vlm_edit_distance` (`integer | null`), `vlm_damage_flag` (`boolean`): Expert 3 blind diplomatic VLM strip read, normalized edit distance against Expert 2, and physical damage/stain/marginalia flag.
  - `judge_verdict` (`"clean_match" | "boundary_shift" | "orthographic" | "nomen_sacrum" | "variant_or_omission" | "stain_uncertain" | "marginalia_insertion" | null`) & `judge_rationale` (`string | null`): Expert 4 guided anomaly judge classification and 1-sentence paleographic rationale.
  - `consensus_tier`:
    - `"tier1_consensus"` → Clean agreement across Experts 1–3 (`edit_distance == 0`, clean ink SNR, high aligner score) → auto-accepted as `status: "moe_consensus"`.
    - `"tier2_anomaly"` → Geometric/ink anomaly (boundary shift, stain, unclear ink) → routed to Exception Queue (`status: "needs_review"` or `"approximate"`).
    - `"tier3_philological"` → Text-critical / paleographic feature (variant, omission, marginalia, *nomen sacrum* discrepancy) → routed to Exception Queue (`status: "needs_review"`).

### 2.4 Multi-Folio Books (`surfaces[]`) & `batch_metrics` (v1.1.0)

- **Backward-Compatible Multi-Folio Books:** Complete biblical books spanning multiple folios (e.g. 1 John Ch. 1–5 across consecutive Codex Vaticanus leaves) keep root `surface` as the primary/first surface for v1.0.0 compatibility, list all folio `Surface` objects in root `surfaces[]`, and tag each `regions[].surface_id` (and optionally `words[].surface_id` for empty-region lacunae) with the exact `surface_id`. Exporters automatically resolve each region to its folio's IIIF Canvas URI and pixel dimensions.
- **`batch_metrics` Object:** Optional root telemetry summarizing the batch run: `folios_processed`, `strips_evaluated`, `total_words`, `moe_consensus_count`, `needs_review_count`, `consensus_rate` (`[0.0, 1.0]`), `gemini_model`, `gemini_input_tokens`, `gemini_output_tokens`, `estimated_batch_cost_usd`, and `elapsed_seconds`.

---

## 3. Handling Biblical Paleography Edge Cases

### 3.1 *Scriptio Continua* (Unspaced Greek Majuscule)
Early New Testament codices (e.g., Codex Sinaiticus, Codex Vaticanus, $\mathfrak{P}^{66}$) are written without word spaces (`ΕΝΑΡΧΗΗΝΟΛΟΓΟΣ`). Adjacent words share horizontal boundaries or slightly touch at serifs.
- Forced alignment segments ink mass along the baseline into contiguous, non-overlapping (or minimally overlapping) word polygons in `regions[]`.
- `diplomatic_text` preserves unaccented majuscule ink (`"ΕΝ"`, `"ΑΡΧΗ"`), while `normalized_text` holds standard polytonic Greek (`"ἐν"`, `"ἀρχῇ"`).

### 3.2 Line-Wrapped & Column-Wrapped Split Words
In narrow codex columns (such as Sinaiticus's 4-column layout), words routinely break mid-word across lines without hyphens (e.g., `ΟΛΟ` at the end of line 1, `ΓΟΣ` at the start of line 2).
- Represent the word as a **single `WordAlignment` entry** with **two objects in `regions[]`**:
  - `regions[0]`: `line_index: 0, part_index: 0` (end of line 1)
  - `regions[1]`: `line_index: 1, part_index: 1` (start of line 2)
- Exporters map this automatically to:
  - **W3C Web Annotation:** Multi-target array `target: [SpecificResource_0, SpecificResource_1]`.
  - **Scripture Burrito:** Full `regions[]` array preserved under the single aligned token.
  - **TEI XML:** Two `<zone xml:id="zone_w_004_0">` and `<zone xml:id="zone_w_004_1">` elements linked by a space-separated `@facs="#zone_w_004_0 #zone_w_004_1"` on `<w>`.

### 3.3 *Nomina Sacra* (Sacred Contractions)
Christian scribes contracted sacred names with a supralinear bar (e.g. `Θ̄Σ̄` for `θεός`, `Κ̄Σ̄` for `κύριος`, `ῙΣ̄` for `Ἰησοῦς`).
- Set `relation: "nomen_sacrum"`.
- Store exact ink letters (with Unicode combining macron `U+0304` or overline `U+0305`) in `diplomatic_text` (e.g. `"Θ̄Ν̄"`), and the full expanded lexical form in `normalized_text` (`"θεόν"`).
- TEI XML automatically wraps the ink text in `<abbr type="nomSac">...</abbr>` inside `<w>`.

### 3.4 Hebrew Morphemes & *Ketiv / Qere*
- **Many-to-One Morphemes:** A single graphic Hebrew word such as `בְּרֵאשִׁית` (*in-beginning*) maps to multiple MACULA morphemes (`preposition בְּ` + `noun רֵאשִׁית`). Store all corresponding MACULA IDs in `canonical_word_ids`, e.g. `["o010010010011", "o010010010012"]` (or word-level `["o01001001001"]`).
- **One-to-Many Splits:** If a manuscript writes a compound as two separated ink tokens corresponding to one canonical MACULA word, both tokens reference the same MACULA ID in `canonical_word_ids`.
- ***Ketiv / Qere*:** Set `relation: "ketiv_qere"`, record the written consonantal *ketiv* in `diplomatic_text`, the Masoretic read *qere* in `normalized_text`, and explain the marginal *qere* in `notes`.

### 3.5 Corrector Hands & Marginalia
Later correctors (e.g., Sinaiticus hands $S^1$, $C^a$, $C^{b1}$, $C^{b2}$) erased, overwrote, or added interlinear/marginal words.
- Use `scribe_hand`: `"original"`, `"corrector_1"`, `"corrector_2"`, `"marginalia"`, or `"unknown"`.
- When a corrector writes an alternative reading over or beside an original word, record both tokens with their respective `scribe_hand`, `regions[]`, and `relation` (`"variant"` or `"addition"`).

### 3.6 Lacunae, Omissions & the Honest Escape Hatch
When ink is physically missing (parchment tear/hole), illegible, or omitted by the witness:
- Leave `regions: []` empty—never invent a fake bounding box.
- Set `relation` to `"lacuna"` or `"omission"` (or retain expected relation when illegible).
- Set `provenance.status: "flagged_unmatchable"` and populate `provenance.flag_reason` (`"lacuna"`, `"damage"`, `"variant_omission"`, `"unclear_ink"`, or `"other"`).
- Exporters handle empty `regions: []` gracefully: W3C targets the whole canvas without a spatial selector; TEI omits `@facs` and emits `<gap reason="lacuna"/>` when diplomatic text is empty.

---

## 4. Open-Standards Interoperability Bridges

The reference exporters (`exporters/export_all.py` for Python 3 stdlib and `exporters/browser_exporters.js` for browsers/Node ES modules) deterministically transform any valid v1.0.0 or v1.1.0 `.spix.json` document into three standards:

| Target Standard | File Suffix | Primary Consumer Ecosystem | Mapping Summary |
| :--- | :--- | :--- | :--- |
| **W3C Web Annotation (JSON-LD)** | `.w3c.jsonld` | IIIF viewers (Mirador, Universal Viewer, OpenSeadragon, Annotorious, Recogito) | `AnnotationPage` with `Annotation` per word; resolves each region's `surface_id` to its exact IIIF Canvas URI & pixel dimensions (`FragmentSelector` + `SvgSelector`), and includes `status` / `consensus_tier` / `provenance.experts` in describing metadata. |
| **Scripture Burrito / Clear-Bible Alignments** | `.burrito.json` | Bible translation tools, MACULA interlinears, Paratext/Aquifer/Clear-Bible pipelines | `records[]` mapping `source` (`canonical_word_ids`) to `target` witness token + normalized `regions[]` + provenance `meta` (preserving `moe_consensus`, `needs_review`, `consensus_tier`, `experts`, multi-folio `surfaces[]`, and `batch_metrics`), plus O(1) `canonical_index`. |
| **TEI P5 XML** | `.tei.xml` | Digital humanities, INTF/IGNTP New Testament Virtual Manuscript Room, Transkribus, XML editions | `<TEI>` with `<teiHeader>/<msDesc>`, multi-surface `<facsimile>/<surface xml:id="..."><zone points="..."/></surface>`, `<text>/<body>/<pb>` + `<ab>/<w @facs @corresp @lemma @msd @norm @cert @ana>`, and `<standOff>` glosses & MoE expert audit annotations. |

---

## 5. Minimal Annotated Example

```json
{
  "schema_version": "1.0.0",
  "document_id": "spix-sinaiticus-jhn-1-1-sample",
  "license": "CC0-1.0",
  "generated_at": "2026-12-13T18:00:00Z",
  "generator": "scripture-pixels/1.0.0",
  "witness": {
    "witness_id": "codex_sinaiticus",
    "name": "Codex Sinaiticus",
    "shelfmark": "British Library Add MS 43725 (GA 01)",
    "tradition": "NT",
    "language": "grc",
    "script": "greek_majuscule",
    "date_range": "c. 330–360 CE",
    "holding_institution": "British Library",
    "license_note": "Metadata CC0; manuscript scans hosted by Codex Sinaiticus Project / British Library.",
    "reading_direction": "ltr"
  },
  "surface": {
    "surface_id": "sinaiticus-q79-f1r",
    "folio": "Quire 79, f. 1r",
    "iiif_manifest": "https://api.bl.uk/metadata/iiif/ark:/81055/vdc_100000000001/manifest.json",
    "iiif_canvas": "https://api.bl.uk/metadata/iiif/ark:/81055/vdc_100000000001/canvas/c1",
    "iiif_image_service": "https://api.bl.uk/image/iiif/ark:/81055/vdc_100000000001",
    "fallback_image_url": null,
    "image_width": 2400,
    "image_height": 3200,
    "sha256": null,
    "copyright_note": "Standoff alignment coordinates (CC0-1.0) only. No restricted library scan is redistributed."
  },
  "words": [
    {
      "id": "w_0001",
      "verse_ref": "JHN 1:1",
      "canonical_word_ids": ["n43001001001"],
      "diplomatic_text": "ΕΝ",
      "normalized_text": "ἐν",
      "lemma": "ἐν",
      "gloss_en": "In",
      "strongs": "G1722",
      "morphology": "PREP",
      "relation": "exact",
      "scribe_hand": "original",
      "regions": [
        {
          "coord_space": "normalized_0_1",
          "polygon": [[0.10, 0.12], [0.15, 0.12], [0.15, 0.15], [0.10, 0.15]],
          "bbox": [0.10, 0.12, 0.05, 0.03],
          "line_index": 0,
          "column_index": 0
        }
      ],
      "provenance": {
        "method": "human_verified",
        "confidence": 1.0,
        "status": "human_verified",
        "flag_reason": null,
        "reviewer": "orcid:0000-0002-1825-0097",
        "updated_at": "2026-12-13T18:00:00Z"
      }
    }
  ]
}
```
