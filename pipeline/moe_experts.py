#!/usr/bin/env python3
"""Expert 1 (Layout & Ink-Physics) + Expert 3 (Blind VLM) + Expert 4 (Guided Judge)
modules for the Scripture Pixels 4-Expert MoE Batch Pipeline.

Security: Reads GEMINI_API_KEY solely from os.environ and never prints, logs,
or writes the key value to any file or stdout.
"""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_ENDPOINT = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"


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
# Expert 1: Vaticanus 42-Line Ruling-Grid Lattice & Ink-Physics SNR
# ---------------------------------------------------------------------------

def fit_vaticanus_column_lines(
    mask: np.ndarray,
    contrast: np.ndarray,
    arr_rgb: np.ndarray,
    col: dict[str, Any],
    skip_ornaments: bool = False,
    expected_n: int = 42,
    y_bot_search: int = 1335,
) -> tuple[list[dict[str, Any]], float, int]:
    """Fit Codex Vaticanus ruling-grid lattice with global pitch search (no drift)."""
    h, w = mask.shape
    x0, x1 = col["x0"], col["x1"]
    ix0 = x0 + int((x1 - x0) * 0.10)
    ix1 = x1 - int((x1 - x0) * 0.04)

    hp = np.clip(contrast[:, ix0:ix1], 0.0, 85.0).mean(axis=1)
    kern = np.array([1.0, 2.0, 3.0, 2.0, 1.0])
    kern /= kern.sum()
    hps = np.convolve(hp, kern, mode="same")

    if skip_ornaments:
        for gy in range(225, 310):
            band = arr_rgb[max(0, gy - 8):min(h, gy + 8), ix0:ix1].astype(float)
            if band.size == 0:
                continue
            teal = ((band[:, :, 1] - band[:, :, 0] > 12) & (band[:, :, 2] - band[:, :, 0] > 6)).mean()
            red = ((band[:, :, 0] - band[:, :, 1] > 28) & (band[:, :, 0] - band[:, :, 2] > 28)).mean()
            if teal > 0.02 or red > 0.02:
                hps[max(0, gy - 12):min(h, gy + 12)] = 0.0

    med_col_peak = float(np.percentile(hps[300:min(1250, y_bot_search)], 90))
    first_min_e = max(14.0, med_col_peak * 0.52)
    cands_y0 = [y for y in range(255, 305) if hps[y] >= first_min_e and hps[y] >= hps[y - 4:y + 5].max()]
    if not cands_y0:
        cands_y0 = [260 + int(np.argmax(hps[260:300]))]

    best_score = -1e9
    best_y0, best_pitch = cands_y0[0], 25.2
    for y0_c in cands_y0:
        for pitch_c in np.linspace(24.0, 26.2, 111):
            sc = 0.0
            valid_k = 0
            for k in range(expected_n):
                yk = int(round(y0_c + k * pitch_c))
                if yk >= y_bot_search:
                    break
                pk_val = float(hps[max(0, yk - 3):min(h, yk + 4)].max())
                sc += pk_val
                if k < expected_n - 1:
                    ymid = int(round(yk + 0.5 * pitch_c))
                    sc -= 0.6 * float(hps[ymid])
                valid_k += 1
            if valid_k >= max(10, expected_n - 2) and sc > best_score:
                best_score = sc
                best_y0 = y0_c
                best_pitch = float(pitch_c)

    # First pass peaks
    raw_peaks: list[int] = []
    for k in range(expected_n):
        pred_y = int(round(best_y0 + k * best_pitch))
        if pred_y > y_bot_search:
            break
        lo = max(0, pred_y - 5)
        hi = min(h, pred_y + 6)
        gy = lo + int(np.argmax(hps[lo:hi]))
        raw_peaks.append(gy)

    # Median left/right column bounds across body lines (to detect gutter drop-caps cleanly)
    med_x0_cands = []
    med_x1_cands = []
    for pk in raw_peaks[2:min(len(raw_peaks), 38)]:
        cb = mask[max(0, pk - 9):min(h, pk + 9), max(0, x0 - 15):min(w, x1 + 15)].sum(axis=0)
        nz = np.where(cb >= 2)[0]
        if len(nz) >= 10:
            med_x0_cands.append(max(0, x0 - 15) + int(nz[0]))
            med_x1_cands.append(max(0, x0 - 15) + int(nz[-1]) + 1)
    med_x0 = int(np.median(med_x0_cands)) if med_x0_cands else x0
    med_x1 = int(np.median(med_x1_cands)) if med_x1_cands else x1

    lines: list[dict[str, Any]] = []
    for i, pk in enumerate(raw_peaks):
        y_top_lim = int(round(pk - best_pitch * 0.50)) if i == 0 else (raw_peaks[i - 1] + pk) // 2
        y_bot_lim = int(round(pk + best_pitch * 0.50)) if i == len(raw_peaks) - 1 else (pk + raw_peaks[i + 1]) // 2
        if i > 0:
            zone = hp[raw_peaks[i - 1]:pk]
            if len(zone) > 4:
                y_top_lim = raw_peaks[i - 1] + int(np.argmin(zone))
        if i < len(raw_peaks) - 1:
            zone = hp[pk:raw_peaks[i + 1]]
            if len(zone) > 4:
                y_bot_lim = pk + int(np.argmin(zone))

        core_y0 = max(y_top_lim, pk - 8)
        core_y1 = min(y_bot_lim, pk + 8)
        # Check for gutter drop-cap extending left of med_x0
        scan_x0 = max(0, med_x0 - 80)
        scan_x1 = min(w, med_x1 + 20)
        core_band = mask[core_y0:core_y1, scan_x0:scan_x1]
        col_sums = core_band.sum(axis=0)

        # Find main text body start near med_x0
        body_start_rel = (med_x0 - 8) - scan_x0
        nz_body = np.where(col_sums[max(0, body_start_rel):] >= 2)[0]
        xl = max(0, body_start_rel) + int(nz_body[0]) + scan_x0 if len(nz_body) else med_x0

        # Trim right edge at >10px whitespace gap beyond med_x1 - 22
        r_start_rel = max(0, (med_x1 - 22) - scan_x0)
        gap = 0
        last_r = r_start_rel
        for cx in range(r_start_rel, len(col_sums)):
            if col_sums[cx] >= 2:
                gap = 0
                last_r = cx
            else:
                gap += 1
                if gap >= 10:
                    break
        xr = min(scan_x0 + last_r + 1, med_x1 + 12)
        if xr <= xl + 40:
            xr = med_x1

        # Check for illuminated drop-cap / ecthesis protruding into left gutter
        drop_cap_x0: int | None = None
        gutter_band = mask[max(0, pk - 14):min(h, pk + 14), scan_x0:max(scan_x0 + 1, med_x0 - 6)]
        g_cols = gutter_band.sum(axis=0)
        nz_g = np.where(g_cols >= 3)[0]
        if len(nz_g) >= 5:
            # Connected component near med_x0 (not far-left Euthalian numeral separated by >24px gap)
            gx0 = scan_x0 + int(nz_g[0])
            # Check gap between gx0 block and xl
            # Scan leftward from right edge of gutter_band allowing <=16px gap
            gap_g = 0
            best_gx = xl
            for cx in range(gutter_band.shape[1] - 1, -1, -1):
                if gutter_band[:, cx].sum() >= 2:
                    gap_g = 0
                    best_gx = scan_x0 + cx
                else:
                    gap_g += 1
                    if gap_g > 16:
                        break
            if xl - best_gx >= 10:
                drop_cap_x0 = best_gx

        full_band = mask[y_top_lim:y_bot_lim, xl:xr]
        row_sums = full_band.sum(axis=1)
        nz_r = np.where(row_sums >= 2)[0]
        yt = y_top_lim + int(nz_r[0]) if len(nz_r) else y_top_lim
        yb = y_top_lim + int(nz_r[-1]) + 1 if len(nz_r) else y_bot_lim

        vp_core = mask[core_y0:core_y1, xl:xr].mean(axis=0) if xr > xl else np.zeros(1)
        vp_smooth = np.convolve(vp_core, np.array([1.0, 2.0, 1.0]) / 4.0, mode="same")

        ink_vals = contrast[core_y0:core_y1, xl:xr][mask[core_y0:core_y1, xl:xr]]
        med_c = float(np.median(ink_vals)) if len(ink_vals) > 8 else 18.0
        line_snr = round(max(0.15, min(1.0, (med_c - 10.0) / 52.0)), 3)

        lines.append({
            "index": i,
            "peak_y": pk,
            "y_top_lim": y_top_lim,
            "y_bot_lim": y_bot_lim,
            "y0": yt,
            "y1": yb,
            "x0": xl,
            "x1": xr,
            "drop_cap_x0": drop_cap_x0,
            "line_snr": line_snr,
            "vp": vp_smooth,
        })
    return lines, best_pitch, med_x0


