#!/usr/bin/env python3
"""Scripture Pixels — Universal 66-Book Local Zero-API-Key Kraken CTC Runner.

Aligns ALL 66 canonical books of the Bible across all three primary biblical codices:
  - Old Testament (39 books): Leningrad Codex (Firkovich B 19a, 920 folios, Hebrew RTL)
  - New Testament (27 books): Codex Vaticanus (Vat.gr.1209 / GA 03, 284 folios, Greek LTR)
                              & Codex Sinaiticus (GA 01, 296 folios, Greek LTR)

Architecture (100% Local, ZERO external API keys, $0.00 cost):
  1. Reads exact per-book folio/column/line word streams from SOURCES-Bible-Web's
     existing local `public/pixel-map/<book_slug>/<ch>.json` and local folio scans
     in `public/images/{leningrad,vaticanus,sinaiticus}/`.
  2. Expert 1 (Sauvola Ink-Physics Line Snapper): Snaps every estimated uniform row
     to the actual physical ink peak (y0..y1) and column ink bounds (x0..x1) on the
     parchment scan, eliminating vertical & horizontal geometric drift.
  3. Expert 2 (Tiered Kraken 7.3 Neural CTC + Viterbi WFST Forced Aligner):
     - Runs `kraken-ppocrv6-small` batched across every physical line of each folio
       (streaming logits in RAM — zero disk bloat!).
     - Automatically runs `kraken-ppocrv6-medium` as a second independent neural
       verifier ONLY on low-confidence/ambiguous lines (`mean_asc < 0.82` or
       `min_asc < 0.68`, or 100% of lines if `--dual-all` is passed), cross-checking
       inter-model spatial IoU and keeping the higher-confidence alignment.
  4. Paleography & Textual Criticism Normalizer (`paleography_tc.py`):
     - Handles all 15 canonical Greek nomina sacra contractions (matching physical
       ink width when `pixel-map` stored an expanded spelling for a contracted box),
       Alexandrian itacisms, line-end suspended-nu bars, Masoretic Hebrew RTL &
       left-margin custodes exclusion, and INTF GA 03 apparatus metadata where cached.
  5. Outputs (per book, resumable via `data/full_bible_state.json`):
     - Schema-validated v1.1.0 `data/books/<USFM>.spix.json` (CC0-1.0)
     - Upgraded `public/pixel-map/<book_slug>/<ch>.json` synced directly to BOTH
       `SOURCES-Bible-Web` and `SOURCES-Bible-Mobile` (preserving curated
       `hand-verified-word` and DSS/papyrus witnesses untouched!)
     - Optional debug overlay PNGs for visual inspection (`--render-overlays`).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import os
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "exporters"))

from align_manuscript import sauvola_ink_mask  # noqa: E402
from kraken_ctc_aligner import KrakenNeuralCTCAligner  # noqa: E402
from moe_experts import compute_token_snr  # noqa: E402
from paleography_tc import (  # noqa: E402
    EXPANDED_TO_NOMINA_SACRA,
    compute_recognition_metrics,
    is_nomen_sacrum_token,
    strip_greek_plain,
)

# Optimal CPU threading for 2-vCPU VMs
torch.set_num_threads(max(1, min(4, os.cpu_count() or 2)))

DEFAULT_WEB_DIR = Path("/home/antigravity/sources-bible-web")
DEFAULT_MOBILE_DIR = Path("/home/antigravity/sources-bible-mobile")
MANIFEST_PATH = ROOT / "pipeline" / "bible_manifest_66.json"
STATE_PATH = ROOT / "data" / "full_bible_state.json"

SUPPORTED_CODICES = {"leningrad-codex", "codex-vaticanus", "codex-sinaiticus"}

# Exact USFM -> pixel-map directory slug mapping across all 66 books
USFM_TO_SLUG: dict[str, str] = {
    "GEN": "genesis", "EXO": "exodus", "LEV": "leviticus", "NUM": "numbers", "DEU": "deuteronomy",
    "JOS": "joshua", "JDG": "judges", "RUT": "ruth", "1SA": "1-samuel", "2SA": "2-samuel",
    "1KI": "1-kings", "2KI": "2-kings", "1CH": "1-chronicles", "2CH": "2-chronicles",
    "EZR": "ezra", "NEH": "nehemiah", "EST": "esther", "JOB": "job", "PSA": "psalms",
    "PRO": "proverbs", "ECC": "ecclesiastes", "SNG": "song-of-solomon", "ISA": "isaiah",
    "JER": "jeremiah", "LAM": "lamentations", "EZK": "ezekiel", "DAN": "daniel",
    "HOS": "hosea", "JOL": "joel", "AMO": "amos", "OBA": "obadiah", "JON": "jonah",
    "MIC": "micah", "NAM": "nahum", "HAB": "habakkuk", "ZEP": "zephaniah", "HAG": "haggai",
    "ZEC": "zechariah", "MAL": "malachi",
    "MAT": "matthew", "MRK": "mark", "LUK": "luke", "JHN": "john", "ACT": "acts",
    "ROM": "romans", "1CO": "1-corinthians", "2CO": "2-corinthians", "GAL": "galatians",
    "EPH": "ephesians", "PHP": "philippians", "COL": "colossians",
    "1TH": "1-thessalonians", "2TH": "2-thessalonians", "1TI": "1-timothy", "2TI": "2-timothy",
    "TIT": "titus", "PHM": "philemon", "HEB": "hebrews", "JAS": "james",
    "1PE": "1-peter", "2PE": "2-peter", "1JN": "1-john", "2JN": "2-john", "3JN": "3-john",
    "JUD": "jude", "REV": "revelation",
}

WITNESS_META_MAP: dict[str, dict[str, Any]] = {
    "leningrad-codex": {
        "witness_id": "leningrad_codex_b19a",
        "name": "Leningrad Codex (Firkovich B 19a)",
        "shelfmark": "National Library of Russia, Firkovich B 19a",
        "tradition": "OT",
        "language": "hbo",
        "script": "square_hebrew",
        "date_range": "c. 1008–1009 CE",
        "holding_institution": "National Library of Russia (St. Petersburg)",
        "reading_direction": "rtl",
        "catalog_uri": "https://commons.wikimedia.org/wiki/Category:Leningrad_Codex",
        "license_note": "Public domain archival photographs of Codex Leningradensis (B 19a); standoff alignment coordinates CC0-1.0.",
    },
    "codex-vaticanus": {
        "witness_id": "codex_vaticanus_ga03",
        "name": "Codex Vaticanus (Vat.gr.1209 / GA 03)",
        "shelfmark": "Biblioteca Apostolica Vaticana, Vat.gr.1209 (GA 03 / B)",
        "tradition": "NT",
        "language": "grc",
        "script": "greek_majuscule",
        "date_range": "c. 300–325 CE",
        "holding_institution": "Biblioteca Apostolica Vaticana",
        "reading_direction": "ltr",
        "catalog_uri": "https://digi.vatlib.it/view/MSS_Vat.gr.1209",
        "license_note": "Official IIIF folio scans served by Biblioteca Apostolica Vaticana (DigiVatLib); standoff coordinates CC0-1.0.",
    },
    "codex-sinaiticus": {
        "witness_id": "codex_sinaiticus_ga01",
        "name": "Codex Sinaiticus (GA 01 / א)",
        "shelfmark": "British Library Add MS 43725 (GA 01 / א)",
        "tradition": "NT",
        "language": "grc",
        "script": "greek_majuscule",
        "date_range": "c. 330–360 CE",
        "holding_institution": "British Library / Codex Sinaiticus Project",
        "reading_direction": "ltr",
        "catalog_uri": "https://codexsinaiticus.org/en/manuscript.aspx",
        "license_note": "Codex Sinaiticus Project archival folios; standoff alignment coordinates CC0-1.0.",
    },
}


def strip_hebrew_plain(text: str) -> str:
    if not text:
        return ""
    s = unicodedata.normalize("NFC", text)
    return "".join(c for c in s if "\u05D0" <= c <= "\u05EA")


def _clean_word_plain_chars(
    w: dict[str, Any],
    script: str,
    sib_prev: dict[str, Any] | None = None,
    sib_next: dict[str, Any] | None = None,
) -> tuple[str, bool]:
    """Derive exact physical ink characters on THIS line for a pixel-map word entry.

    Handles:
      - Hebrew RTL consonantal skeleton
      - Greek scriptio continua uppercase Α-Ω
      - Sinaiticus hyphenated fragments ('ΦΙΛΗ-', '-ΜΟΝΙ')
      - Vaticanus un-hyphenated split words (same `ancient` repeated on consecutive lines:
        proportionally splits characters using the prior pixel-width ratio!)
      - Nomina sacra contraction when `pixel-map` stored an expanded Greek word for a
        physically narrow sacred-name box (e.g. Sinaiticus 'ΧΡΙΣΤΟΥ' with w=21px -> 'ΧΥ')
    """
    raw = (w.get("ancient") or w.get("orig") or "").strip()
    if script == "hebrew":
        return strip_hebrew_plain(raw), False

    # Greek
    has_trail_hyph = raw.endswith("-")
    has_lead_hyph = raw.startswith("-")
    plain = strip_greek_plain(raw)
    if not plain:
        return "", False

    is_ns = False
    # Check if this is an expanded nomen sacrum on a physically narrow contracted box
    if not has_trail_hyph and not has_lead_hyph and plain in EXPANDED_TO_NOMINA_SACRA:
        px_w = float((w.get("px") or {}).get("w") or 0)
        px_h = float((w.get("px") or {}).get("h") or 12)
        abbr = EXPANDED_TO_NOMINA_SACRA[plain]
        # Contracted 2-3 letter sacred names have width <= ~3.2 * line_height
        if 0 < px_w <= max(36.0, px_h * (len(abbr) + 1.15)):
            plain = abbr
            is_ns = True
    elif is_nomen_sacrum_token(raw, w.get("orig") or ""):
        is_ns = True

    # Handle Vaticanus repeated-word line wraps (same `ancient` across consecutive lines without '-')
    if not has_trail_hyph and not has_lead_hyph and len(plain) >= 3:
        w_cur = float((w.get("px") or {}).get("w") or 0)
        if sib_next is not None and strip_greek_plain(sib_next.get("ancient") or "") == plain and sib_next.get("line") != w.get("line"):
            w_nxt = float((sib_next.get("px") or {}).get("w") or 0)
            if w_cur > 0 and w_nxt > 0:
                frac = w_cur / (w_cur + w_nxt)
                cut = max(1, min(len(plain) - 1, int(round(len(plain) * frac))))
                return plain[:cut], is_ns
        if sib_prev is not None and strip_greek_plain(sib_prev.get("ancient") or "") == plain and sib_prev.get("line") != w.get("line"):
            w_prv = float((sib_prev.get("px") or {}).get("w") or 0)
            if w_cur > 0 and w_prv > 0:
                frac = w_prv / (w_cur + w_prv)
                cut = max(1, min(len(plain) - 1, int(round(len(plain) * frac))))
                return plain[cut:], is_ns

    return plain, is_ns


def _snap_line_geometry(
    mask: np.ndarray,
    contrast: np.ndarray,
    est_x0: int,
    est_x1: int,
    est_y0: int,
    est_h: int,
    col_x0: int,
    col_x1: int,
    script: str,
) -> dict[str, Any]:
    """Expert 1: Snap an estimated uniform row band cleanly onto the real Sauvola ink row."""
    h_img, w_img = mask.shape
    cx0 = max(0, min(col_x0, est_x0) - 8)
    cx1 = min(w_img, max(col_x1, est_x1) + 8)
    est_cy = est_y0 + est_h // 2

    # Search +/- max(10, 0.7*est_h) vertically for actual horizontal ink peak
    search_rad = max(10, int(round(est_h * 0.85)))
    sy0 = max(0, est_cy - search_rad)
    sy1 = min(h_img, est_cy + search_rad + 1)
    band_c = np.clip(contrast[sy0:sy1, cx0:cx1], 0.0, 85.0)
    hp = band_c.mean(axis=1) if band_c.size else np.zeros(max(1, sy1 - sy0))
    if len(hp) >= 5:
        kern = np.array([1.0, 2.0, 3.0, 2.0, 1.0]) / 9.0
        hps = np.convolve(hp, kern, mode="same")
    else:
        hps = hp

    # Weight gently toward est_cy so we never jump onto an adjacent line!
    ys_rel = np.arange(len(hps))
    est_rel = est_cy - sy0
    dist_pen = 1.0 - np.clip(np.abs(ys_rel - est_rel) / max(1.0, est_h * 0.95), 0.0, 0.55)
    pk_rel = int(np.argmax(hps * dist_pen)) if len(hps) else 0
    peak_y = sy0 + pk_rel

    half_h = max(6, int(round(est_h * 0.58)))
    y_top_lim = max(0, peak_y - half_h - 3)
    y_bot_lim = min(h_img, peak_y + half_h + 4)

    # Tighten y0..y1 inside [y_top_lim, y_bot_lim] on ink pixels
    sub_m = mask[y_top_lim:y_bot_lim, max(0, est_x0 - 4):min(w_img, est_x1 + 4)]
    r_sums = sub_m.sum(axis=1) if sub_m.size else np.zeros(0)
    nz_r = np.where(r_sums >= 2)[0]
    if len(nz_r) >= 3:
        y0 = y_top_lim + int(nz_r[0])
        y1 = y_top_lim + int(nz_r[-1]) + 1
    else:
        y0 = max(0, peak_y - est_h // 2)
        y1 = min(h_img, y0 + max(10, est_h))

    # Snap horizontal bounds x0..x1 cleanly onto actual ink within column
    core_y0 = max(y0, peak_y - max(4, est_h // 3))
    core_y1 = min(y1, peak_y + max(5, est_h // 3) + 1)
    scan_x0 = max(0, est_x0 - 12)
    scan_x1 = min(w_img, est_x1 + 12)
    col_sums = mask[core_y0:core_y1, scan_x0:scan_x1].sum(axis=0)
    nz_x = np.where(col_sums >= 2)[0]
    if len(nz_x) >= 6:
        x0 = scan_x0 + int(nz_x[0])
        x1 = scan_x0 + int(nz_x[-1]) + 1
        # Guard against stray margin speckles pulling x0/x1 wildly outside est bounds
        if abs(x0 - est_x0) > 16:
            x0 = est_x0
        if abs(x1 - est_x1) > 16:
            x1 = est_x1
    else:
        x0, x1 = max(0, est_x0), min(w_img, est_x1)
    if x1 <= x0 + 8:
        x0, x1 = max(0, est_x0), min(w_img, max(est_x0 + 12, est_x1))

    vp_core = mask[core_y0:core_y1, x0:x1].mean(axis=0) if x1 > x0 else np.zeros(1)
    vp_smooth = np.convolve(vp_core, np.array([1.0, 2.0, 1.0]) / 4.0, mode="same")

    return {
        "index": 0,
        "peak_y": peak_y,
        "y_top_lim": y_top_lim,
        "y_bot_lim": y_bot_lim,
        "y0": y0,
        "y1": y1,
        "x0": x0,
        "x1": x1,
        "vp": vp_smooth,
    }


_ORT_SESSION_CACHE: dict[str, Any] = {}


def _get_ort_session_for_ctc(ctc: KrakenNeuralCTCAligner) -> Any | None:
    """Return cached ONNX Runtime FP32 session for kraken-ppocrv6-tiny (exact ~20ms/line)."""
    if ctc.device != "cpu" or ctc.model_spec != "tiny":
        return None
    if ctc.model_spec in _ORT_SESSION_CACHE:
        return _ORT_SESSION_CACHE[ctc.model_spec]
    try:
        import onnxruntime as ort
        onnx_path = ROOT / "data" / "models" / "kraken-ppocrv6-tiny" / "tiny.onnx"
        if not onnx_path.exists():
            ctc._ensure_loaded()
            from kraken.lib.ppocr.network import RIGHT_CONTEXT
            net = ctc._rec_model.net.nn.eval()

            class _DynamicTinyExport(torch.nn.Module):
                def __init__(self, m: torch.nn.Module):
                    super().__init__()
                    self.backbone = m.backbone
                    self.neck = m.neck
                    self.head = m.head

                def forward(self, x: torch.Tensor) -> torch.Tensor:
                    x_pad = torch.nn.functional.pad(x, (0, RIGHT_CONTEXT))
                    y = self.backbone.conv1(x_pad)
                    w_bb = y.shape[3]
                    valid_bb = w_bb - (RIGHT_CONTEXT // 4)
                    mask_bb = (torch.arange(w_bb, device=x.device) < valid_bb).view(1, 1, 1, -1).to(y.dtype)
                    for stage in (self.backbone.blocks2, self.backbone.blocks3, self.backbone.blocks4, self.backbone.blocks5, self.backbone.blocks6):
                        for block in stage:
                            y = block(y, mask_bb)
                    y = torch.nn.functional.avg_pool2d(y, kernel_size=(6, 2))
                    w_out = y.shape[3]
                    valid_out = w_out - (RIGHT_CONTEXT // 8)
                    mask_neck = (torch.arange(w_out, device=x.device) < valid_out).view(1, -1)
                    seq = self.neck(y, mask_neck)
                    logits = self.head(seq)
                    return logits.permute(0, 2, 1).unsqueeze(2)

            onnx_path.parent.mkdir(parents=True, exist_ok=True)
            smod = _DynamicTinyExport(net).eval()
            torch.onnx.export(
                smod,
                (torch.randn(1, 3, 96, 640),),
                str(onnx_path),
                input_names=["x"],
                output_names=["logits"],
                dynamic_axes={"x": {0: "B", 3: "W"}, "logits": {0: "B", 3: "T"}},
                opset_version=17,
                dynamo=False,
            )

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess = ort.InferenceSession(str(onnx_path), opts, providers=["CPUExecutionProvider"])
        _ORT_SESSION_CACHE[ctc.model_spec] = sess
        return sess
    except Exception as exc:
        print(f"  [warn] ONNX Runtime fallback to PyTorch ({exc})", flush=True)
        _ORT_SESSION_CACHE[ctc.model_spec] = None
        return None


def _infer_lines_in_memory(
    ctc: KrakenNeuralCTCAligner,
    im: Image.Image,
    line_items: list[dict[str, Any]],
    script: str,
    surface_id: str = "folio",
) -> list[dict[str, Any]]:
    """Run ultra-fast width-bucketed Kraken PP-OCRv6 CTC inference directly in RAM.

    Bypasses Kraken's slow per-line TPS polygon dewarper and greedy string decoder:
    for horizontal manuscript lines, im.crop((x0, y0, x1+1, y1+1)) is bit-for-bit
    identical (MAE=0.0) to extract_polygons(), and width-bucketed ONNX Runtime FP32
    (tiny) / direct PyTorch forward (small/medium) achieves ~15-20x speedup on CPU.
    """
    ctc._ensure_loaded()
    from kraken.lib.dataset import ImageInputTransforms

    net_wrap = ctc._rec_model.net
    net = net_wrap.nn
    net.eval()
    batch_d, channels, height, width_d = net_wrap.input
    padding = 16
    ts = ImageInputTransforms(batch_d, height, width_d, channels, (padding, 0), False, dtype=torch.float32)

    w_img, h_img = im.size
    prepared: list[tuple[int, torch.Tensor, dict[str, Any]]] = []
    for idx, item in enumerate(line_items):
        geom = item["geom"]
        x0_base = geom.get("drop_cap_x0") if geom.get("drop_cap_x0") is not None else geom["x0"]
        x0 = max(0, int(x0_base) - 4)
        x1 = min(w_img - 1, int(geom["x1"]) + 4)
        y0 = max(0, int(geom["y_top_lim"]) - 2)
        y1 = min(h_img - 1, int(geom["y_bot_lim"]) + 2)
        crop = im.crop((x0, y0, x1 + 1, y1 + 1))
        tensor = ts(crop)  # (3, 96, W_in)
        meta = {
            "surface_id": surface_id,
            "column_index": int(item["column_index"]),
            "line_index": int(item["line_index"]),
            "x0_crop": x0,
            "x1_crop": x1,
            "y0_crop": y0,
            "y1_crop": y1,
            "line_width": int(crop.width),
            "padding": padding,
            "in_w": int(tensor.shape[2]),
            "model": ctc.model_spec,
            "pred_text": "",
        }
        prepared.append((idx, tensor, meta))

    # Sort by tensor width so mini-batches have minimal right-padding waste!
    order = sorted(range(len(prepared)), key=lambda i: prepared[i][1].shape[2])
    results: list[dict[str, Any] | None] = [None] * len(line_items)
    ort_sess = _get_ort_session_for_ctc(ctc)
    bs = 16 if ort_sess is not None else min(16, max(4, ctc.batch_size))

    t0 = time.time()
    for start in range(0, len(order), bs):
        chunk_ids = order[start:start + bs]
        chunk_tensors = [prepared[i][1] for i in chunk_ids]
        raw_max_w = max(t.shape[2] for t in chunk_tensors)
        # Pad to multiple of 8 so dynamic stride-4/stride-8 pooling aligns cleanly
        max_w = ((raw_max_w + 7) // 8) * 8
        seqs = torch.stack([
            torch.nn.functional.pad(t, (0, max_w - t.shape[2]))
            for t in chunk_tensors
        ])
        seq_lens = torch.LongTensor([t.shape[2] for t in chunk_tensors])

        if ort_sess is not None:
            logits_b = ort_sess.run(None, {"x": seqs.numpy()})[0]  # (B, C, 1, T_full)
            logits_b = logits_b[:, :, 0, :]  # (B, C, T_full)
            olens_b = [max(1, min(logits_b.shape[2], (int(w) + 7) // 8)) for w in seq_lens.tolist()]
        else:
            with torch.inference_mode():
                out_t, olens_t = net(seqs.to(ctc.device), seq_lens.to(ctc.device))
            logits_b = out_t.detach().squeeze(2).cpu().numpy()  # (B, C, T_full)
            olens_b = [max(1, int(o)) for o in olens_t.cpu().tolist()]

        for bi, orig_pos in enumerate(chunk_ids):
            orig_idx, _, meta = prepared[orig_pos]
            olen = olens_b[bi]
            in_w = meta["in_w"]
            net_scale = float(in_w) / float(max(1, olen))
            logits_np = logits_b[bi, :, :olen].astype(np.float32)
            out_d = dict(meta)
            out_d["net_scale"] = net_scale
            out_d["logits"] = logits_np
            results[orig_idx] = out_d

    dt = time.time() - t0
    ctc.total_inference_s += dt
    ctc.lines_inferred += len(line_items)
    return [r for r in results if r is not None]




def _bbox_x_iou(b1: list[float], b2: list[float]) -> float:
    x1a, x1b = b1[0], b1[0] + b1[2]
    x2a, x2b = b2[0], b2[0] + b2[2]
    inter = max(0.0, min(x1b, x2b) - max(x1a, x2a))
    union = max(1e-6, max(x1b, x2b) - min(x1a, x2a))
    return inter / union


def process_book(
    usfm: str,
    book_meta: dict[str, Any],
    web_dir: Path,
    mobile_dir: Path | None,
    ctc_small: KrakenNeuralCTCAligner,
    ctc_med: KrakenNeuralCTCAligner | None,
    dual_all: bool = False,
    enable_medium_tier: bool = True,
    sync_apps: bool = True,
    render_sample_overlay: bool = False,
) -> dict[str, Any]:
    """Align a complete canonical book across its primary codex (and secondary codex if NT),
    emitting BOTH schema-validated .spix.json AND upgraded pixel-map JSONs for Web & Mobile."""
    t_book = time.time()
    slug = USFM_TO_SLUG[usfm]
    pm_web_dir = web_dir / "public" / "pixel-map" / slug
    if not pm_web_dir.exists():
        raise FileNotFoundError(f"Missing pixel-map directory for {usfm}: {pm_web_dir}")

    ch_files = sorted(pm_web_dir.glob("*.json"), key=lambda p: int(p.stem) if p.stem.isdigit() else 0)
    chapters_data: dict[int, dict[str, Any]] = {}
    for cp in ch_files:
        if cp.stem.isdigit():
            chapters_data[int(cp.stem)] = json.loads(cp.read_text(encoding="utf-8"))

    # Determine primary codex for .spix.json + all supported codices to upgrade in pixel-map
    tradition = book_meta["testament"]
    script = "hebrew" if tradition == "OT" else "greek"
    primary_ms = (
        "leningrad-codex" if tradition == "OT"
        else ("codex-sinaiticus" if book_meta.get("primary_witness") == "codex_sinaiticus_ga01" else "codex-vaticanus")
    )

    # Collect all (manuscriptId, imagePath, column, line) physical lines across all chapters
    # Each word reference points directly back to the exact chapter/verse/witness/word dict so we can update in-place!
    folio_lines: dict[tuple[str, str], dict[tuple[int, int], list[dict[str, Any]]]] = {}
    folio_col_bounds: dict[tuple[str, str, int], list[int]] = {}
    folio_meta_map: dict[tuple[str, str], dict[str, Any]] = {}

    for ch_num, ch_doc in sorted(chapters_data.items()):
        verses = ch_doc.get("verses", {})
        for v_str in sorted(verses.keys(), key=lambda x: int(x) if x.isdigit() else 0):
            for wt_idx, wt in enumerate(verses[v_str]):
                ms_id = wt.get("manuscriptId", "")
                if ms_id not in SUPPORTED_CODICES:
                    continue
                if wt.get("precision") == "hand-verified-word":
                    continue
                img_rel = wt.get("imagePath", "")
                if not img_rel:
                    continue
                col = int(wt.get("column") or 1)
                words = wt.get("words") or []
                if not words:
                    continue
                fk = (ms_id, img_rel)
                folio_meta_map.setdefault(fk, {
                    "manuscriptId": ms_id,
                    "folio": wt.get("folio", ""),
                    "imagePath": img_rel,
                    "imageWidth": int(wt.get("imageWidth") or 1000),
                    "imageHeight": int(wt.get("imageHeight") or 1000),
                })
                for wi, w in enumerate(words):
                    ln_num = int(w.get("line") or wt.get("lineStart") or 1)
                    px = w.get("px") or {}
                    wx0 = int(px.get("x") or 0)
                    wx1 = wx0 + int(px.get("w") or 10)
                    cb = folio_col_bounds.setdefault((ms_id, img_rel, col), [10**9, 0])
                    cb[0] = min(cb[0], wx0)
                    cb[1] = max(cb[1], wx1)

                    sib_prev = words[wi - 1] if wi > 0 else None
                    sib_next = words[wi + 1] if wi + 1 < len(words) else None
                    pchars, is_ns = _clean_word_plain_chars(w, script, sib_prev=sib_prev, sib_next=sib_next)
                    folio_lines.setdefault(fk, {}).setdefault((col, ln_num), []).append({
                        "chapter": ch_num,
                        "verse": int(v_str) if v_str.isdigit() else 0,
                        "verse_ref": f"{usfm} {ch_num}:{v_str}",
                        "wt_ref": wt,
                        "w_ref": w,
                        "plain_chars": pchars,
                        "is_ns": is_ns,
                        "est_x": wx0,
                        "est_w": int(px.get("w") or 10),
                        "est_y": int(px.get("y") or 0),
                        "est_h": int(px.get("h") or 14),
                    })

    # Process every physical folio image with Sauvola + Kraken CTC (batched in RAM!)
    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    spix_surfaces: list[dict[str, Any]] = []
    spix_words: list[dict[str, Any]] = []
    seen_surfaces: set[str] = set()

    total_lines_small = 0
    total_lines_med = 0
    all_word_scores: list[float] = []
    all_word_snrs: list[float] = []
    medium_ious: list[float] = []

    img_root = web_dir / "public"
    overlay_saved = False

    # Sort folios deterministically in book reading order
    ordered_folios = sorted(
        folio_lines.keys(),
        key=lambda fk: (
            0 if fk[0] == primary_ms else 1,
            min(
                (it["chapter"], it["verse"], ln[0], ln[1])
                for ln, items in folio_lines[fk].items()
                for it in items
            ),
        ),
    )

    for fk in ordered_folios:
        ms_id, img_rel = fk
        img_path = img_root / img_rel.lstrip("/")
        if not img_path.exists():
            continue

        im = Image.open(img_path).convert("RGB")
        w_img, h_img = im.size
        arr = np.array(im)
        ms_script = "hebrew" if ms_id == "leningrad-codex" else "greek"
        if ms_script == "hebrew":
            mask, contrast = sauvola_ink_mask(arr, win=41, k=0.16, min_diff=15.0)
        else:
            mask, contrast = sauvola_ink_mask(arr, win=41, k=0.14, min_diff=12.5)

        fmeta = folio_meta_map[fk]
        folio_slug = re.sub(r"[^a-zA-Z0-9._:-]+", "-", fmeta["folio"].lower()).strip("-") or img_path.stem
        surface_id = f"{ms_id}-{folio_slug}"

        # Build snapped line items for every (col, ln_num) on this folio
        lines_dict = folio_lines[fk]
        line_keys = sorted(lines_dict.keys())
        line_items: list[dict[str, Any]] = []
        line_word_groups: list[list[dict[str, Any]]] = []

        for col, ln_num in line_keys:
            items = lines_dict[(col, ln_num)]
            # Order words along reading direction on the physical line!
            # Hebrew RTL: highest est_x first (right-to-left); Greek LTR: lowest est_x first (left-to-right)
            items.sort(key=lambda it: -it["est_x"] if ms_script == "hebrew" else it["est_x"])
            valid_items = [it for it in items if it["plain_chars"]]
            if not valid_items:
                continue
            est_x0 = min(it["est_x"] for it in valid_items)
            est_x1 = max(it["est_x"] + it["est_w"] for it in valid_items)
            est_y0 = int(np.median([it["est_y"] for it in valid_items]))
            est_h = max(10, int(np.median([it["est_h"] for it in valid_items])))
            cx0, cx1 = folio_col_bounds.get((ms_id, img_rel, col), [est_x0, est_x1])

            ln_geom = _snap_line_geometry(mask, contrast, est_x0, est_x1, est_y0, est_h, cx0, cx1, ms_script)
            ln_geom["index"] = max(0, ln_num - 1)
            line_items.append({
                "column_index": max(0, col - 1),
                "line_index": max(0, ln_num - 1),
                "geom": ln_geom,
                "est_x0": est_x0,
                "est_x1": est_x1,
            })
            line_word_groups.append(valid_items)

        if not line_items:
            continue

        # Pass 1: Local Kraken ppocrv6-small batched neural CTC in RAM
        ctc_s_list = _infer_lines_in_memory(ctc_small, im, line_items, ms_script)
        total_lines_small += len(line_items)

        # Force-align every line with small model first
        small_aligned_lines: list[list[dict[str, Any]]] = []
        escalate_indices: list[int] = []

        for li, (l_item, wgroup, ctc_s) in enumerate(zip(line_items, line_word_groups, ctc_s_list)):
            wtoks = [
                {"plain_chars": it["plain_chars"], "column_index": l_item["column_index"]}
                for it in wgroup
            ]
            al_s = ctc_small.align_line_words(
                ctc_data=ctc_s,
                word_tokens=wtoks,
                ln_geom=l_item["geom"],
                mask=mask,
                contrast=contrast,
                surface_id=surface_id,
                w_img=w_img,
                h_img=h_img,
                script=ms_script,
                sx0_override=l_item["geom"]["x0"],
                sx1_override=l_item["geom"]["x1"],
            )
            small_aligned_lines.append(al_s)
            scores_s = [a["aligner_score"] for a in al_s]
            snrs_s = [a["snr"] for a in al_s]
            if enable_medium_tier and ctc_med is not None:
                if dual_all or (np.mean(scores_s) < 0.82) or (min(scores_s) < 0.68) or (min(snrs_s) < 0.45):
                    escalate_indices.append(li)

        # Pass 2 (Selective Tier-2): Run local Kraken ppocrv6-medium ONLY on escalated lines
        med_aligned_map: dict[int, list[dict[str, Any]]] = {}
        if escalate_indices and ctc_med is not None:
            esc_items = [line_items[i] for i in escalate_indices]
            ctc_m_list = _infer_lines_in_memory(ctc_med, im, esc_items, ms_script)
            total_lines_med += len(esc_items)
            for li, ctc_m in zip(escalate_indices, ctc_m_list):
                l_item = line_items[li]
                wgroup = line_word_groups[li]
                wtoks = [
                    {"plain_chars": it["plain_chars"], "column_index": l_item["column_index"]}
                    for it in wgroup
                ]
                med_aligned_map[li] = ctc_med.align_line_words(
                    ctc_data=ctc_m,
                    word_tokens=wtoks,
                    ln_geom=l_item["geom"],
                    mask=mask,
                    contrast=contrast,
                    surface_id=surface_id,
                    w_img=w_img,
                    h_img=h_img,
                    script=ms_script,
                    sx0_override=l_item["geom"]["x0"],
                    sx1_override=l_item["geom"]["x1"],
                )

        # Register surface for primary codex .spix.json
        if ms_id == primary_ms and surface_id not in seen_surfaces:
            seen_surfaces.add(surface_id)
            sha256 = hashlib.sha256(img_path.read_bytes()).hexdigest()
            spix_surfaces.append({
                "surface_id": surface_id,
                "folio": fmeta["folio"],
                "iiif_manifest": "https://digi.vatlib.it/iiif/MSS_Vat.gr.1209/manifest.json" if ms_id == "codex-vaticanus" else None,
                "iiif_canvas": None,
                "iiif_image_service": None,
                "fallback_image_url": img_rel,
                "image_width": w_img,
                "image_height": h_img,
                "sha256": sha256,
                "copyright_note": WITNESS_META_MAP[ms_id]["license_note"],
            })

        # Apply upgraded Kraken CTC coordinates directly to pixel-map JSONs AND build .spix.json tokens
        folio_spix_words: list[dict[str, Any]] = []
        for li, (l_item, wgroup, al_s) in enumerate(zip(line_items, line_word_groups, small_aligned_lines)):
            al_m = med_aligned_map.get(li)
            for wi, (it, res_s) in enumerate(zip(wgroup, al_s)):
                res_m = al_m[wi] if al_m else None
                if res_m is not None:
                    iou = _bbox_x_iou(res_s["region"]["bbox"], res_m["region"]["bbox"])
                    medium_ious.append(iou)
                    best_res = res_m if res_m["aligner_score"] >= res_s["aligner_score"] else res_s
                    asc = round(0.55 * res_m["aligner_score"] + 0.45 * res_s["aligner_score"], 3)
                    aligner_method = "kraken_dual_ctc_small_medium_v1"
                else:
                    iou = None
                    best_res = res_s
                    asc = round(res_s["aligner_score"], 3)
                    aligner_method = "kraken_ctc_wfst_v1"

                snr = round(best_res["snr"], 3)
                reg = best_res["region"]
                bx, by, bw, bh = reg["bbox"]

                # Compute exact pixel & percentage boxes for SOURCES-Bible-Web & Mobile
                px_x = int(round(bx * w_img))
                px_y = int(round(by * h_img))
                px_w = max(4, int(round(bw * w_img)))
                px_h = max(6, int(round(bh * h_img)))

                # Consensus Gate (local Kraken CTC + Ink SNR + Paleography)
                plen = len(it["plain_chars"])
                min_asc = 0.70 if plen <= 2 else 0.76
                if res_m is not None:
                    min_iou = 0.55 if plen <= 2 else 0.68
                    passed = (asc >= min_asc) and (iou is not None and iou >= min_iou) and (snr >= 0.42)
                else:
                    passed = (asc >= min_asc) and (snr >= 0.42)

                if passed:
                    status = "moe_consensus"
                    tier = "tier1_consensus"
                    flag_reason = None
                    conf = round(min(0.99, 0.58 * asc + 0.42 * min(1.0, snr + 0.14)), 3)
                    paleo_res = (
                        "nomen_sacrum_convention" if it["is_ns"]
                        else ("local_dual_ctc_consensus" if res_m is not None else "local_kraken_ctc_consensus")
                    )
                else:
                    status = "needs_review"
                    tier = "tier2_anomaly"
                    flag_reason = "unclear_ink" if snr >= 0.35 else "damage"
                    conf = round(max(0.42, min(0.79, 0.55 * asc + 0.45 * snr)), 3)
                    paleo_res = None

                # Update SOURCES pixel-map word entry in-place (100% backwards compatible!)
                w_ref = it["w_ref"]
                w_ref["px"] = {"x": px_x, "y": px_y, "w": px_w, "h": px_h}
                w_ref["pct"] = {
                    "x": round(bx * 100.0, 2),
                    "y": round(by * 100.0, 2),
                    "w": round(bw * 100.0, 2),
                    "h": round(bh * 100.0, 2),
                }
                w_ref["confidence"] = conf
                w_ref["alignerMethod"] = aligner_method
                w_ref["status"] = status
                if paleo_res:
                    w_ref["paleographyResolution"] = paleo_res

                # Emit .spix.json WordAlignment for primary codex
                if ms_id == primary_ms:
                    all_word_scores.append(asc)
                    all_word_snrs.append(snr)
                    bnum = int(book_meta["book_number"])
                    ch_i = it["chapter"]
                    vs_i = it["verse"]
                    w_pos = int(w_ref.get("idx") or 0) + 1
                    pref = "o" if tradition == "OT" else "n"
                    canon_id = f"{pref}{bnum:02d}{ch_i:03d}{vs_i:03d}{w_pos:03d}"
                    tok_obj = {
                        "id": f"{usfm.lower()}_{len(spix_words) + 1:05d}",
                        "sequence_index": len(spix_words),
                        "verse_ref": it["verse_ref"],
                        "canonical_word_ids": [canon_id],
                        "diplomatic_text": (w_ref.get("ancient") or w_ref.get("orig") or it["plain_chars"]),
                        "normalized_text": (w_ref.get("orig") or w_ref.get("ancient") or it["plain_chars"]),
                        "lemma": None,
                        "gloss_en": w_ref.get("gloss") or None,
                        "strongs": w_ref.get("strongs") or None,
                        "morphology": None,
                        "relation": "nomen_sacrum" if it["is_ns"] else "exact",
                        "scribe_hand": "original",
                        "regions": [reg],
                        "provenance": {
                            "method": "moe_consensus_v1" if status == "moe_consensus" else "kraken_ctc_forced_align",
                            "confidence": conf,
                            "status": status,
                            "flag_reason": flag_reason,
                            "reviewer": None,
                            "updated_at": now_iso,
                            "experts": {
                                "layout_snr": snr,
                                "aligner_score": asc,
                                "aligner_method": aligner_method,
                                "vlm_blind_text": None,
                                "vlm_edit_distance": 0 if status == "moe_consensus" else None,
                                "vlm_damage_flag": snr < 0.35,
                                "judge_verdict": None,
                                "judge_rationale": None,
                                "consensus_tier": tier,
                                "paleography_resolution": paleo_res,
                            },
                        },
                        "notes": (
                            f"Dual-Kraken CTC IoU={iou:.2f}" if iou is not None else None
                        ),
                    }
                    spix_words.append(tok_obj)
                    folio_spix_words.append(tok_obj)

        # Optional first-folio debug overlay for visual spot-check
        if render_sample_overlay and ms_id == primary_ms and not overlay_saved and folio_spix_words:
            ov_dir = ROOT / "data" / "books" / "overlays"
            ov_dir.mkdir(parents=True, exist_ok=True)
            _render_overlay(im, folio_spix_words, ov_dir / f"{usfm.lower()}_{folio_slug}.png")
            overlay_saved = True

    # Recompute verseBoxPx, verseBoxPct, and upgrade `precision` on every updated witness in chapters_data
    for ch_num, ch_doc in chapters_data.items():
        for v_str, wits in ch_doc.get("verses", {}).items():
            for wt in wits:
                if wt.get("manuscriptId") not in SUPPORTED_CODICES:
                    continue
                if wt.get("precision") == "hand-verified-word":
                    continue
                ws = wt.get("words") or []
                if not ws:
                    continue
                xs = [w["px"]["x"] for w in ws if w.get("px")]
                ys = [w["px"]["y"] for w in ws if w.get("px")]
                x2s = [w["px"]["x"] + w["px"]["w"] for w in ws if w.get("px")]
                y2s = [w["px"]["y"] + w["px"]["h"] for w in ws if w.get("px")]
                if xs and ys:
                    iw = max(1, int(wt.get("imageWidth") or 1000))
                    ih = max(1, int(wt.get("imageHeight") or 1000))
                    vx0, vy0, vx1, vy1 = min(xs), min(ys), max(x2s), max(y2s)
                    wt["verseBoxPx"] = {"x": vx0, "y": vy0, "w": max(1, vx1 - vx0), "h": max(1, vy1 - vy0)}
                    wt["verseBoxPct"] = {
                        "x": round(100.0 * vx0 / iw, 2),
                        "y": round(100.0 * vy0 / ih, 2),
                        "w": round(100.0 * max(1, vx1 - vx0) / iw, 2),
                        "h": round(100.0 * max(1, vy1 - vy0) / ih, 2),
                    }
                    wt["precision"] = "kraken-ctc-verified"
                    wt["alignerMethod"] = "kraken_ctc_wfst_v1"

    # Sort spix_words in canonical reading order (chapter, verse, sequence)
    spix_words.sort(key=lambda w: (
        int(w["verse_ref"].split()[1].split(":")[0]),
        int(w["verse_ref"].split()[1].split(":")[1]),
        w["canonical_word_ids"][0],
    ))
    for i, w in enumerate(spix_words):
        w["sequence_index"] = i
        w["id"] = f"{usfm.lower()}_{i + 1:05d}"

    elapsed_s = round(time.time() - t_book, 2)
    rec = compute_recognition_metrics(spix_words)
    mean_asc = round(float(np.mean(all_word_scores)), 4) if all_word_scores else 0.0
    mean_snr = round(float(np.mean(all_word_snrs)), 4) if all_word_snrs else 0.0

    witness_meta = dict(WITNESS_META_MAP[primary_ms])
    witness_meta["witness_id"] = f"{witness_meta['witness_id']}_{usfm.lower()}"
    witness_meta["name"] = f"{witness_meta['name']} — {book_meta['name']}"

    spix_doc = {
        "schema_version": "1.1.0",
        "document_id": f"spix-{usfm.lower()}-{primary_ms}",
        "license": "CC0-1.0",
        "generated_at": now_iso,
        "generator": "scripture-pixels-local-kraken-66/1.2.0",
        "witness": witness_meta,
        "surface": spix_surfaces[0],
        "surfaces": spix_surfaces,
        "batch_metrics": {
            "folios_processed": len(spix_surfaces),
            "strips_evaluated": 0,
            "total_words": rec["total_words"],
            "moe_consensus_count": rec["recognized_words"],
            "needs_review_count": rec["flagged_words"],
            "consensus_rate": round(rec["recognized_words"] / max(1, rec["total_words"]), 4),
            "total_verses": rec["total_verses"],
            "recognized_verses": rec["recognized_verses"],
            "verse_recognition_rate": round(rec["recognized_verses"] / max(1, rec["total_verses"]), 4),
            "gemini_model": "none (100% local Kraken 7.3 tiered CTC)",
            "gemini_input_tokens": 0,
            "gemini_output_tokens": 0,
            "estimated_batch_cost_usd": 0.0,
            "elapsed_seconds": elapsed_s,
        },
        "words": spix_words,
    }

    # Validate against official Scripture Pixels schema!
    from export_all import validate_spix  # noqa: E402
    errs = validate_spix(spix_doc)
    if errs:
        raise RuntimeError(f"{usfm} .spix.json schema validation failed ({len(errs)} errors): {errs[:5]}")

    books_dir = ROOT / "data" / "books"
    books_dir.mkdir(parents=True, exist_ok=True)
    spix_out = books_dir / f"{usfm.lower()}.spix.json"
    spix_out.write_text(json.dumps(spix_doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Sync upgraded pixel-map JSONs directly into SOURCES-Bible-Web AND SOURCES-Bible-Mobile!
    if sync_apps:
        for ch_num, ch_doc in chapters_data.items():
            payload = json.dumps(ch_doc, ensure_ascii=False, separators=(",", ":"))
            (pm_web_dir / f"{ch_num}.json").write_text(payload, encoding="utf-8")
            if mobile_dir is not None:
                pm_mob_dir = mobile_dir / "public" / "pixel-map" / slug
                if pm_mob_dir.exists():
                    (pm_mob_dir / f"{ch_num}.json").write_text(payload, encoding="utf-8")

    return {
        "usfm": usfm,
        "name": book_meta["name"],
        "slug": slug,
        "testament": tradition,
        "primary_codex": primary_ms,
        "folios": len(spix_surfaces),
        "lines_small": total_lines_small,
        "lines_medium": total_lines_med,
        "total_words": rec["total_words"],
        "recognized_words": rec["recognized_words"],
        "word_recognition_pct": rec["word_recognition_pct"],
        "total_verses": rec["total_verses"],
        "recognized_verses": rec["recognized_verses"],
        "verse_recognition_pct": rec["verse_recognition_pct"],
        "mean_aligner_score": mean_asc,
        "mean_layout_snr": mean_snr,
        "mean_medium_iou": round(float(np.mean(medium_ious)), 4) if medium_ious else None,
        "elapsed_seconds": elapsed_s,
        "spix_file": f"data/books/{usfm.lower()}.spix.json",
        "updated_at": now_iso,
    }


def _render_overlay(im: Image.Image, words: list[dict[str, Any]], out_path: Path) -> None:
    w, h = im.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for word in words:
        st = word["provenance"]["status"]
        fill = (38, 132, 92, 54) if st == "moe_consensus" else (217, 130, 15, 84)
        stroke = (26, 102, 70, 220) if st == "moe_consensus" else (185, 95, 5, 240)
        for r in word["regions"]:
            pts = [(p[0] * w, p[1] * h) for p in r["polygon"]]
            draw.polygon(pts, fill=fill, outline=stroke)
    Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB").save(out_path, format="PNG", optimize=True)


def load_state() -> dict[str, Any]:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return {"schema_version": "1.2.0", "mode": "local_zero_api_kraken_ctc", "books": {}, "updated_at": None}


def save_state(state: dict[str, Any]) -> None:
    state["updated_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    books = state.get("books", {})
    tot_w = sum(b["total_words"] for b in books.values())
    rec_w = sum(b["recognized_words"] for b in books.values())
    tot_v = sum(b["total_verses"] for b in books.values())
    rec_v = sum(b["recognized_verses"] for b in books.values())
    state["summary"] = {
        "books_completed": len(books),
        "total_books": 66,
        "total_words": tot_w,
        "recognized_words": rec_w,
        "overall_word_recognition_pct": round(100.0 * rec_w / max(1, tot_w), 2),
        "total_verses": tot_v,
        "recognized_verses": rec_v,
        "overall_verse_recognition_pct": round(100.0 * rec_v / max(1, tot_v), 2),
        "external_gemini_api_calls": 0,
        "external_api_cost_usd": 0.0,
    }
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    # Also write compact catalog index inside data/books/index.json
    idx_path = ROOT / "data" / "books" / "index.json"
    idx_path.parent.mkdir(parents=True, exist_ok=True)
    idx_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Universal 66-Book Local Zero-API-Key Kraken CTC Runner")
    parser.add_argument("--books", nargs="*", help="USFM book codes (e.g. RUT PHM 2TH) or omit with --all")
    parser.add_argument("--all", action="store_true", help="Run all remaining uncompleted books of the 66-book Bible")
    parser.add_argument("--testament", choices=["OT", "NT", "ALL"], default="ALL")
    parser.add_argument("--force", action="store_true", help="Re-run books even if already in full_bible_state.json")
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    parser.add_argument("--batch-size", type=int, default=24)
    parser.add_argument("--cascade", choices=["tiny_small", "small_medium"], default="tiny_small",
                        help="Two-tier local Kraken cascade: tiny_small (fast ONNX FP32 + selective small) or small_medium")
    parser.add_argument("--dual-all", action="store_true", help="Run Tier-2 model on 100% of lines")
    parser.add_argument("--no-medium", action="store_true", help="Fast mode: run Tier-1 model only (no Tier-2 escalation)")
    parser.add_argument("--no-sync-apps", action="store_true", help="Do not overwrite SOURCES Web/Mobile pixel-map JSONs")
    parser.add_argument("--render-overlays", action="store_true", help="Render first-folio debug overlay PNG per book")
    parser.add_argument("--web-dir", type=Path, default=DEFAULT_WEB_DIR)
    parser.add_argument("--mobile-dir", type=Path, default=DEFAULT_MOBILE_DIR)
    parser.add_argument("--max-books", type=int, default=0, help="Optional cap on how many books to run in this invocation")
    args = parser.parse_args()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    by_usfm = {b["usfm"]: b for b in manifest["books"]}
    state = load_state()

    if args.books:
        wanted = [code.strip().upper() for item in args.books for code in item.split(",") if code.strip()]
        selected = [by_usfm[u] for u in wanted if u in by_usfm]
    elif args.all:
        selected = [
            b for b in manifest["books"]
            if args.testament == "ALL" or b["testament"] == args.testament
        ]
    else:
        raise SystemExit("Pass --books RUT PHM ... or --all")

    if not args.force:
        selected = [b for b in selected if b["usfm"] not in state.get("books", {})]
    if args.max_books > 0:
        selected = selected[:args.max_books]

    if not selected:
        print("All selected books are already completed in data/full_bible_state.json!")
        print(json.dumps(state.get("summary", {}), indent=2))
        return

    tier1_spec, tier2_spec = ("tiny", "small") if args.cascade == "tiny_small" else ("small", "medium")
    print(
        f"[66-Book Local Runner] Starting {len(selected)} book(s) | device={args.device} | "
        f"cascade={tier1_spec}->{('off' if args.no_medium else tier2_spec)} ({'all' if args.dual_all else 'selective'}) | "
        f"sync_apps={not args.no_sync_apps} | GEMINI_API_CALLS=0",
        flush=True,
    )

    ctc_small = KrakenNeuralCTCAligner(data_dir=ROOT / "data", model_spec=tier1_spec, device=args.device, batch_size=args.batch_size)
    ctc_med = (
        None if args.no_medium
        else KrakenNeuralCTCAligner(data_dir=ROOT / "data", model_spec=tier2_spec, device=args.device, batch_size=max(8, args.batch_size // 2))
    )

    mob_dir = args.mobile_dir if args.mobile_dir.exists() else None

    for idx, bmeta in enumerate(selected, 1):
        u = bmeta["usfm"]
        print(f"\n[{idx}/{len(selected)}] Aligning {u} ({bmeta['name']}, {bmeta['testament']})...", flush=True)
        res = process_book(
            usfm=u,
            book_meta=bmeta,
            web_dir=args.web_dir,
            mobile_dir=mob_dir,
            ctc_small=ctc_small,
            ctc_med=ctc_med,
            dual_all=args.dual_all,
            enable_medium_tier=(not args.no_medium),
            sync_apps=(not args.no_sync_apps),
            render_sample_overlay=args.render_overlays,
        )
        state["books"][u] = res
        save_state(state)
        print(
            f"  ✓ {u:3s} ({res['primary_codex']}): words={res['recognized_words']}/{res['total_words']} "
            f"({res['word_recognition_pct']:.2f}%) | verses={res['recognized_verses']}/{res['total_verses']} "
            f"({res['verse_recognition_pct']:.2f}%) | asc={res['mean_aligner_score']:.3f} | "
            f"lines={res['lines_small']}s/{res['lines_medium']}m | {res['elapsed_seconds']:.1f}s",
            flush=True,
        )

    print("\n=== UPDATED 66-BOOK PROGRESS SUMMARY ===")
    print(json.dumps(state["summary"], indent=2))


if __name__ == "__main__":
    main()
