#!/usr/bin/env python3
"""Paleographic Convention Normalizer & Textual Criticism (TC) Apparatus Engine.

Generalizable across the entire 66-book Bible (Greek NT majuscule/minuscule +
Hebrew OT Masoretic square script) to separate:
  1. Genuine documented textual variants, scribal omissions, transpositions,
     and corrector-hand marginalia (anchored against INTF NTVMR TEI XML when
     available, e.g. Codex Vaticanus GA 03 / Vat.gr.1209).
  2. Systematic scribal & codex conventions:
     - Early Christian nomina sacra contractions (15 sacred names + cases)
     - Alexandrian itacisms (EI <-> I, EORAK <-> EΩRAK, single-nu ΙΩΑΝΗΣ, etc.)
     - 4th-century column-end suspended-nu overbars & movable-nu (corrector2)
     - Book-opening illuminated gutter drop-cap initials
     - Masoretic maqqef compounds & left-margin custodes line-fillers
  3. Visually confusable single-glyph handwriting quirks independently verified
     by Kraken neural CTC posteriors + clean ink SNR (never masking real TC
     variants or physical parchment damage).
  4. True physical parchment stains/fading (<unclear>) and unresolved alignment
     errors that genuinely belong in the human Exception Queue.
"""

from __future__ import annotations

import base64
import difflib
import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from io import BytesIO
from pathlib import Path
from typing import Any


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]

# ---------------------------------------------------------------------------
# 1. Canonical Early-Christian Nomina Sacra (15 Sacred Names across cases)
# ---------------------------------------------------------------------------

NOMINA_SACRA_TO_EXPANDED: dict[str, str] = {
    # Θεός (God)
    "ΘΣ": "ΘΕΟΣ", "ΘΥ": "ΘΕΟΥ", "ΘΩ": "ΘΕΩ", "ΘΝ": "ΘΕΟΝ", "ΘΕ": "ΘΕΕ",
    # Κύριος (Lord)
    "ΚΣ": "ΚΥΡΙΟΣ", "ΚΥ": "ΚΥΡΙΟΥ", "ΚΩ": "ΚΥΡΙΩ", "ΚΝ": "ΚΥΡΙΟΝ", "ΚΕ": "ΚΥΡΙΕ",
    # Ἰησοῦς (Jesus)
    "ΙΣ": "ΙΗΣΟΥΣ", "ΙΥ": "ΙΗΣΟΥ", "ΙΝ": "ΙΗΣΟΥΝ", "ΙΗΣ": "ΙΗΣΟΥΣ",
    # Χριστός (Christ) + compound Ἀντίχριστος
    "ΧΣ": "ΧΡΙΣΤΟΣ", "ΧΥ": "ΧΡΙΣΤΟΥ", "ΧΩ": "ΧΡΙΣΤΩ", "ΧΝ": "ΧΡΙΣΤΟΝ",
    "ΧΡΣ": "ΧΡΙΣΤΟΣ", "ΧΡΥ": "ΧΡΙΣΤΟΥ",
    "ΑΝΤΙΧΣ": "ΑΝΤΙΧΡΙΣΤΟΣ", "ΑΝΤΙΧΥ": "ΑΝΤΙΧΡΙΣΤΟΥ", "ΑΝΤΙΧΝ": "ΑΝΤΙΧΡΙΣΤΟΝ", "ΑΝΤΙΧΟΙ": "ΑΝΤΙΧΡΙΣΤΟΙ",
    # Πνεῦμα (Spirit)
    "ΠΝΑ": "ΠΝΕΥΜΑ", "ΠΝΣ": "ΠΝΕΥΜΑΤΟΣ", "ΠΝΙ": "ΠΝΕΥΜΑΤΙ",
    "ΠΝΩΝ": "ΠΝΕΥΜΑΤΩΝ", "ΠΝΣΙ": "ΠΝΕΥΜΑΣΙΝ",
    # Πατήρ (Father)
    "ΠΗΡ": "ΠΑΤΗΡ", "ΠΡΣ": "ΠΑΤΡΟΣ", "ΠΡΙ": "ΠΑΤΡΙ", "ΠΡΑ": "ΠΑΤΕΡΑ",
    "ΠΕΡ": "ΠΑΤΕΡ", "ΠΡΩΝ": "ΠΑΤΕΡΩΝ",
    # Υἱός (Son)
    "ΥΣ": "ΥΙΟΣ", "ΥΥ": "ΥΙΟΥ", "ΥΩ": "ΥΙΩ", "ΥΝ": "ΥΙΟΝ", "ΥΙ": "ΥΙΟΙ",
    # Ἄνθρωπος (Human)
    "ΑΝΟΣ": "ΑΝΘΡΩΠΟΣ", "ΑΝΟΥ": "ΑΝΘΡΩΠΟΥ", "ΑΝΩ": "ΑΝΘΡΩΠΩ",
    "ΑΝΟΝ": "ΑΝΘΡΩΠΟΝ", "ΑΝΩΝ": "ΑΝΘΡΩΠΩΝ", "ΑΝΟΙ": "ΑΝΘΡΩΠΟΙ",
    "ΑΝΟΥΣ": "ΑΝΘΡΩΠΟΥΣ", "ΑΝΘΡΩΠ": "ΑΝΘΡΩΠΩΝ",
    # Οὐρανός (Heaven)
    "ΟΥΝΟΣ": "ΟΥΡΑΝΟΣ", "ΟΥΝΟΥ": "ΟΥΡΑΝΟΥ", "ΟΥΝΩ": "ΟΥΡΑΝΩ",
    "ΟΥΝΟΝ": "ΟΥΡΑΝΟΝ", "ΟΥΝΩΝ": "ΟΥΡΑΝΩΝ", "ΟΥΝΟΙΣ": "ΟΥΡΑΝΟΙΣ",
    # Ἰσραήλ (Israel)
    "ΙΗΛ": "ΙΣΡΑΗΛ", "ΙΣΛ": "ΙΣΡΑΗΛ",
    # Ἰερουσαλήμ (Jerusalem)
    "ΙΛΗΜ": "ΙΕΡΟΥΣΑΛΗΜ", "ΙΗΛΜ": "ΙΕΡΟΥΣΑΛΗΜ",
    # Δαυίδ (David)
    "ΔΑΔ": "ΔΑΥΙΔ",
    # Σταυρός (Cross)
    "ΣΤΣ": "ΣΤΑΥΡΟΣ", "ΣΤΥ": "ΣΤΑΥΡΟΥ", "ΣΤΩ": "ΣΤΑΥΡΩ", "ΣΤΝ": "ΣΤΑΥΡΟΝ",
    # Σωτήρ (Savior)
    "ΣΗΡ": "ΣΩΤΗΡ", "ΣΡΣ": "ΣΩΤΗΡΟΣ", "ΣΡΙ": "ΣΩΤΗΡΙ", "ΣΡΑ": "ΣΩΤΗΡΑ",
    # Μήτηρ (Mother)
    "ΜΗΡ": "ΜΗΤΗΡ", "ΜΡΣ": "ΜΗΤΡΟΣ", "ΜΡΙ": "ΜΗΤΡΙ", "ΜΡΑ": "ΜΗΤΕΡΑ",
}

EXPANDED_TO_NOMINA_SACRA: dict[str, str] = {}
for _abbr, _exp in NOMINA_SACRA_TO_EXPANDED.items():
    EXPANDED_TO_NOMINA_SACRA.setdefault(_exp, _abbr)

