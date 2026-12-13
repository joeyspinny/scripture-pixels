#!/usr/bin/env python3
"""Build web-ready studio_bundle.json and provide base64 image embedding helpers."""

from __future__ import annotations

import argparse
import base64
import datetime
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def encode_image_data_uri(img_path: Path) -> str:
    ext = img_path.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def summarize_spix(doc: dict[str, Any]) -> dict[str, Any]:
    words = doc["words"]
    confs = [w["provenance"]["confidence"] for w in words]
    by_status: dict[str, int] = {}
    for w in words:
        st = w["provenance"]["status"]
        by_status[st] = by_status.get(st, 0) + 1
    canonical_ids = {cid for w in words for cid in w["canonical_word_ids"]}
    verses = []
    seen = set()
    for w in words:
        vr = w["verse_ref"]
        if vr not in seen:
            seen.add(vr)
            verses.append(vr)
    return {
        "token_count": len(words),
        "canonical_id_count": len(canonical_ids),
        "verse_count": len(verses),
        "verses": verses,
        "status_counts": by_status,
        "split_word_count": sum(1 for w in words if len(w["regions"]) > 1),
        "nomen_sacrum_count": sum(1 for w in words if w.get("relation") == "nomen_sacrum"),
        "marginalia_count": sum(1 for w in words if w.get("scribe_hand") != "original"),
        "orthographic_count": sum(1 for w in words if w.get("relation") == "orthographic"),
        "mean_confidence": round(sum(confs) / len(confs), 3) if confs else 0.0,
        "line_count": len(doc["surface"].get("lines", [])),
    }


def build_bundle(data_dir: Path = DATA_DIR, embed_images: bool = False) -> Path:
    spix_specs = [
        {
            "key": "leningrad_gen_1_1_5",
            "spix_path": data_dir / "leningrad_gen_1_1_5.spix.json",
            "image_rel": "images/leningrad_001b.jpg",
            "crop_rel": "images/leningrad_gen1_crop.jpg",
            "debug_overlay_rel": "debug_overlay_leningrad.png",
            "passage_label": "Genesis 1:1–5",
            "default_focus_bbox": [0.56, 0.14, 0.32, 0.40],
        },
        {
            "key": "vaticanus_jhn_1_1_8",
            "spix_path": data_dir / "vaticanus_jhn_1_1_8.spix.json",
            "image_rel": "images/vaticanus_p1349.jpg",
            "crop_rel": "images/vaticanus_jhn1_crop.jpg",
            "debug_overlay_rel": "debug_overlay_vaticanus.png",
            "passage_label": "John 1:1–8",
            "default_focus_bbox": [0.57, 0.08, 0.39, 0.42],
        },
    ]

    witnesses = []
    for item in spix_specs:
        doc = json.loads(item["spix_path"].read_text(encoding="utf-8"))
        img_path = data_dir / item["image_rel"]
        crop_path = data_dir / item["crop_rel"]
        overlay_path = data_dir / item["debug_overlay_rel"]
        entry: dict[str, Any] = {
            "key": item["key"],
            "passage_label": item["passage_label"],
            "default_focus_bbox": item["default_focus_bbox"],
            "image_path": str(img_path),
            "image_rel": item["image_rel"],
            "crop_rel": item["crop_rel"],
            "debug_overlay_rel": item["debug_overlay_rel"],
            "metrics": summarize_spix(doc),
            "spix": doc,
        }
        if embed_images:
            entry["image_data_uri"] = encode_image_data_uri(img_path)
            entry["crop_data_uri"] = encode_image_data_uri(crop_path)
            entry["debug_overlay_data_uri"] = encode_image_data_uri(overlay_path)
        witnesses.append(entry)

    bundle = {
        "schema_version": "1.0.0",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "witnesses": witnesses,
        "totals": {
            "witness_count": len(witnesses),
            "token_count": sum(w["metrics"]["token_count"] for w in witnesses),
            "canonical_id_count": sum(w["metrics"]["canonical_id_count"] for w in witnesses),
            "split_word_count": sum(w["metrics"]["split_word_count"] for w in witnesses),
            "nomen_sacrum_count": sum(w["metrics"]["nomen_sacrum_count"] for w in witnesses),
            "marginalia_count": sum(w["metrics"]["marginalia_count"] for w in witnesses),
        },
    }

    out_name = "studio_bundle_embedded.json" if embed_images else "studio_bundle.json"
    out_path = data_dir / out_name
    out_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Scripture Pixels studio_bundle.json")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--embed-images", action="store_true", help="Include base64 data URIs in bundle")
    args = parser.parse_args()
    p = build_bundle(args.data_dir, embed_images=args.embed_images)
    print(f"Wrote {p} ({p.stat().st_size:,} bytes)")
