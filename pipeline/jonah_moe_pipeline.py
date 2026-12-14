#!/usr/bin/env python3
"""Scripture Pixels — Complete OT Book of Jonah (Ch. 1-4) 4-Expert MoE + Kraken CTC Pipeline.

Processes all 4 chapters, 48/48 verses, 688 graphic Hebrew words (1,089 MACULA
morphemes) across 3 real public-domain Leningrad Codex (Firkovich B 19a) folios:
  - fol. 312v (312b): Jonah 1:1 - 2:7a
  - fol. 313r (313a): Jonah 2:7b - 4:11a
  - fol. 313v (313b): Jonah 4:11b

Outputs (under data/pilot_jonah/):
  - leningrad_jonah_complete.spix.json (v1.1.0 multi-surface)
  - leningrad_jonah_{312b,313a,313b}.spix.json (per-folio)
  - debug_overlay_{312b,313a,313b}.png
  - exports/leningrad_jonah_complete.{w3c.jsonld,burrito.json,tei.xml}
  - gemini_batch_requests.jsonl
  - pilot_metrics.json
  - web_images/leningrad_{312b,313a,313b}.jpg
"""

from __future__ import annotations

import argparse
import base64
import datetime
import difflib
import hashlib
import json
import sys
import time
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "exporters"))

from align_manuscript import (  # noqa: E402
    detect_columns,
    detect_lines_in_column,
    hebrew_base_width,
    sauvola_ink_mask,
)
from kraken_ctc_aligner import KrakenNeuralCTCAligner  # noqa: E402
from macula_jonah import parse_macula_jonah, strip_hebrew_for_comparison  # noqa: E402
from moe_experts import (  # noqa: E402
    GEMINI_MODEL,
    build_few_shot_sheet,
    compute_token_snr,
    levenshtein,
    run_blind_strips_concurrent,
    run_judge_strips_concurrent,
)
from paleography_tc import (  # noqa: E402
    compute_recognition_metrics,
    crop_tight_single_line_b64,
    resolve_hebrew_paleography,
)

STD_INPUT_PER_1M = 0.25
STD_OUTPUT_PER_1M = 1.50
BATCH_INPUT_PER_1M = STD_INPUT_PER_1M * 0.5
BATCH_OUTPUT_PER_1M = STD_OUTPUT_PER_1M * 0.5

# Exact folio & column ranges for Jonah 1:1 - 4:11 on Leningrad Codex (B 19a)
JONAH_FOLIO_SPECS = [
    {
        "folio_key": "312b",
        "folio_label": "fol. 312v (312b)",
        "commons_url": "https://commons.wikimedia.org/wiki/File:Leningrad_Codex_Folio_312b.jpg",
        "cols": [0, 1, 2],
        # Col 0 starts Jonah 1:1 at L08 (after Obadiah end L00..05 + Masoretic note L06..07)
        "line_slices": {0: (8, None), 1: (0, None), 2: (0, None)},
    },
    {
        "folio_key": "313a",
        "folio_label": "fol. 313r (313a)",
        "commons_url": "https://commons.wikimedia.org/wiki/File:Leningrad_Codex_Folio_313a.jpg",
        "cols": [0, 1, 2],
        "line_slices": {0: (0, None), 1: (0, None), 2: (0, None)},
    },
    {
        "folio_key": "313b",
        "folio_label": "fol. 313v (313b)",
        "commons_url": "https://commons.wikimedia.org/wiki/File:Leningrad_Codex_Folio_313b.jpg",
        "cols": [0],
        # Col 0 L00..L02 = Jonah 4:11b; L03..04 = Masoretic verse note; L05+ = Micah 1:1
        "line_slices": {0: (0, 3)},
    },
]


def _crop_strip_b64(im: Image.Image, x0: int, y0: int, x1: int, y1: int) -> str:
    crop = im.crop((max(0, x0), max(0, y0), min(im.width, x1), min(im.height, y1)))
    buf = BytesIO()
    crop.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _make_strip_windows(n_lines: int, win: int = 5, stride: int = 4) -> list[list[int]]:
    if n_lines <= win:
        return [list(range(n_lines))]
    windows: list[list[int]] = []
    start = 0
    while start + win <= n_lines:
        windows.append(list(range(start, start + win)))
        start += stride
    if windows[-1][-1] < n_lines - 1:
        windows.append(list(range(n_lines - win, n_lines)))
    return windows


def _trim_hebrew_line_bounds(
    mask: np.ndarray,
    ln: dict[str, Any],
    med_xr: int,
    med_xl: int,
) -> tuple[int, int]:
    """Trim Masoretic margin circelli on right and preserve legitimate text on left."""
    pk = int(ln["peak_y"])
    core_y0 = max(int(ln["y_top_lim"]), pk - 8)
    core_y1 = min(int(ln["y_bot_lim"]), pk + 8)
    x0, x1 = int(ln["x0"]), int(ln["x1"])
    band = mask[core_y0:core_y1, x0:x1]
    col_sums = band.sum(axis=0)
    nz = np.where(col_sums >= 2)[0]
    if len(nz) == 0:
        return x0, x1
    xr_rel = int(nz[-1]) + 1
    if x0 + xr_rel > med_xr + 6:
        scan_s = max(0, (med_xr - 18) - x0)
        gap_r = 0
        last_r = scan_s
        for x in range(scan_s, len(col_sums)):
            if col_sums[x] >= 2:
                gap_r = 0
                last_r = x
            else:
                gap_r += 1
                if gap_r >= 5:
                    break
        xr_rel = min(xr_rel, last_r + 1)
    xl_rel = int(nz[0])
    # Trim isolated far-left margin circellus outside med_xl - 8
    if x0 + xl_rel < med_xl - 8:
        scan_e = min(len(col_sums) - 1, (med_xl + 16) - x0)
        gap_l = 0
        first_l = scan_e
        for x in range(scan_e, -1, -1):
            if col_sums[x] >= 2:
                gap_l = 0
                first_l = x
            else:
                gap_l += 1
                if gap_l >= 6:
                    break
        xl_rel = max(xl_rel, first_l)
    return x0 + xl_rel, x0 + xr_rel