def compute_token_snr(
    mask: np.ndarray,
    contrast: np.ndarray,
    bbox: list[float],
    w_img: int,
    h_img: int,
) -> float:
    x0 = max(0, int(bbox[0] * w_img))
    y0 = max(0, int(bbox[1] * h_img))
    x1 = min(w_img, int((bbox[0] + bbox[2]) * w_img) + 1)
    y1 = min(h_img, int((bbox[1] + bbox[3]) * h_img) + 1)
    sub_m = mask[y0:y1, x0:x1]
    sub_c = contrast[y0:y1, x0:x1]
    vals = sub_c[sub_m]
    if len(vals) < 4:
        return 0.35
    med_c = float(np.median(vals))
    # Also check ink coverage fraction inside box
    cov = float(sub_m.mean())
    snr = ((med_c - 10.0) / 50.0) * (0.85 + 0.15 * min(1.0, cov / 0.18))
    return round(max(0.15, min(0.99, snr)), 3)


# ---------------------------------------------------------------------------
# Paleographic Few-Shot Sheet Builder
# ---------------------------------------------------------------------------

def _img_to_b64_png(im: Image.Image) -> str:
    buf = BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def build_few_shot_sheet(data_dir: Path, cache_dir: Path) -> dict[str, str]:
    """Create and cache 3 Vaticanus paleographic exemplars + 1 Leningrad exemplar."""
    fs_dir = cache_dir / "few_shot"
    fs_dir.mkdir(parents=True, exist_ok=True)
    p1349 = Image.open(data_dir / "images" / "vaticanus_p1349.jpg").convert("RGB")
    len_im = Image.open(data_dir / "images" / "leningrad_001b.jpg").convert("RGB")

    # 1. Standard Greek majuscule + scriptio continua (p1349 Col 2 lines 1-3)
    ex1 = p1349.crop((965, 255, 1345, 345))
    ex1.save(fs_dir / "ex_vat_majuscule.png")
    # 2. Nomen sacrum ΘΝ / ΘΣ with supralinear overline (p1349 Col 2 lines 1-2)
    ex2 = p1349.crop((1150, 255, 1345, 325))
    ex2.save(fs_dir / "ex_vat_nomen_sacrum.png")
    # 3. Marginal corrector + yellow stain (p1349 Col 2 lines 7-11)
    ex3 = p1349.crop((965, 395, 1510, 525))
    ex3.save(fs_dir / "ex_vat_marginalia_stain.png")
    # 4. Leningrad Masoretic line-filler custodes (lines 7-9)
    ex4 = len_im.crop((920, 480, 1365, 625))
    ex4.save(fs_dir / "ex_len_filler.png")

    return {
        "vat_majuscule": _img_to_b64_png(ex1),
        "vat_nomen_sacrum": _img_to_b64_png(ex2),
        "vat_marginalia_stain": _img_to_b64_png(ex3),
        "len_filler": _img_to_b64_png(ex4),
    }


