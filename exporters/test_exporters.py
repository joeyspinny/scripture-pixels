#!/usr/bin/env python3
"""
Automated test suite for Scripture Pixels schema & multi-standard exporters
(Python `export_all.py` and ES module `browser_exporters.js`).

Runs with either `pytest` or `python3 -m unittest exporters/test_exporters.py`.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

EXPORTERS_DIR = Path(__file__).resolve().parent
SPEC_DIR = EXPORTERS_DIR.parent / "spec"
SCHEMA_PATH = SPEC_DIR / "schema.json"
BROWSER_EXPORTERS_PATH = EXPORTERS_DIR / "browser_exporters.js"

if str(EXPORTERS_DIR) not in sys.path:
    sys.path.insert(0, str(EXPORTERS_DIR))

import export_all as spix  # noqa: E402

TEI_NS = "http://www.tei-c.org/ns/1.0"
XML_NS = "http://www.w3.org/XML/1998/namespace"
SVG_NS = "http://www.w3.org/2000/svg"


def make_greek_nt_fixture() -> dict:
    """
    Rich Greek NT fixture (Codex Sinaiticus John 1:1) exercising:
      - Standard single-region scriptio continua word
      - Line-wrapped multi-polygon word (2 regions across lines 0 and 1)
      - Nomen sacrum (Θ̄Ν̄ -> θεόν)
      - Corrector hand word
      - Flagged unmatchable / lacuna word with empty regions[]
      - Custom `x_` extension field
    """
    return {
        "schema_version": "1.0.0",
        "document_id": "spix-sinaiticus-jhn-1-1-test",
        "license": "CC0-1.0",
        "generated_at": "2026-12-13T18:00:00Z",
        "generator": "scripture-pixels-test/1.0.0",
        "x_test_suite": "greek_edge_cases",
        "witness": {
            "witness_id": "codex_sinaiticus",
            "name": "Codex Sinaiticus",
            "shelfmark": "British Library Add MS 43725 (GA 01)",
            "tradition": "NT",
            "language": "grc",
            "script": "greek_majuscule",
            "date_range": "c. 330–360 CE",
            "holding_institution": "British Library",
            "license_note": "Metadata CC0; manuscript image hosted by British Library.",
            "reading_direction": "ltr",
        },
        "surface": {
            "surface_id": "sinaiticus-q79-f1r",
            "folio": "Quire 79, f. 1r",
            "iiif_manifest": "https://api.bl.uk/metadata/iiif/ark:/81055/vdc_100000000001/manifest.json",
            "iiif_canvas": "https://api.bl.uk/metadata/iiif/ark:/81055/vdc_100000000001/canvas/c1",
            "iiif_image_service": "https://api.bl.uk/image/iiif/ark:/81055/vdc_100000000001",
            "fallback_image_url": None,
            "image_width": 2000,
            "image_height": 3000,
            "sha256": "a" * 64,
            "copyright_note": "Standoff alignment coordinates (CC0-1.0) only; scan hosted by British Library.",
        },
        "words": [
            {
                "id": "w_001",
                "sequence_index": 0,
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
                        "polygon": [[0.10, 0.10], [0.16, 0.10], [0.16, 0.13], [0.10, 0.13]],
                        "bbox": [0.10, 0.10, 0.06, 0.03],
                        "line_index": 0,
                        "column_index": 0,
                    }
                ],
                "provenance": {
                    "method": "human_verified",
                    "confidence": 1.0,
                    "status": "human_verified",
                    "flag_reason": None,
                    "reviewer": "orcid:0000-0002-1825-0097",
                    "updated_at": "2026-12-13T18:01:00Z",
                },
            },
            {
                "id": "w_002_wrapped",
                "sequence_index": 1,
                "verse_ref": "JHN 1:1",
                "canonical_word_ids": ["n43001001005"],
                "diplomatic_text": "ΛΟΓΟΣ",
                "normalized_text": "λόγος",
                "lemma": "λόγος",
                "gloss_en": "Word",
                "strongs": "G3056",
                "morphology": "N-NSM",
                "relation": "exact",
                "scribe_hand": "original",
                "regions": [
                    {
                        "coord_space": "normalized_0_1",
                        "polygon": [[0.82, 0.10], [0.92, 0.10], [0.92, 0.13], [0.82, 0.13]],
                        "bbox": [0.82, 0.10, 0.10, 0.03],
                        "line_index": 0,
                        "column_index": 0,
                        "part_index": 0,
                    },
                    {
                        "coord_space": "normalized_0_1",
                        "polygon": [[0.10, 0.14], [0.22, 0.14], [0.22, 0.17], [0.10, 0.17]],
                        "bbox": [0.10, 0.14, 0.12, 0.03],
                        "line_index": 1,
                        "column_index": 0,
                        "part_index": 1,
                    },
                ],
                "provenance": {
                    "method": "kraken_ctc_forced_align",
                    "confidence": 0.91,
                    "status": "auto_aligned",
                    "flag_reason": None,
                    "reviewer": None,
                    "updated_at": "2026-12-13T18:02:00Z",
                },
                "notes": "Split across line 0 (ΛΟ) and line 1 (ΓΟΣ).",
            },
            {
                "id": "w_003_nomsac",
                "sequence_index": 2,
                "verse_ref": "JHN 1:1",
                "canonical_word_ids": ["n43001001012"],
                "diplomatic_text": "Θ̄Ν̄",
                "normalized_text": "θεόν",
                "lemma": "θεός",
                "gloss_en": "God",
                "strongs": "G2316",
                "morphology": "N-ASM",
                "relation": "nomen_sacrum",
                "scribe_hand": "original",
                "regions": [
                    {
                        "coord_space": "normalized_0_1",
                        "polygon": [[0.40, 0.14], [0.47, 0.14], [0.47, 0.17], [0.40, 0.17]],
                        "bbox": [0.40, 0.14, 0.07, 0.03],
                        "line_index": 1,
                        "column_index": 0,
                    }
                ],
                "provenance": {
                    "method": "human_verified",
                    "confidence": 1.0,
                    "status": "human_verified",
                    "flag_reason": None,
                    "reviewer": "@paleographer",
                    "updated_at": "2026-12-13T18:03:00Z",
                },
            },
            {
                "id": "w_004_lacuna",
                "sequence_index": 3,
                "verse_ref": "JHN 1:2",
                "canonical_word_ids": ["n43001002001"],
                "diplomatic_text": "",
                "normalized_text": "οὗτος",
                "lemma": "οὗτος",
                "gloss_en": "He",
                "strongs": "G3778",
                "morphology": "D-NSM",
                "relation": "lacuna",
                "scribe_hand": "unknown",
                "regions": [],
                "provenance": {
                    "method": "manual",
                    "confidence": 0.0,
                    "status": "flagged_unmatchable",
                    "flag_reason": "lacuna",
                    "reviewer": "@paleographer",
                    "updated_at": "2026-12-13T18:04:00Z",
                },
                "notes": "Parchment damaged at upper-left margin; honest escape hatch.",
            },
        ],
    }


def make_hebrew_ot_fixture() -> dict:
    """
    Hebrew OT fixture (Leningrad Codex Genesis 1:1) exercising:
      - RTL Hebrew text
      - Many-to-one Hebrew morpheme MACULA IDs (prefix + noun)
      - Ketiv / Qere relation
      - Fallback image URL without IIIF manifest
    """
    return {
        "schema_version": "1.0.0",
        "document_id": "spix-leningrad-gen-1-1-test",
        "license": "CC-BY-4.0",
        "witness": {
            "witness_id": "leningrad_codex",
            "name": "Leningrad Codex (B19a)",
            "shelfmark": "RNL Firkovich B 19a",
            "tradition": "OT",
            "language": "hbo",
            "script": "square_hebrew",
            "date_range": "1008 CE",
            "holding_institution": "National Library of Russia",
            "license_note": "Public domain photographic facsimile; alignments CC-BY-4.0.",
            "reading_direction": "rtl",
        },
        "surface": {
            "surface_id": "leningrad-f1r",
            "folio": "fol. 1r",
            "iiif_manifest": None,
            "iiif_canvas": None,
            "iiif_image_service": None,
            "fallback_image_url": "https://upload.wikimedia.org/wikipedia/commons/leningrad_b19a_f1r.jpg",
            "image_width": 1600,
            "image_height": 2200,
            "sha256": None,
            "copyright_note": "Standoff alignment coordinates (CC-BY-4.0); image linked via open reference URL.",
        },
        "words": [
            {
                "id": "heb_001",
                "verse_ref": "GEN 1:1",
                "canonical_word_ids": ["o010010010011", "o010010010012"],
                "diplomatic_text": "בְּרֵאשִׁ֖ית",
                "normalized_text": "בְּרֵאשִׁית",
                "lemma": "רֵאשִׁית",
                "gloss_en": "In the beginning",
                "strongs": "H9003+H7225",
                "morphology": "HR/Ncfsa",
                "relation": "exact",
                "scribe_hand": "original",
                "regions": [
                    {
                        "coord_space": "normalized_0_1",
                        "polygon": [[0.75, 0.12], [0.88, 0.12], [0.88, 0.16], [0.75, 0.16]],
                        "bbox": [0.75, 0.12, 0.13, 0.04],
                        "line_index": 0,
                        "column_index": 0,
                    }
                ],
                "provenance": {
                    "method": "projection_forced_align",
                    "confidence": 0.87,
                    "status": "approximate",
                    "flag_reason": None,
                    "reviewer": None,
                    "updated_at": "2026-12-13T18:05:00Z",
                },
            },
            {
                "id": "heb_002",
                "verse_ref": "GEN 1:1",
                "canonical_word_ids": ["o010010010021"],
                "diplomatic_text": "בָּרָ֣א",
                "normalized_text": "בָּרָא",
                "lemma": "בָּרָא",
                "gloss_en": "created",
                "strongs": "H1254",
                "morphology": "HVqp3ms",
                "relation": "ketiv_qere",
                "scribe_hand": "corrector_1",
                "regions": [
                    {
                        "coord_space": "normalized_0_1",
                        "polygon": [[0.62, 0.12], [0.73, 0.12], [0.73, 0.16], [0.62, 0.16]],
                        "bbox": [0.62, 0.12, 0.11, 0.04],
                        "line_index": 0,
                        "column_index": 0,
                    }
                ],
                "provenance": {
                    "method": "human_verified",
                    "confidence": 1.0,
                    "status": "human_verified",
                    "flag_reason": None,
                    "reviewer": "@masorete",
                    "updated_at": "2026-12-13T18:06:00Z",
                },
            },
        ],
    }


class TestSchemaAndValidation(unittest.TestCase):
    def test_schema_json_is_valid_draft_2020_12(self) -> None:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        for section in ("Witness", "Surface", "Region", "Provenance", "WordAlignment"):
            self.assertIn(section, schema["$defs"])
        rel_enum = schema["$defs"]["WordAlignment"]["properties"]["relation"]["enum"]
        self.assertEqual(
            set(rel_enum),
            {"exact", "variant", "orthographic", "nomen_sacrum", "ketiv_qere", "addition", "omission", "lacuna"},
        )
        hand_enum = schema["$defs"]["WordAlignment"]["properties"]["scribe_hand"]["enum"]
        self.assertEqual(
            set(hand_enum),
            {"original", "corrector_1", "corrector_2", "marginalia", "unknown"},
        )

    def test_valid_fixtures_pass_validation(self) -> None:
        self.assertEqual(spix.validate_spix(make_greek_nt_fixture()), [])
        self.assertEqual(spix.validate_spix(make_hebrew_ot_fixture()), [])

    def test_validation_catches_invalid_fields(self) -> None:
        bad = make_greek_nt_fixture()
        bad["unexpected_field"] = 123
        bad["words"][0]["canonical_word_ids"] = ["invalid_id"]
        bad["words"][0]["regions"][0]["bbox"] = [0.95, 0.1, 0.2, 0.05]  # x+w > 1.0
        bad["words"][1]["id"] = "w_001"  # duplicate id
        bad["words"][2]["provenance"]["status"] = "bogus_status"

        errors = spix.validate_spix(bad)
        joined = "\n".join(errors)
        self.assertIn("unexpected_field", joined)
        self.assertIn("invalid MACULA BCVWW id", joined)
        self.assertIn("x+w and y+h must not exceed 1.0", joined)
        self.assertIn("duplicate word id", joined)
        self.assertIn("bogus_status", joined)


class TestW3CWebAnnotationExporter(unittest.TestCase):
    def test_greek_nt_w3c_export_and_edge_cases(self) -> None:
        doc = make_greek_nt_fixture()
        out = spix.export_w3c_web_annotation(doc)

        self.assertEqual(out["type"], "AnnotationPage")
        self.assertIn("http://www.w3.org/ns/anno.jsonld", out["@context"])
        self.assertIn("http://iiif.io/api/presentation/3/context.json", out["@context"])
        self.assertEqual(out["partOf"]["type"], "Manifest")
        self.assertEqual(len(out["items"]), 4)

        # 1. Single-region word has FragmentSelector (percent) + valid SVG polygon
        w1 = out["items"][0]
        self.assertIsInstance(w1["target"], dict)
        self.assertEqual(w1["target"]["source"], doc["surface"]["iiif_canvas"])
        selectors = {s["type"]: s for s in w1["target"]["selector"]}
        self.assertEqual(selectors["FragmentSelector"]["value"], "xywh=percent:10,10,6,3")
        svg_root = ET.fromstring(selectors["SvgSelector"]["value"])
        self.assertEqual(svg_root.tag, f"{{{SVG_NS}}}svg")
        poly = svg_root.find(f"{{{SVG_NS}}}polygon")
        self.assertIsNotNone(poly)
        self.assertEqual(poly.attrib["points"], "200,300 320,300 320,390 200,390")

        # 2. Line-wrapped word produces multi-target array with 2 SpecificResources
        w2 = out["items"][1]
        self.assertIsInstance(w2["target"], list)
        self.assertEqual(len(w2["target"]), 2)
        self.assertEqual(w2["target"][0]["selector"][0]["value"], "xywh=percent:82,10,10,3")
        self.assertEqual(w2["target"][1]["selector"][0]["value"], "xywh=percent:10,14,12,3")

        # 3. Nomen sacrum preserves diplomatic ink + MACULA URN + relation metadata
        w3 = out["items"][2]
        transcribing = [b for b in w3["body"] if b.get("purpose") == "transcribing"][0]
        identifying = [b for b in w3["body"] if b.get("purpose") == "identifying"][0]
        describing = [b for b in w3["body"] if b.get("purpose") == "describing"][0]
        self.assertEqual(transcribing["value"], "Θ̄Ν̄")
        self.assertEqual(identifying["source"], "urn:macula:word:n43001001012")
        meta = json.loads(describing["value"])
        self.assertEqual(meta["relation"], "nomen_sacrum")
        self.assertEqual(meta["normalized_text"], "θεόν")

        # 4. Flagged unmatchable lacuna with empty regions targets whole canvas without selector
        w4 = out["items"][3]
        self.assertEqual(
            w4["target"],
            {"type": "SpecificResource", "source": doc["surface"]["iiif_canvas"]},
        )
        meta4 = json.loads([b for b in w4["body"] if b.get("purpose") == "describing"][0]["value"])
        self.assertEqual(meta4["provenance"]["status"], "flagged_unmatchable")
        self.assertEqual(meta4["provenance"]["flag_reason"], "lacuna")


class TestScriptureBurritoExporter(unittest.TestCase):
    def test_hebrew_many_to_one_and_greek_split(self) -> None:
        heb = make_hebrew_ot_fixture()
        out = spix.export_scripture_burrito(heb)

        self.assertEqual(out["format"], "scripture-burrito-alignment")
        self.assertEqual(out["meta"]["documents"]["source"]["id"], "MACULA-OT")
        self.assertEqual(out["meta"]["documents"]["source"]["scheme"], "BCVWW")
        self.assertEqual(len(out["records"]), 2)
        # Many-to-one Hebrew morphemes indexed properly
        self.assertEqual(out["canonical_index"]["o010010010011"], ["heb_001"])
        self.assertEqual(out["canonical_index"]["o010010010012"], ["heb_001"])
        self.assertEqual(out["records"][1]["meta"]["relation"], "ketiv_qere")

        # Greek NT multi-region & flagged empty regions preserved
        grk_out = spix.export_scripture_burrito(make_greek_nt_fixture())
        self.assertEqual(grk_out["meta"]["documents"]["source"]["id"], "MACULA-NT")
        self.assertEqual(len(grk_out["records"][1]["target"][0]["regions"]), 2)
        self.assertEqual(grk_out["records"][3]["target"][0]["regions"], [])
        self.assertEqual(grk_out["records"][3]["meta"]["flag_reason"], "lacuna")


class TestTeiXmlExporter(unittest.TestCase):
    def test_tei_xml_well_formed_and_referentially_valid(self) -> None:
        doc = make_greek_nt_fixture()
        xml_text = spix.export_tei_xml(doc)
        root = ET.fromstring(xml_text)

        self.assertEqual(root.tag, f"{{{TEI_NS}}}TEI")
        surface = root.find(f"{{{TEI_NS}}}facsimile/{{{TEI_NS}}}surface")
        self.assertIsNotNone(surface)
        self.assertEqual(surface.attrib["lrx"], "2000")
        self.assertEqual(surface.attrib["lry"], "3000")

        zones = {
            z.attrib[f"{{{XML_NS}}}id"]: z
            for z in surface.findall(f"{{{TEI_NS}}}zone")
        }
        # 1 region (w_001) + 2 regions (w_002_wrapped) + 1 region (w_003_nomsac) + 0 regions (w_004_lacuna) = 4 zones
        self.assertEqual(len(zones), 4)

        words = {
            w.attrib[f"{{{XML_NS}}}id"]: w
            for w in root.findall(f".//{{{TEI_NS}}}text/{{{TEI_NS}}}body/{{{TEI_NS}}}ab/{{{TEI_NS}}}w")
        }
        self.assertEqual(len(words), 4)

        # Every @facs pointer must resolve to an actual <zone xml:id="...">
        for wid, w_el in words.items():
            if "facs" in w_el.attrib:
                for ptr in w_el.attrib["facs"].split():
                    self.assertTrue(ptr.startswith("#"))
                    self.assertIn(ptr[1:], zones, f"dangling @facs {ptr} on {wid}")

        # Line-wrapped word has 2 @facs pointers
        wrapped_facs = words["w_002_wrapped"].attrib["facs"].split()
        self.assertEqual(wrapped_facs, ["#zone_w_002_wrapped_0", "#zone_w_002_wrapped_1"])

        # Nomen sacrum uses <abbr type="nomSac">
        nomsac_abbr = words["w_003_nomsac"].find(f"{{{TEI_NS}}}abbr")
        self.assertIsNotNone(nomsac_abbr)
        self.assertEqual(nomsac_abbr.attrib["type"], "nomSac")
        self.assertEqual(nomsac_abbr.text, "Θ̄Ν̄")

        # Flagged lacuna has no @facs and emits <gap reason="lacuna"/>
        lacuna = words["w_004_lacuna"]
        self.assertNotIn("facs", lacuna.attrib)
        self.assertIn("#status-flagged_unmatchable", lacuna.attrib["ana"])
        self.assertIn("#flag-lacuna", lacuna.attrib["ana"])
        gap = lacuna.find(f"{{{TEI_NS}}}gap")
        self.assertIsNotNone(gap)
        self.assertEqual(gap.attrib["reason"], "lacuna")

        # StandOff glosses resolve to valid word xml:ids
        notes = root.findall(f"{{{TEI_NS}}}standOff/{{{TEI_NS}}}listAnnotation/{{{TEI_NS}}}note")
        self.assertEqual(len(notes), 4)
        for note in notes:
            target_id = note.attrib["target"].lstrip("#")
            self.assertIn(target_id, words)


class TestCliAndJsParity(unittest.TestCase):
    def test_cli_writes_all_three_formats(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            in_file = tmp_path / "sinaiticus_jhn1.spix.json"
            in_file.write_text(json.dumps(make_greek_nt_fixture(), ensure_ascii=False), encoding="utf-8")

            out_dir = tmp_path / "out"
            proc = subprocess.run(
                [sys.executable, str(EXPORTERS_DIR / "export_all.py"), str(in_file), "--out-dir", str(out_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue((out_dir / "sinaiticus_jhn1.w3c.jsonld").exists())
            self.assertTrue((out_dir / "sinaiticus_jhn1.burrito.json").exists())
            self.assertTrue((out_dir / "sinaiticus_jhn1.tei.xml").exists())

            # Also verify --stdout mode
            proc_stdout = subprocess.run(
                [sys.executable, str(EXPORTERS_DIR / "export_all.py"), str(in_file), "--format", "tei", "--stdout"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_stdout.returncode, 0, proc_stdout.stderr)
            ET.fromstring(proc_stdout.stdout)

    def test_python_and_browser_js_exact_parity(self) -> None:
        node_script = r"""