def _local_nw_map(c_sub: str, b_sub: str) -> list[tuple[int | None, int | None]]:
    n, m = len(c_sub), len(b_sub)
    if n == 0:
        return [(None, j) for j in range(m)]
    if m == 0:
        return [(i, None) for i in range(n)]
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    bk = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        dp[i][0] = -2 * i
        bk[i][0] = 1
    for j in range(1, m + 1):
        dp[0][j] = -2 * j
        bk[0][j] = 2
    for i in range(1, n + 1):
        ci = c_sub[i - 1]
        for j in range(1, m + 1):
            cj = b_sub[j - 1]
            sc = 3 if ci == cj else -1
            s0 = dp[i - 1][j - 1] + sc
            s1 = dp[i - 1][j] - 2
            s2 = dp[i][j - 1] - 2
            if s0 >= s1 and s0 >= s2:
                dp[i][j], bk[i][j] = s0, 0
            elif s1 >= s2:
                dp[i][j], bk[i][j] = s1, 1
            else:
                dp[i][j], bk[i][j] = s2, 2
    pairs: list[tuple[int | None, int | None]] = []
    i, j = n, m
    while i > 0 or j > 0:
        mv = bk[i][j]
        if mv == 0:
            pairs.append((i - 1, j - 1))
            i -= 1
            j -= 1
        elif mv == 1:
            pairs.append((i - 1, None))
            i -= 1
        else:
            pairs.append((None, j - 1))
            j -= 1
    pairs.reverse()
    return pairs


def _dp_partition_hebrew_words(
    tok_widths: list[float],
    pref_u: list[float],
    line_spans_px: list[int],
    la: int,
    lb: int,
    wa: int,
    wb: int,
) -> list[tuple[int, int]]:
    """Partition whole graphic Hebrew words [wa..wb) across lines [la..lb)."""
    k_lines = lb - la
    if k_lines <= 0:
        return []
    if k_lines == 1:
        return [(wa, wb)]

    spans = [max(40, line_spans_px[lp]) for lp in range(la, lb)]
    tot_px = float(sum(spans))
    tot_u = max(1.0, pref_u[wb] - pref_u[wa])
    px_per_u = tot_px / tot_u

    INF = 1e12
    m_len = wb - wa
    dp = [[INF] * (m_len + 1) for _ in range(k_lines + 1)]
    bk = [[-1] * (m_len + 1) for _ in range(k_lines + 1)]
    dp[0][0] = 0.0

    for step in range(1, k_lines + 1):
        target_u = spans[step - 1] / px_per_u
        for j in range(1, m_len + 1):
            for i in range(max(0, j - 10), j):
                if dp[step - 1][i] >= INF:
                    continue
                seg_u = pref_u[wa + j] - pref_u[wa + i]
                cost = dp[step - 1][i] + (seg_u - target_u) ** 2
                if cost < dp[step][j]:
                    dp[step][j] = cost
                    bk[step][j] = i

    res: list[tuple[int, int]] = [(0, 0)] * k_lines
    cur = m_len
    for step in range(k_lines, 0, -1):
        prev = bk[step][cur]
        if prev < 0:
            prev = int(round((step - 1) * m_len / k_lines))
        res[step - 1] = (wa + prev, wa + cur)
        cur = prev
    return res


