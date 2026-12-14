#!/usr/bin/env python3
"""Parse Clear-Bible MACULA Hebrew lowfat XML for the Book of Jonah (Jonah 1:1-4:11).

Produces all 688 graphic Hebrew word records across all 48 verses (4 chapters)
and 1,089 MACULA morpheme IDs (o320010010011..), with lemmas, English glosses,
Strong's numbers, morphology tags, consonantal skeletons, and Masoretic paragraph
markers (petuhah / setumah).
"""

from __future__ import annotations

import json
import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

MACULA_JONAH_BASE = "https://raw.githubusercontent.com/Clear-Bible/macula-hebrew/main/WLC/lowfat"
JONAH_CHAPTER_FILES = [
    "32-Jon-001-lowfat.xml",
    "32-Jon-002-lowfat.xml",
    "32-Jon-003-lowfat.xml",
    "32-Jon-004-lowfat.xml",
]

# Hebrew consonants U+05D0..U+05EA
HEB_CONS_RE = re.compile(r"[\u05D0-\u05EA]")
# Cantillation marks (te'amim) U+0591..U+05AF
CANTILLATION_RANGE = range(0x0591, 0x05B0)


def strip_hebrew_cantillation(text: str) -> str:
    """Keep Hebrew consonants, niqqud vowels, dagesh, shin/sin dots; drop te'amim cantillation."""
    out = []
    for ch in text:
        cp = ord(ch)
        if cp in CANTILLATION_RANGE:
            continue
        out.append(ch)
    return "".join(out)


def hebrew_consonants(text: str) -> str:
    """Extract pure Hebrew consonantal skeleton (U+05D0..U+05EA) in NFD/NFC-safe order."""
    if not text:
        return ""
    return "".join(HEB_CONS_RE.findall(text))


def strip_hebrew_for_comparison(text: str) -> str:
    """Normalize any diplomatic/VLM/CTC Hebrew string to pure consonantal skeleton."""
    if not text:
        return ""
    s = unicodedata.normalize("NFC", text)
    s = s.replace("[?]", "").replace(" ", "").replace("־", "").replace("׃", "").replace("׀", "")
    return hebrew_consonants(s)


def _format_strongs(morphemes: list[dict[str, str]]) -> str | None:
    parts: list[str] = []
    for m in morphemes:
        raw = (m.get("strongnumberx") or "").strip()
        if not raw:
            continue
        # Prefix codes in OSHB/MACULA have letter suffix or 2050b etc.
        if raw.isdigit():
            parts.append(f"H{raw.zfill(4)}")
        else:
            parts.append(f"H{raw}")
    return "+".join(parts) if parts else None


def _format_gloss(morphemes: list[dict[str, str]]) -> str | None:
    parts: list[str] = []
    for m in morphemes:
        eng = (m.get("english") or m.get("gloss") or "").strip()
        if eng:
            parts.append(eng.replace(".", " "))
    joined = " ".join(parts).strip()
    return joined or None