# ---------------------------------------------------------------------------
# Gemini REST Client + Official Batch API JSONL Builder
# ---------------------------------------------------------------------------

BLIND_GREEK_SYSTEM = (
    "You are a computational paleographer performing a STRICT DIPLOMATIC TRANSCRIPTION of 4th-century "
    "Greek biblical majuscule ink (Codex Vaticanus). Rules: "
    "(1) NEVER supply words from biblical memory or guess clipped letters outside the image. "
    "(2) Preserve strict scriptio continua (NO word spaces in main_lines). "
    "(3) Preserve nomina sacra contractions with supralinear bar as inked (e.g. ΘΣ, ΘΝ, ΘΥ, ΘΩ, ΚΣ, ΚΥ, ΙΣ, ΙΥ, ΧΣ, ΧΥ, ΠΝΑ). "
    "(4) Write standard uppercase Greek Α-Ω (use Σ for lunate sigma C). Strip later breathing/accent marks from diplomatic_ink. "
    "(5) Transcribe ONLY the main column lines from top to bottom (strip_line_index 1..N); ignore decorative headbands or crosses above line 1. "
    "(6) Put any outer-margin section numerals (Β, Γ, Δ...) or corrector notes into marginalia[], NEVER into main_lines[]. "
    "(7) Set damage_or_stain=true if parchment stain, severe fading, or water damage obscures any letter on that line, and use [?] for truly illegible glyphs."
)