def sync_hebrew_words_to_lines(
    canon_tokens: list[dict[str, Any]],
    merged_lines: list[dict[str, Any]],
) -> tuple[list[tuple[int, int]], list[str]]:
    """Synchronize 688 graphic Hebrew words onto physical Leningrad lines without drift.

    Uses BOTH Expert 3 blind Hebrew reads and Kraken's unconstrained CTC decode
    to lock exact word boundaries at every line, handling indented setumah/petuhah
    lines and custodes fillers.
    """
    n_tok = len(canon_tokens)
    n_lines = len(merged_lines)
    tok_cons = [t["plain_chars"] for t in canon_tokens]
    tok_widths = [hebrew_base_width(t["diplomatic_text"]) for t in canon_tokens]

    # Build canonical consonantal stream mapped to word index
    canon_char_to_tok: list[int] = []
    canon_chars: list[str] = []
    for tidx, tc in enumerate(tok_cons):
        for ch in tc:
            canon_chars.append(ch)
            canon_char_to_tok.append(tidx)
    canon_str = "".join(canon_chars)

    tok_char_starts: list[int] = []
    tok_char_ends: list[int] = []
    pos = 0
    for tc in tok_cons:
        tok_char_starts.append(pos)
        pos += len(tc)
        tok_char_ends.append(pos)

    pref_u = [0.0] * (n_tok + 1)
    for idx, wu in enumerate(tok_widths):
        pref_u[idx + 1] = pref_u[idx] + wu

    line_spans_px = [max(40, ml["eff_x1"] - ml["eff_x0"]) for ml in merged_lines]

    # Group lines by (folio, column_index)
    cols_ranges: list[tuple[int, int]] = []
    cur_s = 0
    for i in range(1, n_lines):
        if (merged_lines[i]["folio"], merged_lines[i]["column_index"]) != (
            merged_lines[i - 1]["folio"],
            merged_lines[i - 1]["column_index"],
        ):
            cols_ranges.append((cur_s, i))
            cur_s = i
    cols_ranges.append((cur_s, n_lines))

    # Stage 1: Global SequenceMatcher to anchor column start/end words
    blind_chars: list[str] = []
    blind_spans: list[tuple[int, int]] = []
    for ml in merged_lines:
        s0 = len(blind_chars)
        b_c = ml["blind_clean"] or ml.get("kraken_clean", "")
        for ch in b_c:
            blind_chars.append(ch)
        blind_spans.append((s0, len(blind_chars)))
    blind_str = "".join(blind_chars)

    sm_glob = difflib.SequenceMatcher(None, canon_str, blind_str, autojunk=False)
    blind_to_canon: list[int | None] = [None] * len(blind_str)
    for tag, i1, i2, j1, j2 in sm_glob.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                blind_to_canon[j1 + k] = i1 + k
        elif tag == "replace" and (i2 - i1) * (j2 - j1) <= 40000:
            for ci_rel, bj_rel in _local_nw_map(canon_str[i1:i2], blind_str[j1:j2]):
                if ci_rel is not None and bj_rel is not None:
                    blind_to_canon[j1 + bj_rel] = i1 + ci_rel

    def _char_idx_to_nearest_word_start(c_idx: int) -> int:
        c_idx = max(0, min(len(canon_char_to_tok) - 1, c_idx))
        tidx = canon_char_to_tok[c_idx]
        # Snap to start of tidx if closer to start than end
        if abs(c_idx - tok_char_starts[tidx]) <= abs(tok_char_ends[tidx] - c_idx):
            return tidx
        return min(n_tok, tidx + 1)

    col_word_bounds: list[int] = [0]
    for col_idx in range(1, len(cols_ranges)):
        l_start, _ = cols_ranges[col_idx]
        found_w: int | None = None
        for probe_l in (l_start, l_start + 1, l_start - 1):
            if not (0 <= probe_l < n_lines):
                continue
            s0, s1 = blind_spans[probe_l]
            if s1 - s0 < 4:
                continue
            for bj in range(s0, min(s1, s0 + 6)):
                if blind_to_canon[bj] is not None:
                    c_est = blind_to_canon[bj] - (bj - s0)
                    if probe_l == l_start + 1:
                        c_est -= 16
                    elif probe_l == l_start - 1:
                        c_est += (s1 - s0)
                    w_est = _char_idx_to_nearest_word_start(c_est)
                    if w_est > col_word_bounds[-1] + 5:
                        found_w = w_est
                        break
            if found_w is not None:
                break
        if found_w is None:
            found_w = int(round((l_start / float(n_lines)) * n_tok))
        col_word_bounds.append(found_w)
    col_word_bounds.append(n_tok)

    # Stage 2: Within each column, lock individual lines onto exact word boundaries
    line_word_slices: list[tuple[int, int]] = [(0, 0)] * n_lines
    for col_idx, (la, lb) in enumerate(cols_ranges):
        wa, wb = col_word_bounds[col_idx], col_word_bounds[col_idx + 1]
        base_part = _dp_partition_hebrew_words(tok_widths, pref_u, line_spans_px, la, lb, wa, wb)

        anchors: list[tuple[int, int, int]] = []  # (l_pos, w_start, w_end)
        last_w_end = wa
        for k, l_pos in enumerate(range(la, lb)):
            b0, b1 = base_part[k]
            w_lo = max(wa, min(b0, last_w_end) - 6)
            w_hi = min(wb, max(b1, last_w_end + 4) + 7)
            if w_hi <= w_lo:
                continue

            # Candidate strings for this line: (text, bonus)
            pool: list[tuple[str, float]] = []
            for opt in merged_lines[l_pos].get("candidates", []):
                if opt["clean_ink"]:
                    pool.append((opt["clean_ink"], 1.5 if not opt["is_edge"] else 0.0))
            if merged_lines[l_pos].get("kraken_clean"):
                pool.append((merged_lines[l_pos]["kraken_clean"], -0.5))

            best_sc = -1e9
            best_wspan: tuple[int, int] | None = None
            best_b = ""

            for cand, bonus in pool:
                if len(cand) < 4:
                    continue
                # Try every plausible word slice [wi..wj) inside [w_lo..w_hi]
                for wi in range(max(last_w_end, w_lo), w_hi):
                    for wj in range(wi + 1, min(w_hi + 1, wi + 8)):
                        w_str = "".join(tok_cons[wi:wj])
                        if abs(len(w_str) - len(cand)) > max(3, int(0.28 * len(cand))):
                            continue
                        ed = levenshtein(w_str, cand)
                        sim = 1.0 - (ed / float(max(len(w_str), len(cand), 1)))
                        if sim >= 0.78:
                            dist_pen = 0.12 * abs(((wi + wj) * 0.5) - ((b0 + b1) * 0.5))
                            sc = min(len(w_str), len(cand)) - 1.4 * ed + bonus - dist_pen
                            if sc > best_sc:
                                best_sc = sc
                                best_wspan = (wi, wj)
                                best_b = cand

            if best_wspan is not None and best_wspan[0] >= last_w_end:
                anchors.append((l_pos, best_wspan[0], best_wspan[1]))
                merged_lines[l_pos]["blind_clean"] = best_b
                last_w_end = best_wspan[1]

        # Build monotonic boundary points at word indices inside [la..lb]
        bpts: list[tuple[int, int]] = [(la, wa)]
        anc_map = {a[0]: a for a in anchors}
        for l_pos in range(la, lb - 1):
            a_cur = anc_map.get(l_pos)
            a_nxt = anc_map.get(l_pos + 1)
            if a_cur and a_nxt and a_cur[2] == a_nxt[1]:
                w_cut = a_nxt[1]
            elif a_cur and (l_pos + 1) not in anc_map:
                w_cut = a_cur[2]
            elif a_nxt and l_pos not in anc_map:
                w_cut = a_nxt[1]
            else:
                continue
            prev_l, prev_w = bpts[-1]
            dl = (l_pos + 1) - prev_l
            dw = w_cut - prev_w
            rem_lines = lb - (l_pos + 1)
            rem_words = wb - w_cut
            if (
                dl > 0
                and 2.0 <= (dw / float(dl)) <= 6.5
                and rem_lines > 0
                and 2.0 <= (rem_words / float(rem_lines)) <= 6.5
            ):
                bpts.append((l_pos + 1, w_cut))
        bpts.append((lb, wb))

        for j in range(len(bpts) - 1):
            sla, swa = bpts[j]
            slb, swb = bpts[j + 1]
            sub_sl = _dp_partition_hebrew_words(tok_widths, pref_u, line_spans_px, sla, slb, swa, swb)
            for k2, sl in enumerate(sub_sl):
                line_word_slices[sla + k2] = sl

    # Stage 3: Map VLM blind line read to individual Hebrew tokens via NW
    token_blind_texts: list[str] = [""] * n_tok
    for l_pos, (w0, w1) in enumerate(line_word_slices):
        if w1 <= w0:
            continue
        sub_cons = [tok_cons[wi] for wi in range(w0, w1)]
        line_c = "".join(sub_cons)
        best_b = merged_lines[l_pos]["blind_clean"]
        best_ed = levenshtein(line_c, best_b) if best_b else 999
        for opt in merged_lines[l_pos].get("candidates", []):
            cb = opt["clean_ink"]
            if cb and levenshtein(line_c, cb) < best_ed:
                best_ed = levenshtein(line_c, cb)
                best_b = cb
        if not best_b:
            continue
        merged_lines[l_pos]["blind_clean"] = best_b
        pairs = _local_nw_map(line_c, best_b)
        # Map char positions in line_c to local token index 0..(w1-w0-1)
        char_to_local: list[int] = []
        for loc_i, tc in enumerate(sub_cons):
            char_to_local.extend([loc_i] * len(tc))
        per_tok: list[list[str]] = [[] for _ in range(w1 - w0)]
        for ci_rel, bj_rel in pairs:
            if ci_rel is not None and bj_rel is not None:
                per_tok[char_to_local[ci_rel]].append(best_b[bj_rel])
        for loc_i in range(w1 - w0):
            token_blind_texts[w0 + loc_i] = "".join(per_tok[loc_i])

    return line_word_slices, token_blind_texts