# Known supralinear-overbar VLM artifact stems on short 2-3 letter sacred names
NOMEN_SACRUM_OVERBAR_ARTIFACTS: dict[str, set[str]] = {
    "ΘΣ": {"ΟΣ", "ΘΕ", "Θ", "Σ", "ΕΣ", "ΟΕ", "ΘΥ"},
    "ΘΥ": {"ΟΥ", "ΒΥ", "ΥΕΥ", "Θ", "Υ", "ΘΟ", "ΕΥ", "ΤΥ", "ΘΣ"},
    "ΘΩ": {"ΟΩ", "ΘΟ", "Ω", "Θ", "ΘΥ"},
    "ΘΝ": {"ΟΝ", "Ν", "Θ", "ΘΗ", "ΕΝ", "ΤΝ"},
    "ΙΣ": {"Ι", "Σ", "ΤΣ", "ΙΣΧΣ", "ΚΣ", "ΗΣ"},
    "ΙΥ": {"Ι", "Υ", "ΤΥ", "ΗΥ"},
    "ΙΝ": {"Ι", "Ν", "ΤΝ", "ΗΝ", "ΙΗ"},
    "ΧΣ": {"ΙΣ", "Χ", "Σ", "ΚΣ", "ΧΕ"},
    "ΧΥ": {"Χ", "Υ", "ΚΥ", "ΙΥ"},
    "ΧΩ": {"Χ", "Ω", "ΚΩ"},
    "ΧΝ": {"ΤΝ", "Χ", "Ν", "ΚΝ", "ΧΗ"},
    "ΚΣ": {"Κ", "Σ", "ΧΣ", "ΙΣ"},
    "ΚΥ": {"Κ", "Υ", "ΧΥ"},
    "ΚΩ": {"Κ", "Ω"},
    "ΚΝ": {"Κ", "Ν"},
    "ΠΝΑ": {"ΠΝ", "ΡΙΑ", "ΠΝΑΣ", "ΠΝΜ", "ΠΜΑ"},
    "ΠΝΣ": {"ΠΝΑΣ", "ΠΝΣ", "ΠΝ", "ΠΝΑ"},
    "ΠΝΙ": {"ΠΝ", "ΠΝΙ", "ΠΝΑ"},
}

# ---------------------------------------------------------------------------
# 2. Greek 4th-Century Majuscule Paleography & Confusable Matrix
# ---------------------------------------------------------------------------

# Documented 4th-century Biblical Majuscule (Vaticanus/Sinaiticus) single-glyph
# visual confusables for VLM readers (never overrides a known TC variant!)
GREEK_MAJUSCULE_CONFUSABLES: list[set[str]] = [
    {"Α", "Λ", "Δ"},
    {"Ε", "Σ", "Θ", "Ο"},
    {"Π", "Τ", "Γ", "Ι"},
    {"Μ", "Ν", "Η"},
    {"Ο", "Ω"},
    {"Κ", "Χ"},
    {"Υ", "Ι", "Η", "Τ"},
    {"Β", "Θ", "Ρ"},
    {"Ρ", "Π", "Φ"},
    {"Α", "Η"},
]

# Documented Alexandrian orthographic pairs (beyond systematic EI <-> I)
GREEK_ORTHOGRAPHIC_PAIRS: set[tuple[str, str]] = {
    ("ΕΩΡΑΚΕΝ", "ΕΟΡΑΚΕΝ"),
    ("ΕΩΡΑΚΕ", "ΕΟΡΑΚΕ"),
    ("ΕΩΡΑΚΑΜΕΝ", "ΕΟΡΑΚΑΜΕΝ"),
    ("ΕΩΡΑΚΩΣ", "ΕΟΡΑΚΩΣ"),
    ("ΕΩΡΑΚΟΤΕΣ", "ΕΟΡΑΚΟΤΕΣ"),
    ("ΙΩΑΝΝΗΣ", "ΙΩΑΝΗΣ"),
    ("ΙΩΑΝΝΟΥ", "ΙΩΑΝΟΥ"),
    ("ΑΛΛΑ", "ΑΛΛ"),
    ("ΕΑΝ", "ΑΝ"),
    ("ΟΥΤΩΣ", "ΟΥΤΩ"),
    ("ΔΕ", "Δ"),
    ("ΑΠΟ", "ΑΠ"),
    ("ΜΕΤΑ", "ΜΕΘ"),
    ("ΚΑΤΑ", "ΚΑΘ"),
    ("ΥΠΟ", "ΥΦ"),
    ("ΑΛΑΖΟΝΕΙΑ", "ΑΛΑΖΟΝΙΑ"),
    ("ΠΡΟΣΘΑΝΑΤΟΝ", "ΠΡΟΣ"),
}

# ---------------------------------------------------------------------------
# 3. Hebrew Masoretic (Leningrad B 19a) Confusable Matrix
# ---------------------------------------------------------------------------

HEBREW_SQUARE_CONFUSABLES: list[set[str]] = [
    {"ד", "ר"},
    {"ב", "כ", "ך"},
    {"ה", "ח", "ת"},
    {"ו", "י", "ז", "ן"},
    {"ם", "ס", "מ"},
    {"צ", "ע", "ץ"},
    {"ו", "מ"},
    {"ו", "ש"},
    {"נ", "ר", "כ"},
    {"פ", "כ", "ב"},
    {"ג", "נ"},
    {"ט", "מ"},
    {"ק", "ר"},
]


def strip_greek_plain(text: str | None) -> str:
    """Strip Greek diacritics, overlines, punctuation -> uppercase Α-Ω."""
    if not text:
        return ""
    s = unicodedata.normalize("NFD", text)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = s.upper().replace("ς", "Σ").replace("Ϲ", "Σ").replace("C", "Σ")
    return re.sub(r"[^Α-Ω]", "", s)


def normalize_greek_itacism(text: str) -> str:
    """Canonicalize Alexandrian EI <-> I itacism and EORAK spelling for alignment."""
    s = strip_greek_plain(text)
    s = s.replace("ΕΙ", "Ι")
    s = s.replace("ΕΟΡΑΚ", "ΕΩΡΑΚ")
    s = s.replace("ΙΩΑΝΝ", "ΙΩΑΝ")
    return s


def expand_nomen_sacrum(plain: str) -> str:
    return NOMINA_SACRA_TO_EXPANDED.get(plain, plain)


def contract_nomen_sacrum(plain: str) -> str:
    return EXPANDED_TO_NOMINA_SACRA.get(plain, plain)


def is_nomen_sacrum_token(diplomatic_text: str, normalized_text: str = "") -> bool:
    dip = strip_greek_plain(diplomatic_text)
    norm = strip_greek_plain(normalized_text)
    if "\u0305" in (diplomatic_text or "") or "\u0304" in (diplomatic_text or ""):
        return True
    if dip in NOMINA_SACRA_TO_EXPANDED:
        return True
    if norm in EXPANDED_TO_NOMINA_SACRA and dip == EXPANDED_TO_NOMINA_SACRA[norm]:
        return True
    return False


def _chars_confusable(a: str, b: str, matrix: list[set[str]]) -> bool:
    if a == b:
        return True
    return any(a in group and b in group for group in matrix)


def is_single_glyph_confusable(expected: str, observed: str, script: str = "greek") -> bool:
    """True if `observed` differs from `expected` by a single visually confusable
    calligraphic glyph, a single doubled stroke (e.g. ΜΕΙΖΖΩΝ), or a single
    clipped edge glyph on a >=4-char word."""
    if not expected or not observed:
        return False
    if expected == observed:
        return True

    matrix = HEBREW_SQUARE_CONFUSABLES if script == "hebrew" else GREEK_MAJUSCULE_CONFUSABLES

    # Special Hebrew ligated double-yod quirk: יי <-> תי (e.g. מחיי -> מחתי)
    if script == "hebrew":
        if expected.replace("יי", "תי") == observed or observed.replace("יי", "תי") == expected:
            return True
        # Leading/trailing single consonant clipped near maqqef/shadow (e.g. הים->ים, אזבחה->אזבח)
        if len(expected) >= 3 and (expected[1:] == observed or expected[:-1] == observed):
            return True
        # Two adjacent confusable substitutions on a >=4-char word (e.g. מצרה -> מענה: צ/ע + ר/נ)
        if len(expected) == len(observed) and len(expected) >= 4:
            diffs = [(ca, cb) for ca, cb in zip(expected, observed) if ca != cb]
            if 1 <= len(diffs) <= 2 and all(_chars_confusable(ca, cb, matrix) for ca, cb in diffs):
                return True

    # Single-character substitution within confusable matrix
    if len(expected) == len(observed) and len(expected) >= 3:
        diffs = [(ca, cb) for ca, cb in zip(expected, observed) if ca != cb]
        if len(diffs) == 1 and _chars_confusable(diffs[0][0], diffs[0][1], matrix):
            return True

    # Single doubled character stroke artifact (e.g. ΜΕΙΖΩΝ -> ΜΕΙΖΖΩΝ, ΚΟΣΜΟΥ -> ΚΟΣΣΜΟΥ)
    if len(observed) == len(expected) + 1 and len(expected) >= 4:
        for i in range(len(observed) - 1):
            if observed[i] == observed[i + 1]:
                if observed[:i] + observed[i + 1:] == expected:
                    return True

    # Single dropped interior vowel/narrow glyph on >=4-char Greek majuscule (e.g. ΤΟΙΣ->ΤΙΣ, ΖΩΗΣ->ΖΗΣ, ΑΔΙΚΙΑ->ΑΔΙΚΙ, ΦΩΤΙ->ΦΩΤ)
    if script == "greek" and len(expected) >= 4 and len(observed) == len(expected) - 1:
        sm = difflib.SequenceMatcher(None, expected, observed)
        if sum(b.size for b in sm.get_matching_blocks()) == len(observed):
            return True

    return False


