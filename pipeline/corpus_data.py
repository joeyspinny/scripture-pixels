"""Canonical diplomatic + Clear-Bible MACULA BCVWW data for Scripture Pixels PoC witnesses.

Witness 1: Leningrad Codex B19a, fol. 1v (Genesis 1:1-5, Masoretic Hebrew OT, RTL)
Witness 2: Codex Vaticanus (Vat.gr.1209), p. 1349 (John 1:1-8, Greek Majuscule NT, LTR)
"""

LENINGRAD_GEN_1_1_5 = {
    "witness": {
        "witness_id": "leningrad_codex",
        "name": "Leningrad Codex (Codex Leningradensis)",
        "shelfmark": "National Library of Russia, Firkovich B 19a",
        "tradition": "OT",
        "language": "hbo",
        "script": "square_hebrew",
        "date_range": "c. 1008–1009 CE",
        "holding_institution": "National Library of Russia (St. Petersburg)",
        "license_note": "Public Domain archival scan via Wikimedia Commons; standoff alignment data CC0-1.0.",
        "reading_direction": "rtl",
        "catalog_uri": "https://commons.wikimedia.org/wiki/File:Leningrad_Codex_Folio_001b.jpg",
    },
    "surface": {
        "surface_id": "leningrad-b19a-f1v",
        "folio": "fol. 1v (001b)",
        "iiif_manifest": None,
        "iiif_canvas": "https://commons.wikimedia.org/wiki/File:Leningrad_Codex_Folio_001b.jpg",
        "iiif_image_service": None,
        "fallback_image_url": "images/leningrad_001b.jpg",
        "copyright_note": (
            "Public domain photograph of Codex Leningradensis (B 19a, fol. 1v) sourced from Wikimedia Commons. "
            "Standoff word-pixel alignment coordinates released under CC0-1.0."
        ),
    },
    # Each entry: (verse_ref, canonical_word_ids, diplomatic_text, normalized_text, lemma, gloss_en, strongs, morphology, relation, notes)
    "tokens": [
        # Line 0
        ("GEN 1:1", ["o010010010011", "o010010010012"], "בְּרֵאשִׁ֖ית", "בְּרֵאשִׁית", "רֵאשִׁית", "In beginning", "H9003+H7225", "R+Ncfsa", "exact", None),
        ("GEN 1:1", ["o010010010021"], "בָּרָ֣א", "בָּרָא", "בָּרָא", "created", "H1254", "Vqp3ms", "exact", None),
        ("GEN 1:1", ["o010010010031"], "אֱלֹהִ֑ים", "אֱלֹהִים", "אֱלֹהִים", "God", "H0430", "Ncmpa", "exact", "Calligraphic elongated lamed ascender into upper margin"),
        # Line 1
        ("GEN 1:1", ["o010010010041"], "אֵ֥ת", "אֵת", "אֵת", "[OBJ]", "H0853", "To", "exact", None),
        ("GEN 1:1", ["o010010010051", "o010010010052"], "הַשָּׁמַ֖יִם", "הַשָּׁמַיִם", "שָׁמַיִם", "the heavens", "H9009+H8064", "Td+Ncmpa", "exact", None),
        ("GEN 1:1", ["o010010010061", "o010010010062"], "וְאֵ֥ת", "וְאֵת", "אֵת", "and [OBJ]", "H9001+H0853", "C+To", "exact", None),
        ("GEN 1:1", ["o010010010071", "o010010010072"], "הָאָֽרֶץ׃", "הָאָרֶץ", "אֶרֶץ", "the earth", "H9009+H0776", "Td+Ncbsa", "exact", None),
        # Line 2
        ("GEN 1:2", ["o010010020011", "o010010020012", "o010010020013"], "וְהָאָ֗רֶץ", "וְהָאָרֶץ", "אֶרֶץ", "And the earth", "H9001+H9009+H0776", "C+Td+Ncbsa", "exact", None),
        ("GEN 1:2", ["o010010020021"], "הָיְתָ֥ה", "הָיְתָה", "הָיָה", "was", "H1961", "Vqp3fs", "exact", None),
        ("GEN 1:2", ["o010010020031"], "תֹ֙הוּ֙", "תֹהוּ", "תֹּהוּ", "formlessness", "H8414", "Ncmsa", "exact", None),
        ("GEN 1:2", ["o010010020041", "o010010020042"], "וָבֹ֔הוּ", "וָבֹהוּ", "בֹּהוּ", "and void", "H9001+H0922", "C+Ncmsa", "exact", None),
        # Line 3
        ("GEN 1:2", ["o010010020051", "o010010020052"], "וְחֹ֖שֶׁךְ", "וְחֹשֶׁךְ", "חֹשֶׁךְ", "and darkness", "H9001+H2822", "C+Ncmsa", "exact", None),
        ("GEN 1:2", ["o010010020061", "o010010020071"], "עַל־פְּנֵ֣י", "עַל־פְּנֵי", "עַל + פָּנִים", "over face of", "H5921+H6440", "R+Ncbpc", "exact", "Maqqef-joined graphic unit spanning two MACULA words"),
        ("GEN 1:2", ["o010010020081"], "תְה֑וֹם", "תְהוֹם", "תְּהוֹם", "deep", "H8415", "Ncbsa", "exact", None),
        ("GEN 1:2", ["o010010020091", "o010010020092"], "וְר֣וּחַ", "וְרוּחַ", "רוּחַ", "and Spirit of", "H9001+H7307", "C+Ncbsc", "exact", None),
        # Line 4
        ("GEN 1:2", ["o010010020101"], "אֱלֹהִ֔ים", "אֱלֹהִים", "אֱלֹהִים", "God", "H0430", "Ncmpa", "exact", None),
        ("GEN 1:2", ["o010010020111"], "מְרַחֶ֖פֶת", "מְרַחֶפֶת", "רָחַף", "hovering", "H7363", "Vprfsa", "exact", None),
        ("GEN 1:2", ["o010010020121", "o010010020131"], "עַל־פְּנֵ֥י", "עַל־פְּנֵי", "עַל + פָּנִים", "over face of", "H5921+H6440", "R+Ncbpc", "exact", "Maqqef-joined graphic unit"),
        # Line 5
        ("GEN 1:2", ["o010010020141", "o010010020142"], "הַמָּֽיִם׃", "הַמָּיִם", "מַיִם", "the waters", "H9009+H4325", "Td+Ncmpa", "exact", None),
        ("GEN 1:3", ["o010010030011", "o010010030012"], "וַיֹּ֥אמֶר", "וַיֹּאמֶר", "אָמַר", "And said", "H9001+H0559", "C+Vqw3ms", "exact", None),
        ("GEN 1:3", ["o010010030021"], "אֱלֹהִ֖ים", "אֱלֹהִים", "אֱלֹהִים", "God", "H0430", "Ncmpa", "exact", None),
        ("GEN 1:3", ["o010010030031"], "יְהִ֣י", "יְהִי", "הָיָה", "Let there be", "H1961", "Vqj3ms", "exact", None),
        # Line 6
        ("GEN 1:3", ["o010010030041"], "א֑וֹר", "אוֹר", "אוֹר", "light", "H0216", "Ncbsa", "exact", None),
        ("GEN 1:3", ["o010010030051", "o010010030052", "o010010030061"], "וַֽיְהִי־אֽוֹר׃", "וַיְהִי־אוֹר", "הָיָה + אוֹר", "and there was light", "H9001+H1961+H0216", "C+Vqw3ms+Ncbsa", "exact", "Maqqef-joined graphic unit"),
        ("GEN 1:4", ["o010010040011", "o010010040012"], "וַיַּ֧רְא", "וַיַּרְא", "רָאָה", "And saw", "H9001+H7200", "C+Vqw3ms", "exact", None),
        ("GEN 1:4", ["o010010040021"], "אֱלֹהִ֛ים", "אֱלֹהִים", "אֱלֹהִים", "God", "H0430", "Ncmpa", "exact", None),
        # Line 7
        ("GEN 1:4", ["o010010040031", "o010010040041", "o010010040042"], "אֶת־הָא֖וֹר", "אֶת־הָאוֹר", "אֵת + אוֹר", "[OBJ] the light", "H0853+H9009+H0216", "To+Td+Ncbsa", "exact", "Maqqef-joined graphic unit"),
        ("GEN 1:4", ["o010010040051", "o010010040061"], "כִּי־ט֑וֹב", "כִּי־טוֹב", "כִּי + טוֹב", "that good", "H3588+H2896", "C+Aamsa", "exact", "Maqqef-joined graphic unit"),
        ("GEN 1:4", ["o010010040071", "o010010040072"], "וַיַּבְדֵּ֣ל", "וַיַּבְדֵּל", "בָּדַל", "and separated", "H9001+H0914", "C+Vhw3ms", "exact", None),
        # Line 8 (left end has 2 unpointed Masoretic line-filler glyphs)
        ("GEN 1:4", ["o010010040081"], "אֱלֹהִ֔ים", "אֱלֹהִים", "אֱלֹהִים", "God", "H0430", "Ncmpa", "exact", None),
        ("GEN 1:4", ["o010010040091"], "בֵּ֥ין", "בֵּין", "בֵּין", "between", "H0996", "R", "exact", None),
        ("GEN 1:4", ["o010010040101", "o010010040102"], "הָא֖וֹר", "הָאוֹר", "אוֹר", "the light", "H9009+H0216", "Td+Ncbsa", "exact", None),
        ("GEN 1:4", ["o010010040111", "o010010040112"], "וּבֵ֥ין", "וּבֵין", "בֵּין", "and between", "H9001+H0996", "C+R", "exact", "Followed at left margin by unpointed Masoretic line-filler letters (custodes) before הַחֹשֶׁךְ on next line"),
        # Line 9 (left end has unpointed Masoretic line-filler 'ל')
        ("GEN 1:4", ["o010010040121", "o010010040122"], "הַחֹֽשֶׁךְ׃", "הַחֹשֶׁךְ", "חֹשֶׁךְ", "the darkness", "H9009+H2822", "Td+Ncmsa", "exact", None),
        ("GEN 1:5", ["o010010050011", "o010010050012"], "וַיִּקְרָ֨א", "וַיִּקְרָא", "קָרָא", "And called", "H9001+H7121", "C+Vqw3ms", "exact", None),
        ("GEN 1:5", ["o010010050021"], "אֱלֹהִ֤ים", "אֱלֹהִים", "אֱלֹהִים", "God", "H0430", "Ncmpa", "exact", "Followed at left margin by unpointed Masoretic line-filler 'ל' before לָאוֹר on next line"),
        # Line 10
        ("GEN 1:5", ["o010010050031", "o010010050032", "o010010050033"], "לָא֣וֹר", "לָאוֹר", "אוֹר", "to the light", "H9005+H9009+H0216", "R+Td+Ncbsa", "exact", None),
        ("GEN 1:5", ["o010010050041"], "י֔וֹם", "יוֹם", "יוֹם", "Day", "H3117", "Ncmsa", "exact", None),
        ("GEN 1:5", ["o010010050051", "o010010050052", "o010010050053", "o010010050054"], "וְלַחֹ֖שֶׁךְ", "וְלַחֹשֶׁךְ", "חֹשֶׁךְ", "and to the darkness", "H9001+H9005+H9009+H2822", "C+R+Td+Ncmsa", "exact", None),
        ("GEN 1:5", ["o010010050061"], "קָ֣רָא", "קָרָא", "קָרָא", "he called", "H7121", "Vqp3ms", "exact", None),
        # Line 11
        ("GEN 1:5", ["o010010050071"], "לָ֑יְלָה", "לָיְלָה", "לַיְלָה", "Night", "H3915", "Ncmsa", "exact", None),
        ("GEN 1:5", ["o010010050081", "o010010050082", "o010010050091"], "וַֽיְהִי־עֶ֥רֶב", "וַיְהִי־עֶרֶב", "הָיָה + עֶרֶב", "and there was evening", "H9001+H1961+H6153", "C+Vqw3ms+Ncmsa", "exact", "Maqqef-joined graphic unit"),
        ("GEN 1:5", ["o010010050101", "o010010050102", "o010010050111"], "וַֽיְהִי־בֹ֖קֶר", "וַיְהִי־בֹקֶר", "הָיָה + בֹּקֶר", "and there was morning", "H9001+H1961+H1242", "C+Vqw3ms+Ncmsa", "exact", "Maqqef-joined graphic unit"),
        # Line 12 (ends at petuhah open paragraph break)
        ("GEN 1:5", ["o010010050121"], "י֥וֹם", "יוֹם", "יוֹם", "day", "H3117", "Ncmsa", "exact", None),
        ("GEN 1:5", ["o010010050131"], "אֶחָֽד׃", "אֶחָד", "אֶחָד", "one", "H0259", "Acmsa", "exact", "Followed by petuhah (open paragraph space) before Gen 1:6 on next line"),
    ],
    # Left-margin unpointed Masoretic line-filler hints per line index (for accurate RTL ink exclusion)
    "line_fillers": {8: 2.0, 9: 1.5},
}