BLIND_HEBREW_SYSTEM = (
    "You are a Hebrew Masoretic paleographer performing a STRICT DIPLOMATIC TRANSCRIPTION of medieval square Hebrew ink. "
    "Rules: (1) Read strictly RIGHT-TO-LEFT. (2) Preserve spaces between graphic words (maqqef compounds joined by ־). "
    "(3) Unpointed truncated glyphs at the far left margin are scribal space-fillers (custodes) — place them in line_fillers[], NEVER in diplomatic_ink. "
    "(4) Do NOT supply words from memory; report damage_or_stain=true if ink is faded/obscured."
)

BLIND_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "main_lines": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "strip_line_index": {"type": "INTEGER"},
                    "diplomatic_ink": {"type": "STRING"},
                    "damage_or_stain": {"type": "BOOLEAN"},
                    "visual_notes": {"type": "STRING"},
                },
                "required": ["strip_line_index", "diplomatic_ink", "damage_or_stain"],
            },
        },
        "marginalia": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "margin_side": {"type": "STRING"},
                    "anchor_line_index": {"type": "INTEGER"},
                    "diplomatic_ink": {"type": "STRING"},
                },
                "required": ["margin_side", "anchor_line_index", "diplomatic_ink"],
            },
        },
        "line_fillers": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
    },
    "required": ["main_lines", "marginalia"],
}

JUDGE_SYSTEM = (
    "You are an impartial computational paleographer auditing flagged manuscript alignments for Scripture Pixels (.spix.json). "
    "You receive a cropped manuscript strip image, Pass 1's blind diplomatic read, and the candidate aligned tokens for these lines. "
    "Inspect the ACTUAL INK carefully. Do NOT rubber-stamp canonical text when the manuscript differs! "
    "For each flagged token ID, emit an accurate verdict classifying whether the ink matches cleanly, shows a minor orthographic/itacism spelling "
    "(e.g. ΕΙ/Ι, ΕΟΡΑΚΑΜΕΝ vs ΕΩΡΑΚΑΜΕΝ, movable nu), shows a nomen sacrum contraction, shows a genuine variant/omission, has a stain/fading issue, "
    "needs a minor boundary shift, or is marginalia."
)

JUDGE_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "verdicts": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "token_id": {"type": "STRING"},
                    "judge_verdict": {
                        "type": "STRING",
                        "enum": [
                            "clean_match",
                            "boundary_shift",
                            "orthographic",
                            "nomen_sacrum",
                            "variant_or_omission",
                            "stain_uncertain",
                            "marginalia_insertion",
                        ],
                    },
                    "observed_ink": {"type": "STRING"},
                    "judge_rationale": {"type": "STRING"},
                },
                "required": ["token_id", "judge_verdict", "observed_ink", "judge_rationale"],
            },
        }
    },
    "required": ["verdicts"],
}