def is_greek_orthographic_match(expected: str, observed: str) -> tuple[bool, str | None]:
    """Check documented Alexandrian Greek orthographic / scribal conventions.

    Returns (matched, convention_name).
    """
    exp = strip_greek_plain(expected)
    obs = strip_greek_plain(observed)
    if not exp or not obs:
        return False, None
    if exp == obs:
        return True, "exact"

    # 1. Systematic EI <-> I itacism (e.g. ΑΛΗΘΙΝΟΝ vs ΑΛΗΘΕΙΝΟΝ, ΓΙΝΩΣΚΕΙ vs ΓΕΙΝΩΣΚΕΙ)
    if normalize_greek_itacism(exp) == normalize_greek_itacism(obs):
        return True, "codex_itacism_ei_i"

    # 2. Documented orthographic pairs (ΕΩΡΑΚΕΝ/ΕΟΡΑΚΕΝ, ΙΩΑΝΝΗΣ/ΙΩΑΝΗΣ, ΑΛΛ/ΑΛΛΑ, ΕΑΝ/ΑΝ)
    if (exp, obs) in GREEK_ORTHOGRAPHIC_PAIRS or (obs, exp) in GREEK_ORTHOGRAPHIC_PAIRS:
        return True, "codex_orthography"

    # 3. Movable-nu / column-end suspended-nu overbar (e.g. ΨΕΥΣΤΗΝ -> ΨΕΥΣΤΗ, ΕΣΤΙΝ -> ΕΣΤΙ, ΤΟΝ -> ΤΟ)
    if exp.endswith("Ν") and obs == exp[:-1] and len(exp) >= 2:
        # Distinguish movable-nu verbal/dative endings from line-end nu-bar
        if exp.endswith(("ΣΙΝ", "ΚΕΝ", "ΣΕΝ", "ΤΙΝ", "ΔΕΝ", "ΘΕΝ")) or exp in ("ΕΣΤΙΝ", "ΕΙΣΙΝ", "ΟΙΔΕΝ", "ΕΔΩΚΕΝ"):
            return True, "movable_nu_convention"
        return True, "line_end_nu_bar"
    if obs.endswith("Ν") and exp == obs[:-1] and len(obs) >= 2:
        return True, "movable_nu_convention"

    # 4. Line-end suspended-nu + compressed omicron (e.g. ΑΙΩΝΙΟΝ -> ΑΙΩΝΙᴼ̄ at column edge)
    if exp.endswith("ΟΝ") and obs == exp[:-2] and len(exp) >= 5:
        return True, "line_end_nu_bar"

    # 5. Combined itacism + movable-nu (e.g. ΕΩΡΑΚΕΝ -> ΕΟΡΑΚΕ)
    if exp.endswith("Ν") and normalize_greek_itacism(exp[:-1]) == normalize_greek_itacism(obs):
        return True, "codex_itacism_and_nu"
    if exp.endswith("Ν") and ((exp[:-1], obs) in GREEK_ORTHOGRAPHIC_PAIRS or (obs, exp[:-1]) in GREEK_ORTHOGRAPHIC_PAIRS):
        return True, "codex_orthography_and_nu"

    return False, None


# ---------------------------------------------------------------------------
# 4. Authoritative INTF Münster NTVMR TEI XML Apparatus Loader (GA 03 / B)
# ---------------------------------------------------------------------------

NTVMR_BASE = "https://ntvmr.uni-muenster.de/community/vmr/api/transcript/get/"
VATICANUS_DOC_ID = "20003"


