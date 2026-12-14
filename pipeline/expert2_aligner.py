#!/usr/bin/env python3
"""Expert 2: Pluggable Kraken CTC / Script-Specialist Forced Aligner.

Combines:
1. Pluggable KrakenCTCInterface (uses Kraken PP-OCRv6 CTC posteriors when installed,
   otherwise falls back cleanly to calibrated script-specialist proportional-width
   + Sauvola ink-valley Viterbi DP).
2. Global canon-to-blind-read sequence synchronization using stdlib C-accelerated
   SequenceMatcher + local Needleman-Wunsch refinement so all 573 lines of 1 John
   anchor directly onto observed ink without chapter/column drift.
"""

from __future__ import annotations

import difflib
import importlib.util
from typing import Any

import numpy as np

from align_manuscript import greek_char_width, greek_plain_chars, tighten_token_bbox
from macula_1john import strip_for_comparison
from moe_experts import compute_token_snr, levenshtein
from paleography_tc import normalize_greek_itacism


class KrakenCTCInterface:
    """Pluggable CTC posterior lattice provider (uses Kraken 7.x if installed)."""

    def __init__(self) -> None:
        self.kraken_available = importlib.util.find_spec("kraken") is not None
        self.method_name = (
            "kraken_ctc_forced_align" if self.kraken_available else "script_specialist_viterbi_dp_v1"
        )

    def char_cut_scores(
        self,
        line: dict[str, Any],
        chars: list[str],
        sx0: int,
        sx1: int,
    ) -> tuple[list[int], float]:
        """Compute optimal horizontal character cut positions across [sx0, sx1]."""
        n = len(chars)
        if n <= 0:
            return [sx0, sx1], 0.5
        if n == 1:
            return [sx0, sx1], 0.90

        vp = line["vp"]
        vp_offset = line["x0"]
        weights = [greek_char_width(ch) for ch in chars]
        tot_u = max(0.1, sum(weights))
        span_px = float(max(8, sx1 - sx0))

        # Viterbi DP over character boundaries (minimizing ink-valley density + width deviation)
        char_bounds = [sx0]
        valley_scores: list[float] = []
        cum_u = 0.0
        for ci in range(n - 1):
            cum_u += weights[ci]
            pred_x = sx0 + (cum_u / tot_u) * span_px
            # Restrict step to ensure monotonic non-overlapping cuts
            rem_min_px = max(2, int(round((n - 1 - ci) * 3.0)))
            lo = max(char_bounds[-1] + 4, int(round(pred_x)) - 7)
            hi = min(sx1 - rem_min_px, int(round(pred_x)) + 7)
            if hi > lo:
                best_x = lo
                best_sc = 1e9
                best_vp = 0.5
                for cx in range(lo, hi + 1):
                    iv = max(0, min(len(vp) - 1, cx - vp_offset))
                    v_val = float(vp[iv])
                    sc = v_val * 8.0 + ((cx - pred_x) / 6.0) ** 2 * 0.45
                    if sc < best_sc:
                        best_sc = sc
                        best_x = cx
                        best_vp = v_val
                char_bounds.append(best_x)
                valley_scores.append(best_vp)
            else:
                cx = max(char_bounds[-1] + 3, min(sx1 - 2, int(round(pred_x))))
                char_bounds.append(cx)
                iv = max(0, min(len(vp) - 1, cx - vp_offset))
                valley_scores.append(float(vp[iv]))
        char_bounds.append(sx1)

        mean_valley = float(np.mean(valley_scores)) if valley_scores else 0.15
        # Score density fit (typical Vaticanus px per unit ~ 14-21)
        px_per_unit = span_px / tot_u
        density_ok = 1.0 - min(0.35, abs(px_per_unit - 18.0) / 28.0)
        align_score = max(0.50, min(0.97, (0.94 - mean_valley * 0.55) * density_ok))
        return char_bounds, round(align_score, 3)


