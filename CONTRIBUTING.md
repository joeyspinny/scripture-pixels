# Contributing to Scripture Pixels

Thank you for helping map every surviving biblical manuscript word directly to its primary-source ink!

Scripture Pixels operates on a **Machine-Proposed, Human-Verified** flywheel: automated Kraken CTC forced alignment and our 4-Expert Mixture-of-Experts (MoE) pipeline ship high-confidence consensus polygons immediately (`moe_consensus`), route uncertain tokens to an Exceptions Queue (`needs_review`), and accept scholarly corrections (`human_verified`) or honest impossibility flags (`flagged_unmatchable`) via lightweight `.spix.json` Pull Requests.

---

## Ways to Contribute

### 1. Verify or Correct Word Polygons (No Code Required)
1. Open the live **[Scripture Pixels Studio](https://joeyspinny.github.io/scripture-pixels/studio/)** (or run `site` / `app` locally).
2. Switch to **Exceptions Only** (`needs_review`) or browse any folio in **Jonah (Leningrad Codex)**, **1 John (Codex Vaticanus)**, **Genesis 1:1–5**, or **John 1:1–8**.
3. Click a word polygon to inspect its ink crop, diplomatic text, MACULA ID, and **MoE Expert Audit** (Expert 1 Ink SNR, Expert 2 Kraken CTC WFST score, Expert 3 Blind Gemini read, Expert 4 Judge verdict).
4. Use **Adjust Word Box**, **1-Click Approve Clean Line**, or **Can't match / Flag** (`lacuna`, `damage`, `variant_omission`, `unclear_ink`).
5. Click **Export → PR Patch** (or W3C Web Annotation / Scripture Burrito / TEI P5 XML) and open a Pull Request updating the target `.spix.json` under `data/`.

### 2. Align Additional Books or Witnesses
1. Review [`spec/SPEC.md`](spec/SPEC.md) and [`spec/schema.json`](spec/schema.json) (`.spix.json` v1.1.0).
2. Inspect [`pipeline/bible_manifest_66.json`](pipeline/bible_manifest_66.json) and run the orchestrator:
   ```bash
   python3 pipeline/full_bible_runner.py --help
   ```
3. Ensure every `.spix.json` file validates cleanly and exports to all three open standards:
   ```bash
   python3 exporters/export_all.py path/to/book.spix.json --out-dir /tmp/test-exports
   ```

### 3. Code, Exporters & Web Studio
- **Exporters (`exporters/`):** `export_all.py` (Python 3 stdlib-only) and `browser_exporters.js` must maintain exact parity across W3C Web Annotation JSON-LD, Scripture Burrito JSON, and TEI P5 XML.
- **Standalone Studio & Overview (`app/`, `site/`):** Keep zero external runtime dependencies, follow accessible contrast and keyboard (`Escape` closes active panels/modals) conventions, and keep web assets lightweight.

---

## Local Validation Checklist

Before opening a Pull Request, run the test suite and validate all `.spix.json` documents:

```bash
# 1. Run exporter unit & Python↔JS parity tests
python3 -m unittest exporters/test_exporters.py -v

# 2. Validate every .spix.json document in data/
find data -name "*.spix.json" -print0 | xargs -0 -I{} python3 exporters/export_all.py "{}" --format w3c --stdout > /dev/null
```

## Licensing & Attribution

- **Code** contributions are licensed under the [MIT License](LICENSE).
- **Standoff Alignment Data** contributions are dedicated under `CC0-1.0` (or `CC-BY-4.0` where explicitly noted in the `.spix.json` header) — see [LICENSE-DATA](LICENSE-DATA).
- **Do not commit** restricted high-resolution institutional manuscript scans or API keys/secrets. Reference institutional scans via their official IIIF Manifest/Canvas URIs (`surface.iiif_manifest`, `surface.iiif_canvas`, `surface.iiif_image_service`).
