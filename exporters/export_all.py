#!/usr/bin/env python3
"""
Scripture Pixels Multi-Standard Exporter (Python 3 stdlib-only).

Validates a `.spix.json` (Scripture Pixels Alignment Document) and exports it to:
  1. W3C Web Annotation Data Model (JSON-LD) targeting IIIF Canvases (.w3c.jsonld)
  2. Scripture Burrito / Clear-Bible Alignments compatible JSON (.burrito.json)
  3. TEI P5 XML (<TEI> with <facsimile><surface><zone/></surface></facsimile> + @facs) (.tei.xml)

CLI Usage:
  python3 exporters/export_all.py path/to/doc.spix.json --out-dir ./exports
  python3 exporters/export_all.py path/to/doc.spix.json --format tei --stdout
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

VALID_SCHEMA_VERSIONS = {"1.0.0", "1.1.0"}
ID_RE = re.compile(r"^[A-Za-z0-9._:-]+$")
LANG_RE = re.compile(r"^[a-z]{3}$")
SCRIPT_RE = re.compile(r"^[a-z0-9_]+$")
SHA256_RE = re.compile(r"^[a-fA-F0-9]{64}$")
MACULA_ID_RE = re.compile(r"^[on][0-9]{11,13}$")
ISO_DATETIME_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)

VALID_TRADITIONS = {"OT", "NT"}
VALID_DIRECTIONS = {"ltr", "rtl"}
VALID_RELATIONS = {
    "exact",
    "variant",
    "orthographic",
    "nomen_sacrum",
    "ketiv_qere",
    "addition",
    "omission",
    "lacuna",
}
VALID_SCRIBE_HANDS = {
    "original",
    "corrector_1",
    "corrector_2",
    "marginalia",
    "unknown",
}
VALID_METHODS = {
    "kraken_ctc_forced_align",
    "projection_forced_align",
    "moe_consensus_v1",
    "hybrid_ctc_vlm_batch",
    "human_verified",
    "manual",
}
VALID_STATUSES = {
    "auto_aligned",
    "moe_consensus",
    "needs_review",
    "human_verified",
    "flagged_unmatchable",
    "approximate",
}
VALID_FLAG_REASONS = {
    "lacuna",
    "damage",
    "variant_omission",
    "unclear_ink",
    "other",
    None,
}
VALID_JUDGE_VERDICTS = {
    "clean_match",
    "boundary_shift",
    "orthographic",
    "nomen_sacrum",
    "variant_or_omission",
    "stain_uncertain",
    "marginalia_insertion",
    None,
}
VALID_CONSENSUS_TIERS = {
    "tier1_consensus",
    "tier2_anomaly",
    "tier3_philological",
}

LICENSE_URI_MAP = {
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC-BY-SA-4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
}

TOP_LEVEL_KEYS = {
    "schema_version",
    "document_id",
    "license",
    "generated_at",
    "generator",
    "witness",
    "surface",
    "surfaces",
    "batch_metrics",
    "words",
}
WITNESS_KEYS = {
    "witness_id",
    "name",
    "shelfmark",
    "tradition",
    "language",
    "script",
    "date_range",
    "holding_institution",
    "license_note",
    "reading_direction",
    "catalog_uri",
}
SURFACE_KEYS = {
    "surface_id",
    "folio",
    "iiif_manifest",
    "iiif_canvas",
    "iiif_image_service",
    "fallback_image_url",
    "image_width",
    "image_height",
    "sha256",
    "copyright_note",
    "lines",
    "columns",
}
WORD_KEYS = {
    "id",
    "sequence_index",
    "surface_id",
    "verse_ref",
    "canonical_word_ids",
    "diplomatic_text",
    "normalized_text",
    "lemma",
    "gloss_en",
    "strongs",
    "morphology",
    "relation",
    "scribe_hand",
    "regions",
    "provenance",
    "notes",
    "textual_criticism",
}
REGION_KEYS = {
    "coord_space",
    "polygon",
    "bbox",
    "line_index",
    "column_index",
    "part_index",
    "surface_id",
}
PROVENANCE_KEYS = {
    "method",
    "confidence",
    "status",
    "flag_reason",
    "reviewer",
    "updated_at",
    "notes",
    "experts",
}
EXPERTS_KEYS = {
    "layout_snr",
    "aligner_score",
    "aligner_method",
    "vlm_blind_text",
    "vlm_edit_distance",
    "vlm_damage_flag",
    "judge_verdict",
    "judge_rationale",
    "consensus_tier",
    "paleography_resolution",
}
BATCH_METRICS_KEYS = {
    "folios_processed",
    "strips_evaluated",
    "total_words",
    "moe_consensus_count",
    "needs_review_count",
    "consensus_rate",
    "total_verses",
    "recognized_verses",
    "verse_recognition_rate",
    "gemini_model",
    "gemini_input_tokens",
    "gemini_output_tokens",
    "estimated_batch_cost_usd",
    "elapsed_seconds",
}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_bool(value: Any) -> bool:
    return isinstance(value, bool)


def _is_unit_float(value: Any) -> bool:
    return _is_num(value) and 0.0 <= float(value) <= 1.0


def _check_extra_keys(obj: dict[str, Any], allowed: set[str], path: str, errors: list[str]) -> None:
    for key in obj:
        if key not in allowed and not key.startswith("x_"):
            errors.append(f"{path}: unexpected property '{key}' (custom fields must start with 'x_')")


def _validate_surface(surface: Any, path: str, errors: list[str]) -> str | None:
    if not isinstance(surface, dict):
        errors.append(f"{path}: must be an object")
        return None
    _check_extra_keys(surface, SURFACE_KEYS, path, errors)
    for req in (
        "surface_id",
        "folio",
        "iiif_manifest",
        "iiif_canvas",
        "iiif_image_service",
        "fallback_image_url",
        "image_width",
        "image_height",
        "sha256",
        "copyright_note",
    ):
        if req not in surface:
            errors.append(f"{path}: missing required property '{req}'")
    sid = surface.get("surface_id")
    valid_sid: str | None = None
    if not isinstance(sid, str) or not ID_RE.match(sid):
        errors.append(f"{path}.surface_id: must match '^[A-Za-z0-9._:-]+$'")
    else:
        valid_sid = sid
    for sfield in ("folio", "copyright_note"):
        val = surface.get(sfield)
        if not isinstance(val, str) or not val:
            errors.append(f"{path}.{sfield}: must be a non-empty string")
    for nfield in ("iiif_manifest", "iiif_canvas", "iiif_image_service", "fallback_image_url"):
        val = surface.get(nfield)
        if val is not None and (not isinstance(val, str) or not val):
            errors.append(f"{path}.{nfield}: must be a non-empty string or null")
    for df in ("image_width", "image_height"):
        val = surface.get(df)
        if not _is_int(val) or val < 1:
            errors.append(f"{path}.{df}: must be an integer >= 1")
    sha = surface.get("sha256")
    if sha is not None and (not isinstance(sha, str) or not SHA256_RE.match(sha)):
        errors.append(f"{path}.sha256: must be a 64-char hex string or null")
    return valid_sid


def validate_spix(doc: Any) -> list[str]:
    """
    Validate a Scripture Pixels (.spix.json) document against spec/schema.json v1.0.0 / v1.1.0 rules.
    Returns a list of human-readable error strings (empty list means valid).
    """
    errors: list[str] = []
    if not isinstance(doc, dict):
        return ["root: document must be a JSON object"]

    _check_extra_keys(doc, TOP_LEVEL_KEYS, "root", errors)

    for req in ("schema_version", "document_id", "license", "witness", "surface", "words"):
        if req not in doc:
            errors.append(f"root: missing required property '{req}'")

    sv = doc.get("schema_version")
    if not isinstance(sv, str) or sv not in VALID_SCHEMA_VERSIONS:
        errors.append("root.schema_version: must be '1.0.0' or '1.1.0'")

    doc_id = doc.get("document_id")
    if not isinstance(doc_id, str) or not doc_id or not ID_RE.match(doc_id):
        errors.append("root.document_id: must be a non-empty identifier matching '^[A-Za-z0-9._:-]+$'")

    lic = doc.get("license")
    if not isinstance(lic, str) or not lic:
        errors.append("root.license: must be a non-empty string")

    gen_at = doc.get("generated_at")
    if gen_at is not None and (not isinstance(gen_at, str) or not ISO_DATETIME_RE.match(gen_at)):
        errors.append("root.generated_at: must be an ISO-8601 date-time string or null")

    # Witness
    witness = doc.get("witness")
    if not isinstance(witness, dict):
        errors.append("witness: must be an object")
    else:
        _check_extra_keys(witness, WITNESS_KEYS, "witness", errors)
        for req in (
            "witness_id",
            "name",
            "shelfmark",
            "tradition",
            "language",
            "script",
            "date_range",
            "holding_institution",
            "license_note",
        ):
            if req not in witness:
                errors.append(f"witness: missing required property '{req}'")
        wid = witness.get("witness_id")
        if not isinstance(wid, str) or not ID_RE.match(wid):
            errors.append("witness.witness_id: must match '^[A-Za-z0-9._:-]+$'")
        for sfield in ("name", "shelfmark", "date_range", "holding_institution", "license_note"):
            val = witness.get(sfield)
            if not isinstance(val, str) or not val:
                errors.append(f"witness.{sfield}: must be a non-empty string")
        if witness.get("tradition") not in VALID_TRADITIONS:
            errors.append(f"witness.tradition: must be one of {sorted(VALID_TRADITIONS)}")
        lang = witness.get("language")
        if not isinstance(lang, str) or not LANG_RE.match(lang):
            errors.append("witness.language: must be a 3-letter lowercase ISO 639-3 code (e.g. 'hbo', 'grc')")
        script = witness.get("script")
        if not isinstance(script, str) or not SCRIPT_RE.match(script):
            errors.append("witness.script: must match '^[a-z0-9_]+$'")
        rdir = witness.get("reading_direction")
        if rdir is not None and rdir not in VALID_DIRECTIONS:
            errors.append("witness.reading_direction: must be 'ltr' or 'rtl'")

    # Primary surface & optional multi-folio surfaces[]
    known_surface_ids: set[str] = set()
    primary_sid = _validate_surface(doc.get("surface"), "surface", errors)
    if primary_sid:
        known_surface_ids.add(primary_sid)

    if "surfaces" in doc:
        surfaces = doc.get("surfaces")
        if not isinstance(surfaces, list) or len(surfaces) < 1:
            errors.append("surfaces: must be a non-empty array of surface objects")
        else:
            seen_sids: set[str] = set()
            for s_idx, surf in enumerate(surfaces):
                s_sid = _validate_surface(surf, f"surfaces[{s_idx}]", errors)
                if s_sid:
                    if s_sid in seen_sids:
                        errors.append(f"surfaces[{s_idx}].surface_id: duplicate surface_id '{s_sid}'")
                    seen_sids.add(s_sid)
                    known_surface_ids.add(s_sid)

    # Optional batch_metrics
    if "batch_metrics" in doc:
        bm = doc.get("batch_metrics")
        if not isinstance(bm, dict):
            errors.append("batch_metrics: must be an object")
        else:
            _check_extra_keys(bm, BATCH_METRICS_KEYS, "batch_metrics", errors)
            for int_field in (
                "folios_processed",
                "strips_evaluated",
                "total_words",
                "moe_consensus_count",
                "needs_review_count",
                "gemini_input_tokens",
                "gemini_output_tokens",
            ):
                if int_field in bm and (not _is_int(bm[int_field]) or bm[int_field] < 0):
                    errors.append(f"batch_metrics.{int_field}: must be an integer >= 0")
            if "consensus_rate" in bm and not _is_unit_float(bm["consensus_rate"]):
                errors.append("batch_metrics.consensus_rate: must be a number in [0, 1]")
            if "gemini_model" in bm and bm["gemini_model"] is not None and not isinstance(bm["gemini_model"], str):
                errors.append("batch_metrics.gemini_model: must be a string or null")
            for num_field in ("estimated_batch_cost_usd", "elapsed_seconds"):
                if num_field in bm and (not _is_num(bm[num_field]) or float(bm[num_field]) < 0.0):
                    errors.append(f"batch_metrics.{num_field}: must be a number >= 0")

    # Words
    words = doc.get("words")
    if not isinstance(words, list):
        errors.append("words: must be an array")
    else:
        seen_ids: set[str] = set()
        for idx, word in enumerate(words):
            wpath = f"words[{idx}]"
            if not isinstance(word, dict):
                errors.append(f"{wpath}: must be an object")
                continue
            _check_extra_keys(word, WORD_KEYS, wpath, errors)
            for req in (
                "id",
                "verse_ref",
                "canonical_word_ids",
                "diplomatic_text",
                "normalized_text",
                "relation",
                "scribe_hand",
                "regions",
                "provenance",
            ):
                if req not in word:
                    errors.append(f"{wpath}: missing required property '{req}'")

            wid = word.get("id")
            if not isinstance(wid, str) or not ID_RE.match(wid):
                errors.append(f"{wpath}.id: must match '^[A-Za-z0-9._:-]+$'")
            elif wid in seen_ids:
                errors.append(f"{wpath}.id: duplicate word id '{wid}'")
            else:
                seen_ids.add(wid)

            if "surface_id" in word:
                wsid = word.get("surface_id")
                if not isinstance(wsid, str) or not ID_RE.match(wsid):
                    errors.append(f"{wpath}.surface_id: must match '^[A-Za-z0-9._:-]+$'")
                elif known_surface_ids and wsid not in known_surface_ids:
                    errors.append(f"{wpath}.surface_id: unknown surface_id '{wsid}'")

            vref = word.get("verse_ref")
            if not isinstance(vref, str) or not vref:
                errors.append(f"{wpath}.verse_ref: must be a non-empty string")

            cids = word.get("canonical_word_ids")
            if not isinstance(cids, list):
                errors.append(f"{wpath}.canonical_word_ids: must be an array")
            else:
                for c_idx, cid in enumerate(cids):
                    if not isinstance(cid, str) or not MACULA_ID_RE.match(cid):
                        errors.append(
                            f"{wpath}.canonical_word_ids[{c_idx}]: invalid MACULA BCVWW id '{cid}' "
                            "(expected '^[on][0-9]{11,13}$')"
                        )

            for sfield in ("diplomatic_text", "normalized_text"):
                if not isinstance(word.get(sfield), str):
                    errors.append(f"{wpath}.{sfield}: must be a string")

            for opt_str in ("lemma", "gloss_en", "strongs", "morphology", "notes"):
                val = word.get(opt_str)
                if val is not None and not isinstance(val, str):
                    errors.append(f"{wpath}.{opt_str}: must be a string or null")

            if word.get("relation") not in VALID_RELATIONS:
                errors.append(f"{wpath}.relation: invalid value '{word.get('relation')}'")
            if word.get("scribe_hand") not in VALID_SCRIBE_HANDS:
                errors.append(f"{wpath}.scribe_hand: invalid value '{word.get('scribe_hand')}'")

            # Regions
            regions = word.get("regions")
            if not isinstance(regions, list):
                errors.append(f"{wpath}.regions: must be an array")
            else:
                for r_idx, reg in enumerate(regions):
                    rpath = f"{wpath}.regions[{r_idx}]"
                    if not isinstance(reg, dict):
                        errors.append(f"{rpath}: must be an object")
                        continue
                    _check_extra_keys(reg, REGION_KEYS, rpath, errors)
                    if reg.get("coord_space") != "normalized_0_1":
                        errors.append(f"{rpath}.coord_space: must be 'normalized_0_1'")
                    poly = reg.get("polygon")
                    if not isinstance(poly, list) or len(poly) < 3:
                        errors.append(f"{rpath}.polygon: must be an array of at least 3 [x, y] points")
                    else:
                        for p_idx, pt in enumerate(poly):
                            if (
                                not isinstance(pt, list)
                                or len(pt) != 2
                                or not _is_unit_float(pt[0])
                                or not _is_unit_float(pt[1])
                            ):
                                errors.append(f"{rpath}.polygon[{p_idx}]: must be [x, y] with values in [0, 1]")
                    bbox = reg.get("bbox")
                    if (
                        not isinstance(bbox, list)
                        or len(bbox) != 4
                        or not all(_is_unit_float(v) for v in bbox)
                    ):
                        errors.append(f"{rpath}.bbox: must be [x, y, w, h] with values in [0, 1]")
                    else:
                        if float(bbox[0]) + float(bbox[2]) > 1.0001 or float(bbox[1]) + float(bbox[3]) > 1.0001:
                            errors.append(f"{rpath}.bbox: x+w and y+h must not exceed 1.0")
                    for ifield in ("line_index", "column_index"):
                        val = reg.get(ifield)
                        if not _is_int(val) or val < 0:
                            errors.append(f"{rpath}.{ifield}: must be an integer >= 0")
                    if "part_index" in reg and (not _is_int(reg["part_index"]) or reg["part_index"] < 0):
                        errors.append(f"{rpath}.part_index: must be an integer >= 0")
                    if "surface_id" in reg:
                        rsid = reg.get("surface_id")
                        if not isinstance(rsid, str) or not ID_RE.match(rsid):
                            errors.append(f"{rpath}.surface_id: must match '^[A-Za-z0-9._:-]+$'")
                        elif known_surface_ids and rsid not in known_surface_ids:
                            errors.append(f"{rpath}.surface_id: unknown surface_id '{rsid}'")

            # Provenance
            prov = word.get("provenance")
            if not isinstance(prov, dict):
                errors.append(f"{wpath}.provenance: must be an object")
            else:
                _check_extra_keys(prov, PROVENANCE_KEYS, f"{wpath}.provenance", errors)
                if prov.get("method") not in VALID_METHODS:
                    errors.append(f"{wpath}.provenance.method: invalid value '{prov.get('method')}'")
                if not _is_unit_float(prov.get("confidence")):
                    errors.append(f"{wpath}.provenance.confidence: must be a number in [0, 1]")
                if prov.get("status") not in VALID_STATUSES:
                    errors.append(f"{wpath}.provenance.status: invalid value '{prov.get('status')}'")
                if prov.get("flag_reason") not in VALID_FLAG_REASONS:
                    errors.append(f"{wpath}.provenance.flag_reason: invalid value '{prov.get('flag_reason')}'")
                rev = prov.get("reviewer")
                if rev is not None and not isinstance(rev, str):
                    errors.append(f"{wpath}.provenance.reviewer: must be a string or null")
                upd = prov.get("updated_at")
                if not isinstance(upd, str) or not ISO_DATETIME_RE.match(upd):
                    errors.append(f"{wpath}.provenance.updated_at: must be an ISO-8601 date-time string")
                if "notes" in prov and prov["notes"] is not None and not isinstance(prov["notes"], str):
                    errors.append(f"{wpath}.provenance.notes: must be a string or null")
                if "experts" in prov:
                    exp = prov.get("experts")
                    epath = f"{wpath}.provenance.experts"
                    if not isinstance(exp, dict):
                        errors.append(f"{epath}: must be an object")
                    else:
                        _check_extra_keys(exp, EXPERTS_KEYS, epath, errors)
                        if "layout_snr" in exp and (
                            not _is_num(exp["layout_snr"]) or not (0.0 <= float(exp["layout_snr"]) <= 100.0)
                        ):
                            errors.append(f"{epath}.layout_snr: must be a number in [0, 100]")
                        if "aligner_score" in exp and not _is_unit_float(exp["aligner_score"]):
                            errors.append(f"{epath}.aligner_score: must be a number in [0, 1]")
                        if "aligner_method" in exp and (
                            not isinstance(exp["aligner_method"], str) or not exp["aligner_method"]
                        ):
                            errors.append(f"{epath}.aligner_method: must be a non-empty string")
                        if (
                            "vlm_blind_text" in exp
                            and exp["vlm_blind_text"] is not None
                            and not isinstance(exp["vlm_blind_text"], str)
                        ):
                            errors.append(f"{epath}.vlm_blind_text: must be a string or null")
                        if "vlm_edit_distance" in exp and exp["vlm_edit_distance"] is not None and (
                            not _is_int(exp["vlm_edit_distance"]) or exp["vlm_edit_distance"] < 0
                        ):
                            errors.append(f"{epath}.vlm_edit_distance: must be an integer >= 0 or null")
                        if "vlm_damage_flag" in exp and not _is_bool(exp["vlm_damage_flag"]):
                            errors.append(f"{epath}.vlm_damage_flag: must be a boolean")
                        if "judge_verdict" in exp and exp["judge_verdict"] not in VALID_JUDGE_VERDICTS:
                            errors.append(f"{epath}.judge_verdict: invalid value '{exp['judge_verdict']}'")
                        if (
                            "judge_rationale" in exp
                            and exp["judge_rationale"] is not None
                            and not isinstance(exp["judge_rationale"], str)
                        ):
                            errors.append(f"{epath}.judge_rationale: must be a string or null")
                        if "consensus_tier" in exp and exp["consensus_tier"] not in VALID_CONSENSUS_TIERS:
                            errors.append(f"{epath}.consensus_tier: invalid value '{exp['consensus_tier']}'")

    return errors


def _fmt_num(val: float, decimals: int = 2) -> str:
    text = f"{val:.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _safe_xml_id(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", raw)
    if not cleaned or not re.match(r"^[A-Za-z_]", cleaned):
        cleaned = f"w_{cleaned}"
    return cleaned


def _xml_attr(val: str) -> str:
    return xml_escape(val, {'"': "&quot;", "'": "&apos;"})


def _resolve_canvas_source(surface: dict[str, Any]) -> str:
    return (
        surface.get("iiif_canvas")
        or surface.get("fallback_image_url")
        or f"urn:spix:surface:{surface['surface_id']}"
    )


def _get_surfaces_context(
    doc: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, dict[str, Any]]]:
    primary_surface = doc["surface"]
    raw_surfaces = doc.get("surfaces")
    if isinstance(raw_surfaces, list) and len(raw_surfaces) > 0:
        surfaces_list = list(raw_surfaces)
        if not any(s.get("surface_id") == primary_surface["surface_id"] for s in surfaces_list):
            surfaces_list.insert(0, primary_surface)
    else:
        surfaces_list = [primary_surface]
    surface_map = {s["surface_id"]: s for s in surfaces_list}
    surface_map.setdefault(primary_surface["surface_id"], primary_surface)
    return primary_surface, surfaces_list, surface_map


def _resolve_word_surface_id(word: dict[str, Any], primary_surface: dict[str, Any]) -> str:
    if word.get("surface_id"):
        return str(word["surface_id"])
    regions = word.get("regions") or []
    if regions and isinstance(regions[0], dict) and regions[0].get("surface_id"):
        return str(regions[0]["surface_id"])
    return str(primary_surface["surface_id"])


def _resolve_region_surface_id(
    reg: dict[str, Any], word: dict[str, Any], primary_surface: dict[str, Any]
) -> str:
    return str(reg.get("surface_id") or word.get("surface_id") or primary_surface["surface_id"])


def _build_region_target(
    region: dict[str, Any], canvas_source: str, width: int, height: int
) -> dict[str, Any]:
    x, y, w, h = region["bbox"]
    pct_val = (
        f"xywh=percent:"
        f"{_fmt_num(x * 100.0, 4)},"
        f"{_fmt_num(y * 100.0, 4)},"
        f"{_fmt_num(w * 100.0, 4)},"
        f"{_fmt_num(h * 100.0, 4)}"
    )
    svg_points = " ".join(
        f"{_fmt_num(pt[0] * width, 2)},{_fmt_num(pt[1] * height, 2)}"
        for pt in region["polygon"]
    )
    svg_value = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
        f'<polygon points="{svg_points}"/></svg>'
    )
    return {
        "type": "SpecificResource",
        "source": canvas_source,
        "selector": [
            {
                "type": "FragmentSelector",
                "conformsTo": "http://www.w3.org/TR/media-frags/",
                "value": pct_val,
            },
            {
                "type": "SvgSelector",
                "value": svg_value,
            },
        ],
    }


def export_w3c_web_annotation(
    doc: dict[str, Any], base_uri: str = "https://scripturepixels.org"
) -> dict[str, Any]:
    """Export a `.spix.json` document to W3C Web Annotation Data Model (JSON-LD) for IIIF Canvases."""
    base = base_uri.rstrip("/")
    witness = doc["witness"]
    primary_surface, surfaces_list, surface_map = _get_surfaces_context(doc)
    doc_id = doc["document_id"]

    items: list[dict[str, Any]] = []
    for word in doc["words"]:
        prov = word["provenance"]
        experts = prov.get("experts") if isinstance(prov.get("experts"), dict) else None
        bodies: list[dict[str, Any]] = [
            {
                "type": "TextualBody",
                "purpose": "transcribing",
                "format": "text/plain",
                "language": witness["language"],
                "value": word["diplomatic_text"],
            }
        ]
        if word.get("gloss_en"):
            bodies.append(
                {
                    "type": "TextualBody",
                    "purpose": "commenting",
                    "format": "text/plain",
                    "language": "en",
                    "value": word["gloss_en"],
                }
            )
        for cid in word["canonical_word_ids"]:
            bodies.append(
                {
                    "type": "SpecificResource",
                    "purpose": "identifying",
                    "source": f"urn:macula:word:{cid}",
                }
            )
        structured_meta: dict[str, Any] = {
            "id": word["id"],
            "verse_ref": word["verse_ref"],
            "canonical_word_ids": word["canonical_word_ids"],
            "normalized_text": word["normalized_text"],
            "lemma": word.get("lemma"),
            "gloss_en": word.get("gloss_en"),
            "strongs": word.get("strongs"),
            "morphology": word.get("morphology"),
            "relation": word["relation"],
            "scribe_hand": word["scribe_hand"],
            "status": prov["status"],
            "consensus_tier": experts.get("consensus_tier") if experts else None,
            "provenance": prov,
            "notes": word.get("notes"),
        }
        if len(surfaces_list) > 1 or word.get("surface_id"):
            structured_meta["surface_id"] = _resolve_word_surface_id(word, primary_surface)
        bodies.append(
            {
                "type": "TextualBody",
                "purpose": "describing",
                "format": "application/json",
                "value": json.dumps(structured_meta, ensure_ascii=False, separators=(",", ":")),
            }
        )

        regions = word["regions"]
        if len(regions) == 0:
            wsurf = surface_map.get(
                _resolve_word_surface_id(word, primary_surface), primary_surface
            )
            target: Any = {"type": "SpecificResource", "source": _resolve_canvas_source(wsurf)}
        elif len(regions) == 1:
            reg = regions[0]
            rsurf = surface_map.get(
                _resolve_region_surface_id(reg, word, primary_surface), primary_surface
            )
            target = _build_region_target(
                reg,
                _resolve_canvas_source(rsurf),
                int(rsurf["image_width"]),
                int(rsurf["image_height"]),
            )
        else:
            target = []
            for reg in regions:
                rsurf = surface_map.get(
                    _resolve_region_surface_id(reg, word, primary_surface), primary_surface
                )
                target.append(
                    _build_region_target(
                        reg,
                        _resolve_canvas_source(rsurf),
                        int(rsurf["image_width"]),
                        int(rsurf["image_height"]),
                    )
                )

        anno: dict[str, Any] = {
            "id": f"{base}/annotations/{doc_id}/word/{word['id']}",
            "type": "Annotation",
            "motivation": "supplementing",
            "modified": prov["updated_at"],
            "generator": {
                "type": "Software",
                "name": f"Scripture Pixels ({prov['method']})",
            },
            "body": bodies,
            "target": target,
        }
        if prov.get("reviewer"):
            anno["creator"] = prov["reviewer"]
        items.append(anno)

    if len(surfaces_list) == 1:
        label_text = f"{witness['name']} — {primary_surface['folio']} ({doc_id})"
    else:
        label_text = (
            f"{witness['name']} — {surfaces_list[0]['folio']} – {surfaces_list[-1]['folio']} "
            f"({len(surfaces_list)} folios) ({doc_id})"
        )

    page: dict[str, Any] = {
        "@context": [
            "http://iiif.io/api/presentation/3/context.json",
            "http://www.w3.org/ns/anno.jsonld",
        ],
        "id": f"{base}/annotations/{doc_id}.w3c.jsonld",
        "type": "AnnotationPage",
        "label": {"en": [label_text]},
        "rights": LICENSE_URI_MAP.get(doc["license"], doc["license"]),
        "items": items,
    }
    if primary_surface.get("iiif_manifest"):
        page["partOf"] = {"id": primary_surface["iiif_manifest"], "type": "Manifest"}
    return page


def export_scripture_burrito(doc: dict[str, Any]) -> dict[str, Any]:
    """Export a `.spix.json` document to Scripture Burrito / Clear-Bible Alignments compatible JSON."""
    witness = doc["witness"]
    primary_surface, surfaces_list, _ = _get_surfaces_context(doc)
    source_id = "MACULA-OT" if witness["tradition"] == "OT" else "MACULA-NT"

    records: list[dict[str, Any]] = []
    canonical_index: dict[str, list[str]] = {}

    for word in doc["words"]:
        prov = word["provenance"]
        experts = prov.get("experts") if isinstance(prov.get("experts"), dict) else None
        for cid in word["canonical_word_ids"]:
            canonical_index.setdefault(cid, []).append(word["id"])

        rec_meta: dict[str, Any] = {
            "id": word["id"],
            "verse_ref": word["verse_ref"],
            "origin": prov["method"],
            "status": prov["status"],
            "confidence": prov["confidence"],
            "relation": word["relation"],
            "scribe_hand": word["scribe_hand"],
            "flag_reason": prov.get("flag_reason"),
            "reviewer": prov.get("reviewer"),
            "updated_at": prov["updated_at"],
        }
        if experts is not None:
            rec_meta["consensus_tier"] = experts.get("consensus_tier")
            rec_meta["experts"] = experts

        target_entry: dict[str, Any] = {
            "token_id": word["id"],
            "diplomatic_text": word["diplomatic_text"],
            "normalized_text": word["normalized_text"],
            "lemma": word.get("lemma"),
            "gloss_en": word.get("gloss_en"),
            "strongs": word.get("strongs"),
            "morphology": word.get("morphology"),
            "regions": word["regions"],
            "notes": word.get("notes"),
        }
        if len(surfaces_list) > 1 or word.get("surface_id"):
            target_entry["surface_id"] = _resolve_word_surface_id(word, primary_surface)

        records.append(
            {
                "meta": rec_meta,
                "source": list(word["canonical_word_ids"]),
                "target": [target_entry],
            }
        )

    target_doc_meta: dict[str, Any] = {
        "witness_id": witness["witness_id"],
        "name": witness["name"],
        "shelfmark": witness["shelfmark"],
        "script": witness["script"],
        "date_range": witness["date_range"],
        "holding_institution": witness["holding_institution"],
        "surface_id": primary_surface["surface_id"],
        "folio": primary_surface["folio"],
        "iiif_manifest": primary_surface.get("iiif_manifest"),
        "iiif_canvas": primary_surface.get("iiif_canvas"),
        "iiif_image_service": primary_surface.get("iiif_image_service"),
        "fallback_image_url": primary_surface.get("fallback_image_url"),
        "image_width": primary_surface["image_width"],
        "image_height": primary_surface["image_height"],
        "sha256": primary_surface.get("sha256"),
    }
    if isinstance(doc.get("surfaces"), list) and len(doc["surfaces"]) > 0:
        target_doc_meta["surfaces"] = [
            {
                "surface_id": s["surface_id"],
                "folio": s["folio"],
                "iiif_manifest": s.get("iiif_manifest"),
                "iiif_canvas": s.get("iiif_canvas"),
                "iiif_image_service": s.get("iiif_image_service"),
                "fallback_image_url": s.get("fallback_image_url"),
                "image_width": s["image_width"],
                "image_height": s["image_height"],
                "sha256": s.get("sha256"),
            }
            for s in surfaces_list
        ]

    burrito_meta: dict[str, Any] = {
        "type": "manuscript-pixel-alignment",
        "generated_at": doc.get("generated_at"),
        "generator": doc.get("generator"),
        "documents": {
            "source": {
                "id": source_id,
                "scheme": "BCVWW",
                "tradition": witness["tradition"],
                "language": witness["language"],
            },
            "target": target_doc_meta,
        },
    }
    if isinstance(doc.get("batch_metrics"), dict):
        burrito_meta["batch_metrics"] = doc["batch_metrics"]

    return {
        "format": "scripture-burrito-alignment",
        "version": "1.0",
        "spix_schema_version": doc["schema_version"],
        "document_id": doc["document_id"],
        "license": doc["license"],
        "copyright_note": primary_surface["copyright_note"],
        "meta": burrito_meta,
        "records": records,
        "canonical_index": canonical_index,
    }


def export_tei_xml(doc: dict[str, Any]) -> str:
    """Export a `.spix.json` document to TEI P5 XML with <facsimile>/<surface>/<zone> linked via @facs."""
    witness = doc["witness"]
    primary_surface, surfaces_list, surface_map = _get_surfaces_context(doc)
    doc_xml_id = _safe_xml_id(doc["document_id"])
    license_uri = LICENSE_URI_MAP.get(doc["license"], doc["license"])

    if len(surfaces_list) == 1:
        title_str = f"{witness['name']} — {primary_surface['folio']}"
    else:
        title_str = (
            f"{witness['name']} — {surfaces_list[0]['folio']}–{surfaces_list[-1]['folio']} "
            f"({len(surfaces_list)} folios)"
        )

    lines: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<TEI xmlns="http://www.tei-c.org/ns/1.0" xml:id="{_xml_attr(doc_xml_id)}">',
        "  <teiHeader>",
        "    <fileDesc>",
        "      <titleStmt>",
        f"        <title>{xml_escape(title_str)}</title>",
        "      </titleStmt>",
        "      <publicationStmt>",
        "        <availability>",
        f'          <licence target="{_xml_attr(license_uri)}">{xml_escape(doc["license"])}</licence>',
        f"          <p>{xml_escape(primary_surface['copyright_note'])}</p>",
        "        </availability>",
        "      </publicationStmt>",
    ]

    bm = doc.get("batch_metrics") if isinstance(doc.get("batch_metrics"), dict) else None
    if bm is not None:
        bm_parts: list[str] = []
        for k in (
            "folios_processed",
            "strips_evaluated",
            "total_words",
            "moe_consensus_count",
            "needs_review_count",
        ):
            if k in bm:
                bm_parts.append(f"{k}={bm[k]}")
        if "consensus_rate" in bm:
            bm_parts.append(f"consensus_rate={_fmt_num(float(bm['consensus_rate']), 4)}")
        if bm.get("gemini_model"):
            bm_parts.append(f"gemini_model={bm['gemini_model']}")
        if "estimated_batch_cost_usd" in bm:
            bm_parts.append(
                f"estimated_batch_cost_usd={_fmt_num(float(bm['estimated_batch_cost_usd']), 4)}"
            )
        if bm_parts:
            lines.extend(
                [
                    "      <notesStmt>",
                    f'        <note type="batch_metrics">{xml_escape("; ".join(bm_parts))}</note>',
                    "      </notesStmt>",
                ]
            )

    lines.extend(
        [
            "      <sourceDesc>",
            "        <msDesc>",
            "          <msIdentifier>",
            f"            <institution>{xml_escape(witness['holding_institution'])}</institution>",
            f"            <idno>{xml_escape(witness['shelfmark'])}</idno>",
            f"            <msName>{xml_escape(witness['name'])}</msName>",
            "          </msIdentifier>",
            "          <history>",
            "            <origin>",
            f"              <origDate>{xml_escape(witness['date_range'])}</origDate>",
            "            </origin>",
            "          </history>",
            "        </msDesc>",
            "      </sourceDesc>",
            "    </fileDesc>",
            "    <encodingDesc>",
            "      <appInfo>",
            f'        <application ident="scripture-pixels" version="{_xml_attr(doc["schema_version"])}">',
            "          <label>Scripture Pixels Exporter</label>",
            "        </application>",
            "      </appInfo>",
            "    </encodingDesc>",
            "  </teiHeader>",
            "  <facsimile>",
        ]
    )

    word_zone_ids: dict[str, list[str]] = {}
    zones_by_surface: dict[str, list[str]] = {s["surface_id"]: [] for s in surfaces_list}
    for word in doc["words"]:
        wid_safe = _safe_xml_id(word["id"])
        zids: list[str] = []
        for r_idx, reg in enumerate(word["regions"]):
            zid = f"zone_{wid_safe}_{r_idx}"
            zids.append(zid)
            reg_sid = _resolve_region_surface_id(reg, word, primary_surface)
            reg_surf = surface_map.get(reg_sid, primary_surface)
            w_px = int(reg_surf["image_width"])
            h_px = int(reg_surf["image_height"])
            x, y, w, h = reg["bbox"]
            ulx = int(math.floor(x * w_px + 0.5))
            uly = int(math.floor(y * h_px + 0.5))
            lrx = int(math.floor((x + w) * w_px + 0.5))
            lry = int(math.floor((y + h) * h_px + 0.5))
            pts = " ".join(
                f"{_fmt_num(pt[0] * w_px, 2)},{_fmt_num(pt[1] * h_px, 2)}"
                for pt in reg["polygon"]
            )
            zone_xml = (
                f'      <zone xml:id="{_xml_attr(zid)}" '
                f'ulx="{ulx}" uly="{uly}" lrx="{lrx}" lry="{lry}" '
                f'points="{_xml_attr(pts)}" '
                f'n="col:{reg["column_index"]};line:{reg["line_index"]}"/>'
            )
            zones_by_surface.setdefault(reg_surf["surface_id"], []).append(zone_xml)
        word_zone_ids[word["id"]] = zids

    for surf in surfaces_list:
        s_width = int(surf["image_width"])
        s_height = int(surf["image_height"])
        surf_xml_id = _safe_xml_id(surf["surface_id"])
        graphic_url = (
            surf.get("iiif_image_service")
            or surf.get("fallback_image_url")
            or _resolve_canvas_source(surf)
        )
        surf_attrs = [
            f'xml:id="{_xml_attr(surf_xml_id)}"',
            'ulx="0"',
            'uly="0"',
            f'lrx="{s_width}"',
            f'lry="{s_height}"',
            f'n="{_xml_attr(surf["folio"])}"',
        ]
        if surf.get("iiif_canvas"):
            surf_attrs.append(f'corresp="{_xml_attr(surf["iiif_canvas"])}"')
        lines.append(f'    <surface {" ".join(surf_attrs)}>')
        lines.append(
            f'      <graphic url="{_xml_attr(graphic_url)}" width="{s_width}px" height="{s_height}px"/>'
        )
        lines.extend(zones_by_surface.get(surf["surface_id"], []))
        lines.append("    </surface>")

    lines.append("  </facsimile>")

    # Group contiguous words by verse_ref while preserving document reading order
    verse_groups: list[tuple[str, list[dict[str, Any]]]] = []
    for word in doc["words"]:
        vref = word["verse_ref"]
        if verse_groups and verse_groups[-1][0] == vref:
            verse_groups[-1][1].append(word)
        else:
            verse_groups.append((vref, [word]))

    lines.append(f'  <text xml:lang="{_xml_attr(witness["language"])}">')
    lines.append("    <body>")

    gloss_notes: list[tuple[str, str]] = []
    expert_notes: list[tuple[str, str | None, str]] = []
    current_surface_id: str | None = None
    multi_surface = len(surfaces_list) > 1

    for vref, group_words in verse_groups:
        first_sid = _resolve_word_surface_id(group_words[0], primary_surface)
        if multi_surface and first_sid != current_surface_id:
            wsurf = surface_map.get(first_sid, primary_surface)
            lines.append(
                f'      <pb facs="#{_xml_attr(_safe_xml_id(wsurf["surface_id"]))}" '
                f'n="{_xml_attr(wsurf["folio"])}"/>'
            )
            current_surface_id = first_sid

        lines.append(f'      <ab type="verse" n="{_xml_attr(vref)}">')
        for word in group_words:
            wsid = _resolve_word_surface_id(word, primary_surface)
            if multi_surface and wsid != current_surface_id:
                wsurf = surface_map.get(wsid, primary_surface)
                lines.append(
                    f'        <pb facs="#{_xml_attr(_safe_xml_id(wsurf["surface_id"]))}" '
                    f'n="{_xml_attr(wsurf["folio"])}"/>'
                )
                current_surface_id = wsid

            wid_safe = _safe_xml_id(word["id"])
            prov = word["provenance"]
            experts = prov.get("experts") if isinstance(prov.get("experts"), dict) else None
            zids = word_zone_ids[word["id"]]
            w_attrs = [f'xml:id="{_xml_attr(wid_safe)}"']
            if zids:
                w_attrs.append(f'facs="{" ".join("#" + z for z in zids)}"')
            if word["canonical_word_ids"]:
                corresp = " ".join(f"macula:{cid}" for cid in word["canonical_word_ids"])
                w_attrs.append(f'corresp="{_xml_attr(corresp)}"')
            if word.get("lemma"):
                w_attrs.append(f'lemma="{_xml_attr(word["lemma"])}"')
            if word.get("strongs"):
                w_attrs.append(f'lemmaRef="strongs:{_xml_attr(word["strongs"])}"')
            if word.get("morphology"):
                w_attrs.append(f'msd="{_xml_attr(word["morphology"])}"')
            if word["normalized_text"]:
                w_attrs.append(f'norm="{_xml_attr(word["normalized_text"])}"')
            w_attrs.append(f'type="{_xml_attr(word["relation"])}"')
            w_attrs.append(f'hand="#{_xml_attr(word["scribe_hand"])}"')
            w_attrs.append(f'cert="{_fmt_num(float(prov["confidence"]), 4)}"')
            ana_tokens = [
                f'#rel-{word["relation"]}',
                f'#hand-{word["scribe_hand"]}',
                f'#status-{prov["status"]}',
            ]
            if prov.get("flag_reason"):
                ana_tokens.append(f'#flag-{prov["flag_reason"]}')
            if experts:
                if experts.get("consensus_tier"):
                    ana_tokens.append(f'#tier-{experts["consensus_tier"]}')
                if experts.get("judge_verdict"):
                    ana_tokens.append(f'#verdict-{experts["judge_verdict"]}')
            w_attrs.append(f'ana="{_xml_attr(" ".join(ana_tokens))}"')
            if prov.get("reviewer"):
                w_attrs.append(f'resp="{_xml_attr(prov["reviewer"])}"')

            diplo = xml_escape(word["diplomatic_text"])
            if word["relation"] == "nomen_sacrum" and diplo:
                inner = f'<abbr type="nomSac">{diplo}</abbr>'
            elif word["relation"] == "lacuna" and not diplo:
                inner = '<gap reason="lacuna"/>'
            elif word["relation"] == "omission" and not diplo:
                inner = '<gap reason="omission"/>'
            else:
                inner = diplo

            lines.append(f'        <w {" ".join(w_attrs)}>{inner}</w>')

            if word.get("gloss_en"):
                gloss_notes.append((wid_safe, word["gloss_en"]))

            if experts is not None:
                eparts: list[str] = []
                if experts.get("consensus_tier"):
                    eparts.append(f"tier={experts['consensus_tier']}")
                if experts.get("aligner_method"):
                    eparts.append(f"aligner={experts['aligner_method']}")
                if experts.get("aligner_score") is not None:
                    eparts.append(f"aligner_score={_fmt_num(float(experts['aligner_score']), 4)}")
                if experts.get("layout_snr") is not None:
                    eparts.append(f"layout_snr={_fmt_num(float(experts['layout_snr']), 4)}")
                if experts.get("vlm_blind_text") is not None:
                    eparts.append(f"vlm={experts['vlm_blind_text']}")
                if experts.get("vlm_edit_distance") is not None:
                    eparts.append(f"edit_dist={experts['vlm_edit_distance']}")
                if "vlm_damage_flag" in experts:
                    eparts.append(f"damage={'true' if experts['vlm_damage_flag'] else 'false'}")
                if experts.get("judge_verdict"):
                    eparts.append(f"verdict={experts['judge_verdict']}")
                if experts.get("judge_rationale"):
                    eparts.append(f"rationale={experts['judge_rationale']}")
                if eparts:
                    expert_notes.append((wid_safe, experts.get("consensus_tier"), "; ".join(eparts)))

        lines.append("      </ab>")

    lines.append("    </body>")
    lines.append("  </text>")

    if gloss_notes or expert_notes:
        lines.append("  <standOff>")
        if gloss_notes:
            lines.append('    <listAnnotation type="glosses">')
            for wid_safe, gloss in gloss_notes:
                lines.append(
                    f'      <note target="#{_xml_attr(wid_safe)}" xml:lang="en">{xml_escape(gloss)}</note>'
                )
            lines.append("    </listAnnotation>")
        if expert_notes:
            lines.append('    <listAnnotation type="moe-experts">')
            for wid_safe, tier, summary in expert_notes:
                subtype_attr = f' subtype="{_xml_attr(tier)}"' if tier else ""
                lines.append(
                    f'      <note target="#{_xml_attr(wid_safe)}" type="moe-expert"{subtype_attr}>{xml_escape(summary)}</note>'
                )
            lines.append("    </listAnnotation>")
        lines.append("  </standOff>")

    lines.append("</TEI>")
    return "\n".join(lines) + "\n"


def export_all(
    doc: dict[str, Any],
    out_dir: str | Path,
    stem: str | None = None,
    base_uri: str = "https://scripturepixels.org",
    validate: bool = True,
) -> dict[str, Path]:
    """Export a `.spix.json` dict to all three standards inside `out_dir`."""
    if validate:
        errs = validate_spix(doc)
        if errs:
            raise ValueError("Invalid .spix.json document:\n  - " + "\n  - ".join(errs))

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    file_stem = stem or doc["document_id"]

    w3c_path = out_path / f"{file_stem}.w3c.jsonld"
    burrito_path = out_path / f"{file_stem}.burrito.json"
    tei_path = out_path / f"{file_stem}.tei.xml"

    w3c_path.write_text(
        json.dumps(export_w3c_web_annotation(doc, base_uri=base_uri), indent=2, ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    burrito_path.write_text(
        json.dumps(export_scripture_burrito(doc), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    tei_path.write_text(export_tei_xml(doc), encoding="utf-8")

    return {"w3c": w3c_path, "burrito": burrito_path, "tei": tei_path}


def _strip_spix_stem(input_path: Path) -> str:
    name = input_path.name
    for suffix in (".spix.json", ".json"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return input_path.stem


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate and export a Scripture Pixels (.spix.json) document to W3C Web Annotation, Scripture Burrito, and TEI XML."
    )
    parser.add_argument("input", type=Path, help="Path to input .spix.json file")
    parser.add_argument(
        "-o", "--out-dir", type=Path, default=Path("."), help="Output directory (default: current directory)"
    )
    parser.add_argument(
        "--format",
        choices=("all", "w3c", "burrito", "tei"),
        default="all",
        help="Format to export (default: all)",
    )
    parser.add_argument(
        "--base-uri",
        default="https://scripturepixels.org",
        help="Base URI for W3C Web Annotation IDs",
    )
    parser.add_argument(
        "--stdout",
        action="store_true",
        help="Write output to stdout (requires --format to be w3c, burrito, or tei)",
    )
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="Skip schema validation before exporting",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate .spix.json schema strictly and exit without writing export artifacts",
    )
    args = parser.parse_args(argv)

    if args.stdout and args.format == "all":
        parser.error("--stdout requires --format to be one of: w3c, burrito, tei")

    doc = json.loads(args.input.read_text(encoding="utf-8"))
    if not args.no_validate:
        errs = validate_spix(doc)
        if errs:
            print("Validation failed:", file=sys.stderr)
            for err in errs:
                print(f"  - {err}", file=sys.stderr)
            return 1
    if args.validate_only:
        print(f"valid: {args.input} ({len(doc.get('words', []))} words)")
        return 0

    if args.stdout:
        if args.format == "w3c":
            print(json.dumps(export_w3c_web_annotation(doc, base_uri=args.base_uri), indent=2, ensure_ascii=False))
        elif args.format == "burrito":
            print(json.dumps(export_scripture_burrito(doc), indent=2, ensure_ascii=False))
        elif args.format == "tei":
            sys.stdout.write(export_tei_xml(doc))
        return 0

    stem = _strip_spix_stem(args.input)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    if args.format == "all":
        written = export_all(doc, args.out_dir, stem=stem, base_uri=args.base_uri, validate=False)
        for fmt, path in written.items():
            print(f"wrote {fmt}: {path}")
    elif args.format == "w3c":
        out = args.out_dir / f"{stem}.w3c.jsonld"
        out.write_text(
            json.dumps(export_w3c_web_annotation(doc, base_uri=args.base_uri), indent=2, ensure_ascii=False)
            + "\n",
            encoding="utf-8",
        )
        print(f"wrote w3c: {out}")
    elif args.format == "burrito":
        out = args.out_dir / f"{stem}.burrito.json"
        out.write_text(
            json.dumps(export_scripture_burrito(doc), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"wrote burrito: {out}")
    elif args.format == "tei":
        out = args.out_dir / f"{stem}.tei.xml"
        out.write_text(export_tei_xml(doc), encoding="utf-8")
        print(f"wrote tei: {out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