def build_blind_request_body(
    strip_b64: str,
    n_lines: int,
    few_shot: dict[str, str],
    script_type: str = "greek",
) -> dict[str, Any]:
    if script_type == "hebrew":
        parts = [
            {"text": "EXEMPLAR (Left-edge unpointed Masoretic line-filler custodes -> place in line_fillers[], not diplomatic_ink):"},
            {"inlineData": {"mimeType": "image/png", "data": few_shot["len_filler"]}},
            {"text": f"TARGET STRIP ({n_lines} RTL Hebrew lines top-to-bottom). Transcribe visible graphic words and list any left-edge line fillers separately:"},
            {"inlineData": {"mimeType": "image/png", "data": strip_b64}},
        ]
        sys_txt = BLIND_HEBREW_SYSTEM
    else:
        parts = [
            {"text": "Paleographic exemplars from this same scribal hand (Codex Vaticanus):"},
            {"text": "EXEMPLAR_1 (Standard Greek majuscule scriptio continua, lunate sigma C -> transcribe as Σ, no spaces):"},
            {"inlineData": {"mimeType": "image/png", "data": few_shot["vat_majuscule"]}},
            {"text": "EXEMPLAR_2 (Nomen sacrum ΘΝ / ΘΣ with supralinear bar -> transcribe as ΘΝ / ΘΣ, never expand):"},
            {"inlineData": {"mimeType": "image/png", "data": few_shot["vat_nomen_sacrum"]}},
            {"text": "EXEMPLAR_3 (Yellow stain + right-margin corrector note -> flag damage_or_stain=true and put margin text in marginalia[]):"},
            {"inlineData": {"mimeType": "image/png", "data": few_shot["vat_marginalia_stain"]}},
            {"text": f"TARGET STRIP ({n_lines} consecutive column lines top-to-bottom). Transcribe ONLY the visible ink:"},
            {"inlineData": {"mimeType": "image/png", "data": strip_b64}},
        ]
        sys_txt = BLIND_GREEK_SYSTEM

    return {
        "systemInstruction": {"parts": [{"text": sys_txt}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "temperature": 0.0,
            "thinkingConfig": {"thinkingLevel": "MINIMAL"},
            "responseMimeType": "application/json",
            "responseSchema": BLIND_RESPONSE_SCHEMA,
        },
    }


def _call_gemini(payload: dict[str, Any], timeout: int = 45, max_retries: int = 6) -> dict[str, Any]:
    import re
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is required")
    url = f"{GEMINI_ENDPOINT}?key={api_key}"
    data_bytes = json.dumps(payload).encode("utf-8")

    last_err: Exception | None = None
    for attempt in range(max_retries):
        t0 = time.time()
        try:
            req = urllib.request.Request(
                url, data=data_bytes, headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            latency = time.time() - t0
            txt = raw["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(txt)
            usage = raw.get("usageMetadata", {})
            return {
                "parsed": parsed,
                "usage": usage,
                "latency_s": round(latency, 3),
                "model": GEMINI_MODEL,
            }
        except urllib.error.HTTPError as exc:
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="ignore")
            except Exception:
                pass
            last_err = RuntimeError(f"HTTP {exc.code}: {exc.reason}")
            delay = min(45.0, 2.5 * (2 ** attempt))
            m = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', body)
            if m:
                delay = max(delay, float(m.group(1)) + 1.0)
            time.sleep(delay)
        except Exception as exc:
            last_err = exc
            time.sleep(min(20.0, 1.5 * (2 ** attempt)))
    raise RuntimeError(f"Gemini call failed after {max_retries} retries: {last_err}")


def run_blind_strips_concurrent(
    strips: list[dict[str, Any]],
    few_shot: dict[str, str],
    cache_dir: Path,
    jsonl_path: Path | None = None,
    max_workers: int = 5,
) -> dict[str, dict[str, Any]]:
    """Run Expert 3 Blind Diplomatic Reader across strips with resumable disk cache."""
    strip_cache_dir = cache_dir / "strips"
    strip_cache_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, dict[str, Any]] = {}
    todo: list[tuple[dict[str, Any], dict[str, Any], Path]] = []

    jsonl_lines: list[str] = []
    for st in strips:
        sid = st["strip_id"]
        cpath = strip_cache_dir / f"{sid}.json"
        payload = build_blind_request_body(
            st["strip_b64"], len(st["line_indices"]), few_shot, st.get("script_type", "greek")
        )
        if jsonl_path is not None:
            jsonl_lines.append(json.dumps({"key": sid, "request": payload}, ensure_ascii=False))

        if cpath.exists():
            results[sid] = json.loads(cpath.read_text(encoding="utf-8"))
        else:
            todo.append((st, payload, cpath))

    if jsonl_path is not None:
        jsonl_path.write_text("\n".join(jsonl_lines) + "\n", encoding="utf-8")

    if not todo:
        return results

    print(f"[Expert 3] Running {len(todo)} uncached blind strips (cached={len(results)}, concurrency={max_workers})...", flush=True)

    def _worker(item: tuple[dict[str, Any], dict[str, Any], Path]) -> tuple[str, dict[str, Any]]:
        st, payload, cpath = item
        res = _call_gemini(payload)
        out = {
            "strip_id": st["strip_id"],
            "folio": st["folio"],
            "column_index": st["column_index"],
            "line_indices": st["line_indices"],
            **res,
        }
        cpath.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        return st["strip_id"], out

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = [pool.submit(_worker, item) for item in todo]
        done = 0
        for fut in as_completed(futs):
            sid, out = fut.result()
            results[sid] = out
            done += 1
            if done % 15 == 0 or done == len(todo):
                print(f"[Expert 3] Completed {done}/{len(todo)} strips", flush=True)

    return results


def run_judge_strips_concurrent(
    judge_jobs: list[dict[str, Any]],
    cache_dir: Path,
    max_workers: int = 6,
) -> dict[str, dict[str, Any]]:
    """Run Expert 4 Pass 2 Guided Anomaly Judge ONLY on flagged strips."""
    j_cache = cache_dir / "judge"
    j_cache.mkdir(parents=True, exist_ok=True)
    results: dict[str, dict[str, Any]] = {}
    todo: list[tuple[dict[str, Any], dict[str, Any], Path]] = []

    for job in judge_jobs:
        jid = job["judge_key"]
        cpath = j_cache / f"{jid}.json"
        if cpath.exists():
            results[jid] = json.loads(cpath.read_text(encoding="utf-8"))
            continue

        prompt_txt = (
            "Audit these FLAGGED tokens on the attached manuscript strip.\n"
            f"Pass 1 Blind Diplomatic Read (per line): {json.dumps(job['blind_lines'], ensure_ascii=False)}\n"
            f"Flagged Candidate Tokens: {json.dumps(job['flagged_tokens'], ensure_ascii=False)}\n"
            "Inspect the ink in the image carefully and output verdicts JSON."
        )
        payload = {
            "systemInstruction": {"parts": [{"text": JUDGE_SYSTEM}]},
            "contents": [{
                "role": "user",
                "parts": [
                    {"text": prompt_txt},
                    {"inlineData": {"mimeType": "image/png", "data": job["strip_b64"]}},
                ],
            }],
            "generationConfig": {
                "temperature": 0.0,
                "thinkingConfig": {"thinkingLevel": "MINIMAL"},
                "responseMimeType": "application/json",
                "responseSchema": JUDGE_RESPONSE_SCHEMA,
            },
        }
        todo.append((job, payload, cpath))

    if not todo:
        return results

    print(f"[Expert 4] Judging {len(todo)} flagged strips (cached={len(results)}, concurrency={max_workers})...", flush=True)

    def _worker(item: tuple[dict[str, Any], dict[str, Any], Path]) -> tuple[str, dict[str, Any]]:
        job, payload, cpath = item
        res = _call_gemini(payload)
        out = {"judge_key": job["judge_key"], **res}
        cpath.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        return job["judge_key"], out

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = [pool.submit(_worker, item) for item in todo]
        done = 0
        for fut in as_completed(futs):
            jid, out = fut.result()
            results[jid] = out
            done += 1
            if done % 15 == 0 or done == len(todo):
                print(f"[Expert 4] Completed {done}/{len(todo)} judge strips", flush=True)

    return results