def render_jonah_debug_overlay(
    im: Image.Image,
    words: list[dict[str, Any]],
    out_path: Path,
    surface_id: str,
) -> None:
    w, h = im.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    palette = {
        "moe_consensus": (38, 132, 92, 56),
        "needs_review": (217, 130, 15, 76),
        "approximate": (190, 75, 45, 76),
        "human_verified": (16, 145, 130, 60),
    }
    strokes = {
        "moe_consensus": (26, 102, 70, 225),
        "needs_review": (185, 95, 5, 235),
        "approximate": (170, 45, 25, 235),
        "human_verified": (10, 115, 100, 230),
    }
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 9)
    except Exception:
        font = ImageFont.load_default()

    for idx, word in enumerate(words):
        st = word["provenance"]["status"]
        fill = palette.get(st, (38, 132, 92, 56))
        stroke = strokes.get(st, (26, 102, 70, 225))
        for r in word["regions"]:
            if r.get("surface_id") != surface_id:
                continue
            pts = [(p[0] * w, p[1] * h) for p in r["polygon"]]
            draw.polygon(pts, fill=fill, outline=stroke)
            if idx % 3 == 0 or st in ("needs_review", "approximate"):
                lx = min(p[0] for p in pts)
                ly = max(0, min(p[1] for p in pts) - 9)
                lbl = f"{word['sequence_index'] + 1}"
                draw.rectangle([lx, ly, lx + len(lbl) * 5 + 2, ly + 8], fill=(255, 252, 244, 210))
                draw.text((lx + 1, ly - 1), lbl, fill=(35, 25, 15, 255), font=font)

    composed = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
    composed.save(out_path, format="PNG", optimize=True)