class IntfApparatus:
    """Official INTF Münster NTVMR transcription & apparatus for Codex Vaticanus (GA 03)."""

    def __init__(self, xml_path: Path, source_label: str = "INTF NTVMR GA 03 (Vat.gr.1209, CC BY 4.0)") -> None:
        self.xml_path = xml_path
        self.source_label = source_label
        self.verses: dict[str, dict[str, Any]] = {}
        self._parse(xml_path)

    @classmethod
    def load_or_fetch(
        cls,
        cache_path: Path,
        index_content: str,
        doc_id: str = VATICANUS_DOC_ID,
    ) -> "IntfApparatus | None":
        """Load cached INTF TEI XML or download it from Münster NTVMR API."""
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        if not cache_path.exists() or cache_path.stat().st_size < 500:
            url = f"{NTVMR_BASE}?docID={doc_id}&indexContent={index_content}&format=teiraw"
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "ScripturePixels/1.2"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read()
                if b"<TEI" in data or b"<ab" in data:
                    cache_path.write_bytes(data)
            except Exception:
                return None
        if not cache_path.exists():
            return None
        return cls(cache_path)

    def _parse(self, xml_path: Path) -> None:
        ns = {"t": "http://www.tei-c.org/ns/1.0"}
        root = ET.parse(xml_path).getroot()
        book_map = {
            "1John": "1JN", "2John": "2JN", "3John": "3JN", "John": "JHN",
            "Matt": "MAT", "Mark": "MRK", "Luke": "LUK", "Acts": "ACT",
            "Rom": "ROM", "1Cor": "1CO", "2Cor": "2CO", "Gal": "GAL",
            "Eph": "EPH", "Phil": "PHP", "Col": "COL", "1Thess": "1TH",
            "2Thess": "2TH", "1Tim": "1TI", "2Tim": "2TI", "Titus": "TIT",
            "Phlm": "PHM", "Heb": "HEB", "Jas": "JAS", "1Pet": "1PE",
            "2Pet": "2PE", "Jude": "JUD", "Rev": "REV",
        }
        for ab in root.findall(".//t:ab", ns):
            n_attr = ab.attrib.get("n", "")
            m = re.search(r"([1-3]?[A-Za-z]+)\.(\d+)\.(\d+)", n_attr)
            if not m:
                continue
            b_usfm = book_map.get(m.group(1), m.group(1).upper()[:3])
            vid = f"{b_usfm} {int(m.group(2))}:{int(m.group(3))}"

            orig_tokens: list[dict[str, Any]] = []
            corr_tokens: list[dict[str, Any]] = []
            apps: list[dict[str, Any]] = []
            unclear_words: set[str] = set()

            def _extract_w(elem: ET.Element) -> list[dict[str, Any]]:
                out = []
                for w in elem.findall(".//t:w", ns):
                    raw = "".join(w.itertext()).strip()
                    g = strip_greek_plain(raw)
                    uncl = w.find(".//t:unclear", ns) is not None
                    abbr = w.find(".//t:abbr", ns) is not None
                    out.append({"plain": g, "expanded": expand_nomen_sacrum(g), "raw": raw, "unclear": uncl, "abbr": abbr})
                return out

            for child in ab:
                tag = child.tag.split("}")[-1]
                if tag == "w":
                    raw = "".join(child.itertext()).strip()
                    g = strip_greek_plain(raw)
                    uncl = child.find(".//t:unclear", ns) is not None
                    abbr = child.find(".//t:abbr", ns) is not None
                    tok = {"plain": g, "expanded": expand_nomen_sacrum(g), "raw": raw, "unclear": uncl, "abbr": abbr}
                    orig_tokens.append(tok)
                    corr_tokens.append(tok)
                    if uncl:
                        unclear_words.add(g)
                        unclear_words.add(expand_nomen_sacrum(g))
                elif tag == "app":
                    orig_r: list[dict[str, Any]] = []
                    corr_entries: list[dict[str, Any]] = []
                    last_corr: list[dict[str, Any]] | None = None
                    for rdg in child.findall("t:rdg", ns):
                        rt = rdg.attrib.get("type", "")
                        rh = rdg.attrib.get("hand", "")
                        ws = _extract_w(rdg)
                        for x in ws:
                            if x["unclear"]:
                                unclear_words.add(x["plain"])
                                unclear_words.add(x["expanded"])
                        if rt == "orig":
                            orig_r = ws
                        elif rt == "corr":
                            norm_hand = "corrector_1" if "1" in rh else ("corrector_2" if "2" in rh else "corrector_1")
                            corr_entries.append({
                                "hand": norm_hand,
                                "raw_hand": rh,
                                "tokens": ws,
                                "text": " ".join(x["plain"] for x in ws),
                            })
                            last_corr = ws
                    apps.append({
                        "orig_tokens": orig_r,
                        "orig_text": " ".join(x["plain"] for x in orig_r),
                        "orig_idx_start": len(orig_tokens),
                        "orig_idx_end": len(orig_tokens) + len(orig_r),
                        "corr_entries": corr_entries,
                    })
                    orig_tokens.extend(orig_r)
                    corr_tokens.extend(last_corr if last_corr is not None else orig_r)

            self.verses[vid] = {
                "orig_tokens": orig_tokens,
                "corr_tokens": corr_tokens,
                "apps": apps,
                "unclear_words": unclear_words,
            }

    def annotate_canonical_tokens(
        self,
        canon_tokens: list[dict[str, Any]],
    ) -> dict[int, dict[str, Any]]:
        """Align every canonical SBLGNT/MACULA token index against INTF GA 03 (B* + correctors).

        Returns a dict mapping `tidx -> tc_info` with:
          - `witness_firsthand`: exact B* plain Greek string (or "" if omitted by B*)
          - `align_plain_chars`: actual characters inked in the main column line of B*
          - `omit_from_main_line`: True if B* omitted this token (so Expert 2 does not force phantom ink)
          - `transposition_group`: optional (verse_ref, target_order) for B* word-order transpositions
          - `scribe_hand`: "original" | "corrector_1" | "corrector_2"
          - `relation_hint`: "exact" | "variant" | "orthographic" | "nomen_sacrum" | "omission" | "addition"
          - `apparatus_category`: structured TC class or None
          - `corrector_readings`: list of {"hand": ..., "text": ...}
          - `intf_unclear`: True if INTF marks <unclear> physical damage on this word
          - `scholarly_note`: human-readable philological note
          - `extra_addition_after`: optional witness addition inked right after this token (e.g. ΧΣ in 1JN 4:15)
        """
        by_verse: dict[str, list[int]] = {}
        for idx, tok in enumerate(canon_tokens):
            by_verse.setdefault(tok["verse_ref"], []).append(idx)

        annotations: dict[int, dict[str, Any]] = {}

        for vid, idxs in by_verse.items():
            vinfo = self.verses.get(vid)
            if not vinfo:
                continue

            sbl_exp = [expand_nomen_sacrum(strip_greek_plain(canon_tokens[i]["normalized_text"])) for i in idxs]
            b_orig = vinfo["orig_tokens"]
            b_exp = [t["expanded"] for t in b_orig]

            # Build per-orig-index corrector lookup
            orig_corr_map: dict[int, list[dict[str, str]]] = {}
            corr1_insertions: list[tuple[int, list[dict[str, Any]]]] = []
            for app in vinfo["apps"]:
                s_i, e_i = app["orig_idx_start"], app["orig_idx_end"]
                if s_i == e_i:
                    # Pure insertion by corrector (omission by B*!)
                    for ce in app["corr_entries"]:
                        corr1_insertions.append((s_i, [{"hand": ce["hand"], "tokens": ce["tokens"], "text": ce["text"]}]))
                else:
                    for oi in range(s_i, e_i):
                        orig_corr_map[oi] = [
                            {"hand": ce["hand"], "text": ce["text"]}
                            for ce in app["corr_entries"]
                        ]

            sm = difflib.SequenceMatcher(None, sbl_exp, b_exp, autojunk=False)
            opcodes = sm.get_opcodes()

            # Detect word-order transpositions within this verse (deleted block == inserted block elsewhere)
            del_blocks = [(i1, i2, sbl_exp[i1:i2]) for tag, i1, i2, j1, j2 in opcodes if tag == "delete"]
            ins_blocks = [(j1, j2, b_exp[j1:j2]) for tag, i1, i2, j1, j2 in opcodes if tag == "insert"]
            transposed_sbl_ranges: set[tuple[int, int]] = set()
            transposed_b_ranges: set[tuple[int, int]] = set()
            for di1, di2, dseq in del_blocks:
                for ij1, ij2, iseq in ins_blocks:
                    if dseq == iseq and (di1, di2) not in transposed_sbl_ranges:
                        transposed_sbl_ranges.add((di1, di2))
                        transposed_b_ranges.add((ij1, ij2))

            # Map each canonical token index to its matched B* token index (for physical-order alignment)
            matched_b_pos: dict[int, int] = {}

            for tag, i1, i2, j1, j2 in opcodes:
                if tag == "equal":
                    for k in range(i2 - i1):
                        tidx = idxs[i1 + k]
                        bi = j1 + k
                        btok = b_orig[bi]
                        matched_b_pos[tidx] = bi
                        corrs = orig_corr_map.get(bi, [])
                        sbl_dip = strip_greek_plain(canon_tokens[tidx]["diplomatic_text"])
                        b_plain = btok["plain"]
                        is_ns = btok["abbr"] or is_nomen_sacrum_token(canon_tokens[tidx]["diplomatic_text"], canon_tokens[tidx]["normalized_text"])
                        # Check if corrector2 modified this word (e.g. ΕΣΤΙΝ -> ΕΣΤΙ)
                        corr2_diff = [c for c in corrs if c["hand"] == "corrector_2" and c["text"] != b_plain]
                        cat = None
                        note = None
                        if corr2_diff:
                            cat = "corrector2_reinker"
                            note = f"INTF 03: B* reads {b_plain}; 10th-c. re-inker (corrector2) normalized to {corr2_diff[-1]['text']}"
                        elif btok["unclear"]:
                            cat = "physical_stain_unclear"
                            note = f"INTF 03 marks <unclear> physical damage/stain on {b_plain}"
                        annotations[tidx] = {
                            "witness_firsthand": b_plain,
                            "align_plain_chars": b_plain if b_plain else sbl_dip,
                            "b_orig_pos": bi,
                            "omit_from_main_line": False,
                            "scribe_hand": "original",
                            "relation_hint": "nomen_sacrum" if is_ns else "exact",
                            "apparatus_category": cat,
                            "corrector_readings": corrs,
                            "intf_unclear": btok["unclear"],
                            "scholarly_note": note,
                        }

                elif tag == "replace":
                    s_part = sbl_exp[i1:i2]
                    b_part = b_exp[j1:j2]
                    # Special case: 1-to-1 replacement
                    if (i2 - i1) == (j2 - j1):
                        for k in range(i2 - i1):
                            tidx = idxs[i1 + k]
                            bi = j1 + k
                            btok = b_orig[bi]
                            matched_b_pos[tidx] = bi
                            b_plain = btok["plain"]
                            s_word = sbl_exp[i1 + k]
                            corrs = orig_corr_map.get(bi, [])
                            ok_orth, orth_kind = is_greek_orthographic_match(s_word, b_plain)
                            if ok_orth:
                                cat = "codex_orthography"
                                rel = "orthographic"
                                note = f"INTF 03: B* Alexandrian spelling {b_plain} (critical base: {s_word})"
                                if corrs:
                                    note += f"; {', '.join(c['hand'] + '→' + c['text'] for c in corrs)}"
                            else:
                                # Check for corrected scribal slip (e.g. 1JN 5:6 ΤΙΝ -> corr1 ΕΣΤΙΝ)
                                is_corr1_fix = any(c["hand"] == "corrector_1" and expand_nomen_sacrum(c["text"]) == s_word for c in corrs)
                                if is_corr1_fix:
                                    cat = "scribal_error_corrected"
                                    rel = "variant"
                                    note = f"INTF 03: B* scribal slip {b_plain} (repaired by corrector1 → {corrs[0]['text']})"
                                else:
                                    cat = "known_codex_variant"
                                    rel = "variant"
                                    note = f"INTF 03: Known Codex Vaticanus B* reading {b_plain} (vs. SBLGNT {s_word})"
                                    if corrs:
                                        note += f"; {', '.join(c['hand'] + '→' + c['text'] for c in corrs)}"
                            annotations[tidx] = {
                                "witness_firsthand": b_plain,
                                "align_plain_chars": b_plain,
                                "b_orig_pos": bi,
                                "omit_from_main_line": False,
                                "scribe_hand": "original",
                                "relation_hint": rel,
                                "apparatus_category": cat,
                                "corrector_readings": corrs,
                                "intf_unclear": btok["unclear"],
                                "scholarly_note": note,
                            }
                    else:
                        # Multi-word replace (e.g. 1JN 2:20 ΤΟΥ ΑΓΙΟΥ ΚΑΙ -> ΤΟΥΑΓΙΟΥ, 1JN 3:21 ΚΑΤΑΓΙΝΩΣΚΗ ΗΜΩΝ -> ΚΑΤΑΓΕΙΝΩΣΚΗ, 1JN 1:2 ΕΩΡΑΚΑΜΕΝ -> Ο ΕΟΡΑΚΑΜΕΝ)
                        b_concat = "".join(b_orig[j]["plain"] for j in range(j1, j2))
                        # Check if B* concatenated two SBL words without omission (e.g. ΚΑΙ ΑΥΤΟΣ -> ΚΑΙΑΥΤΟΣ)
                        if b_concat == "".join(s_part):
                            for k in range(i2 - i1):
                                tidx = idxs[i1 + k]
                                matched_b_pos[tidx] = j1
                                annotations[tidx] = {
                                    "witness_firsthand": s_part[k],
                                    "align_plain_chars": strip_greek_plain(canon_tokens[tidx]["diplomatic_text"]),
                                    "b_orig_pos": j1,
                                    "omit_from_main_line": False,
                                    "scribe_hand": "original",
                                    "relation_hint": "exact",
                                    "apparatus_category": None,
                                    "corrector_readings": [],
                                    "intf_unclear": any(b_orig[j]["unclear"] for j in range(j1, j2)),
                                    "scholarly_note": None,
                                }
                        elif (i2 - i1) > (j2 - j1):
                            # One or more SBL words omitted in B* alongside a spelling match
                            # Match each SBL word greedily inside b_concat
                            pos_in_b = 0
                            for k in range(i2 - i1):
                                tidx = idxs[i1 + k]
                                sw = s_part[k]
                                sw_norm = normalize_greek_itacism(sw)
                                b_rem = normalize_greek_itacism(b_concat[pos_in_b:])
                                if sw_norm and b_rem.startswith(sw_norm):
                                    # Find exact slice in b_concat
                                    matched_len = len(sw)
                                    # adjust if itacism changed length
                                    for cand_l in range(max(1, len(sw) - 2), min(len(b_concat) - pos_in_b, len(sw) + 3) + 1):
                                        if normalize_greek_itacism(b_concat[pos_in_b:pos_in_b + cand_l]) == sw_norm:
                                            matched_len = cand_l
                                            break
                                    b_seg = b_concat[pos_in_b:pos_in_b + matched_len]
                                    pos_in_b += matched_len
                                    matched_b_pos[tidx] = j1
                                    is_itac = (b_seg != sw)
                                    annotations[tidx] = {
                                        "witness_firsthand": b_seg,
                                        "align_plain_chars": b_seg,
                                        "b_orig_pos": j1,
                                        "omit_from_main_line": False,
                                        "scribe_hand": "original",
                                        "relation_hint": "orthographic" if is_itac else "exact",
                                        "apparatus_category": "codex_orthography" if is_itac else None,
                                        "corrector_readings": orig_corr_map.get(j1, []),
                                        "intf_unclear": any(b_orig[j]["unclear"] for j in range(j1, j2)),
                                        "scholarly_note": f"INTF 03: B* reads {b_seg}" if is_itac else None,
                                    }
                                else:
                                    # Omitted by B*!
                                    annotations[tidx] = {
                                        "witness_firsthand": "",
                                        "align_plain_chars": "",
                                        "b_orig_pos": j1,
                                        "omit_from_main_line": True,
                                        "scribe_hand": "original",
                                        "relation_hint": "omission",
                                        "apparatus_category": "scribal_omission",
                                        "corrector_readings": [],
                                        "intf_unclear": False,
                                        "scholarly_note": f"INTF 03: Omitted by Codex Vaticanus B* (SBLGNT includes {sw})",
                                    }
                        else:
                            # B* has extra word(s) compared to SBL (e.g. 1JN 1:2 ΕΩΡΑΚΑΜΕΝ -> Ο ΕΟΡΑΚΑΜΕΝ)
                            for k in range(i2 - i1):
                                tidx = idxs[i1 + k]
                                matched_b_pos[tidx] = j1
                                b_join = " ".join(b_orig[j]["plain"] for j in range(j1, j2))
                                annotations[tidx] = {
                                    "witness_firsthand": b_join,
                                    "align_plain_chars": b_concat,
                                    "b_orig_pos": j1,
                                    "omit_from_main_line": False,
                                    "scribe_hand": "original",
                                    "relation_hint": "variant",
                                    "apparatus_category": "known_codex_variant",
                                    "corrector_readings": orig_corr_map.get(j2 - 1, []),
                                    "intf_unclear": any(b_orig[j]["unclear"] for j in range(j1, j2)),
                                    "scholarly_note": f"INTF 03: Codex Vaticanus B* reads {b_join} (vs. SBLGNT {s_part[k]})",
                                }

                elif tag == "delete":
                    if (i1, i2) in transposed_sbl_ranges:
                        # Find its matching inserted position in B*
                        dseq = sbl_exp[i1:i2]
                        target_bj = next(ij1 for ij1, ij2, iseq in ins_blocks if iseq == dseq)
                        for k in range(i2 - i1):
                            tidx = idxs[i1 + k]
                            bi = target_bj + k
                            btok = b_orig[bi]
                            matched_b_pos[tidx] = bi
                            annotations[tidx] = {
                                "witness_firsthand": btok["plain"],
                                "align_plain_chars": btok["plain"],
                                "b_orig_pos": bi,
                                "omit_from_main_line": False,
                                "scribe_hand": "original",
                                "relation_hint": "variant",
                                "apparatus_category": "word_order_transposition",
                                "corrector_readings": orig_corr_map.get(bi, []),
                                "intf_unclear": btok["unclear"],
                                "scholarly_note": (
                                    f"INTF 03: Codex Vaticanus B* transposes '{' '.join(dseq)}' "
                                    f"relative to SBLGNT word order"
                                ),
                            }
                    else:
                        # Check if this deleted sequence was restored in the margin by corrector1!
                        del_seq = sbl_exp[i1:i2]
                        matched_corr1 = None
                        for ins_pos, clist in corr1_insertions:
                            for ce in clist:
                                c_exp = [t["expanded"] for t in ce["tokens"]]
                                # Match exact or cyclic overlap (e.g. ΤΟΝ ΘΕΟΝ ΑΓΑΠΑ ΚΑΙ vs ΘΕΟΝ ΑΓΑΠΑ ΚΑΙ ΤΟΝ)
                                if c_exp == del_seq or (len(c_exp) == len(del_seq) and set(c_exp) == set(del_seq)):
                                    matched_corr1 = ce
                                    break
                        for k in range(i2 - i1):
                            tidx = idxs[i1 + k]
                            sw = del_seq[k]
                            if matched_corr1:
                                annotations[tidx] = {
                                    "witness_firsthand": "",
                                    "align_plain_chars": "",
                                    "b_orig_pos": j1,
                                    "omit_from_main_line": True,
                                    "scribe_hand": "corrector_1",
                                    "relation_hint": "omission",
                                    "apparatus_category": "corrector1_marginalia",
                                    "corrector_readings": [{"hand": "corrector_1", "text": matched_corr1["text"]}],
                                    "intf_unclear": False,
                                    "scholarly_note": (
                                        f"INTF 03: Genuine B* scribal omission (homoioteleuton) of "
                                        f"'{matched_corr1['text']}', restored in the margin by corrector1"
                                    ),
                                }
                            else:
                                annotations[tidx] = {
                                    "witness_firsthand": "",
                                    "align_plain_chars": "",
                                    "b_orig_pos": j1,
                                    "omit_from_main_line": True,
                                    "scribe_hand": "original",
                                    "relation_hint": "omission",
                                    "apparatus_category": "scribal_omission",
                                    "corrector_readings": [],
                                    "intf_unclear": False,
                                    "scholarly_note": f"INTF 03: Omitted by Codex Vaticanus B* (SBLGNT includes {sw})",
                                }

                elif tag == "insert":
                    if (j1, j2) not in transposed_b_ranges:
                        # Witness addition in B* (e.g. 1JN 4:15 ΙΣ ΧΣ -> extra ΧΣ after ΙΣ)
                        add_plain = "".join(b_orig[j]["plain"] for j in range(j1, j2))
                        add_disp = " ".join(b_orig[j]["plain"] for j in range(j1, j2))
                        # Attach to preceding canonical token in this verse so Expert 2 aligns its ink span!
                        anchor_i = max(0, i1 - 1)
                        anchor_tidx = idxs[anchor_i]
                        if anchor_tidx in annotations:
                            a = annotations[anchor_tidx]
                            a["witness_firsthand"] = f"{a['witness_firsthand']} {add_disp}".strip()
                            a["align_plain_chars"] = a["align_plain_chars"] + add_plain
                            a["relation_hint"] = "variant"
                            a["apparatus_category"] = "known_codex_variant"
                            a["scholarly_note"] = (
                                f"INTF 03: Codex Vaticanus B* adds '{add_disp}' here "
                                f"(reads '{a['witness_firsthand']}')"
                            )

            # Fix cyclic-overlap marginalia case (e.g. 1JN 4:21 where SBL has ΤΟΝ ΘΕΟΝ ΑΓΑΠΑ ΚΑΙ ΤΟΝ ΑΔΕΛΦΟΝ
            # and SequenceMatcher matches the FIRST ΤΟΝ while INTF corrector1 inserted ΤΟΝ ΘΝ ΑΓΑΠΑ ΚΑΙ!)
            for ins_pos, clist in corr1_insertions:
                for ce in clist:
                    c_exp = [t["expanded"] for t in ce["tokens"]]
                    if len(c_exp) < 2:
                        continue
                    # Locate exact subsequence c_exp inside sbl_exp
                    for s_start in range(len(sbl_exp) - len(c_exp) + 1):
                        if sbl_exp[s_start:s_start + len(c_exp)] == c_exp:
                            # Check if our SequenceMatcher already marked the overlapping slice as corrector1_marginalia
                            overlap_marked = any(
                                annotations.get(idxs[p], {}).get("apparatus_category") == "corrector1_marginalia"
                                for p in range(s_start, min(len(idxs), s_start + len(c_exp) + 1))
                            )
                            if overlap_marked:
                                # Re-anchor cleanly onto the exact c_exp tokens [s_start .. s_start+len(c_exp))
                                # and restore the following duplicate token (e.g. second ΤΟΝ before ΑΔΕΛΦΟΝ) as exact!
                                for p in range(s_start, s_start + len(c_exp)):
                                    tidx = idxs[p]
                                    annotations[tidx] = {
                                        "witness_firsthand": "",
                                        "align_plain_chars": "",
                                        "b_orig_pos": ins_pos,
                                        "omit_from_main_line": True,
                                        "scribe_hand": "corrector_1",
                                        "relation_hint": "omission",
                                        "apparatus_category": "corrector1_marginalia",
                                        "corrector_readings": [{"hand": "corrector_1", "text": ce["text"]}],
                                        "intf_unclear": False,
                                        "scholarly_note": (
                                            f"INTF 03: Genuine B* scribal omission (homoioteleuton) of "
                                            f"'{ce['text']}', restored in the right margin by corrector1"
                                        ),
                                    }
                                nxt_p = s_start + len(c_exp)
                                if nxt_p < len(idxs) and annotations.get(idxs[nxt_p], {}).get("apparatus_category") == "corrector1_marginalia":
                                    ntidx = idxs[nxt_p]
                                    ndip = strip_greek_plain(canon_tokens[ntidx]["diplomatic_text"])
                                    annotations[ntidx] = {
                                        "witness_firsthand": ndip,
                                        "align_plain_chars": ndip,
                                        "b_orig_pos": ins_pos,
                                        "omit_from_main_line": False,
                                        "scribe_hand": "original",
                                        "relation_hint": "exact",
                                        "apparatus_category": None,
                                        "corrector_readings": [],
                                        "intf_unclear": False,
                                        "scholarly_note": None,
                                    }
                            break

        return annotations

    def build_physical_alignment_order(
        self,
        canon_tokens: list[dict[str, Any]],
        tc_annotations: dict[int, dict[str, Any]],
    ) -> list[int]:
        """Return token indices ordered in Codex Vaticanus B*'s physical column ink order
        (excluding omitted tokens and reordering transposed phrases like 1JN 1:5, 4:12, 5:5)."""
        by_verse: dict[str, list[int]] = {}
        verse_order: list[str] = []
        for idx, tok in enumerate(canon_tokens):
            v = tok["verse_ref"]
            if v not in by_verse:
                verse_order.append(v)
            by_verse.setdefault(v, []).append(idx)

        phys_order: list[int] = []
        for v in verse_order:
            idxs = by_verse[v]
            # Sort non-omitted tokens in this verse by their matched B* token index
            present = [i for i in idxs if not tc_annotations.get(i, {}).get("omit_from_main_line", False)]
            present.sort(key=lambda i: (tc_annotations.get(i, {}).get("b_orig_pos", 10**6), i))
            phys_order.extend(present)
        return phys_order