VATICANUS_JHN_1_1_8 = {
    "witness": {
        "witness_id": "codex_vaticanus",
        "name": "Codex Vaticanus",
        "shelfmark": "Biblioteca Apostolica Vaticana, Vat.gr.1209 (GA 03 / B)",
        "tradition": "NT",
        "language": "grc",
        "script": "greek_majuscule",
        "date_range": "c. 300–325 CE",
        "holding_institution": "Biblioteca Apostolica Vaticana",
        "license_note": (
            "IIIF manifest and folio scan served by Biblioteca Apostolica Vaticana (DigiVatLib); "
            "standoff word-pixel alignment coordinates CC0-1.0."
        ),
        "reading_direction": "ltr",
        "catalog_uri": "https://digi.vatlib.it/view/MSS_Vat.gr.1209",
    },
    "surface": {
        "surface_id": "vaticanus-vat-gr-1209-p1349",
        "folio": "p. 1349 (fol. 675r, Col. 3)",
        "iiif_manifest": "https://digi.vatlib.it/iiif/MSS_Vat.gr.1209/manifest.json",
        "iiif_canvas": "https://digi.vatlib.it/iiif/MSS_Vat.gr.1209/canvas/p1353",
        "iiif_image_service": "https://digi.vatlib.it/iiifimage/MSS_Vat.gr.1209/Vat.gr.1209_1353_pa_1349.jp2",
        "fallback_image_url": "images/vaticanus_p1349.jpg",
        "copyright_note": (
            "Copyright © Biblioteca Apostolica Vaticana (IIIF canvas p1353). "
            "Standoff alignment coordinates are CC0-1.0 and reference the institutional IIIF surface without claiming rights over the scan."
        ),
    },
    # Each entry: (verse_ref, canonical_word_ids, diplomatic_text, normalized_text, lemma, gloss_en, strongs, morphology, relation, scribe_hand, notes)
    "tokens": [
        # JHN 1:1
        ("JHN 1:1", ["n43001001001"], "ΕΝ", "ἐν", "ἐν", "In", "G1722", "PREP", "exact", "original", "Illuminated blue/gold rubricated initial Ε in left gutter + Ν at column start"),
        ("JHN 1:1", ["n43001001002"], "ΑΡΧΗ", "ἀρχῇ", "ἀρχή", "beginning", "G0746", "N-DSF", "exact", "original", None),
        ("JHN 1:1", ["n43001001003"], "ΗΝ", "ἦν", "εἰμί", "was", "G1510", "V-IAI-3S", "exact", "original", None),
        ("JHN 1:1", ["n43001001004"], "Ο", "ὁ", "ὁ", "the", "G3588", "T-NSM", "exact", "original", None),
        ("JHN 1:1", ["n43001001005"], "ΛΟΓΟΣ", "λόγος", "λόγος", "Word", "G3056", "N-NSM", "exact", "original", None),
        ("JHN 1:1", ["n43001001006"], "ΚΑΙ", "καί", "καί", "and", "G2532", "CONJ", "exact", "original", None),
        ("JHN 1:1", ["n43001001007"], "Ο", "ὁ", "ὁ", "the", "G3588", "T-NSM", "exact", "original", None),
        ("JHN 1:1", ["n43001001008"], "ΛΟΓΟΣ", "λόγος", "λόγος", "Word", "G3056", "N-NSM", "exact", "original", None),
        ("JHN 1:1", ["n43001001009"], "ΗΝ", "ἦν", "εἰμί", "was", "G1510", "V-IAI-3S", "exact", "original", None),
        ("JHN 1:1", ["n43001001010"], "ΠΡΟΣ", "πρός", "πρός", "with", "G4314", "PREP", "exact", "original", None),
        ("JHN 1:1", ["n43001001011"], "ΤΟΝ", "τόν", "ὁ", "the", "G3588", "T-ASM", "exact", "original", None),
        ("JHN 1:1", ["n43001001012"], "Θ̅Ν̅", "θεόν", "θεός", "God", "G2316", "N-ASM", "nomen_sacrum", "original", "Nomen sacrum contraction ΘΝ with supralinear bar"),
        ("JHN 1:1", ["n43001001013"], "ΚΑΙ", "καί", "καί", "and", "G2532", "CONJ", "exact", "original", None),
        ("JHN 1:1", ["n43001001014"], "Θ̅Σ̅", "θεός", "θεός", "God", "G2316", "N-NSM", "nomen_sacrum", "original", "Nomen sacrum contraction ΘΣ with supralinear bar"),
        ("JHN 1:1", ["n43001001015"], "ΗΝ", "ἦν", "εἰμί", "was", "G1510", "V-IAI-3S", "exact", "original", None),
        ("JHN 1:1", ["n43001001016"], "Ο", "ὁ", "ὁ", "the", "G3588", "T-NSM", "exact", "original", None),
        ("JHN 1:1", ["n43001001017"], "ΛΟΓΟΣ", "λόγος", "λόγος", "Word", "G3056", "N-NSM", "exact", "original", None),
        # JHN 1:2
        ("JHN 1:2", ["n43001002001"], "ΟΥΤΟΣ", "οὗτος", "οὗτος", "This one", "G3778", "D-NSM", "exact", "original", None),
        ("JHN 1:2", ["n43001002002"], "ΗΝ", "ἦν", "εἰμί", "was", "G1510", "V-IAI-3S", "exact", "original", None),
        ("JHN 1:2", ["n43001002003"], "ΕΝ", "ἐν", "ἐν", "in", "G1722", "PREP", "exact", "original", None),
        ("JHN 1:2", ["n43001002004"], "ΑΡΧΗ", "ἀρχῇ", "ἀρχή", "beginning", "G0746", "N-DSF", "exact", "original", None),
        ("JHN 1:2", ["n43001002005"], "ΠΡΟΣ", "πρός", "πρός", "with", "G4314", "PREP", "exact", "original", None),
        ("JHN 1:2", ["n43001002006"], "ΤΟΝ", "τόν", "ὁ", "the", "G3588", "T-ASM", "exact", "original", None),
        ("JHN 1:2", ["n43001002007"], "Θ̅Ν̅", "θεόν", "θεός", "God", "G2316", "N-ASM", "nomen_sacrum", "original", "Nomen sacrum contraction ΘΝ with supralinear bar"),
        # JHN 1:3
        ("JHN 1:3", ["n43001003001"], "ΠΑΝΤΑ", "πάντα", "πᾶς", "All things", "G3956", "A-NPN", "exact", "original", None),
        ("JHN 1:3", ["n43001003002"], "ΔΙ", "δι’", "διά", "through", "G1223", "PREP", "orthographic", "original", "Scriptio continua elision (ΔΙΑΥΤΟΥ)"),
        ("JHN 1:3", ["n43001003003"], "ΑΥΤΟΥ", "αὐτοῦ", "αὐτός", "Him", "G0846", "P-GSM", "exact", "original", None),
        ("JHN 1:3", ["n43001003004"], "ΕΓΕΝΕΤΟ", "ἐγένετο", "γίνομαι", "came into being", "G1096", "V-2ADI-3S", "exact", "original", "Wraps across lines 4–5 (ΕΓΕΝΕ | ΤΟ)"),
        ("JHN 1:3", ["n43001003005"], "ΚΑΙ", "καί", "καί", "and", "G2532", "CONJ", "exact", "original", None),
        ("JHN 1:3", ["n43001003006"], "ΧΩΡΙΣ", "χωρίς", "χωρίς", "apart from", "G5565", "ADV", "exact", "original", None),
        ("JHN 1:3", ["n43001003007"], "ΑΥΤΟΥ", "αὐτοῦ", "αὐτός", "Him", "G0846", "P-GSM", "exact", "original", None),
        ("JHN 1:3", ["n43001003008"], "ΕΓΕΝΕΤΟ", "ἐγένετο", "γίνομαι", "came into being", "G1096", "V-2ADI-3S", "exact", "original", "Wraps across lines 5–6 (ΕΓΕ | ΝΕΤΟ)"),
        ("JHN 1:3", ["n43001003009"], "ΟΥΔΕ", "οὐδέ", "οὐδέ", "not even", "G3761", "CONJ-N", "exact", "original", None),
        ("JHN 1:3", ["n43001003010"], "ΕΝ", "ἕν", "εἷς", "one thing", "G1520", "A-NSN", "exact", "original", None),
        ("JHN 1:3", ["n43001003011"], "Ο", "ὅ", "ὅς", "that which", "G3739", "R-NSN", "exact", "original", None),
        ("JHN 1:3", ["n43001003012"], "ΓΕΓΟΝΕ", "γέγονεν", "γίνομαι", "has come into being", "G1096", "V-2RAI-3S", "orthographic", "original", "Written without movable nu (ΓΕΓΟΝΕ)"),
        # JHN 1:4
        ("JHN 1:4", ["n43001004001"], "ΕΝ", "ἐν", "ἐν", "in", "G1722", "PREP", "exact", "original", None),
        ("JHN 1:4", ["n43001004002"], "ΑΥΤΩ", "αὐτῷ", "αὐτός", "Him", "G0846", "P-DSM", "exact", "original", None),
        ("JHN 1:4", ["n43001004003"], "ΖΩΗ", "ζωή", "ζωή", "life", "G2222", "N-NSF", "exact", "original", None),
        ("JHN 1:4", ["n43001004004"], "ΗΝ", "ἦν", "εἰμί", "was", "G1510", "V-IAI-3S", "exact", "original", None),
        ("JHN 1:4", ["n43001004005"], "ΚΑΙ", "καί", "καί", "and", "G2532", "CONJ", "exact", "original", None),
        ("JHN 1:4", ["n43001004006"], "Η", "ἡ", "ὁ", "the", "G3588", "T-NSF", "exact", "original", None),
        ("JHN 1:4", ["n43001004007"], "ΖΩΗ", "ζωή", "ζωή", "life", "G2222", "N-NSF", "exact", "original", None),
        ("JHN 1:4", ["n43001004008"], "ΗΝ", "ἦν", "εἰμί", "was", "G1510", "V-IAI-3S", "exact", "original", None),
        ("JHN 1:4", ["n43001004009"], "ΤΟ", "τό", "ὁ", "the", "G3588", "T-NSN", "exact", "original", None),
        ("JHN 1:4", ["n43001004010"], "ΦΩΣ", "φῶς", "φῶς", "light", "G5457", "N-NSN", "exact", "original", "Original hand omitted τῶν ἀνθρώπων here; corrector added it in right margin"),
        # JHN 1:5
        ("JHN 1:5", ["n43001005001"], "ΚΑΙ", "καί", "καί", "and", "G2532", "CONJ", "exact", "original", None),
        ("JHN 1:5", ["n43001005002"], "ΤΟ", "τό", "ὁ", "the", "G3588", "T-NSN", "exact", "original", None),
        ("JHN 1:5", ["n43001005003"], "ΦΩΣ", "φῶς", "φῶς", "light", "G5457", "N-NSN", "exact", "original", None),
        ("JHN 1:5", ["n43001005004"], "ΕΝ", "ἐν", "ἐν", "in", "G1722", "PREP", "exact", "original", None),
        ("JHN 1:5", ["n43001005005"], "ΤΗ", "τῇ", "ὁ", "the", "G3588", "T-DSF", "exact", "original", None),
        ("JHN 1:5", ["n43001005006"], "ΣΚΟΤΙΑ", "σκοτίᾳ", "σκοτία", "darkness", "G4653", "N-DSF", "exact", "original", None),
        ("JHN 1:5", ["n43001005007"], "ΦΑΙΝΕΙ", "φαίνει", "φαίνω", "shines", "G5316", "V-PAI-3S", "exact", "original", "Wraps across lines 9–10 (ΦΑΙ | ΝΕΙ)"),
        ("JHN 1:5", ["n43001005008"], "ΚΑΙ", "καί", "καί", "and", "G2532", "CONJ", "exact", "original", None),
        ("JHN 1:5", ["n43001005009"], "Η", "ἡ", "ὁ", "the", "G3588", "T-NSF", "exact", "original", None),
        ("JHN 1:5", ["n43001005010"], "ΣΚΟΤΙΑ", "σκοτία", "σκοτία", "darkness", "G4653", "N-NSF", "exact", "original", "Partially obscured by parchment yellow stain; verify ink bounds"),
        ("JHN 1:5", ["n43001005011"], "ΑΥΤΟ", "αὐτό", "αὐτός", "it", "G0846", "P-ASN", "exact", "original", "Under yellow parchment stain on line 10; lower confidence"),
        ("JHN 1:5", ["n43001005012"], "ΟΥ", "οὐ", "οὐ", "not", "G3756", "PRT-N", "exact", "original", None),
        ("JHN 1:5", ["n43001005013"], "ΚΑΤΕΛΑΒΕΝ", "κατέλαβεν", "καταλαμβάνω", "overcame / comprehended", "G2638", "V-2AAI-3S", "exact", "original", None),
        # JHN 1:6
        ("JHN 1:6", ["n43001006001"], "ΕΓΕΝΕΤΟ", "ἐγένετο", "γίνομαι", "Came into being", "G1096", "V-2ADI-3S", "exact", "original", "Wraps across lines 11–12 (ΕΓΕΝΕ | ΤΟ)"),
        ("JHN 1:6", ["n43001006002"], "ΑΝΘΡΩΠΟΣ", "ἄνθρωπος", "ἄνθρωπος", "a man", "G0444", "N-NSM", "exact", "original", None),
        ("JHN 1:6", ["n43001006003"], "ΑΠΕΣΤΑΛΜΕΝΟΣ", "ἀπεσταλμένος", "ἀποστέλλω", "having been sent", "G0649", "V-RPP-NSM", "exact", "original", "Wraps across lines 12–13 (ΑΠΕΣΤΑΛ | ΜΕΝΟΣ)"),
        ("JHN 1:6", ["n43001006004"], "ΠΑΡΑ", "παρά", "παρά", "from", "G3844", "PREP", "exact", "original", None),
        ("JHN 1:6", ["n43001006005"], "Θ̅Υ̅", "θεοῦ", "θεός", "God", "G2316", "N-GSM", "nomen_sacrum", "original", "Nomen sacrum contraction ΘΥ with supralinear bar"),
        ("JHN 1:6", ["n43001006006"], "ΟΝΟΜΑ", "ὄνομα", "ὄνομα", "name", "G3686", "N-NSN", "exact", "original", None),
        ("JHN 1:6", ["n43001006007"], "ΑΥΤΩ", "αὐτῷ", "αὐτός", "to him", "G0846", "P-DSM", "exact", "original", None),
        ("JHN 1:6", ["n43001006008"], "ΙΩΑΝΗΣ", "Ἰωάννης", "Ἰωάννης", "John", "G2491", "N-NSM", "orthographic", "original", "Alexandrian orthography with single nu (ΙΩΑΝΗΣ)"),
        # JHN 1:7
        ("JHN 1:7", ["n43001007001"], "ΟΥΤΟΣ", "οὗτος", "οὗτος", "This one", "G3778", "D-NSM", "exact", "original", None),
        ("JHN 1:7", ["n43001007002"], "ΗΛΘΕΝ", "ἦλθεν", "ἔρχομαι", "came", "G2064", "V-2AAI-3S", "exact", "original", None),
        ("JHN 1:7", ["n43001007003"], "ΕΙΣ", "εἰς", "εἰς", "for", "G1519", "PREP", "exact", "original", None),
        ("JHN 1:7", ["n43001007004"], "ΜΑΡΤΥΡΙΑΝ", "μαρτυρίαν", "μαρτυρία", "testimony", "G3141", "N-ASF", "exact", "original", None),
        ("JHN 1:7", ["n43001007005"], "ΙΝΑ", "ἵνα", "ἵνα", "so that", "G2443", "CONJ", "exact", "original", None),
        ("JHN 1:7", ["n43001007006"], "ΜΑΡΤΥΡΗΣΗ", "μαρτυρήσῃ", "μαρτυρέω", "he might testify", "G3140", "V-AAS-3S", "exact", "original", None),
        ("JHN 1:7", ["n43001007007"], "ΠΕΡΙ", "περί", "περί", "concerning", "G4012", "PREP", "exact", "original", None),
        ("JHN 1:7", ["n43001007008"], "ΤΟΥ", "τοῦ", "ὁ", "the", "G3588", "T-GSN", "exact", "original", None),
        ("JHN 1:7", ["n43001007009"], "ΦΩΤΟΣ", "φωτός", "φῶς", "light", "G5457", "N-GSN", "exact", "original", None),
        ("JHN 1:7", ["n43001007010"], "ΙΝΑ", "ἵνα", "ἵνα", "so that", "G2443", "CONJ", "exact", "original", None),
        ("JHN 1:7", ["n43001007011"], "ΠΑΝΤΕΣ", "πάντες", "πᾶς", "all", "G3956", "A-NPM", "exact", "original", None),
        ("JHN 1:7", ["n43001007012"], "ΠΙΣΤΕΥΣΩΣΙΝ", "πιστεύσωσιν", "πιστεύω", "might believe", "G4100", "V-AAS-3P", "exact", "original", "Wraps across lines 17–18 (ΠΙ | ΣΤΕΥΣΩΣΙΝ)"),
        ("JHN 1:7", ["n43001007013"], "ΔΙ", "δι’", "διά", "through", "G1223", "PREP", "orthographic", "original", "Scriptio continua elision (ΔΙΑΥΤΟΥ)"),
        ("JHN 1:7", ["n43001007014"], "ΑΥΤΟΥ", "αὐτοῦ", "αὐτός", "him", "G0846", "P-GSM", "exact", "original", None),
        # JHN 1:8
        ("JHN 1:8", ["n43001008001"], "ΟΥΚ", "οὐκ", "οὐ", "Not", "G3756", "PRT-N", "exact", "original", None),
        ("JHN 1:8", ["n43001008002"], "ΗΝ", "ἦν", "εἰμί", "was", "G1510", "V-IAI-3S", "exact", "original", None),
        ("JHN 1:8", ["n43001008003"], "ΕΚΕΙΝΟΣ", "ἐκεῖνος", "ἐκεῖνος", "that one", "G1565", "D-NSM", "exact", "original", None),
        ("JHN 1:8", ["n43001008004"], "ΤΟ", "τό", "ὁ", "the", "G3588", "T-NSN", "exact", "original", None),
        ("JHN 1:8", ["n43001008005"], "ΦΩΣ", "φῶς", "φῶς", "light", "G5457", "N-NSN", "exact", "original", None),
        ("JHN 1:8", ["n43001008006"], "ΑΛΛ", "ἀλλ’", "ἀλλά", "but", "G0235", "CONJ", "orthographic", "original", "Scriptio continua elision (ΑΛΛΙΝΑ)"),
        ("JHN 1:8", ["n43001008007"], "ΙΝΑ", "ἵνα", "ἵνα", "so that", "G2443", "CONJ", "exact", "original", None),
        ("JHN 1:8", ["n43001008008"], "ΜΑΡΤΥΡΗΣΗ", "μαρτυρήσῃ", "μαρτυρέω", "he might testify", "G3140", "V-AAS-3S", "exact", "original", None),
        ("JHN 1:8", ["n43001008009"], "ΠΕΡΙ", "περί", "περί", "concerning", "G4012", "PREP", "exact", "original", "Wraps across lines 20–21 (ΠΕ | ΡΙ)"),
        ("JHN 1:8", ["n43001008010"], "ΤΟΥ", "τοῦ", "ὁ", "the", "G3588", "T-GSN", "exact", "original", None),
        ("JHN 1:8", ["n43001008011"], "ΦΩΤΟΣ", "φωτός", "φῶς", "light", "G5457", "N-GSN", "exact", "original", None),
    ],
    # Corrector marginalia in John 1:4 (right margin next to Line 8)
    "marginalia_tokens": [
        ("JHN 1:4", ["n43001004011"], "των", "τῶν", "ὁ", "of the", "G3588", "T-GPM", "variant", "corrector_1", "Omitted by original hand B*; added in right margin next to line 8 with insertion sign"),
        ("JHN 1:4", ["n43001004012"], "ανθρωπων", "ἀνθρώπων", "ἄνθρωπος", "men / humanity", "G0444", "N-GPM", "variant", "corrector_1", "Marginal correction adjacent to line 8 (abbreviated ανθρ̅ωπ̅)"),
    ],
    # Diplomatic line character counts (post drop-cap E) for line-anchored scriptio continua forced alignment
    "line_char_counts": [
        16,  # L0:  [Ε] ΝΑΡΧΗΗΝΟΛΟΓΟΣΚΑΙ
        17,  # L1:  ΟΛΟΓΟΣΗΝΠΡΟΣΤΟΝΘΝ
        18,  # L2:  ΚΑΙΘΣΗΝΟΛΟΓΟΣΟΥΤΟΣ
        17,  # L3:  ΗΝΕΝΑΡΧΗΠΡΟΣΤΟΝΘΝ
        17,  # L4:  ΠΑΝΤΑΔΙΑΥΤΟΥΕΓΕΝΕ
        18,  # L5:  ΤΟΚΑΙΧΩΡΙΣΑΥΤΟΥΕΓΕ
        17,  # L6:  ΝΕΤΟΟΥΔΕΕΝΟΓΕΓΟΝΕ
        15,  # L7:  ΕΝΑΥΤΩΖΩΗΗΝΚΑΙΗ
        15,  # L8:  ΖΩΗΗΝΤΟΦΩΣΚΑΙΤΟ
        16,  # L9:  ΦΩΣΕΝΤΗΣΚΟΤΙΑΦΑΙ
        17,  # L10: ΝΕΙΚΑΙΗΣΚΟΤΙΑΑΥΤΟ
        16,  # L11: ΟΥΚΑΤΕΛΑΒΕΝΕΓΕΝΕ
        17,  # L12: ΤΟΑΝΘΡΩΠΟΣΑΠΕΣΤΑΛ
        16,  # L13: ΜΕΝΟΣΠΑΡΑΘΥΟΝΟΜΑ
        15,  # L14: ΑΥΤΩΙΩΑΝΗΣΟΥΤΟΣ
        17,  # L15: ΗΛΘΕΝΕΙΣΜΑΡΤΥΡΙΑΝ
        19,  # L16: ΙΝΑΜΑΡΤΥΡΗΣΗΠΕΡΙΤΟΥ
        16,  # L17: ΦΩΤΟΣΙΝΑΠΑΝΤΕΣΠΙ
        16,  # L18: ΣΤΕΥΣΩΣΙΝΔΙΑΥΤΟΥ
        17,  # L19: ΟΥΚΗΝΕΚΕΙΝΟΣΤΟΦΩΣ
        17,  # L20: ΑΛΛΙΝΑΜΑΡΤΥΡΗΣΗΠΕ
        17,  # L21: ΡΙΤΟΥΦΩΤΟΣ + ΗΝΤΟΦΩΣ
    ],
}