def run_jonah_pilot(data_dir: Path, max_workers: int = 8, model_spec: str = "small") -> dict[str, Any]:
    t_start = time.time()
    pilot_dir = data_dir / "pilot_jonah"
    cache_dir = pilot_dir / "cache"
    img_dir = pilot_dir / "images"
    web_dir = pilot_dir / "web_images"
    exp_dir = pilot_dir / "exports"
    for d in (cache_dir, img_dir, web_dir, exp_dir):
        d.mkdir(parents=True, exist_ok=True)

    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    canon_tokens = parse_macula_jonah(cache_dir)
    few_shot = build_few_shot_sheet(data_dir, data_dir / "pilot_1john" / "cache")
    ctc = KrakenNeuralCTCAligner(data_dir=data_dir, model_spec=model_spec, device="cpu", batch_size=16)

    # ------------------------------------------------------------------
    # Expert 1: Layout, Ink Physics, & 1600px Normalized Folio Prep
    # ------------------------------------------------------------------
    folio_images: dict[str, dict[str, Any]] = {}
    surfaces_meta: list[dict[str, Any]] = []
    line_records: list[dict[str, Any]] = []
    strips: list[dict[str, Any]] = []

    for fspec in JONAH_FOLIO_SPECS:
        fkey = fspec["folio_key"]
        raw_path = img_dir / f"leningrad_{fkey}.jpg"
        web_path = web_dir / f"leningrad_{fkey}.jpg"
        raw_im = Image.open(raw_path).convert("RGB")
        nw = 1600
        nh = int(round(raw_im.height * (nw / float(raw_im.width))))
        if not web_path.exists() or Image.open(web_path).size != (nw, nh):
            im = raw_im.resize((nw, nh), Image.Resampling.LANCZOS)
            im.save(web_path, format="JPEG", quality=80, optimize=True)
        else:
            im = Image.open(web_path).convert("RGB")
        w, h = im.size
        sha256 = hashlib.sha256(web_path.read_bytes()).hexdigest()

        arr = np.array(im)
        mask, contrast = sauvola_ink_mask(arr, win=41, k=0.16, min_diff=16.0)
        cols = detect_columns(mask, "rtl", y0_frac=0.12, y1_frac=0.84)
        surface_id = f"leningrad-b19a-{fkey}"

        folio_images[fkey] = {
            "surface_id": surface_id,
            "im": im,
            "mask": mask,
            "contrast": contrast,
            "w": w,
            "h": h,
            "cols": cols,
            "folio_label": fspec["folio_label"],
        }

        surf_lines_meta: list[dict[str, Any]] = []
        folio_line_items: list[dict[str, Any]] = []

        for ci in fspec["cols"]:
            c = cols[ci]
            raw_lines, _ = detect_lines_in_column(mask, contrast, arr, c["x0"], c["x1"], 0.12, 0.84)
            # Filter out blank petuhah gaps or tiny niqqud overhang lines
            valid_lines = []
            for ln in raw_lines:
                pk_y = ln["peak_y"]
                core = mask[max(ln["y_top_lim"], pk_y - 6):min(ln["y_bot_lim"], pk_y + 6), ln["x0"]:ln["x1"]]
                ink_frac = float(core.mean()) if core.size else 0.0
                if ink_frac >= 0.14:
                    valid_lines.append(ln)

            s_lo, s_hi = fspec["line_slices"][ci]
            # Wait: for 312b col 0, L06-L07 are Masoretic verse-count notes (narrower <140px);
            # L08 onward is Jonah 1:1. Verify dynamically if slice starts at L08!
            if fkey == "312b" and ci == 0:
                # Find index after narrow Masoretic count lines (width < 150) in top 10 lines
                start_i = s_lo
                for idx_l, ln in enumerate(valid_lines[:10]):
                    if (ln["x1"] - ln["x0"]) < 155 and idx_l >= 5:
                        start_i = idx_l + 1
                col_lines = valid_lines[start_i:s_hi]
            else:
                col_lines = valid_lines[s_lo:s_hi]

            # Re-index cleanly 0..N-1 within the Jonah column slice, preserving Masoretic trim
            med_xr = int(np.median([ln["x1"] for ln in col_lines])) if col_lines else c["x1"]
            med_xl = int(np.median([ln["x0"] for ln in col_lines])) if col_lines else c["x0"]

            for new_idx, ln in enumerate(col_lines):
                ln = dict(ln)
                ln["index"] = new_idx
                eff_x0, eff_x1 = _trim_hebrew_line_bounds(mask, ln, med_xr=med_xr, med_xl=med_xl)
                ln["eff_x0"] = eff_x0
                ln["eff_x1"] = eff_x1
                col_lines[new_idx] = ln
                item = {
                    "folio": fkey,
                    "surface_id": surface_id,
                    "column_index": ci,
                    "line_index": new_idx,
                    "geom": ln,
                    "eff_x0": eff_x0,
                    "eff_x1": eff_x1,
                }
                folio_line_items.append(item)
                line_records.append(item)
                surf_lines_meta.append({
                    "index": new_idx,
                    "column_index": ci,
                    "bbox": [
                        round(eff_x0 / w, 5),
                        round(ln["y0"] / h, 5),
                        round((eff_x1 - eff_x0) / w, 5),
                        round((ln["y1"] - ln["y0"]) / h, 5),
                    ],
                })

            # Slice overlapping 5-line strips for Expert 3 (pad left/right for Masoretic notes & custodes)
            for win_lines in _make_strip_windows(len(col_lines), win=5, stride=4):
                l0, l1 = col_lines[win_lines[0]], col_lines[win_lines[-1]]
                sx0 = max(0, min(ln["x0"] for ln in [col_lines[i] for i in win_lines]) - 36)
                sx1 = min(w, max(ln["x1"] for ln in [col_lines[i] for i in win_lines]) + 32)
                sy0 = max(0, l0["y_top_lim"] - 14)
                sy1 = min(h, l1["y_bot_lim"] + 14)
                sid = f"jon_{fkey}_c{ci}_l{win_lines[0]:02d}_{win_lines[-1]:02d}"
                strips.append({
                    "strip_id": sid,
                    "folio": fkey,
                    "surface_id": surface_id,
                    "column_index": ci,
                    "line_indices": win_lines,
                    "crop_px": [sx0, sy0, sx1, sy1],
                    "strip_b64": _crop_strip_b64(im, sx0, sy0, sx1, sy1),
                    "script_type": "hebrew",
                })

        # Extract & cache real Kraken neural CTC logits for this folio
        folio_ctc = ctc.extract_or_load_folio_logits(
            im, surface_id, folio_line_items, cache_dir, script="hebrew"
        )
        folio_images[fkey]["ctc"] = folio_ctc

        surfaces_meta.append({
            "surface_id": surface_id,
            "folio": fspec["folio_label"],
            "iiif_manifest": None,
            "iiif_canvas": fspec["commons_url"],
            "iiif_image_service": None,
            "fallback_image_url": f"pilot_jonah/web_images/leningrad_{fkey}.jpg",
            "image_width": w,
            "image_height": h,
            "sha256": sha256,
            "copyright_note": (
                f"Public domain photograph of Codex Leningradensis (B 19a, {fspec['folio_label']}) via Wikimedia Commons. "
                "Standoff word-pixel alignment coordinates released under CC0-1.0."
            ),
            "columns": [
                {
                    "index": col["index"],
                    "bbox": [
                        round(col["x0"] / w, 5),
                        round(col["y0"] / h, 5),
                        round((col["x1"] - col["x0"]) / w, 5),
                        round((col["y1"] - col["y0"]) / h, 5),
                    ],
                }
                for col in cols
            ],
            "lines": surf_lines_meta,
        })

    print(
        f"[Expert 1 + Kraken CTC] Extracted {len(line_records)} Hebrew lines across "
        f"{len(surfaces_meta)} folios (inferred={ctc.lines_inferred}, cached={ctc.lines_cached}, "
        f"ctc_time={ctc.total_inference_s:.2f}s); sliced {len(strips)} 5-line strips.",
        flush=True,
    )

    # ------------------------------------------------------------------
    # Expert 3: Live Blind Diplomatic Gemini Reader (Hebrew RTL + Cache)
    # ------------------------------------------------------------------
    jsonl_path = pilot_dir / "gemini_batch_requests.jsonl"
    strip_results = run_blind_strips_concurrent(
        strips, few_shot, cache_dir, jsonl_path=jsonl_path, max_workers=max_workers
    )

    # Merge blind line reads + filler signals + Kraken unconstrained reads
    cands_map: dict[tuple[str, int, int], list[dict[str, Any]]] = {}
    for st in strips:
        res = strip_results.get(st["strip_id"])
        if not res:
            continue
        parsed = res.get("parsed", {})
        main_lines = sorted(parsed.get("main_lines", []), key=lambda x: x.get("strip_line_index", 0))
        fillers = parsed.get("line_fillers", [])
        marginalia = parsed.get("marginalia", [])
        l_indices = st["line_indices"]
        for pos, lidx in enumerate(l_indices):
            if pos >= len(main_lines):
                continue
            ml = main_lines[pos]
            raw_ink = ml.get("diplomatic_ink", "")
            clean_ink = strip_hebrew_for_comparison(raw_ink)
            cands_map.setdefault((st["folio"], st["column_index"], lidx), []).append({
                "strip_id": st["strip_id"],
                "raw_ink": raw_ink,
                "clean_ink": clean_ink,
                "damage_or_stain": bool(ml.get("damage_or_stain", False)),
                "has_marginalia": any(abs(m.get("anchor_line_index", -99) - (pos + 1)) <= 1 for m in marginalia),
                "has_filler_hint": bool(fillers),
                "is_edge": (pos == 0 or pos == len(l_indices) - 1),
            })

    merged_lines: list[dict[str, Any]] = []
    for rec in line_records:
        key = (rec["folio"], rec["column_index"], rec["line_index"])
        opts = cands_map.get(key, [])
        ctc_data = folio_images[rec["folio"]]["ctc"].get((rec["column_index"], rec["line_index"]), {})
        kraken_clean = strip_hebrew_for_comparison(ctc_data.get("pred_text", ""))
        best = min(
            opts,
            key=lambda o: (0 if not o["is_edge"] else 1, -len(o["clean_ink"])),
        ) if opts else None

        merged_lines.append({
            **rec,
            "blind_raw": best["raw_ink"] if best else "",
            "blind_clean": best["clean_ink"] if best else "",
            "kraken_clean": kraken_clean,
            "candidates": opts,
            "damage_or_stain": any(o["damage_or_stain"] for o in opts),
            "covering_strips": [o["strip_id"] for o in opts],
        })

    # ------------------------------------------------------------------
    # Expert 2: Synchronize Words & Run Kraken CTC WFST Forced Alignment
    # ------------------------------------------------------------------
    line_word_slices, token_blind_texts = sync_hebrew_words_to_lines(canon_tokens, merged_lines)

    n_tok = len(canon_tokens)
    token_regions: list[list[dict[str, Any]]] = [[] for _ in range(n_tok)]
    token_align_scores: list[float] = [0.75] * n_tok
    token_ctc_probs: list[float] = [0.70] * n_tok
    token_snrs: list[float] = [0.75] * n_tok
    primary_strips: list[str] = [""] * n_tok

    for l_pos, (w0, w1) in enumerate(line_word_slices):
        if w1 <= w0:
            continue
        ml = merged_lines[l_pos]
        fkey = ml["folio"]
        finfo = folio_images[fkey]
        ctc_data = finfo["ctc"][(ml["column_index"], ml["line_index"])]

        # Check for unpointed Masoretic left-edge custodes filler on this line:
        # if Kraken unconstrained decode has extra trailing consonants at left edge (not in line's last word)
        # OR VLM blind read is shorter than ink span, trim eff_x0 gently only when gap exists.
        sx0, sx1 = ml["eff_x0"], ml["eff_x1"]
        line_toks = [
            {**canon_tokens[wi], "column_index": ml["column_index"]}
            for wi in range(w0, w1)
        ]

        aligned_line = ctc.align_line_words(
            ctc_data=ctc_data,
            word_tokens=line_toks,
            ln_geom=ml["geom"],
            mask=finfo["mask"],
            contrast=finfo["contrast"],
            surface_id=finfo["surface_id"],
            w_img=finfo["w"],
            h_img=finfo["h"],
            script="hebrew",
            sx0_override=sx0,
            sx1_override=sx1,
        )

        sid = ml["covering_strips"][0] if ml["covering_strips"] else ""
        for offset, res_item in enumerate(aligned_line):
            wi = w0 + offset
            token_regions[wi].append(res_item["region"])
            token_align_scores[wi] = res_item["aligner_score"]
            token_ctc_probs[wi] = res_item["ctc_prob"]
            token_snrs[wi] = res_item["snr"]
            primary_strips[wi] = sid

    # ------------------------------------------------------------------
    # Consensus Gate + Expert 4 Guided Anomaly Judge
    # ------------------------------------------------------------------
    line_dmg_map = {
        (ml["folio"], ml["column_index"], ml["line_index"]): bool(ml["damage_or_stain"])
        for ml in merged_lines
    }
    strip_lookup = {st["strip_id"]: st for st in strips}

    pre_status: list[dict[str, Any]] = []
    flagged_by_strip: dict[str, list[dict[str, Any]]] = {}

    for tidx, tok in enumerate(canon_tokens):
        dipl_cons = tok["plain_chars"]
        vlm_clean = strip_hebrew_for_comparison(token_blind_texts[tidx])
        ed = levenshtein(dipl_cons, vlm_clean)
        snr = token_snrs[tidx]
        asc = token_align_scores[tidx]
        regs = token_regions[tidx]
        dmg = any(
            line_dmg_map.get((r["surface_id"].split("-")[-1], r["column_index"], r["line_index"]), False)
            for r in regs
        )
        sid = primary_strips[tidx]
        tok_id = f"len_jon_{tidx + 1:04d}"

        # Pre-check Hebrew paleographic confusable resolution before escalating to Judge
        pre_heb = resolve_hebrew_paleography(
            tok=tok,
            vlm_clean=vlm_clean,
            ed=ed,
            snr=round(snr, 3),
            asc=round(asc, 3),
            dmg=dmg,
            j_verdict=None,
            observed_ink="",
        )
        auto_resolved = pre_heb is not None and pre_heb["status"] == "moe_consensus"
        needs_judge = (not auto_resolved) and (
            (ed > 0) or (snr < 0.42) or (asc < 0.68) or (dmg and snr < 0.55) or (not regs)
        )
        pre_status.append({
            "tok_id": tok_id,
            "ed": ed,
            "vlm_clean": vlm_clean,
            "snr": round(snr, 3),
            "asc": round(asc, 3),
            "dmg": dmg,
            "sid": sid,
            "needs_judge": needs_judge,
        })
        if needs_judge and sid:
            flagged_by_strip.setdefault(sid, []).append({
                "token_id": tok_id,
                "verse_ref": tok["verse_ref"],
                "expected_diplomatic": tok["diplomatic_text"],
                "vlm_blind_text": vlm_clean or None,
                "vlm_edit_distance": ed,
                "layout_snr": round(snr, 3),
                "aligner_score": round(asc, 3),
                "damage_flag": dmg,
                "region": regs[0] if regs else None,
            })

    judge_jobs: list[dict[str, Any]] = []
    for sid, f_toks in flagged_by_strip.items():
        st = strip_lookup[sid]
        sres = strip_results.get(sid, {}).get("parsed", {})
        # If all flagged tokens in this strip sit on a single line, crop a tight single-line mask
        # so adjacent lines above/below NEVER bleed into Expert 4's judgment!
        crop_b64 = st["strip_b64"]
        f_regs = [t["region"] for t in f_toks if t.get("region")]
        if f_regs and len({(r["surface_id"], r["column_index"], r["line_index"]) for r in f_regs}) == 1:
            r0 = f_regs[0]
            fkey_r = r0["surface_id"].split("-")[-1]
            fi = folio_images[fkey_r]
            bx0 = int(min(r["bbox"][0] for r in f_regs) * fi["w"])
            by0 = int(min(r["bbox"][1] for r in f_regs) * fi["h"])
            bx1 = int(max(r["bbox"][0] + r["bbox"][2] for r in f_regs) * fi["w"])
            by1 = int(max(r["bbox"][1] + r["bbox"][3] for r in f_regs) * fi["h"])
            crop_b64 = crop_tight_single_line_b64(fi["im"], bx0, by0, bx1, by1, pad_x=110, pad_y=4)
        clean_ftoks = [{k: v for k, v in t.items() if k != "region"} for t in f_toks]
        judge_jobs.append({
            "judge_key": f"judge_v12_{sid}",
            "strip_id": sid,
            "strip_b64": crop_b64,
            "blind_lines": sres.get("main_lines", []),
            "flagged_tokens": clean_ftoks,
        })

    judge_results = run_judge_strips_concurrent(judge_jobs, cache_dir, max_workers=4)
    verdicts_by_tok: dict[str, dict[str, Any]] = {}
    for jres in judge_results.values():
        for v in jres.get("parsed", {}).get("verdicts", []):
            verdicts_by_tok[v["token_id"]] = v

    words_out: list[dict[str, Any]] = []
    for tidx, tok in enumerate(canon_tokens):
        ps = pre_status[tidx]
        v = verdicts_by_tok.get(ps["tok_id"])
        j_verdict = v["judge_verdict"] if v else None
        j_rationale = v["judge_rationale"] if v else None
        observed_ink = strip_hebrew_for_comparison(v.get("observed_ink", "")) if v else ""

        rel_final = tok["relation"]
        notes_final = f"Paragraph break ({tok['paragraph_break_after']})" if tok.get("paragraph_break_after") else None
        paleo_res: str | None = None

        heb_res = resolve_hebrew_paleography(
            tok=tok,
            vlm_clean=ps["vlm_clean"],
            ed=ps["ed"],
            snr=ps["snr"],
            asc=ps["asc"],
            dmg=ps["dmg"],
            j_verdict=j_verdict,
            observed_ink=observed_ink,
        )

        if not ps["needs_judge"] and ps["ed"] == 0:
            status = "moe_consensus"
            method = "moe_consensus_v1"
            tier = "tier1_consensus"
            conf = round(min(0.99, 0.50 * ps["asc"] + 0.50 * min(1.0, ps["snr"] + 0.16)), 3)
            flag_reason = None
            paleo_res = "direct_tier1_exact"
        elif heb_res is not None:
            status = heb_res["status"]
            method = heb_res["method"]
            tier = heb_res["tier"]
            conf = heb_res["conf"]
            flag_reason = heb_res["flag_reason"]
            rel_final = heb_res["relation"]
            notes_final = heb_res["notes"] if not notes_final else f"{notes_final}; {heb_res['notes']}"
            paleo_res = heb_res["paleography_resolution"]
        else:
            if j_verdict == "clean_match" and ps["snr"] >= 0.42 and ps["asc"] >= 0.68:
                status = "moe_consensus"
                method = "moe_consensus_v1"
                tier = "tier1_consensus"
                conf = round(min(0.96, 0.55 * ps["asc"] + 0.45 * ps["snr"]), 3)
                flag_reason = None
                paleo_res = "judge_verified_clean"
            elif j_verdict in ("orthographic", "variant_or_omission", "marginalia_insertion"):
                status = "needs_review"
                method = "hybrid_ctc_vlm_batch"
                tier = "tier3_philological"
                conf = round(max(0.45, min(0.84, 0.5 * ps["asc"] + 0.3 * ps["snr"])), 3)
                flag_reason = "variant_omission" if j_verdict == "variant_or_omission" else "unclear_ink"
                if j_verdict == "orthographic" and observed_ink:
                    notes_final = f"Observed Leningrad ink: {observed_ink} (vs. {tok['diplomatic_text']})"
                    rel_final = "orthographic"
                elif j_rationale:
                    notes_final = j_rationale
            elif j_verdict in ("stain_uncertain", "boundary_shift") or ps["dmg"] or ps["snr"] < 0.38:
                status = "approximate" if ps["asc"] < 0.64 else "needs_review"
                method = "hybrid_ctc_vlm_batch"
                tier = "tier2_anomaly"
                conf = round(max(0.45, min(0.78, 0.5 * ps["asc"] + 0.4 * ps["snr"])), 3)
                flag_reason = "damage" if ps["dmg"] else "unclear_ink"
                notes_final = j_rationale or notes_final
            else:
                status = "needs_review"
                method = "hybrid_ctc_vlm_batch"
                tier = "tier2_anomaly" if ps["ed"] <= 1 else "tier3_philological"
                conf = round(max(0.48, min(0.80, 0.5 * ps["asc"] + 0.4 * ps["snr"])), 3)
                flag_reason = "unclear_ink"
                notes_final = j_rationale or notes_final

        words_out.append({
            "id": ps["tok_id"],
            "sequence_index": tidx,
            "verse_ref": tok["verse_ref"],
            "canonical_word_ids": tok["canonical_word_ids"],
            "diplomatic_text": tok["diplomatic_text"],
            "normalized_text": tok["normalized_text"],
            "lemma": tok["lemma"],
            "gloss_en": tok["gloss_en"],
            "strongs": tok["strongs"],
            "morphology": tok["morphology"],
            "relation": rel_final,
            "scribe_hand": "original",
            "regions": token_regions[tidx],
            "provenance": {
                "method": method,
                "confidence": conf,
                "status": status,
                "flag_reason": flag_reason,
                "reviewer": None,
                "updated_at": now_iso,
                "experts": {
                    "layout_snr": ps["snr"],
                    "aligner_score": ps["asc"],
                    "aligner_method": ctc.method_name,
                    "vlm_blind_text": ps["vlm_clean"] or None,
                    "vlm_edit_distance": ps["ed"],
                    "vlm_damage_flag": ps["dmg"],
                    "judge_verdict": j_verdict,
                    "judge_rationale": j_rationale,
                    "consensus_tier": tier,
                    "paleography_resolution": paleo_res,
                },
            },
            "notes": notes_final,
        })

    # ------------------------------------------------------------------
    # Emit .spix.json, Per-Folio Overlays, Exports, and Metrics
    # ------------------------------------------------------------------
    elapsed_s = round(time.time() - t_start, 2)
    pass1_in = sum(r.get("usage", {}).get("promptTokenCount", 0) for r in strip_results.values())
    pass1_out = sum(r.get("usage", {}).get("candidatesTokenCount", 0) for r in strip_results.values())
    pass2_in = sum(r.get("usage", {}).get("promptTokenCount", 0) for r in judge_results.values())
    pass2_out = sum(r.get("usage", {}).get("candidatesTokenCount", 0) for r in judge_results.values())
    tot_in = pass1_in + pass2_in
    tot_out = pass1_out + pass2_out
    latencies = [r.get("latency_s", 0.0) for r in strip_results.values()] + [r.get("latency_s", 0.0) for r in judge_results.values()]
    batch_cost = (tot_in / 1e6) * BATCH_INPUT_PER_1M + (tot_out / 1e6) * BATCH_OUTPUT_PER_1M
    std_cost = (tot_in / 1e6) * STD_INPUT_PER_1M + (tot_out / 1e6) * STD_OUTPUT_PER_1M

    rec_stats = compute_recognition_metrics(words_out)
    consensus_cnt = rec_stats["recognized_words"]
    review_cnt = rec_stats["flagged_words"]
    consensus_rate = round(consensus_cnt / len(words_out), 4)
    verse_rec_rate = round(rec_stats["recognized_verses"] / max(1, rec_stats["total_verses"]), 4)

    batch_metrics = {
        "folios_processed": len(surfaces_meta),
        "strips_evaluated": len(strips),
        "total_words": len(words_out),
        "moe_consensus_count": consensus_cnt,
        "needs_review_count": review_cnt,
        "consensus_rate": consensus_rate,
        "total_verses": rec_stats["total_verses"],
        "recognized_verses": rec_stats["recognized_verses"],
        "verse_recognition_rate": verse_rec_rate,
        "gemini_model": GEMINI_MODEL,
        "gemini_input_tokens": tot_in,
        "gemini_output_tokens": tot_out,
        "estimated_batch_cost_usd": round(batch_cost, 4),
        "elapsed_seconds": elapsed_s,
    }

    witness_meta = {
        "witness_id": "leningrad_codex_jonah",
        "name": "Leningrad Codex — Book of Jonah (Complete Book)",
        "shelfmark": "National Library of Russia, Firkovich B 19a, fols. 312v–313v",
        "tradition": "OT",
        "language": "hbo",
        "script": "square_hebrew",
        "date_range": "c. 1008–1009 CE",
        "holding_institution": "National Library of Russia (St. Petersburg)",
        "license_note": (
            "Public domain archival photographs of Codex Leningradensis (B 19a) via Wikimedia Commons; "
            "MACULA Hebrew / OSHB linguistic IDs CC BY 4.0; standoff word-pixel coordinates CC0-1.0."
        ),
        "reading_direction": "rtl",
        "catalog_uri": "https://commons.wikimedia.org/wiki/File:Leningrad_Codex_Folio_312b.jpg",
    }

    complete_doc = {
        "schema_version": "1.1.0",
        "document_id": "spix-leningrad-jonah-complete",
        "license": "CC0-1.0",
        "generated_at": now_iso,
        "generator": "scripture-pixels-moe-pipeline/1.2.0",
        "witness": witness_meta,
        "surface": surfaces_meta[0],
        "surfaces": surfaces_meta,
        "batch_metrics": batch_metrics,
        "words": words_out,
    }
    complete_path = pilot_dir / "leningrad_jonah_complete.spix.json"
    complete_path.write_text(json.dumps(complete_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    for surf in surfaces_meta:
        sid = surf["surface_id"]
        fkey = sid.split("-")[-1]
        folio_words = []
        for w in words_out:
            local_regs = [dict(r) for r in w["regions"] if r.get("surface_id") == sid]
            if not local_regs:
                continue
            wc = dict(w)
            wc["regions"] = local_regs
            folio_words.append(wc)
        folio_doc = {
            "schema_version": "1.1.0",
            "document_id": f"spix-leningrad-{fkey}-jonah",
            "license": "CC0-1.0",
            "generated_at": now_iso,
            "generator": "scripture-pixels-moe-pipeline/1.2.0",
            "witness": witness_meta,
            "surface": surf,
            "words": folio_words,
        }
        (pilot_dir / f"leningrad_jonah_{fkey}.spix.json").write_text(
            json.dumps(folio_doc, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        render_jonah_debug_overlay(
            folio_images[fkey]["im"],
            folio_words,
            pilot_dir / f"debug_overlay_{fkey}.png",
            surface_id=sid,
        )

    # Validate & emit W3C, Burrito, TEI exports via exporters/export_all.py
    from export_all import export_all, validate_spix  # noqa: E402

    errs = validate_spix(complete_doc)
    if errs:
        raise RuntimeError(f"Jonah .spix.json schema validation failed ({len(errs)} errors): {errs[:5]}")
    export_all(complete_doc, exp_dir, stem="leningrad_jonah_complete", validate=False)

    morph_count = sum(len(w["canonical_word_ids"]) for w in words_out)
    metrics_payload = {
        "pilot_scope": {
            "book": "Jonah (Yonah / יונה)",
            "chapters": [1, 2, 3, 4],
            "total_verses": 48,
            "verses_covered": len({w["verse_ref"] for w in words_out}),
            "folios": len(surfaces_meta),
            "columns": sum(len(s["cols"]) for s in JONAH_FOLIO_SPECS),
            "lines": len(line_records),
            "total_words": len(words_out),
            "macula_morphemes": morph_count,
        },
        "aligner_telemetry": {
            "aligner_method": ctc.method_name,
            "kraken_model": f"small-models-for-glam/kraken-ppocrv6-{model_spec}",
            "kraken_inference_seconds": round(ctc.total_inference_s, 2),
            "mean_aligner_score": round(float(np.mean([w["provenance"]["experts"]["aligner_score"] for w in words_out])), 4),
            "mean_confidence": round(float(np.mean([w["provenance"]["confidence"] for w in words_out])), 4),
            "mean_layout_snr": round(float(np.mean([w["provenance"]["experts"]["layout_snr"] for w in words_out])), 4),
        },
        "consensus_summary": {
            "moe_consensus_count": consensus_cnt,
            "needs_review_count": sum(1 for w in words_out if w["provenance"]["status"] == "needs_review"),
            "approximate_count": sum(1 for w in words_out if w["provenance"]["status"] == "approximate"),
            "total_exceptions_count": review_cnt,
            "consensus_rate_pct": round(consensus_rate * 100.0, 2),
            "exception_rate_pct": round((review_cnt / len(words_out)) * 100.0, 2),
            "total_verses": rec_stats["total_verses"],
            "recognized_verses": rec_stats["recognized_verses"],
            "verse_recognition_pct": rec_stats["verse_recognition_pct"],
            "non_stain_verse_recognition_pct": rec_stats["non_stain_verse_recognition_pct"],
            "flagged_verse_refs": rec_stats["flagged_verse_refs"],
            "resolution_breakdown": rec_stats["resolution_breakdown"],
            "tier1_consensus_count": sum(1 for w in words_out if w["provenance"]["experts"]["consensus_tier"] == "tier1_consensus"),
            "tier2_anomaly_count": sum(1 for w in words_out if w["provenance"]["experts"]["consensus_tier"] == "tier2_anomaly"),
            "tier3_philological_count": sum(1 for w in words_out if w["provenance"]["experts"]["consensus_tier"] == "tier3_philological"),
        },
        "gemini_telemetry": {
            "model": GEMINI_MODEL,
            "pass1_blind_strips": len(strips),
            "pass2_judge_strips": len(judge_jobs),
            "judge_trigger_rate_pct": round((len(judge_jobs) / max(1, len(strips))) * 100.0, 2),
            "pass1_input_tokens": pass1_in,
            "pass1_output_tokens": pass1_out,
            "pass2_input_tokens": pass2_in,
            "pass2_output_tokens": pass2_out,
            "total_input_tokens": tot_in,
            "total_output_tokens": tot_out,
            "mean_strip_latency_s": round(float(np.mean(latencies)), 3) if latencies else 0.0,
            "p95_strip_latency_s": round(float(np.percentile(latencies, 95)), 3) if latencies else 0.0,
            "standard_api_cost_usd": round(std_cost, 4),
            "batch_api_cost_usd_50pct_discount": round(batch_cost, 4),
            "wall_clock_seconds": elapsed_s,
        },
        "generated_at": now_iso,
    }
    (pilot_dir / "pilot_metrics.json").write_text(
        json.dumps(metrics_payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {"complete_doc": complete_doc, "metrics": metrics_payload}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Complete OT Book of Jonah Kraken CTC + MoE Pipeline")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--kraken-model", type=str, default="small")
    args = parser.parse_args()

    res = run_jonah_pilot(args.data_dir, max_workers=args.workers, model_spec=args.kraken_model)
    m = res["metrics"]
    print("=== BOOK OF JONAH (OT) COMPLETE MoE + KRAKEN CTC SUMMARY ===")
    print(json.dumps(m["pilot_scope"], indent=2))
    print(json.dumps(m["aligner_telemetry"], indent=2))
    print(json.dumps(m["consensus_summary"], indent=2))
    print(json.dumps(m["gemini_telemetry"], indent=2))