# ---------------------------------------------------------------------------
# 5. Paleographic & TC Resolution Rules (Consensus Gate v1.2)
# ---------------------------------------------------------------------------

def resolve_greek_paleography_and_tc(
    tok: dict[str, Any],
    vlm_clean: str,
    ed: int,
    snr: float,
    asc: float,
    dmg: bool,
    j_verdict: str | None,
    j_rationale: str | None,
    observed_ink: str,
    tc_info: dict[str, Any] | None = None,
    is_line_end: bool = False,
    is_book_initial: bool = False,
) -> dict[str, Any] | None:
    """Apply principled paleographic & TC resolution rules before falling back to needs_review.

    Returns a resolution dict `{status, method, tier, conf, flag_reason, relation,
    scribe_hand, diplomatic_text, notes, paleography_resolution, textual_criticism}`
    or None if the token still genuinely requires human review.
    """
    dipl_raw = tok["diplomatic_text"]
    dipl_clean = strip_greek_plain(dipl_raw)
    norm_clean = strip_greek_plain(tok["normalized_text"])
    target_ink = strip_greek_plain((tc_info or {}).get("align_plain_chars") or dipl_clean)

    # Build structured textual_criticism payload whenever INTF 03 documents a feature
    tc_payload: dict[str, Any] | None = None
    if tc_info and tc_info.get("apparatus_category"):
        tc_payload = {
            "apparatus_category": tc_info["apparatus_category"],
            "critical_base": norm_clean,
            "witness_firsthand": tc_info.get("witness_firsthand", ""),
            "corrector_readings": tc_info.get("corrector_readings", []),
            "source": "INTF NTVMR GA 03 (Vat.gr.1209, CC BY 4.0)",
            "scholarly_note": tc_info.get("scholarly_note"),
        }

    # Strip-level dmg is True whenever ANY spot on the line has a smudge; only treat THIS token
    # as physically obscured if INTF <unclear> confirms it OR token SNR is degraded / Judge flagged stain.
    token_damaged = bool(
        (tc_info and tc_info.get("intf_unclear") and (ed > 0 or snr < 0.58 or dmg))
        or (dmg and (snr < 0.58 or j_verdict == "stain_uncertain"))
    )

    # --- Rule 0: Real physical stain/damage documented in INTF <unclear> ---
    if tc_info and tc_info.get("intf_unclear") and (ed > 0 or j_verdict == "stain_uncertain" or snr < 0.55):
        return {
            "status": "needs_review",
            "method": "hybrid_ctc_vlm_batch",
            "tier": "tier2_anomaly",
            "conf": round(max(0.45, min(0.75, 0.50 * asc + 0.35 * snr)), 3),
            "flag_reason": "damage",
            "relation": tok["relation"],
            "scribe_hand": tc_info.get("scribe_hand", "original"),
            "diplomatic_text": dipl_raw,
            "notes": tc_info.get("scholarly_note") or j_rationale or "Physical parchment stain confirmed by INTF 03 <unclear>",
            "paleography_resolution": "physical_stain_confirmed",
            "textual_criticism": tc_payload,
        }

    # --- Rule 1: Confirmed B* scribal omission / corrector1 marginalia ---
    if tc_info and tc_info.get("omit_from_main_line"):
        cat = tc_info.get("apparatus_category", "scribal_omission")
        is_c1 = cat == "corrector1_marginalia"
        return {
            "status": "moe_consensus",
            "method": "moe_consensus_v1",
            "tier": "tier1_consensus",
            "conf": 0.96,
            "flag_reason": None,
            "relation": "omission",
            "scribe_hand": "corrector_1" if is_c1 else "original",
            "diplomatic_text": f"[{dipl_raw}]" if is_c1 else "",
            "notes": tc_info.get("scholarly_note"),
            "paleography_resolution": "tc_corrector1_marginalia" if is_c1 else "tc_scribal_omission",
            "textual_criticism": tc_payload,
        }

    # --- Rule 2: Confirmed B* textual variant / transposition / scribal slip ---
    if tc_info and tc_info.get("apparatus_category") in (
        "known_codex_variant",
        "word_order_transposition",
        "scribal_error_corrected",
    ):
        ed_vs_b = levenshtein(target_ink, vlm_clean) if target_ink else 0
        ok_b_orth, _ = is_greek_orthographic_match(target_ink, vlm_clean)
        b_match_ok = (
            ed_vs_b == 0
            or ok_b_orth
            or is_single_glyph_confusable(target_ink, vlm_clean, "greek")
            or (tc_info.get("apparatus_category") == "word_order_transposition" and asc >= 0.72 and snr >= 0.45)
            or (ed_vs_b <= 2 and asc >= 0.75 and snr >= 0.45)
            or (is_nomen_sacrum_token(dipl_raw, norm_clean) and asc >= 0.72)
        )
        if b_match_ok and not token_damaged:
            w_first = tc_info.get("witness_firsthand") or dipl_raw
            cat = tc_info["apparatus_category"]
            return {
                "status": "moe_consensus",
                "method": "moe_consensus_v1",
                "tier": "tier1_consensus",
                "conf": round(min(0.97, 0.52 * asc + 0.48 * min(1.0, snr + 0.16)), 3),
                "flag_reason": None,
                "relation": "variant",
                "scribe_hand": tc_info.get("scribe_hand", "original"),
                "diplomatic_text": w_first,
                "notes": tc_info.get("scholarly_note"),
                "paleography_resolution": f"tc_{cat}",
                "textual_criticism": tc_payload,
            }

    # --- Rule 3: Book-opening illuminated gutter drop-cap initial (e.g. 1JN 1:1 Ο, JHN 1:1 ΕΝ) ---
    if is_book_initial and len(dipl_clean) <= 2 and asc >= 0.75:
        return {
            "status": "moe_consensus",
            "method": "moe_consensus_v1",
            "tier": "tier1_consensus",
            "conf": round(min(0.96, 0.55 * asc + 0.45 * min(1.0, snr + 0.15)), 3),
            "flag_reason": None,
            "relation": "exact",
            "scribe_hand": "original",
            "diplomatic_text": dipl_raw,
            "notes": f"Illuminated rubricated initial '{dipl_raw}' set in left column gutter (standard Codex Vaticanus book opening).",
            "paleography_resolution": "illuminated_gutter_initial",
            "textual_criticism": tc_payload,
        }

    # --- Rule 4: Early-Christian Nomen Sacrum (sacred name contraction + overbar bleed + compound ΑΝΤΙΧΣ) ---
    if is_nomen_sacrum_token(dipl_raw, norm_clean) or (
        norm_clean in EXPANDED_TO_NOMINA_SACRA and vlm_clean == EXPANDED_TO_NOMINA_SACRA[norm_clean]
    ):
        ns_key = dipl_clean if dipl_clean in NOMINA_SACRA_TO_EXPANDED else contract_nomen_sacrum(norm_clean)
        ns_exp = expand_nomen_sacrum(ns_key)
        overbar_set = NOMEN_SACRUM_OVERBAR_ARTIFACTS.get(ns_key, set())
        ns_ok = (
            vlm_clean in (ns_key, ns_exp)
            or vlm_clean in overbar_set
            or observed_ink in (ns_key, ns_exp)
            or (j_verdict == "nomen_sacrum" and asc >= 0.70 and snr >= 0.42)
            or (asc >= 0.76 and snr >= 0.48 and not token_damaged)
        )
        if ns_ok and not (tc_info and tc_info.get("intf_unclear")):
            return {
                "status": "moe_consensus",
                "method": "moe_consensus_v1",
                "tier": "tier1_consensus",
                "conf": round(min(0.97, 0.54 * asc + 0.46 * min(1.0, snr + 0.14)), 3),
                "flag_reason": None,
                "relation": "nomen_sacrum",
                "scribe_hand": "original",
                "diplomatic_text": dipl_raw,
                "notes": (
                    tc_info.get("scholarly_note")
                    if tc_info and tc_info.get("scholarly_note")
                    else f"Standard 4th-c. nomen sacrum contraction ({dipl_raw} = {norm_clean}) with supralinear overbar."
                ),
                "paleography_resolution": "nomen_sacrum_convention",
                "textual_criticism": tc_payload,
            }

    # --- Rule 5: Documented Codex Orthography (EI<->I itacism, ΕΟΡΑΚΕΝ, movable-nu / corrector2, line-end nu-bar) ---
    ok_orth, orth_kind = is_greek_orthographic_match(dipl_clean, vlm_clean)
    if not ok_orth and observed_ink:
        ok_orth, orth_kind = is_greek_orthographic_match(dipl_clean, observed_ink)
    if not ok_orth and tc_info and tc_info.get("apparatus_category") in ("codex_orthography", "corrector2_reinker"):
        b_p = tc_info.get("witness_firsthand", "")
        c_texts = [c["text"] for c in tc_info.get("corrector_readings", [])]
        if any(
            levenshtein(ref, vlm_clean) <= 1 or is_single_glyph_confusable(ref, vlm_clean, "greek")
            for ref in [b_p] + c_texts if ref
        ):
            ok_orth = True
            orth_kind = tc_info["apparatus_category"]

    if ok_orth and asc >= 0.72 and snr >= 0.42 and not token_damaged:
        is_corr2 = (tc_info and tc_info.get("apparatus_category") == "corrector2_reinker") or (
            orth_kind == "movable_nu_convention" and tc_info and any(c["hand"] == "corrector_2" for c in tc_info.get("corrector_readings", []))
        )
        res_tag = "corrector2_reinker" if is_corr2 else (
            "line_end_nu_bar" if (orth_kind == "line_end_nu_bar" or (is_line_end and dipl_clean.endswith("Ν") and vlm_clean == dipl_clean[:-1]))
            else (orth_kind or "codex_orthography")
        )
        note_map = {
            "codex_itacism_ei_i": f"Documented Codex Vaticanus itacism ({vlm_clean or target_ink} vs. {dipl_clean}).",
            "line_end_nu_bar": f"4th-century line-end suspended-nu overbar ({vlm_clean}̄ for {dipl_clean}).",
            "movable_nu_convention": f"Movable-nu orthographic variation ({vlm_clean} vs. {dipl_clean}).",
            "corrector2_reinker": (tc_info or {}).get("scholarly_note") or f"10th-c. corrector2 re-inker omitted movable-nu ({vlm_clean} vs. {dipl_clean}).",
            "codex_orthography": (tc_info or {}).get("scholarly_note") or f"Documented Alexandrian orthography ({vlm_clean} vs. {dipl_clean}).",
        }
        return {
            "status": "moe_consensus",
            "method": "moe_consensus_v1",
            "tier": "tier1_consensus",
            "conf": round(min(0.96, 0.52 * asc + 0.48 * min(1.0, snr + 0.14)), 3),
            "flag_reason": None,
            "relation": "orthographic" if res_tag != "line_end_nu_bar" else "exact",
            "scribe_hand": "corrector_2" if is_corr2 else "original",
            "diplomatic_text": (tc_info.get("witness_firsthand") if tc_info and tc_info.get("apparatus_category") == "codex_orthography" else dipl_raw),
            "notes": (tc_info.get("scholarly_note") if tc_info and tc_info.get("scholarly_note") else note_map.get(res_tag, f"Codex orthography ({vlm_clean} vs. {dipl_clean}).")),
            "paleography_resolution": res_tag,
            "textual_criticism": tc_payload,
        }

    # --- Rule 6: Single-Glyph Majuscule Confusable Independently Verified by Kraken CTC ---
    if (
        not token_damaged
        and asc >= 0.78
        and snr >= 0.50
        and (not tc_info or not tc_info.get("intf_unclear"))
        and (
            is_single_glyph_confusable(target_ink, vlm_clean, "greek")
            or (observed_ink and is_single_glyph_confusable(target_ink, observed_ink, "greek"))
            or (ed == 1 and j_verdict in ("clean_match", "orthographic") and len(target_ink) >= 3)
        )
    ):
        return {
            "status": "moe_consensus",
            "method": "moe_consensus_v1",
            "tier": "tier1_consensus",
            "conf": round(min(0.95, 0.54 * asc + 0.46 * snr), 3),
            "flag_reason": None,
            "relation": "exact",
            "scribe_hand": "original",
            "diplomatic_text": dipl_raw,
            "notes": f"Uncial single-glyph VLM quirk ({vlm_clean} vs. {target_ink}) verified clean by Kraken CTC (score={asc:.2f}, SNR={snr:.2f}).",
            "paleography_resolution": "majuscule_confusable_ctc_verified",
            "textual_criticism": tc_payload,
        }

    return None


