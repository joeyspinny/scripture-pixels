#!/usr/bin/env python3
"""Genuine Kraken Neural CTC + Viterbi WFST Forced Aligner (Expert 2 Upgrade).

Uses Kraken 7.x (`small-models-for-glam/kraken-ppocrv6-small` or `medium`
multilingual historical CTC recognizer) to compute real neural CTC emission
log-probabilities P in R^{T x |Sigma|} over cropped manuscript lines, caches
per-line neural logits to disk, and runs script-aware Viterbi WFST forced
alignment for both:
  - Greek Majuscule scriptio continua (Codex Vaticanus Vat.gr.1209, LTR)
    with paleographic case/lunate-sigma/homoglyph equivalence classes,
    nomina sacra contractions, and illuminated drop-cap handling.
  - Masoretic Hebrew (Leningrad Codex B 19a, RTL)
    with BiDi display-order CTC alignment, inter-word space anchoring,
    maqqef handling, and left-margin custodes line-filler exclusion.

Fuses neural CTC character-cut anchors with Sauvola x-height ink-valley
micro-snapping and emits calibrated `aligner_score` + `aligner_method =
"kraken_ctc_wfst_v1"`.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

from align_manuscript import greek_char_width, hebrew_base_width, tighten_token_bbox  # noqa: E402
from moe_experts import compute_token_snr  # noqa: E402

ALIGNER_METHOD_NAME = "kraken_ctc_wfst_v1"

DEFAULT_MODEL_SPECS = {
    "tiny": {
        "repo_id": "small-models-for-glam/kraken-ppocrv6-tiny",
        "filename": "tiny.safetensors",
        "local_rel": "models/kraken-ppocrv6-tiny/tiny.safetensors",
    },
    "small": {
        "repo_id": "small-models-for-glam/kraken-ppocrv6-small",
        "filename": "small.safetensors",
        "local_rel": "models/kraken-ppocrv6-small/small.safetensors",
    },
    "medium": {
        "repo_id": "small-models-for-glam/kraken-ppocrv6-medium",
        "filename": "medium.safetensors",
        "local_rel": "models/kraken-ppocrv6-medium/medium.safetensors",
    },
}

# Paleographic visual equivalence classes in Kraken PP-OCRv6's 1,622-char codec.
# 4th-century uncial Greek (Vaticanus) shares letterforms across Greek upper/lower,
# lunate sigma (Ϲ/ϲ/C/c), and Cyrillic/Latin visual homoglyphs.
GREEK_EQUIV_MAP: dict[str, str] = {
    "Α": "ΑαАаAa",
    "Β": "ΒβВвB",
    "Γ": "ΓγГг",
    "Δ": "ΔδД",
    "Ε": "ΕεЕеEe",
    "Ζ": "ΖζZz",
    "Η": "ΗηИиНнHh",
    "Θ": "ΘθӨө",
    "Ι": "ΙιІіIi",
    "Κ": "ΚκКкKk",
    "Λ": "ΛλЛл",
    "Μ": "ΜμМмMm",
    "Ν": "ΝνNn",
    "Ξ": "Ξξ",
    "Ο": "ΟοОоOo",
    "Π": "ΠπПп",
    "Ρ": "ΡρРрPp",
    "Σ": "ΣσςϹϲCcСс",
    "Τ": "ΤτТтTt",
    "Υ": "ΥυУуYy",
    "Φ": "ΦφФф",
    "Χ": "ΧχХхXx",
    "Ψ": "ΨψѰѱ",
    "Ω": "ΩωѠѡ",
}

# Masoretic square Hebrew consonantal visual equivalence tolerance
HEBREW_EQUIV_MAP: dict[str, str] = {
    "א": "א",
    "ב": "בכ",
    "ג": "גנ",
    "ד": "דר",
    "ה": "הח",
    "ו": "ויזן",
    "ז": "זוי",
    "ח": "חהת",
    "ט": "טמ",
    "י": "יו",
    "ך": "ךןף",
    "כ": "כב",
    "ל": "ל",
    "מ": "םמ",
    "ם": "םמס",
    "ן": "ןו",
    "נ": "נג",
    "ס": "סם",
    "ע": "עצ",
    "ף": "ףך",
    "פ": "פכ",
    "ץ": "ץע",
    "צ": "צע",
    "ק": "קר",
    "ר": "רד",
    "ש": "ש",
    "ת": "תח",
    " ": " .,:־",
}


def resolve_kraken_model_path(
    data_dir: Path,
    model_spec: str = "small",
) -> Path:
    """Resolve local Kraken model path, downloading from HuggingFace Hub if absent."""
    p = Path(model_spec)
    if p.exists():
        return p

    spec = DEFAULT_MODEL_SPECS.get(model_spec, DEFAULT_MODEL_SPECS["small"])
    local_path = data_dir / spec["local_rel"]
    if local_path.exists() and local_path.stat().st_size > 1_000_000:
        return local_path

    local_path.parent.mkdir(parents=True, exist_ok=True)
    from huggingface_hub import hf_hub_download

    downloaded = hf_hub_download(
        repo_id=spec["repo_id"],
        filename=spec["filename"],
        local_dir=str(local_path.parent),
    )
    return Path(downloaded)


class KrakenNeuralCTCAligner:
    """Real Kraken 7.x neural CTC posterior extractor + Viterbi WFST forced aligner."""

    def __init__(
        self,
        data_dir: Path | None = None,
        model_spec: str = "small",
        device: str = "cpu",
        batch_size: int = 16,
    ) -> None:
        self.data_dir = data_dir or (ROOT / "data")
        self.model_spec = model_spec
        if device == "cuda" and not torch.cuda.is_available():
            device = "cpu"
        self.device = device
        self.batch_size = batch_size
        self.method_name = ALIGNER_METHOD_NAME
        self._loaded = False
        self._rec_model = None
        self._c2l: dict[str, list[int]] = {}
        self.model_path: Path | None = None
        self.total_inference_s = 0.0
        self.lines_inferred = 0
        self.lines_cached = 0

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        from kraken.models import load_models
        from kraken.tasks import RecognitionTaskModel

        self.model_path = resolve_kraken_model_path(self.data_dir, self.model_spec)
        models = load_models(self.model_path)
        self._rec_model = RecognitionTaskModel(models)
        if self.device != "cpu":
            self._rec_model.to(self.device)
        self._c2l = dict(self._rec_model.net.codec.c2l)
        self._loaded = True

    def _equiv_label_ids(self, ch: str, script: str) -> list[int]:
        self._ensure_loaded()
        emap = HEBREW_EQUIV_MAP if script == "hebrew" else GREEK_EQUIV_MAP
        chars = emap.get(ch, ch)
        ids: list[int] = []
        for ec in chars:
            if ec in self._c2l:
                ids.extend(self._c2l[ec])
        if not ids and ch in self._c2l:
            ids.extend(self._c2l[ch])
        return sorted(set(ids))

    def extract_or_load_folio_logits(
        self,
        im: Image.Image,
        surface_id: str,
        line_items: list[dict[str, Any]],
        cache_dir: Path,
        script: str = "greek",
    ) -> dict[tuple[int, int], dict[str, Any]]:
        """Run Kraken RecognitionTaskModel on all lines of a folio (with compressed .npz disk cache)."""
        ctc_dir = cache_dir / "kraken_ctc"
        ctc_dir.mkdir(parents=True, exist_ok=True)

        out: dict[tuple[int, int], dict[str, Any]] = {}
        pending: list[tuple[dict[str, Any], Path, int, int, int, int, int]] = []

        w_img, h_img = im.size
        for item in line_items:
            col_i = int(item["column_index"])
            line_i = int(item["line_index"])
            geom = item["geom"]
            npz_path = ctc_dir / f"{surface_id}_c{col_i}_l{line_i:03d}.npz"
            meta_path = ctc_dir / f"{surface_id}_c{col_i}_l{line_i:03d}.json"

            x0_base = geom.get("drop_cap_x0") if geom.get("drop_cap_x0") is not None else geom["x0"]
            x0 = max(0, int(x0_base) - 4)
            x1 = min(w_img - 1, int(geom["x1"]) + 4)
            y0 = max(0, int(geom["y_top_lim"]) - 2)
            y1 = min(h_img - 1, int(geom["y_bot_lim"]) + 2)
            yb = max(y0 + 1, min(y1 - 1, int(geom["peak_y"]) + (3 if script == "hebrew" else 4)))

            if npz_path.exists() and meta_path.exists():
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                arr = np.load(npz_path)["logits"].astype(np.float32)
                out[(col_i, line_i)] = {**meta, "logits": arr}
                self.lines_cached += 1
            else:
                pending.append((item, npz_path, x0, x1, y0, y1, yb))

        if not pending:
            return out

        self._ensure_loaded()
        from kraken.configs import RecognitionInferenceConfig
        from kraken.containers import BaselineLine, Segmentation

        bl_lines = []
        for idx, (item, _, x0, x1, y0, y1, yb) in enumerate(pending):
            bl_lines.append(
                BaselineLine(
                    id=f"{surface_id}_{idx}",
                    baseline=[(x0, yb), (x1, yb)],
                    boundary=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
                )
            )

        text_dir = "horizontal-rl" if script == "hebrew" else "horizontal-lr"
        seg = Segmentation(
            type="baselines",
            imagename=surface_id,
            text_direction=text_dir,
            script_detection=False,
            lines=bl_lines,
            regions={},
            line_orders=[],
        )
        padding = 16
        cfg = RecognitionInferenceConfig(
            batch_size=self.batch_size,
            return_logits=True,
            return_line_image=True,
            bidi_reordering=("R" if script == "hebrew" else False),
            padding=padding,
            accelerator=("gpu" if self.device == "cuda" else "cpu"),
            device=1,
            num_threads=2,
        )

        t0 = time.time()
        recs = list(self._rec_model.predict(im, seg, cfg))
        dt = time.time() - t0
        self.total_inference_s += dt
        self.lines_inferred += len(pending)

        net_scale = float(getattr(self._rec_model.net, "net_scale", 8.0) or 8.0)

        for (item, npz_path, x0, x1, y0, y1, yb), rec in zip(pending, recs):
            col_i = int(item["column_index"])
            line_i = int(item["line_index"])
            logits_np = (
                rec.logits.detach().cpu().numpy().astype(np.float16)
                if rec.logits is not None
                else np.zeros((1, 1), dtype=np.float16)
            )
            line_w = int(rec.image.width) if rec.image is not None else max(8, x1 - x0)
            meta = {
                "surface_id": surface_id,
                "column_index": col_i,
                "line_index": line_i,
                "x0_crop": x0,
                "x1_crop": x1,
                "y0_crop": y0,
                "y1_crop": y1,
                "line_width": line_w,
                "padding": padding,
                "net_scale": net_scale,
                "pred_text": rec.prediction,
                "model": self.model_spec,
            }
            np.savez_compressed(npz_path, logits=logits_np)
            meta_path = npz_path.with_suffix(".json")
            meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            out[(col_i, line_i)] = {**meta, "logits": logits_np.astype(np.float32)}

        return out

    def viterbi_wfst_align_chars(
        self,
        ctc_data: dict[str, Any],
        chars: list[str],
        script: str,
        sx0: int,
        sx1: int,
        temperature: float = 1.0,
    ) -> tuple[list[tuple[int, int, float]], float]:
        """Run Viterbi WFST / CTC forced alignment over cached Kraken neural logits.

        Returns:
          - per_char_spans: list of (cx0, cx1, ctc_prob) in **logical order** of `chars`
          - mean_ctc_prob: mean posterior across aligned characters
        """
        logits_np = ctc_data["logits"]  # (C, T)
        if logits_np.ndim != 2 or logits_np.shape[1] < max(4, 2 * len(chars)) or not chars:
            # Graceful proportional fallback if line image was degenerate
            n = max(1, len(chars))
            step = (sx1 - sx0) / float(n)
            if script == "hebrew":
                spans = [
                    (int(round(sx1 - (i + 1) * step)), int(round(sx1 - i * step)), 0.55)
                    for i in range(len(chars))
                ]
            else:
                spans = [
                    (int(round(sx0 + i * step)), int(round(sx0 + (i + 1) * step)), 0.55)
                    for i in range(len(chars))
                ]
            return spans, 0.55

        logits_t = torch.from_numpy(logits_np).float()
        em = (logits_t / temperature).log_softmax(dim=0).T  # (T, C)
        T = int(em.size(0))

        # Display order for CNN horizontal scan (left-to-right)
        display_chars = list(reversed(chars)) if script == "hebrew" else list(chars)
        L = len(display_chars)

        wfst_em = torch.full((T, L), -12.0, dtype=torch.float32)
        for j, ch in enumerate(display_chars):
            idxs = self._equiv_label_ids(ch, script)
            if idxs:
                sc = torch.logsumexp(em[:, idxs], dim=1)
                # For spaces in Hebrew, also allow blank state lightly so tight word gaps never break path
                if ch == " ":
                    sc = torch.logsumexp(torch.stack([sc, em[:, 0] - 1.2], dim=1), dim=1)
                wfst_em[:, j] = sc

        # Coordinate scaling matching Kraken's CTCRecognitionInferenceMixin
        padding = float(ctc_data.get("padding", 16))
        net_scale = float(ctc_data.get("net_scale", 8.0))
        line_w = float(ctc_data.get("line_width", max(8, sx1 - sx0)))
        x0_crop = float(ctc_data.get("x0_crop", sx0))
        seq_padded = T * net_scale
        denom = max(1.0, seq_padded - 2.0 * padding)
        in_scale = line_w / denom

        def t_to_x(t_val: float) -> int:
            px = x0_crop + (t_val * net_scale - padding) * in_scale
            return int(round(max(float(sx0), min(float(sx1), px))))

        # Restrict start/end padding frames slightly so alignment stays inside [sx0, sx1]
        t_min_px = max(0, int(math.floor(((sx0 - x0_crop) / max(1e-6, in_scale) + padding) / net_scale)))
        t_max_px = min(T, int(math.ceil(((sx1 - x0_crop) / max(1e-6, in_scale) + padding) / net_scale)))
        if t_max_px - t_min_px < L + 2:
            t_min_px, t_max_px = 0, T

        em_sub = em[t_min_px:t_max_px]
        wfst_sub = wfst_em[t_min_px:t_max_px]
        T_sub = int(em_sub.size(0))

        # Viterbi Trellis (stay on blank vs advance to next character)
        trellis = torch.full((T_sub + 1, L + 1), -1e9, dtype=torch.float32)
        trellis[0, 0] = 0.0
        trellis[1:, 0] = torch.cumsum(em_sub[:, 0], 0)

        for t in range(T_sub):
            stay = trellis[t, 1:] + em_sub[t, 0]
            adv = trellis[t, :-1] + wfst_sub[t]
            trellis[t + 1, 1:] = torch.maximum(stay, adv)

        # Backtrack from optimal end time
        j = L
        t_cur = int(torch.argmax(trellis[L:, j]).item()) + L
        char_t_bounds: list[tuple[int, int, float]] = [(0, 0, 0.5)] * L

        cur_end = t_cur
        cur_probs: list[float] = []
        failed = False
        for t in range(t_cur, 0, -1):
            stayed = float(trellis[t - 1, j] + em_sub[t - 1, 0])
            changed = float(trellis[t - 1, j - 1] + wfst_sub[t - 1, j - 1])
            if changed >= stayed:
                p_val = float(math.exp(min(0.0, float(wfst_sub[t - 1, j - 1]))))
                cur_probs.append(p_val)
                t_start = t - 1
                t_end = max(t_start + 1, cur_end)
                mean_p = float(sum(cur_probs) / len(cur_probs))
                char_t_bounds[j - 1] = (t_min_px + t_start, t_min_px + t_end, mean_p)
                j -= 1
                cur_end = t - 1
                cur_probs = []
                if j == 0:
                    break
            else:
                p_stay = float(math.exp(min(0.0, float(em_sub[t - 1, 0]))))
                cur_probs.append(p_stay)
        if j != 0:
            failed = True

        if failed:
            # Uniform proportional fallback inside [sx0, sx1]
            step = (sx1 - sx0) / float(L)
            disp_spans = [
                (int(round(sx0 + i * step)), int(round(sx0 + (i + 1) * step)), 0.52)
                for i in range(L)
            ]
        else:
            disp_spans = []
            for idx_c, (ts, te, cp) in enumerate(char_t_bounds):
                cx0 = t_to_x(float(ts))
                # Expand end up to next char start for contiguous coverage
                if idx_c + 1 < L:
                    cx1 = max(cx0 + 2, t_to_x(float(char_t_bounds[idx_c + 1][0])))
                else:
                    cx1 = max(cx0 + 2, sx1)
                if idx_c == 0:
                    cx0 = sx0
                disp_spans.append((cx0, min(sx1, cx1), cp))

        # Restore logical reading order (reverse display spans for RTL Hebrew)
        logical_spans = list(reversed(disp_spans)) if script == "hebrew" else disp_spans
        probs = [s[2] for s in logical_spans if (display_chars[0] != " " or True)]
        mean_prob = float(np.mean(probs)) if probs else 0.65
        return logical_spans, round(mean_prob, 3)

    def snap_word_boundaries_with_ink_valleys(
        self,
        word_char_spans: list[tuple[int, int, float]],
        word_texts: list[str],
        ln_geom: dict[str, Any],
        mask: np.ndarray,
        script: str,
        sx0: int,
        sx1: int,
    ) -> tuple[list[tuple[int, int]], list[float]]:
        """Fuse CTC word boundaries with Sauvola x-height ink-valley micro-snapping.

        Returns:
          - word_boxes_x: list of (wx0, wx1) in image pixels
          - word_align_scores: calibrated Kraken CTC + valley + width-fit scores
        """
        m = len(word_char_spans)
        if m == 0:
            return [], []

        pk = int(ln_geom["peak_y"])
        core_y0 = max(int(ln_geom["y_top_lim"]), pk - 5)
        core_y1 = min(int(ln_geom["y_bot_lim"]), pk + 6)
        w_img = mask.shape[1]
        vp_line = mask[core_y0:core_y1, max(0, sx0):min(w_img, sx1)].mean(axis=0)
        if len(vp_line) == 0:
            vp_line = np.zeros(max(1, sx1 - sx0), dtype=float)

        def _valley(gx: int) -> float:
            idx = max(0, min(len(vp_line) - 1, gx - sx0))
            return float(vp_line[idx])

        # Compute raw CTC boundary cuts between consecutive words
        if m == 1:
            word_boxes_x = [(sx0, sx1)]
            mean_p = word_char_spans[0][2]
            sc = max(0.55, min(0.98, 0.58 + 0.38 * mean_p))
            return word_boxes_x, [round(sc, 3)]

        # Expected proportional widths as sanity anchor against CTC drift
        if script == "hebrew":
            weights = [hebrew_base_width(t) for t in word_texts]
        else:
            weights = [max(0.5, sum(greek_char_width(c) for c in t)) for t in word_texts]
        tot_u = max(0.1, sum(weights))
        span_px = float(max(10, sx1 - sx0))

        rad = 7 if script == "hebrew" else 5
        cuts: list[int] = []
        valley_vals: list[float] = []

        if script == "hebrew":
            # RTL: word 0 is rightmost (near sx1), word m-1 is leftmost (near sx0)
            prev_x = sx1
            cum_u = 0.0
            for k in range(m - 1):
                cum_u += weights[k]
                prop_x = sx1 - (cum_u / tot_u) * span_px
                # CTC cut between word k (left edge) and word k+1 (right edge)
                ctc_left_k = word_char_spans[k][0]
                ctc_right_nxt = word_char_spans[k + 1][1]
                ctc_mid = 0.5 * (ctc_left_k + ctc_right_nxt)
                # Blend CTC anchor strongly (0.80) with proportional prior (0.20)
                anchor = 0.80 * ctc_mid + 0.20 * prop_x
                rem_min = max(4, (m - 1 - k) * 6)
                lo = max(sx0 + rem_min, int(round(anchor)) - rad)
                hi = min(prev_x - 6, int(round(anchor)) + rad)
                if hi >= lo:
                    best_x = lo
                    best_cost = 1e9
                    best_v = 0.2
                    for cx in range(lo, hi + 1):
                        v = _valley(cx)
                        cost = v * 9.0 + ((cx - ctc_mid) / 5.0) ** 2 * 0.45
                        if cost < best_cost:
                            best_cost = cost
                            best_x = cx
                            best_v = v
                    cuts.append(best_x)
                    valley_vals.append(best_v)
                    prev_x = best_x
                else:
                    cx = max(sx0 + rem_min, min(prev_x - 5, int(round(anchor))))
                    cuts.append(cx)
                    valley_vals.append(_valley(cx))
                    prev_x = cx

            word_boxes_x = []
            xr = sx1
            for k in range(m - 1):
                xl = cuts[k]
                word_boxes_x.append((xl, xr))
                xr = xl
            word_boxes_x.append((sx0, xr))
        else:
            # LTR: word 0 is leftmost (near sx0), word m-1 is rightmost (near sx1)
            prev_x = sx0
            cum_u = 0.0
            for k in range(m - 1):
                cum_u += weights[k]
                prop_x = sx0 + (cum_u / tot_u) * span_px
                ctc_right_k = word_char_spans[k][1]
                ctc_left_nxt = word_char_spans[k + 1][0]
                ctc_mid = 0.5 * (ctc_right_k + ctc_left_nxt)
                anchor = 0.82 * ctc_mid + 0.18 * prop_x
                rem_min = max(4, (m - 1 - k) * 5)
                lo = max(prev_x + 5, int(round(anchor)) - rad)
                hi = min(sx1 - rem_min, int(round(anchor)) + rad)
                if hi >= lo:
                    best_x = lo
                    best_cost = 1e9
                    best_v = 0.2
                    for cx in range(lo, hi + 1):
                        v = _valley(cx)
                        cost = v * 8.5 + ((cx - ctc_mid) / 4.5) ** 2 * 0.40
                        if cost < best_cost:
                            best_cost = cost
                            best_x = cx
                            best_v = v
                    cuts.append(best_x)
                    valley_vals.append(best_v)
                    prev_x = best_x
                else:
                    cx = max(prev_x + 4, min(sx1 - rem_min, int(round(anchor))))
                    cuts.append(cx)
                    valley_vals.append(_valley(cx))
                    prev_x = cx

            word_boxes_x = []
            xl = sx0
            for k in range(m - 1):
                xr = cuts[k]
                word_boxes_x.append((xl, xr))
                xl = xr
            word_boxes_x.append((xl, sx1))

        # Calibrate per-word aligner_score from CTC posterior + ink-valley cleanliness + width fit
        scores: list[float] = []
        for k in range(m):
            ctc_p = word_char_spans[k][2]
            wx0, wx1 = word_boxes_x[k]
            obs_w = max(2.0, float(wx1 - wx0))
            exp_w = max(4.0, (weights[k] / tot_u) * span_px)
            w_ratio = min(obs_w / exp_w, exp_w / obs_w)
            v_left = valley_vals[k - 1] if k > 0 else 0.05
            v_right = valley_vals[k] if k < m - 1 else 0.05
            v_score = 1.0 - min(0.65, 0.5 * (v_left + v_right))
            # Calibrated fusion of neural CTC posterior + valley cleanliness + duration consistency
            sc = 0.42 * (0.35 + 0.65 * math.sqrt(max(0.01, ctc_p))) + 0.35 * v_score + 0.23 * w_ratio
            scores.append(round(max(0.50, min(0.98, sc)), 3))

        return word_boxes_x, scores

    def align_line_words(
        self,
        ctc_data: dict[str, Any],
        word_tokens: list[dict[str, Any]],
        ln_geom: dict[str, Any],
        mask: np.ndarray,
        contrast: np.ndarray,
        surface_id: str,
        w_img: int,
        h_img: int,
        script: str = "greek",
        sx0_override: int | None = None,
        sx1_override: int | None = None,
    ) -> list[dict[str, Any]]:
        """Align a single physical line's word tokens using Kraken CTC WFST + ink-valley snap."""
        sx0 = int(sx0_override if sx0_override is not None else ln_geom["x0"])
        sx1 = int(sx1_override if sx1_override is not None else ln_geom["x1"])
        drop_x0 = ln_geom.get("drop_cap_x0")

        # Build flat character sequence for the line
        if script == "hebrew":
            chars: list[str] = []
            tok_char_slices: list[tuple[int, int]] = []
            for idx, wt in enumerate(word_tokens):
                if idx > 0:
                    chars.append(" ")
                c_start = len(chars)
                w_chars = list(wt["plain_chars"])
                if not w_chars:
                    w_chars = ["א"]
                chars.extend(w_chars)
                tok_char_slices.append((c_start, len(chars)))
            char_spans, _ = self.viterbi_wfst_align_chars(ctc_data, chars, "hebrew", sx0, sx1)
        else:
            # Greek scriptio continua (no inter-word spaces)
            chars = []
            tok_char_slices = []
            for wt in word_tokens:
                c_start = len(chars)
                w_chars = list(wt["plain_chars"])
                if not w_chars:
                    w_chars = ["Α"]
                chars.extend(w_chars)
                tok_char_slices.append((c_start, len(chars)))

            if drop_x0 is not None and len(chars) > 1:
                main_spans, _ = self.viterbi_wfst_align_chars(ctc_data, chars[1:], "greek", sx0, sx1)
                char_spans = [(int(drop_x0), sx0, 0.90)] + main_spans
            else:
                char_spans, _ = self.viterbi_wfst_align_chars(ctc_data, chars, "greek", sx0, sx1)

        # Aggregate character spans per word
        word_char_spans: list[tuple[int, int, float]] = []
        for cs, ce in tok_char_slices:
            sub = char_spans[cs:ce]
            wx0 = min(s[0] for s in sub)
            wx1 = max(s[1] for s in sub)
            wp = float(np.mean([s[2] for s in sub]))
            word_char_spans.append((wx0, wx1, wp))

        # Handle drop-cap prefix word separately if Greek line has gutter drop-cap
        if script == "greek" and drop_x0 is not None and len(word_tokens) > 1 and len(word_tokens[0]["plain_chars"]) == 1:
            rest_boxes, rest_scores = self.snap_word_boundaries_with_ink_valleys(
                word_char_spans[1:],
                [wt["plain_chars"] for wt in word_tokens[1:]],
                ln_geom,
                mask,
                script,
                sx0,
                sx1,
            )
            word_boxes_x = [(int(drop_x0), sx0)] + rest_boxes
            word_scores = [0.92] + rest_scores
        else:
            eff_sx0 = int(drop_x0) if (script == "greek" and drop_x0 is not None) else sx0
            word_boxes_x, word_scores = self.snap_word_boundaries_with_ink_valleys(
                word_char_spans,
                [wt["plain_chars"] for wt in word_tokens],
                ln_geom,
                mask,
                script,
                eff_sx0,
                sx1,
            )

        out: list[dict[str, Any]] = []
        for wt, (xa, xb), asc in zip(word_tokens, word_boxes_x, word_scores):
            poly, bbox, box_conf = tighten_token_bbox(mask, contrast, ln_geom, xa, xb, w_img, h_img)
            snr = compute_token_snr(mask, contrast, bbox, w_img, h_img)
            fused_score = round(max(0.45, min(0.99, 0.65 * asc + 0.35 * box_conf)), 3)
            out.append({
                "region": {
                    "coord_space": "normalized_0_1",
                    "surface_id": surface_id,
                    "polygon": poly,
                    "bbox": bbox,
                    "line_index": int(ln_geom["index"]),
                    "column_index": int(wt.get("column_index", 0)),
                },
                "aligner_score": fused_score,
                "ctc_prob": round(word_char_spans[len(out)][2], 3),
                "snr": snr,
            })
        return out