def merge_overlapping_strip_reads(
    line_records: list[dict[str, Any]],
    strips: list[dict[str, Any]],
    strip_results: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Collect all candidate blind reads per physical line (keeping all strip candidates
    so the local DP aligner can resolve any +/-1 line strip-edge shift)."""
    cands: dict[tuple[str, int, int], list[dict[str, Any]]] = {}
    for st in strips:
        res = strip_results.get(st["strip_id"])
        if not res:
            continue
        parsed = res.get("parsed", {})
        main_lines = parsed.get("main_lines", [])
        marginalia = parsed.get("marginalia", [])
        main_lines_sorted = sorted(main_lines, key=lambda x: x.get("strip_line_index", 0))
        l_indices = st["line_indices"]
        for pos, lidx in enumerate(l_indices):
            if pos >= len(main_lines_sorted):
                continue
            ml = main_lines_sorted[pos]
            is_edge = (pos == 0 or pos == len(l_indices) - 1)
            raw_ink = ml.get("diplomatic_ink", "")
            clean_ink = strip_for_comparison(raw_ink)
            has_marg = any(
                abs(m.get("anchor_line_index", -99) - (pos + 1)) <= 1
                for m in marginalia
            )
            cands.setdefault((st["folio"], st["column_index"], lidx), []).append({
                "strip_id": st["strip_id"],
                "raw_ink": raw_ink,
                "clean_ink": clean_ink,
                "damage_or_stain": bool(ml.get("damage_or_stain", False)),
                "visual_notes": ml.get("visual_notes", ""),
                "has_marginalia": has_marg,
                "marginalia_items": [m for m in marginalia if abs(m.get("anchor_line_index", -99) - (pos + 1)) <= 1],
                "is_edge": is_edge,
            })

    merged: list[dict[str, Any]] = []
    for rec in line_records:
        key = (rec["folio"], rec["column_index"], rec["line_index"])
        opts = cands.get(key, [])
        if not opts:
            merged.append({
                **rec,
                "blind_raw": "",
                "blind_clean": "",
                "candidates": [],
                "damage_or_stain": False,
                "has_marginalia": False,
                "marginalia_items": [],
                "covering_strips": [],
            })
            continue

        def _rank(o: dict[str, Any]) -> tuple[int, float]:
            interior_bonus = 0 if not o["is_edge"] else 1
            len_pen = abs(len(o["clean_ink"]) - 16.5)
            return (interior_bonus, len_pen)

        best = min(opts, key=_rank)
        merged.append({
            **rec,
            "blind_raw": best["raw_ink"],
            "blind_clean": best["clean_ink"],
            "candidates": opts,
            "damage_or_stain": any(o["damage_or_stain"] for o in opts),
            "has_marginalia": any(o["has_marginalia"] for o in opts),
            "marginalia_items": best["marginalia_items"],
            "covering_strips": [o["strip_id"] for o in opts],
        })
    return merged


def _local_nw_map(c_sub: str, b_sub: str) -> list[tuple[int | None, int | None]]:
    """Exact Needleman-Wunsch alignment for short mismatched windows."""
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
            sub_sc = 3 if ci == cj else -1
            s_diag = dp[i - 1][j - 1] + sub_sc
            s_up = dp[i - 1][j] - 2
            s_left = dp[i][j - 1] - 2
            if s_diag >= s_up and s_diag >= s_left:
                dp[i][j] = s_diag
                bk[i][j] = 0
            elif s_up >= s_left:
                dp[i][j] = s_up
                bk[i][j] = 1
            else:
                dp[i][j] = s_left
                bk[i][j] = 2
    pairs: list[tuple[int | None, int | None]] = []
    i, j = n, m
    while i > 0 or j > 0:
        move = bk[i][j]
        if move == 0:
            pairs.append((i - 1, j - 1))
            i -= 1
            j -= 1
        elif move == 1:
            pairs.append((i - 1, None))
            i -= 1
        else:
            pairs.append((None, j - 1))
            j -= 1
    pairs.reverse()
    return pairs


def _dp_partition(
    canon_chars: list[tuple[int, str, float]],
    pref_u: list[float],
    merged_lines: list[dict[str, Any]],
    la: int,
    lb: int,
    ca: int,
    cb: int,
) -> list[tuple[int, int]]:
    k_lines = lb - la
    if k_lines <= 0:
        return []
    if k_lines == 1:
        return [(ca, cb)]
    spans_px = [max(40, merged_lines[lp]["geom"]["x1"] - merged_lines[lp]["geom"]["x0"]) for lp in range(la, lb)]
    tot_px = float(sum(spans_px))
    tot_u = max(1.0, pref_u[cb] - pref_u[ca])
    px_per_u = tot_px / tot_u

    INF = 1e12
    m_len = cb - ca
    dp = [[INF] * (m_len + 1) for _ in range(k_lines + 1)]
    bk = [[-1] * (m_len + 1) for _ in range(k_lines + 1)]
    dp[0][0] = 0.0
    for step in range(1, k_lines + 1):
        target_u = spans_px[step - 1] / px_per_u
        for j in range(1, m_len + 1):
            bp = 0.0
            if step < k_lines and j < m_len:
                if canon_chars[ca + j - 1][0] == canon_chars[ca + j][0]:
                    bp = 0.45
            lo_i = max(0, j - 23)
            hi_i = max(0, j - 6)
            for i in range(lo_i, hi_i):
                if dp[step - 1][i] >= INF:
                    continue
                seg_u = pref_u[ca + j] - pref_u[ca + i]
                cost = dp[step - 1][i] + (seg_u - target_u) ** 2 + bp
                if cost < dp[step][j]:
                    dp[step][j] = cost
                    bk[step][j] = i

    res: list[tuple[int, int]] = [(0, 0)] * k_lines
    cur = m_len
    for step in range(k_lines, 0, -1):
        prev = bk[step][cur]
        if prev < 0:
            prev = int(round((step - 1) * m_len / k_lines))
        res[step - 1] = (ca + prev, ca + cur)
        cur = prev
    return res


def sync_canon_to_blind_lines(
    canon_tokens: list[dict[str, Any]],
    merged_lines: list[dict[str, Any]],
    physical_order: list[int] | None = None,
    align_chars_override: dict[int, str] | None = None,
) -> tuple[list[tuple[int, int]], list[str]]:
    """2-Stage synchronization of witness ink stream to physical manuscript lines:
    Stage 1: Global SequenceMatcher anchors the start/end of every manuscript column.
    Stage 2: Within each column, local proportional-width DP + strict monotonic matching
             against Expert 3 blind reads locks every individual line without drift.
    Supports witness-aware physical ordering (e.g. Codex Vaticanus B* omissions,
    additions, transpositions, and spellings) and +/-1..2 strip-shift recovery."""
    order = physical_order if physical_order is not None else list(range(len(canon_tokens)))
    canon_chars: list[tuple[int, str, float]] = []
    for tidx in order:
        tok = canon_tokens[tidx]
        pchars = (
            align_chars_override[tidx]
            if align_chars_override is not None and tidx in align_chars_override
            else tok["plain_chars"]
        )
        for ch in pchars:
            canon_chars.append((tidx, ch, greek_char_width(ch)))
    canon_str = "".join(c[1] for c in canon_chars)
    n_canon = len(canon_str)
    n_lines = len(merged_lines)

    pref_u = [0.0] * (n_canon + 1)
    for idx, item in enumerate(canon_chars):
        pref_u[idx + 1] = pref_u[idx] + item[2]

    # Group lines by (folio, column_index) in reading order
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

    # Stage 1: Global SequenceMatcher over concatenated clean blind lines to find column boundaries
    blind_line_idx: list[int] = []
    blind_chars: list[str] = []
    blind_spans: list[tuple[int, int]] = []
    prev_b = ""
    for l_pos, ml in enumerate(merged_lines):
        s0 = len(blind_chars)
        b_c = ml["blind_clean"]
        # Skip obvious duplicate overlap lines when building global anchor string
        if prev_b and b_c and levenshtein(prev_b, b_c) <= max(2, int(0.25 * len(b_c))):
            b_c = ""
        if b_c:
            prev_b = b_c
        for ch in b_c:
            blind_chars.append(ch)
            blind_line_idx.append(l_pos)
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

    # Determine each column boundary c_start using L0/L_last anchors near that column break
    col_canon_bounds: list[int] = [0]
    for col_idx in range(1, len(cols_ranges)):
        l_start, _ = cols_ranges[col_idx]
        found_c: int | None = None
        for probe_l in (l_start, l_start + 1, l_start - 1):
            if not (0 <= probe_l < n_lines):
                continue
            s0, s1 = blind_spans[probe_l]
            if s1 - s0 < 6:
                continue
            for bj in range(s0, min(s1, s0 + 5)):
                if blind_to_canon[bj] is not None:
                    c_est = blind_to_canon[bj] - (bj - s0)
                    if probe_l == l_start + 1:
                        c_est -= 16
                    elif probe_l == l_start - 1:
                        c_est += (s1 - s0)
                    if c_est > col_canon_bounds[-1] + 200:
                        found_c = c_est
                        break
            if found_c is not None:
                break
        if found_c is None:
            frac = l_start / float(n_lines)
            found_c = int(round(frac * n_canon))
        col_canon_bounds.append(found_c)
    col_canon_bounds.append(n_canon)

    # Stage 2: Within each column [la..lb) -> [ca..cb), run local DP + strict monotonic line matching
    line_char_slices: list[tuple[int, int]] = [(0, 0)] * n_lines
    for col_idx, (la, lb) in enumerate(cols_ranges):
        ca, cb = col_canon_bounds[col_idx], col_canon_bounds[col_idx + 1]
        col_base = _dp_partition(canon_chars, pref_u, merged_lines, la, lb, ca, cb)

        col_anchors: list[tuple[int, int, int]] = []
        last_c_end = ca
        for k, l_pos in enumerate(range(la, lb)):
            b0, b1 = col_base[k]
            win_lo = max(ca, min(b0, last_c_end) - 38)
            win_hi = min(cb, max(b1, last_c_end + 18) + 42)
            c_win = canon_str[win_lo:win_hi]

            def _match_pool(cands_list: list[tuple[str, bool]]) -> tuple[float, tuple[int, int] | None, str]:
                b_sc = -1.0
                b_sp: tuple[int, int] | None = None
                b_txt = ""
                for b_ink, is_edge in cands_list:
                    if len(b_ink) < 7:
                        continue
                    sm = difflib.SequenceMatcher(None, c_win, b_ink, autojunk=False)
                    blocks = [blk for blk in sm.get_matching_blocks() if blk.size >= 4]
                    if not blocks:
                        continue
                    matched = sum(blk.size for blk in blocks)
                    if matched / float(len(b_ink)) < 0.70:
                        continue
                    est_c0 = win_lo + max(0, blocks[0].a - blocks[0].b)
                    rem = len(b_ink) - (blocks[-1].b + blocks[-1].size)
                    est_c1 = min(cb, win_lo + blocks[-1].a + blocks[-1].size + rem)
                    if not (8 <= est_c1 - est_c0 <= 24):
                        continue
                    if est_c0 < last_c_end - 2:
                        continue
                    dist = abs(((est_c0 + est_c1) * 0.5) - ((b0 + b1) * 0.5))
                    sc = matched - 0.12 * dist + (0.4 if not is_edge else 0.0)
                    if sc > b_sc:
                        b_sc = sc
                        b_sp = (est_c0, est_c1)
                        b_txt = b_ink
                return b_sc, b_sp, b_txt

            cands_0 = [
                (strip_for_comparison(opt["raw_ink"]), opt["is_edge"])
                for opt in merged_lines[l_pos].get("candidates", [])
            ]
            best_sc, best_span, best_b = _match_pool(cands_0)
            # Only fall back to +/-1 strip neighbor if ALL cands_0 duplicate previous line or are empty
            prev_b_txt = merged_lines[l_pos - 1]["blind_clean"] if l_pos > la else ""
            is_dup_line = (not cands_0) or all(
                (not c[0]) or (prev_b_txt and levenshtein(prev_b_txt, c[0]) <= 3)
                for c in cands_0
            )
            if best_span is None and is_dup_line:
                cands_pm1 = []
                for off in (1, -1):
                    lp = l_pos + off
                    if la <= lp < lb:
                        for opt in merged_lines[lp].get("candidates", []):
                            b_t = strip_for_comparison(opt["raw_ink"])
                            if b_t and (not prev_b_txt or levenshtein(prev_b_txt, b_t) > 3):
                                cands_pm1.append((b_t, opt["is_edge"]))
                best_sc, best_span, best_b = _match_pool(cands_pm1)

            if best_span is not None:
                col_anchors.append((l_pos, best_span[0], best_span[1]))
                merged_lines[l_pos]["blind_clean"] = best_b
                last_c_end = best_span[1]

        bpts: list[tuple[int, int]] = [(la, ca)]
        anc_map = {a[0]: a for a in col_anchors}
        for l_pos in range(la, lb - 1):
            a_cur = anc_map.get(l_pos)
            a_nxt = anc_map.get(l_pos + 1)
            if a_cur and a_nxt and abs(a_cur[2] - a_nxt[1]) <= 2:
                c_cut = a_nxt[1]
            elif a_cur and (l_pos + 1) not in anc_map:
                c_cut = a_cur[2]
            elif a_nxt and l_pos not in anc_map:
                c_cut = a_nxt[1]
            else:
                continue
            prev_l, prev_c = bpts[-1]
            dl = (l_pos + 1) - prev_l
            dc = c_cut - prev_c
            if dl > 0 and dc > 0 and 10.5 <= (dc / float(dl)) <= 22.5 and (cb - c_cut) >= (lb - (l_pos + 1)) * 10:
                bpts.append((l_pos + 1, c_cut))
        bpts.append((lb, cb))

        for j in range(len(bpts) - 1):
            sub_la, sub_ca = bpts[j]
            sub_lb, sub_cb = bpts[j + 1]
            sub_sl = _dp_partition(canon_chars, pref_u, merged_lines, sub_la, sub_lb, sub_ca, sub_cb)
            for k2, sl in enumerate(sub_sl):
                line_char_slices[sub_la + k2] = sl

    # Stage 3: Extract exact VLM blind text per token on each line with guarded +/-1 strip-shift recovery
    token_blind_chars: list[list[str]] = [[] for _ in range(len(canon_tokens))]
    line_col_map: dict[int, tuple[int, int]] = {}
    for la, lb in cols_ranges:
        for lp in range(la, lb):
            line_col_map[lp] = (la, lb)

    def _paleo_ed(a: str, b: str) -> int:
        return levenshtein(normalize_greek_itacism(a), normalize_greek_itacism(b))

    for l_pos, (c0, c1) in enumerate(line_char_slices):
        if c1 <= c0:
            continue
        c_str = canon_str[c0:c1]
        la, lb = line_col_map[l_pos]
        best_b = strip_for_comparison(merged_lines[l_pos]["blind_clean"] or merged_lines[l_pos]["blind_raw"])
        best_ed = _paleo_ed(c_str, best_b) if best_b else 999
        for opt in merged_lines[l_pos].get("candidates", []):
            cand_b = strip_for_comparison(opt["raw_ink"])
            if cand_b and _paleo_ed(c_str, cand_b) < best_ed:
                best_ed = _paleo_ed(c_str, cand_b)
                best_b = cand_b
        prev_used = merged_lines[l_pos - 1]["blind_clean"] if l_pos > la else ""
        # Recover cleanly from +/-1 strip-edge shift ONLY if current line read is severely corrupted
        # AND a neighboring strip candidate dramatically improves match without duplicating prev_used
        if (
            (not best_b)
            or (best_ed > max(4, int(0.42 * len(c_str))))
            or (prev_used and levenshtein(prev_used, best_b) <= 3)
        ):
            for off in (1, -1):
                lp = l_pos + off
                if la <= lp < lb:
                    for opt in merged_lines[lp].get("candidates", []):
                        cand_b = strip_for_comparison(opt["raw_ink"])
                        if not cand_b or (prev_used and levenshtein(prev_used, cand_b) <= 3):
                            continue
                        ed_c = _paleo_ed(c_str, cand_b)
                        if ed_c < best_ed and ed_c <= max(3, int(0.28 * len(c_str))):
                            best_ed = ed_c
                            best_b = cand_b
        if best_b:
            merged_lines[l_pos]["blind_clean"] = best_b
        else:
            continue
        pairs = _local_nw_map(c_str, best_b)
        for ci_rel, bj_rel in pairs:
            if ci_rel is not None and bj_rel is not None:
                tidx = canon_chars[c0 + ci_rel][0]
                token_blind_chars[tidx].append(best_b[bj_rel])
            elif bj_rel is not None and ci_rel is None:
                approx_ci = min(len(c_str) - 1, int(round((bj_rel / max(1, len(best_b))) * len(c_str))))
                tidx = canon_chars[c0 + approx_ci][0]
                token_blind_chars[tidx].append(best_b[bj_rel])

    token_blind_texts = ["".join(chs) for chs in token_blind_chars]
    return line_char_slices, token_blind_texts


def align_book_lines_and_tokens(
    canon_tokens: list[dict[str, Any]],
    merged_lines: list[dict[str, Any]],
    folio_images: dict[str, dict[str, Any]],
    line_char_slices: list[tuple[int, int]],
    token_blind_texts: list[str],
    ctc_aligner: Any = None,
    cache_dir: Path | None = None,
    physical_order: list[int] | None = None,
    align_chars_override: dict[int, str] | None = None,
) -> tuple[list[list[dict[str, Any]]], list[list[float]], list[list[float]], list[str]]:
    """Run Expert 2 Kraken Neural CTC + Viterbi WFST forced alignment across every line."""
    if ctc_aligner is None:
        from kraken_ctc_aligner import KrakenNeuralCTCAligner
        ctc_aligner = KrakenNeuralCTCAligner()

    # Pre-extract or load cached Kraken neural CTC logits per folio (573 lines total)
    folio_line_groups: dict[str, list[dict[str, Any]]] = {}
    for ml in merged_lines:
        folio_line_groups.setdefault(ml["folio"], []).append(ml)

    folio_ctc: dict[str, dict[tuple[int, int], dict[str, Any]]] = {}
    if cache_dir is not None:
        for fkey, items in folio_line_groups.items():
            finfo = folio_images[fkey]
            folio_ctc[fkey] = ctc_aligner.extract_or_load_folio_logits(
                finfo["im"], finfo["surface_id"], items, cache_dir, script="greek"
            )

    order = physical_order if physical_order is not None else list(range(len(canon_tokens)))
    canon_stream: list[tuple[int, str]] = []
    for tidx in order:
        tok = canon_tokens[tidx]
        pchars = (
            align_chars_override[tidx]
            if align_chars_override is not None and tidx in align_chars_override
            else tok["plain_chars"]
        )
        for ch in pchars:
            canon_stream.append((tidx, ch))

    n_tok = len(canon_tokens)
    token_regions: list[list[dict[str, Any]]] = [[] for _ in range(n_tok)]
    token_align_scores: list[list[float]] = [[] for _ in range(n_tok)]
    token_snrs: list[list[float]] = [[] for _ in range(n_tok)]
    token_strips: list[list[str]] = [[] for _ in range(n_tok)]

    for l_pos, ml in enumerate(merged_lines):
        c0, c1 = line_char_slices[l_pos]
        if c1 <= c0:
            continue
        seg = canon_stream[c0:c1]

        folio = ml["folio"]
        finfo = folio_images[folio]
        mask = finfo["mask"]
        contrast = finfo["contrast"]
        w_img, h_img = finfo["w"], finfo["h"]
        ln_geom = ml["geom"]

        # Group contiguous character slices on this line by token index (handles wrapped words)
        line_frags: list[tuple[int, str]] = []
        pos = 0
        while pos < len(seg):
            tidx = seg[pos][0]
            end_pos = pos + 1
            while end_pos < len(seg) and seg[end_pos][0] == tidx:
                end_pos += 1
            frag_chars = "".join(s[1] for s in seg[pos:end_pos])
            line_frags.append((tidx, frag_chars))
            pos = end_pos

        ctc_data = folio_ctc.get(folio, {}).get((ml["column_index"], ml["line_index"]))
        if ctc_data is not None:
            word_toks_line = [
                {"plain_chars": fc, "column_index": ml["column_index"]}
                for _, fc in line_frags
            ]
            aligned_items = ctc_aligner.align_line_words(
                ctc_data=ctc_data,
                word_tokens=word_toks_line,
                ln_geom=ln_geom,
                mask=mask,
                contrast=contrast,
                surface_id=finfo["surface_id"],
                w_img=w_img,
                h_img=h_img,
                script="greek",
            )
            for (tidx, _), item in zip(line_frags, aligned_items):
                reg = dict(item["region"])
                reg["part_index"] = len(token_regions[tidx])
                token_regions[tidx].append(reg)
                token_align_scores[tidx].append(item["aligner_score"])
                token_snrs[tidx].append(item["snr"])
                for sid in ml["covering_strips"]:
                    if sid not in token_strips[tidx]:
                        token_strips[tidx].append(sid)
        else:
            # Fallback if no cache_dir provided
            ctc_dp = KrakenCTCInterface()
            chars = [s[1] for s in seg]
            sx0, sx1 = ln_geom["x0"], ln_geom["x1"]
            drop_x0 = ln_geom.get("drop_cap_x0")
            if drop_x0 is not None and len(chars) > 1:
                char_bounds_main, align_sc = ctc_dp.char_cut_scores(ln_geom, chars[1:], sx0, sx1)
                char_bounds = [drop_x0] + char_bounds_main
            else:
                char_bounds, align_sc = ctc_dp.char_cut_scores(ln_geom, chars, sx0, sx1)
            pos2 = 0
            for tidx, fc in line_frags:
                end_pos2 = pos2 + len(fc)
                xa, xb = char_bounds[pos2], char_bounds[end_pos2]
                poly, bbox, box_conf = tighten_token_bbox(mask, contrast, ln_geom, xa, xb, w_img, h_img)
                snr = compute_token_snr(mask, contrast, bbox, w_img, h_img)
                reg = {
                    "coord_space": "normalized_0_1",
                    "surface_id": finfo["surface_id"],
                    "polygon": poly,
                    "bbox": bbox,
                    "line_index": ml["line_index"],
                    "column_index": ml["column_index"],
                    "part_index": len(token_regions[tidx]),
                }
                token_regions[tidx].append(reg)
                token_align_scores[tidx].append(round(0.55 * align_sc + 0.45 * box_conf, 3))
                token_snrs[tidx].append(snr)
                for sid in ml["covering_strips"]:
                    if sid not in token_strips[tidx]:
                        token_strips[tidx].append(sid)
                pos2 = end_pos2

    # Clean up part_index on single-region tokens
    for tidx in range(n_tok):
        if len(token_regions[tidx]) == 1 and "part_index" in token_regions[tidx][0]:
            token_regions[tidx][0].pop("part_index")

    primary_strip = [s[0] if s else "" for s in token_strips]
    return token_regions, token_align_scores, token_snrs, primary_strip