import { pathToFileURL } from "node:url";
const mod = await import(pathToFileURL(process.argv[1]).href);
const chunks = [];
for await (const c of process.stdin) chunks.push(c);
const doc = JSON.parse(Buffer.concat(chunks).toString("utf8"));
const result = {
  errors: mod.validateSpix(doc),
  w3c: mod.exportW3CWebAnnotation(doc),
  burrito: mod.exportScriptureBurrito(doc),
  tei: mod.exportTeiXml(doc),
};
process.stdout.write(JSON.stringify(result));
"""
        for label, doc in [("greek_nt", make_greek_nt_fixture()), ("hebrew_ot", make_hebrew_ot_fixture())]:
            proc = subprocess.run(
                ["node", "--input-type=module", "-e", node_script, str(BROWSER_EXPORTERS_PATH)],
                input=json.dumps(doc, ensure_ascii=False),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"Node failed on {label}: {proc.stderr}")
            js_res = json.loads(proc.stdout)

            def _normalize_w3c(page: dict) -> dict:
                cloned = copy.deepcopy(page)
                for item in cloned["items"]:
                    for body in item["body"]:
                        if body.get("format") == "application/json" and isinstance(body.get("value"), str):
                            body["value"] = json.loads(body["value"])
                return cloned

            self.assertEqual(js_res["errors"], [], f"JS validation failed on {label}: {js_res['errors']}")
            self.assertEqual(
                _normalize_w3c(js_res["w3c"]),
                _normalize_w3c(spix.export_w3c_web_annotation(doc)),
                f"W3C parity mismatch on {label}",
            )
            self.assertEqual(
                js_res["burrito"], spix.export_scripture_burrito(doc), f"Burrito parity mismatch on {label}"
            )
            self.assertEqual(js_res["tei"], spix.export_tei_xml(doc), f"TEI XML parity mismatch on {label}")

        # Verify JS validator also catches bad documents
        bad = copy.deepcopy(make_greek_nt_fixture())
        bad["words"][0]["canonical_word_ids"] = ["BAD_ID"]
        proc_bad = subprocess.run(
            ["node", "--input-type=module", "-e", node_script, str(BROWSER_EXPORTERS_PATH)],
            input=json.dumps(bad, ensure_ascii=False),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_bad.returncode, 0, proc_bad.stderr)
        js_bad = json.loads(proc_bad.stdout)
        self.assertGreater(len(js_bad["errors"]), 0)


def make_v110_multifolio_moe_fixture() -> dict:
    """
    v1.1.0 multi-folio complete-book fixture (1 John across 2 Codex Vaticanus folios) exercising:
      - schema_version '1.1.0'
      - root surfaces[] with distinct dimensions & IIIF Canvas URIs
      - root batch_metrics telemetry
      - provenance.status 'moe_consensus' and 'needs_review'
      - provenance.method 'moe_consensus_v1' and 'hybrid_ctc_vlm_batch'
      - provenance.experts (layout_snr, aligner_score, vlm_blind_text, judge_verdict, consensus_tier)
      - cross-folio split word + empty-region lacuna with word.surface_id on folio 2
    """
    surf1 = {
        "surface_id": "vaticanus-vat-gr-1209-p1435",
        "folio": "p. 1435 (fol. 718r)",
        "iiif_manifest": "https://digi.vatlib.it/iiif/MSS_Vat.gr.1209/manifest.json",
        "iiif_canvas": "https://digi.vatlib.it/iiif/MSS_Vat.gr.1209/canvas/p1439",
        "iiif_image_service": "https://digi.vatlib.it/iiifimage/MSS_Vat.gr.1209/Vat.gr.1209_1439_pa_1435.jp2",
        "fallback_image_url": "pilot_1john/web_images/vaticanus_p1435.jpg",
        "image_width": 1200,
        "image_height": 1400,
        "sha256": "b" * 64,
        "copyright_note": "Copyright © Biblioteca Apostolica Vaticana. Standoff coordinates CC0-1.0.",
    }
    surf2 = {
        "surface_id": "vaticanus-vat-gr-1209-p1436",
        "folio": "p. 1436 (fol. 718v)",
        "iiif_manifest": "https://digi.vatlib.it/iiif/MSS_Vat.gr.1209/manifest.json",
        "iiif_canvas": "https://digi.vatlib.it/iiif/MSS_Vat.gr.1209/canvas/p1440",
        "iiif_image_service": "https://digi.vatlib.it/iiifimage/MSS_Vat.gr.1209/Vat.gr.1209_1440_pa_1436.jp2",
        "fallback_image_url": "pilot_1john/web_images/vaticanus_p1436.jpg",
        "image_width": 1600,
        "image_height": 1800,
        "sha256": "c" * 64,
        "copyright_note": "Copyright © Biblioteca Apostolica Vaticana. Standoff coordinates CC0-1.0.",
    }
    return {
        "schema_version": "1.1.0",
        "document_id": "spix-vaticanus-1jn-complete-test",
        "license": "CC0-1.0",
        "generated_at": "2026-12-13T20:10:00Z",
        "generator": "scripture-pixels-moe/1.1.0",
        "witness": {
            "witness_id": "codex_vaticanus",
            "name": "Codex Vaticanus",
            "shelfmark": "Biblioteca Apostolica Vaticana, Vat.gr.1209 (GA 03 / B)",
            "tradition": "NT",
            "language": "grc",
            "script": "greek_majuscule",
            "date_range": "c. 300–325 CE",
            "holding_institution": "Biblioteca Apostolica Vaticana",
            "license_note": "IIIF manifest served by Vatican Library; standoff alignments CC0-1.0.",
            "reading_direction": "ltr",
            "catalog_uri": "https://digi.vatlib.it/view/MSS_Vat.gr.1209",
        },
        "surface": surf1,
        "surfaces": [surf1, surf2],
        "batch_metrics": {
            "folios_processed": 2,
            "strips_evaluated": 12,
            "total_words": 4,
            "moe_consensus_count": 2,
            "needs_review_count": 2,
            "consensus_rate": 0.5,
            "gemini_model": "gemini-2.5-flash",
            "gemini_input_tokens": 18420,
            "gemini_output_tokens": 1950,
            "estimated_batch_cost_usd": 0.0042,
            "elapsed_seconds": 14.3,
        },
        "words": [
            {
                "id": "1jn_001",
                "sequence_index": 0,
                "surface_id": "vaticanus-vat-gr-1209-p1435",
                "verse_ref": "1JN 1:1",
                "canonical_word_ids": ["n62001001001"],
                "diplomatic_text": "Ο",
                "normalized_text": "ὃ",
                "lemma": "ὅς",
                "gloss_en": "That which",
                "strongs": "G3739",
                "morphology": "R-NSN",
                "relation": "exact",
                "scribe_hand": "original",
                "regions": [
                    {
                        "coord_space": "normalized_0_1",
                        "surface_id": "vaticanus-vat-gr-1209-p1435",
                        "polygon": [[0.10, 0.20], [0.15, 0.20], [0.15, 0.22], [0.10, 0.22]],
                        "bbox": [0.10, 0.20, 0.05, 0.02],
                        "line_index": 0,
                        "column_index": 0,
                    }
                ],
                "provenance": {
                    "method": "moe_consensus_v1",
                    "confidence": 0.99,
                    "status": "moe_consensus",
                    "flag_reason": None,
                    "reviewer": None,
                    "updated_at": "2026-12-13T20:10:00Z",
                    "experts": {
                        "layout_snr": 24.5,
                        "aligner_score": 0.97,
                        "aligner_method": "kraken_ctc_forced_align",
                        "vlm_blind_text": "Ο",
                        "vlm_edit_distance": 0,
                        "vlm_damage_flag": False,
                        "judge_verdict": None,
                        "judge_rationale": None,
                        "consensus_tier": "tier1_consensus",
                    },
                },
            },
            {
                "id": "1jn_002_cross",
                "sequence_index": 1,
                "surface_id": "vaticanus-vat-gr-1209-p1435",
                "verse_ref": "1JN 2:1",
                "canonical_word_ids": ["n62002001001"],
                "diplomatic_text": "ΤΕΚΝΙΑ",
                "normalized_text": "τεκνία",
                "lemma": "τεκνίον",
                "gloss_en": "little children",
                "strongs": "G5040",
                "morphology": "N-VPN",
                "relation": "exact",
                "scribe_hand": "original",
                "regions": [
                    {
                        "coord_space": "normalized_0_1",
                        "surface_id": "vaticanus-vat-gr-1209-p1435",
                        "polygon": [[0.75, 0.78], [0.82, 0.78], [0.82, 0.80], [0.75, 0.80]],
                        "bbox": [0.75, 0.78, 0.07, 0.02],
                        "line_index": 41,
                        "column_index": 2,
                        "part_index": 0,
                    },
                    {
                        "coord_space": "normalized_0_1",
                        "surface_id": "vaticanus-vat-gr-1209-p1436",
                        "polygon": [[0.10, 0.14], [0.16, 0.14], [0.16, 0.16], [0.10, 0.16]],
                        "bbox": [0.10, 0.14, 0.06, 0.02],
                        "line_index": 0,
                        "column_index": 0,
                        "part_index": 1,
                    },
                ],
                "provenance": {
                    "method": "moe_consensus_v1",
                    "confidence": 0.96,
                    "status": "moe_consensus",
                    "flag_reason": None,
                    "reviewer": None,
                    "updated_at": "2026-12-13T20:10:01Z",
                    "experts": {
                        "layout_snr": 21.0,
                        "aligner_score": 0.94,
                        "aligner_method": "kraken_ctc_forced_align",
                        "vlm_blind_text": "ΤΕΚΝΙΑ",
                        "vlm_edit_distance": 0,
                        "vlm_damage_flag": False,
                        "judge_verdict": "clean_match",
                        "judge_rationale": "Exact match across folio boundary from p. 1435 col. 3 to p. 1436 col. 1.",
                        "consensus_tier": "tier1_consensus",
                    },
                },
            },
            {
                "id": "1jn_003_stain",
                "sequence_index": 2,
                "surface_id": "vaticanus-vat-gr-1209-p1436",
                "verse_ref": "1JN 3:8",
                "canonical_word_ids": ["n62003008008"],
                "diplomatic_text": "Θ̄Ῡ",
                "normalized_text": "θεοῦ",
                "lemma": "θεός",
                "gloss_en": "of God",
                "strongs": "G2316",
                "morphology": "N-GSM",
                "relation": "nomen_sacrum",
                "scribe_hand": "original",
                "regions": [
                    {
                        "coord_space": "normalized_0_1",
                        "surface_id": "vaticanus-vat-gr-1209-p1436",
                        "polygon": [[0.20, 0.30], [0.25, 0.30], [0.25, 0.32], [0.20, 0.32]],
                        "bbox": [0.20, 0.30, 0.05, 0.02],
                        "line_index": 10,
                        "column_index": 1,
                    }
                ],
                "provenance": {
                    "method": "hybrid_ctc_vlm_batch",
                    "confidence": 0.72,
                    "status": "needs_review",
                    "flag_reason": "unclear_ink",
                    "reviewer": None,
                    "updated_at": "2026-12-13T20:10:02Z",
                    "experts": {
                        "layout_snr": 6.2,
                        "aligner_score": 0.71,
                        "aligner_method": "kraken_ctc_forced_align",
                        "vlm_blind_text": "ΘΥ",
                        "vlm_edit_distance": 1,
                        "vlm_damage_flag": True,
                        "judge_verdict": "stain_uncertain",
                        "judge_rationale": "Faint supralinear bar partially obscured by parchment foxing.",
                        "consensus_tier": "tier2_anomaly",
                    },
                },
            },
            {
                "id": "1jn_004_lacuna",
                "sequence_index": 3,
                "surface_id": "vaticanus-vat-gr-1209-p1436",
                "verse_ref": "1JN 5:7",
                "canonical_word_ids": [],
                "diplomatic_text": "",
                "normalized_text": "",
                "lemma": None,
                "gloss_en": None,
                "strongs": None,
                "morphology": None,
                "relation": "omission",
                "scribe_hand": "original",
                "regions": [],
                "provenance": {
                    "method": "hybrid_ctc_vlm_batch",
                    "confidence": 0.93,
                    "status": "needs_review",
                    "flag_reason": "variant_omission",
                    "reviewer": None,
                    "updated_at": "2026-12-13T20:10:03Z",
                    "experts": {
                        "layout_snr": 19.8,
                        "aligner_score": 0.65,
                        "aligner_method": "kraken_ctc_forced_align",
                        "vlm_blind_text": "",
                        "vlm_edit_distance": 0,
                        "vlm_damage_flag": False,
                        "judge_verdict": "variant_or_omission",
                        "judge_rationale": "Codex Vaticanus lacks the Comma Johanneum clause.",
                        "consensus_tier": "tier3_philological",
                    },
                },
            },
        ],
    }


class TestV110MoEAndMultiFolio(unittest.TestCase):
    def test_v110_schema_and_backward_compatibility_with_data_files(self) -> None:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertIn("surfaces", schema["properties"])
        self.assertIn("batch_metrics", schema["properties"])
        self.assertIn("ProvenanceExperts", schema["$defs"])
        self.assertIn("BatchMetrics", schema["$defs"])
        self.assertEqual(set(schema["properties"]["schema_version"]["enum"]), {"1.0.0", "1.1.0"})

        v110_doc = make_v110_multifolio_moe_fixture()
        self.assertEqual(spix.validate_spix(v110_doc), [])

        try:
            import jsonschema
        except ImportError:
            jsonschema = None

        if jsonschema is not None:
            jsonschema.validate(make_greek_nt_fixture(), schema)
            jsonschema.validate(make_hebrew_ot_fixture(), schema)
            jsonschema.validate(v110_doc, schema)

        data_dir = EXPORTERS_DIR.parent / "data"
        for fname in ("leningrad_gen_1_1_5.spix.json", "vaticanus_jhn_1_1_8.spix.json"):
            fpath = data_dir / fname
            if fpath.exists():
                doc = json.loads(fpath.read_text(encoding="utf-8"))
                self.assertEqual(spix.validate_spix(doc), [], f"validate_spix failed on {fname}")
                if jsonschema is not None:
                    jsonschema.validate(doc, schema)

    def test_v110_validation_catches_bad_moe_and_surface_refs(self) -> None:
        bad = make_v110_multifolio_moe_fixture()
        bad["schema_version"] = "2.0.0"
        bad["words"][0]["regions"][0]["surface_id"] = "nonexistent-surface"
        bad["words"][2]["provenance"]["experts"]["consensus_tier"] = "tier99_bogus"
        bad["words"][2]["provenance"]["experts"]["judge_verdict"] = "made_up_verdict"
        bad["words"][2]["provenance"]["experts"]["layout_snr"] = 150.0
        bad["batch_metrics"]["consensus_rate"] = 1.5

        errs = spix.validate_spix(bad)
        joined = "\n".join(errs)
        self.assertIn("root.schema_version", joined)
        self.assertIn("unknown surface_id 'nonexistent-surface'", joined)
        self.assertIn("consensus_tier", joined)
        self.assertIn("judge_verdict", joined)
        self.assertIn("layout_snr", joined)
        self.assertIn("consensus_rate", joined)

    def test_v110_multifolio_exports_and_canvas_resolution(self) -> None:
        doc = make_v110_multifolio_moe_fixture()
        c1 = doc["surfaces"][0]["iiif_canvas"]
        c2 = doc["surfaces"][1]["iiif_canvas"]

        # 1. W3C Web Annotation resolves each region to its exact IIIF Canvas & pixel dimensions
        w3c = spix.export_w3c_web_annotation(doc)
        self.assertEqual(len(w3c["items"]), 4)
        self.assertEqual(w3c["items"][0]["target"]["source"], c1)
        # Cross-folio split word targets c1 for part 0 (1200x1400) and c2 for part 1 (1600x1800)
        cross_targets = w3c["items"][1]["target"]
        self.assertIsInstance(cross_targets, list)
        self.assertEqual(cross_targets[0]["source"], c1)
        self.assertIn('viewBox="0 0 1200 1400"', cross_targets[0]["selector"][1]["value"])
        self.assertEqual(cross_targets[1]["source"], c2)
        self.assertIn('viewBox="0 0 1600 1800"', cross_targets[1]["selector"][1]["value"])
        # Empty-region lacuna/omission resolves via word.surface_id to c2
        self.assertEqual(w3c["items"][3]["target"], {"type": "SpecificResource", "source": c2})
        # Describing metadata includes status, consensus_tier, and experts
        desc2 = json.loads(
            [b for b in w3c["items"][2]["body"] if b.get("purpose") == "describing"][0]["value"]
        )
        self.assertEqual(desc2["status"], "needs_review")
        self.assertEqual(desc2["consensus_tier"], "tier2_anomaly")
        self.assertEqual(desc2["provenance"]["experts"]["judge_verdict"], "stain_uncertain")

        # 2. Scripture Burrito preserves MoE fields, multi-surface metadata, and batch_metrics
        burrito = spix.export_scripture_burrito(doc)
        self.assertEqual(burrito["spix_schema_version"], "1.1.0")
        self.assertEqual(len(burrito["meta"]["documents"]["target"]["surfaces"]), 2)
        self.assertEqual(burrito["meta"]["batch_metrics"]["folios_processed"], 2)
        self.assertEqual(burrito["records"][0]["meta"]["status"], "moe_consensus")
        self.assertEqual(burrito["records"][0]["meta"]["consensus_tier"], "tier1_consensus")
        self.assertEqual(burrito["records"][2]["meta"]["status"], "needs_review")
        self.assertEqual(burrito["records"][2]["meta"]["experts"]["judge_verdict"], "stain_uncertain")
        self.assertEqual(burrito["records"][3]["target"][0]["surface_id"], doc["surfaces"][1]["surface_id"])

        # 3. TEI P5 XML emits multi-surface <surface> blocks, <pb>, @ana tiers, and <standOff> moe-experts
        tei = spix.export_tei_xml(doc)
        root = ET.fromstring(tei)
        surfaces = root.findall(f"{{{TEI_NS}}}facsimile/{{{TEI_NS}}}surface")
        self.assertEqual(len(surfaces), 2)
        self.assertEqual(surfaces[0].attrib[f"{{{XML_NS}}}id"], "vaticanus-vat-gr-1209-p1435")
        self.assertEqual(surfaces[0].attrib["lrx"], "1200")
        self.assertEqual(surfaces[1].attrib[f"{{{XML_NS}}}id"], "vaticanus-vat-gr-1209-p1436")
        self.assertEqual(surfaces[1].attrib["lrx"], "1600")
        self.assertEqual(len(surfaces[0].findall(f"{{{TEI_NS}}}zone")), 2)
        self.assertEqual(len(surfaces[1].findall(f"{{{TEI_NS}}}zone")), 2)

        # Verify all @facs resolve across both <surface> blocks
        all_zones = {
            z.attrib[f"{{{XML_NS}}}id"]
            for z in root.findall(f".//{{{TEI_NS}}}facsimile/{{{TEI_NS}}}surface/{{{TEI_NS}}}zone")
        }
        words = {
            w.attrib[f"{{{XML_NS}}}id"]: w
            for w in root.findall(f".//{{{TEI_NS}}}text/{{{TEI_NS}}}body/{{{TEI_NS}}}ab/{{{TEI_NS}}}w")
        }
        for wid, w_el in words.items():
            if "facs" in w_el.attrib:
                for ptr in w_el.attrib["facs"].split():
                    self.assertIn(ptr.lstrip("#"), all_zones, f"dangling @facs {ptr} on {wid}")

        self.assertIn("#status-moe_consensus", words["w_1jn_001"].attrib["ana"])
        self.assertIn("#tier-tier1_consensus", words["w_1jn_001"].attrib["ana"])
        self.assertIn("#status-needs_review", words["w_1jn_003_stain"].attrib["ana"])
        self.assertIn("#tier-tier2_anomaly", words["w_1jn_003_stain"].attrib["ana"])
        self.assertIn("#verdict-stain_uncertain", words["w_1jn_003_stain"].attrib["ana"])

        pbs = root.findall(f".//{{{TEI_NS}}}text/{{{TEI_NS}}}body//{{{TEI_NS}}}pb")
        self.assertGreaterEqual(len(pbs), 2)
        moe_notes = root.findall(
            f"{{{TEI_NS}}}standOff/{{{TEI_NS}}}listAnnotation[@type='moe-experts']/{{{TEI_NS}}}note"
        )
        self.assertEqual(len(moe_notes), 4)
        for note in moe_notes:
            self.assertIn(note.attrib["target"].lstrip("#"), words)

    def test_v110_and_real_data_python_js_parity(self) -> None:
        node_script = r"""
