#!/usr/bin/env python3
"""Unit tests for Scripture Pixels v1.2 Paleography & Textual Criticism engine."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

from paleography_tc import (  # noqa: E402
    IntfApparatus,
    compute_recognition_metrics,
    is_greek_orthographic_match,
    is_nomen_sacrum_token,
    is_single_glyph_confusable,
    resolve_greek_paleography_and_tc,
    resolve_hebrew_paleography,
)


class TestPaleographyAndTC(unittest.TestCase):
    def test_nomen_sacrum_recognition(self) -> None:
        self.assertTrue(is_nomen_sacrum_token("Θ̅Υ̅", "Θεοῦ"))
        self.assertTrue(is_nomen_sacrum_token("Ι̅Σ̅", "Ἰησοῦς"))
        self.assertFalse(is_nomen_sacrum_token("ΛΟΓΟΣ", "λόγος"))

        tok = {"diplomatic_text": "Θ̅Υ̅", "normalized_text": "Θεοῦ", "relation": "nomen_sacrum"}
        res = resolve_greek_paleography_and_tc(
            tok=tok, vlm_clean="ΟΥ", ed=1, snr=0.72, asc=0.84, dmg=False,
            j_verdict="nomen_sacrum", j_rationale=None, observed_ink="ΘΥ",
        )
        self.assertIsNotNone(res)
        self.assertEqual(res["status"], "moe_consensus")
        self.assertEqual(res["paleography_resolution"], "nomen_sacrum_convention")

    def test_greek_orthography_and_nu_bar(self) -> None:
        self.assertEqual(is_greek_orthographic_match("ΑΛΗΘΙΝΟΝ", "ΑΛΗΘΕΙΝΟΝ"), (True, "codex_itacism_ei_i"))
        self.assertEqual(is_greek_orthographic_match("ΨΕΥΣΤΗΝ", "ΨΕΥΣΤΗ"), (True, "line_end_nu_bar"))
        self.assertEqual(is_greek_orthographic_match("ΕΣΤΙΝ", "ΕΣΤΙ"), (True, "movable_nu_convention"))
        self.assertEqual(is_greek_orthographic_match("ΕΩΡΑΚΕΝ", "ΕΟΡΑΚΕ"), (True, "codex_itacism_and_nu"))
        self.assertEqual(is_greek_orthographic_match("ΑΙΩΝΙΟΝ", "ΑΙΩΝΙ"), (True, "line_end_nu_bar"))

    def test_single_glyph_confusables(self) -> None:
        # Greek uncial confusables & doubled stroke
        self.assertTrue(is_single_glyph_confusable("ΑΓΑΠΗ", "ΑΠΑΠΗ", "greek"))
        self.assertTrue(is_single_glyph_confusable("ΜΕΙΖΩΝ", "ΜΕΙΖΖΩΝ", "greek"))
        # Hebrew Masoretic square confusables
        self.assertTrue(is_single_glyph_confusable("עברו", "עבדו", "hebrew"))
        self.assertTrue(is_single_glyph_confusable("ויקם", "ויקס", "hebrew"))
        self.assertTrue(is_single_glyph_confusable("מחיי", "מחתי", "hebrew"))
        self.assertTrue(is_single_glyph_confusable("מצרה", "מענה", "hebrew"))

    def test_hebrew_resolver_respects_damage(self) -> None:
        tok = {"plain_chars": "ויקם", "diplomatic_text": "וַיָּ֣קָם", "relation": "exact"}
        ok = resolve_hebrew_paleography(tok, "ויקס", 1, 0.85, 0.92, False, None, "")
        self.assertIsNotNone(ok)
        self.assertEqual(ok["status"], "moe_consensus")
        # Must NOT auto-resolve when physical damage flag is set
        blocked = resolve_hebrew_paleography(tok, "ויקס", 1, 0.85, 0.92, True, None, "")
        self.assertIsNone(blocked)

    def test_tc_variant_and_stain_preservation(self) -> None:
        # Known B* variant ΧΑΡΙΣΜΑ vs SBLGNT ΧΡΙΣΜΑ resolves with TC metadata
        tok = {"diplomatic_text": "ΧΡΙΣΜΑ", "normalized_text": "χρίσμα", "relation": "exact"}
        tc_info = {
            "apparatus_category": "known_codex_variant",
            "witness_firsthand": "ΧΑΡΙΣΜΑ",
            "align_plain_chars": "ΧΑΡΙΣΜΑ",
            "corrector_readings": [],
            "intf_unclear": False,
            "scribe_hand": "original",
            "scholarly_note": "INTF 03: B* reads ΧΑΡΙΣΜΑ",
        }
        res = resolve_greek_paleography_and_tc(
            tok=tok, vlm_clean="ΧΑΡΙΣΜΑ", ed=0, snr=0.80, asc=0.91, dmg=False,
            j_verdict=None, j_rationale=None, observed_ink="", tc_info=tc_info,
        )
        self.assertIsNotNone(res)
        self.assertEqual(res["status"], "moe_consensus")
        self.assertEqual(res["diplomatic_text"], "ΧΑΡΙΣΜΑ")
        self.assertEqual(res["textual_criticism"]["apparatus_category"], "known_codex_variant")

        # Confirmed INTF <unclear> stain MUST stay needs_review (honest exception!)
        tok_stain = {"diplomatic_text": "ΤΗΝ", "normalized_text": "τὴν", "relation": "exact"}
        tc_stain = {
            "apparatus_category": "physical_stain_unclear",
            "witness_firsthand": "ΤΗΝ",
            "align_plain_chars": "ΤΗΝ",
            "corrector_readings": [],
            "intf_unclear": True,
            "scribe_hand": "original",
            "scholarly_note": "INTF 03 marks <unclear>",
        }
        res_s = resolve_greek_paleography_and_tc(
            tok=tok_stain, vlm_clean="ΤΑΧΝ", ed=2, snr=0.45, asc=0.72, dmg=True,
            j_verdict="stain_uncertain", j_rationale="Stain", observed_ink="ΤΑΧΝ", tc_info=tc_stain,
        )
        self.assertIsNotNone(res_s)
        self.assertEqual(res_s["status"], "needs_review")
        self.assertEqual(res_s["flag_reason"], "damage")

    def test_verse_recognition_metrics(self) -> None:
        words = [
            {"verse_ref": "1JN 1:1", "provenance": {"status": "moe_consensus", "experts": {"paleography_resolution": "direct_tier1_exact"}}},
            {"verse_ref": "1JN 1:1", "provenance": {"status": "moe_consensus", "experts": {"paleography_resolution": "nomen_sacrum_convention"}}},
            {"verse_ref": "1JN 1:2", "provenance": {"status": "moe_consensus", "experts": {"paleography_resolution": "direct_tier1_exact"}}},
            {"verse_ref": "1JN 1:2", "provenance": {"status": "needs_review", "flag_reason": "damage", "experts": {"paleography_resolution": "physical_stain_confirmed"}}},
        ]
        m = compute_recognition_metrics(words)
        self.assertEqual(m["total_verses"], 2)
        self.assertEqual(m["recognized_verses"], 1)
        self.assertEqual(m["verse_recognition_pct"], 50.0)
        self.assertEqual(m["non_stain_verse_recognition_pct"], 100.0)


if __name__ == "__main__":
    unittest.main()