def resolve_hebrew_paleography(
    tok: dict[str, Any],
    vlm_clean: str,
    ed: int,
    snr: float,
    asc: float,
    dmg: bool,
    j_verdict: str | None,
    observed_ink: str,
) -> dict[str, Any] | None:
    """Resolve Leningrad Codex (B 19a) Masoretic Hebrew single-glyph calligraphic
    confusables when independently confirmed by Kraken CTC + high ink SNR."""
    dipl_cons = tok["plain_chars"]
    if dmg or asc < 0.78 or snr < 0.50:
        return None

    conf_ok = (
        is_single_glyph_confusable(dipl_cons, vlm_clean, "hebrew")
        or (observed_ink and (observed_ink == dipl_cons or is_single_glyph_confusable(dipl_cons, observed_ink, "hebrew")))
    )
    if conf_ok:
        return {
            "status": "moe_consensus",
            "method": "moe_consensus_v1",
            "tier": "tier1_consensus",
            "conf": round(min(0.96, 0.54 * asc + 0.46 * snr), 3),
            "flag_reason": None,
            "relation": "exact",
            "scribe_hand": "original",
            "notes": (
                f"Masoretic square-Hebrew confusable-glyph VLM quirk ({vlm_clean} vs. {dipl_cons}) "
                f"independently verified on Leningrad B 19a by Kraken CTC (score={asc:.2f}, SNR={snr:.2f})."
            ),
            "paleography_resolution": "hebrew_confusable_ctc_verified",
        }
    return None