def ensure_macula_jonah_xmls(cache_dir: Path) -> list[Path]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for fname in JONAH_CHAPTER_FILES:
        p = cache_dir / fname
        if not p.exists():
            url = f"{MACULA_JONAH_BASE}/{fname}"
            req = urllib.request.Request(url, headers={"User-Agent": "ScripturePixels/1.1"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                p.write_bytes(resp.read())
        paths.append(p)
    return paths


def parse_macula_jonah(cache_dir: Path) -> list[dict[str, Any]]:
    """Parse Clear-Bible MACULA Hebrew Jonah XML files into graphic word records."""
    xml_paths = ensure_macula_jonah_xmls(cache_dir)
    xml_id_attr = "{http://www.w3.org/XML/1998/namespace}id"

    tokens: list[dict[str, Any]] = []
    cur_morphemes: list[dict[str, str]] = []
    cur_ids: list[str] = []

    def _flush() -> None:
        if not cur_morphemes:
            return
        last = cur_morphemes[-1]
        ref_raw = last.get("ref", "")
        verse_ref = ref_raw.split("!")[0].strip()  # e.g. "JON 1:1"
        after_val = last.get("after", "")

        # Concatenate morpheme unicode strings; keep maqqef or sof pasuq inside diplomatic_text
        raw_uni = "".join(m.get("unicode", "") for m in cur_morphemes).strip()
        if after_val in ("׃", "׃פ", "׃ס") and not raw_uni.endswith("׃"):
            raw_uni = raw_uni + "׃"
        dipl_text = unicodedata.normalize("NFC", raw_uni)
        norm_text = unicodedata.normalize("NFC", strip_hebrew_cantillation(dipl_text.rstrip("׃־׀")))

        # Stem lemma = last non-prefix/non-suffix substantive lemma if available, else last lemma
        stem_lemma = None
        for m in reversed(cur_morphemes):
            if m.get("pos") in ("noun", "verb", "adjective", "adverb", "proper"):
                stem_lemma = m.get("lemma")
                break
        if not stem_lemma:
            stem_lemma = cur_morphemes[-1].get("lemma") or None

        morph_tag = "+".join(m.get("morph", "") for m in cur_morphemes if m.get("morph")) or None
        para_break = "petuhah" if after_val == "׃פ" else ("setumah" if after_val == "׃ס" else None)

        tokens.append({
            "canonical_word_ids": list(cur_ids),
            "verse_ref": verse_ref,
            "diplomatic_text": dipl_text,
            "normalized_text": norm_text or dipl_text,
            "lemma": stem_lemma,
            "gloss_en": _format_gloss(cur_morphemes),
            "strongs": _format_strongs(cur_morphemes),
            "morphology": morph_tag,
            "relation": "exact",
            "plain_chars": strip_hebrew_for_comparison(dipl_text),
            "after": after_val,
            "paragraph_break_after": para_break,
        })
        cur_morphemes.clear()
        cur_ids.clear()

    for xml_p in xml_paths:
        tree = ET.parse(xml_p)
        root = tree.getroot()
        # MACULA Hebrew lowfat XML traverses syntax-tree order, which can invert
        # discontinuous clauses (e.g. JON 1:9 אֲנִי and JON 1:14 כִּי־אַתָּה יְהוָה).
        # Sort strictly by canonical BCVWW+morpheme xml:id to guarantee surface reading order.
        raw_elems: list[tuple[str, dict[str, str]]] = []
        for w in root.iter("w"):
            xid = w.attrib.get(xml_id_attr) or w.attrib.get("xml:id")
            if not xid or not xid.startswith("o32"):
                continue
            # MACULA Hebrew marks implicit elided article (Td) with trailing 'ה' (e.g. o320010040101ה)
            clean_xid = re.sub(r"[^0-9]+$", "", xid)
            if not re.match(r"^[on][0-9]{11,13}$", clean_xid):
                continue
            raw_elems.append((clean_xid, dict(w.attrib)))

        raw_elems.sort(key=lambda item: item[0])

        for clean_xid, attrib in raw_elems:
            # If ref word-index changes before flushing, flush safely
            if cur_morphemes and attrib.get("ref") != cur_morphemes[-1].get("ref"):
                _flush()
            cur_morphemes.append(attrib)
            if clean_xid not in cur_ids:
                cur_ids.append(clean_xid)
            if "after" in attrib:
                _flush()
        _flush()

    return tokens


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    cdir = root / "data" / "pilot_jonah" / "cache"
    toks = parse_macula_jonah(cdir)
    verses = sorted({t["verse_ref"] for t in toks}, key=lambda v: tuple(int(x) for x in v.split()[1].split(":")))
    chapters = sorted({int(v.split()[1].split(":")[0]) for v in verses})
    morph_cnt = sum(len(t["canonical_word_ids"]) for t in toks)
    out_p = cdir / "macula_jonah_tokens.json"
    out_p.write_text(json.dumps(toks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Parsed {len(toks)} graphic Hebrew words ({morph_cnt} MACULA morphemes) across {len(verses)} verses in chapters {chapters}")
    print(f"Total Hebrew base consonants: {sum(len(t['plain_chars']) for t in toks)}")
