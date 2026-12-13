#!/usr/bin/env python3
"""Parse Clear-Bible MACULA Greek SBLGNT XML for 1 John (1JN 1:1-5:21, 105 verses).

Produces canonical word records with authentic MACULA BCVWW IDs, lemmas,
English glosses, Strong's numbers, morphology tags, and initial Codex
Vaticanus diplomatic majuscule expectations (including nomina sacra).
"""

from __future__ import annotations

import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

# Standard Codex Vaticanus (B) nomina sacra contractions (by unaccented uppercase form)
NOMINA_SACRA_MAP: dict[str, str] = {
    "ΘΕΟΣ": "Θ̅Σ̅",
    "ΘΕΟΥ": "Θ̅Υ̅",
    "ΘΕΩ": "Θ̅Ω̅",
    "ΘΕΟΝ": "Θ̅Ν̅",
    "ΘΕΕ": "Θ̅Ε̅",
    "ΚΥΡΙΟΣ": "Κ̅Σ̅",
    "ΚΥΡΙΟΥ": "Κ̅Υ̅",
    "ΚΥΡΙΩ": "Κ̅Ω̅",
    "ΚΥΡΙΟΝ": "Κ̅Ν̅",
    "ΙΗΣΟΥΣ": "Ι̅Σ̅",
    "ΙΗΣΟΥ": "Ι̅Υ̅",
    "ΙΗΣΟΥΝ": "Ι̅Ν̅",
    "ΧΡΙΣΤΟΣ": "Χ̅Σ̅",
    "ΧΡΙΣΤΟΥ": "Χ̅Υ̅",
    "ΧΡΙΣΤΩ": "Χ̅Ω̅",
    "ΧΡΙΣΤΟΝ": "Χ̅Ν̅",
    "ΠΝΕΥΜΑ": "Π̅Ν̅Α̅",
    "ΠΝΕΥΜΑΤΙ": "Π̅Ν̅Ι̅",
}


def strip_diacritics_upper(text: str) -> str:
    """Convert accented/punctuated Greek to unaccented uppercase majuscule (ς -> Σ)."""
    nfd = unicodedata.normalize("NFD", text)
    base = "".join(ch for ch in nfd if not unicodedata.category(ch).startswith("M"))
    base = re.sub(r"[,.;·’'\"()\[\]—–\-]", "", base)
    base = base.upper().replace("ς", "Σ")
    # Keep only Greek uppercase letters A-Ω
    return "".join(ch for ch in base if "\u0391" <= ch <= "\u03A9")


LATIN_HOMOGLYPHS = str.maketrans({
    "A": "Α", "B": "Β", "E": "Ε", "Z": "Ζ", "H": "Η",
    "I": "Ι", "K": "Κ", "M": "Μ", "N": "Ν", "O": "Ο",
    "P": "Ρ", "T": "Τ", "Y": "Υ", "X": "Χ", "C": "Σ",
    "Ϲ": "Σ", "ς": "Σ",
})


def strip_for_comparison(text: str) -> str:
    """Normalize any diplomatic/VLM Greek string for edit-distance comparison.

    Maps lunate sigma C and Latin visual homoglyphs (A,E,H,I,K,M,N,O,P,T,Y,X,B,Z)
    to Greek Α-Ω, removing overlines/spaces/punctuation/markers.
    """
    if not text:
        return ""
    s = unicodedata.normalize("NFD", text)
    s = "".join(ch for ch in s if not unicodedata.category(ch).startswith("M"))
    s = s.upper().translate(LATIN_HOMOGLYPHS)
    s = s.replace("[?]", "").replace(" ", "")
    return "".join(ch for ch in s if "\u0391" <= ch <= "\u03A9")


def to_diplomatic_expectation(unicode_word: str, normalized_form: str) -> tuple[str, str]:
    """Return (diplomatic_text, relation) for a canonical Greek word."""
    clean_norm = re.sub(r"[,.;·’'\"]+$", "", unicode_word).strip()
    key_up = strip_diacritics_upper(normalized_form)
    if key_up in NOMINA_SACRA_MAP:
        return NOMINA_SACRA_MAP[key_up], "nomen_sacrum"
    # Check if elided (e.g. ἀπ’, δι’, ἀλλ’)
    is_elided = unicode_word.endswith("’") or unicode_word.endswith("'")
    dipl = strip_diacritics_upper(clean_norm)
    return dipl, ("orthographic" if is_elided else "exact")


def parse_macula_1john(xml_path: Path) -> list[dict[str, Any]]:
    """Parse Clear-Bible MACULA 23-1john.xml into ordered token dicts."""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    tokens: list[dict[str, Any]] = []
    xml_id_attr = "{http://www.w3.org/XML/1998/namespace}id"

    for node in root.iter("Node"):
        xid = node.attrib.get(xml_id_attr) or node.attrib.get("xml:id")
        if not xid or not xid.startswith("n62"):
            continue
        if "morphId" not in node.attrib:
            continue
        ref_raw = node.attrib.get("ref", "")
        verse_ref = ref_raw.split("!")[0].strip()  # e.g. "1JN 1:1"
        unicode_w = node.attrib.get("Unicode", "")
        norm_form = node.attrib.get("NormalizedForm", "") or unicode_w
        clean_norm = re.sub(r"[,.;·\"()\[\]]+", "", unicode_w).strip()
        lemma = node.attrib.get("UnicodeLemma") or None
        gloss = node.attrib.get("Gloss") or node.attrib.get("English") or None
        strong_raw = node.attrib.get("StrongNumber", "").strip()
        strongs = f"G{strong_raw.zfill(4)}" if strong_raw.isdigit() else (f"G{strong_raw}" if strong_raw else None)
        morph = node.attrib.get("FormalTag") or node.attrib.get("FunctionalTag") or None

        dipl, rel = to_diplomatic_expectation(unicode_w, norm_form)
        tokens.append({
            "canonical_word_id": xid,
            "verse_ref": verse_ref,
            "diplomatic_text": dipl,
            "normalized_text": clean_norm,
            "lemma": lemma,
            "gloss_en": gloss,
            "strongs": strongs,
            "morphology": morph,
            "relation": rel,
            "plain_chars": strip_for_comparison(dipl),
        })

    tokens.sort(key=lambda t: t["canonical_word_id"])
    return tokens


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    xml_p = root / "data" / "pilot_1john" / "cache" / "macula_1john.xml"
    toks = parse_macula_1john(xml_p)
    verses = sorted({t["verse_ref"] for t in toks})
    chapters = sorted({int(v.split()[1].split(":")[0]) for v in verses})
    ns_count = sum(1 for t in toks if t["relation"] == "nomen_sacrum")
    out_json = root / "data" / "pilot_1john" / "cache" / "macula_1john_tokens.json"
    out_json.write_text(json.dumps(toks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Parsed {len(toks)} words across {len(verses)} verses in chapters {chapters} (nomina_sacra={ns_count})")
    print(f"Total base characters: {sum(len(t['plain_chars']) for t in toks)}")