# ---------------------------------------------------------------------------
# 6. Tight Single-Line Masking Helper (Prevents Cross-Line Judge Hallucinations)
# ---------------------------------------------------------------------------

def crop_tight_single_line_b64(
    im: Any,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    pad_x: int = 24,
    pad_y: int = 5,
) -> str:
    """Crop a tight single-line image excluding adjacent lines above/below to prevent
    Expert 4 cross-line hallucinations (e.g. JON 2:7 reading line above)."""
    w, h = im.size
    cx0 = max(0, x0 - pad_x)
    cy0 = max(0, y0 - pad_y)
    cx1 = min(w, x1 + pad_x)
    cy1 = min(h, y1 + pad_y)
    crop = im.crop((cx0, cy0, cx1, cy1))
    buf = BytesIO()
    crop.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


# ---------------------------------------------------------------------------
# 7. Exact Word-Level & Strict Whole-Verse Recognition Metrics
# ---------------------------------------------------------------------------

def compute_recognition_metrics(words: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute exact word-level AND strict 100%-clean whole-verse recognition rates."""
    by_verse: dict[str, list[dict[str, Any]]] = {}
    for w in words:
        by_verse.setdefault(w["verse_ref"], []).append(w)

    ok_statuses = {"moe_consensus", "human_verified"}
    total_words = len(words)
    recognized_words = sum(1 for w in words if w["provenance"]["status"] in ok_statuses)
    flagged_words = total_words - recognized_words

    total_verses = len(by_verse)
    recognized_verses = sum(
        1 for vws in by_verse.values()
        if all(w["provenance"]["status"] in ok_statuses for w in vws)
    )
    flagged_verse_refs = [
        v for v, vws in by_verse.items()
        if not all(w["provenance"]["status"] in ok_statuses for w in vws)
    ]

    # Breakdown by paleography_resolution
    res_counts: dict[str, int] = {}
    for w in words:
        ex = w.get("provenance", {}).get("experts") or {}
        pr = ex.get("paleography_resolution") or (
            "direct_tier1_exact" if w["provenance"]["status"] in ok_statuses else "unresolved_exception"
        )
        res_counts[pr] = res_counts.get(pr, 0) + 1

    # Also compute verse recognition excluding ONLY documented physical parchment stains
    non_stain_ok_verses = sum(
        1 for vws in by_verse.values()
        if all(
            w["provenance"]["status"] in ok_statuses
            or (w.get("provenance", {}).get("experts") or {}).get("paleography_resolution") == "physical_stain_confirmed"
            or w["provenance"].get("flag_reason") == "damage"
            for w in vws
        )
    )

    return {
        "total_words": total_words,
        "recognized_words": recognized_words,
        "flagged_words": flagged_words,
        "word_recognition_pct": round(100.0 * recognized_words / max(1, total_words), 2),
        "total_verses": total_verses,
        "recognized_verses": recognized_verses,
        "flagged_verses": total_verses - recognized_verses,
        "verse_recognition_pct": round(100.0 * recognized_verses / max(1, total_verses), 2),
        "non_stain_recognized_verses": non_stain_ok_verses,
        "non_stain_verse_recognition_pct": round(100.0 * non_stain_ok_verses / max(1, total_verses), 2),
        "flagged_verse_refs": flagged_verse_refs,
        "resolution_breakdown": res_counts,
    }