import { pathToFileURL } from "node:url";
const mod = await import(pathToFileURL(process.argv[1]).href);
const chunks = [];
for await (const c of process.stdin) chunks.push(c);
const doc = JSON.parse(Buffer.concat(chunks).toString("utf8"));
const result = {
  errors: mod.validateSpix(doc),
  w3c: mod.exportW3CWebAnnotation(doc),
  burrito: mod.exportScriptureBurrito(doc),
  tei: mod.exportTeiXml(doc),
};
process.stdout.write(JSON.stringify(result));
"""
        fixtures = [("v110_1john_moe", make_v110_multifolio_moe_fixture())]
        data_dir = EXPORTERS_DIR.parent / "data"
        for fname in ("leningrad_gen_1_1_5.spix.json", "vaticanus_jhn_1_1_8.spix.json"):
            fpath = data_dir / fname
            if fpath.exists():
                fixtures.append((fname, json.loads(fpath.read_text(encoding="utf-8"))))

        for label, doc in fixtures:
            proc = subprocess.run(
                ["node", "--input-type=module", "-e", node_script, str(BROWSER_EXPORTERS_PATH)],
                input=json.dumps(doc, ensure_ascii=False),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"Node failed on {label}: {proc.stderr}")
            js_res = json.loads(proc.stdout)

            def _normalize_w3c(page: dict) -> dict:
                cloned = copy.deepcopy(page)
                for item in cloned["items"]:
                    for body in item["body"]:
                        if body.get("format") == "application/json" and isinstance(body.get("value"), str):
                            body["value"] = json.loads(body["value"])
                return cloned

            self.assertEqual(js_res["errors"], [], f"JS validation failed on {label}: {js_res['errors']}")
            self.assertEqual(
                _normalize_w3c(js_res["w3c"]),
                _normalize_w3c(spix.export_w3c_web_annotation(doc)),
                f"W3C parity mismatch on {label}",
            )
            self.assertEqual(
                js_res["burrito"], spix.export_scripture_burrito(doc), f"Burrito parity mismatch on {label}"
            )
            self.assertEqual(js_res["tei"], spix.export_tei_xml(doc), f"TEI parity mismatch on {label}")


if __name__ == "__main__":
    unittest.main()
