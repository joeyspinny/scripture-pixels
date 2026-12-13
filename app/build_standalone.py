#!/usr/bin/env python3
"""
Build Scripture Pixels Studio in two deployment modes:
1. Single-file self-contained HTML artifact (app/dist/index.html + artifact path)
   using compact WebP data URIs so offline / file:// loads stay fast and crisp.
2. Web-hosted GitHub Pages bundle (app/dist-pages/) referencing external
   images/ + studio_bundle.json so hosted Pages loads instantaneously.
"""

import base64
import io
import json
import mimetypes
import re
import shutil
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app"
DATA_DIR = ROOT / "data"
EXPORTERS_JS = ROOT / "exporters" / "browser_exporters.js"

DIST_OUT = APP_DIR / "dist" / "index.html"
PAGES_OUT_DIR = APP_DIR / "dist-pages"
ARTIFACT_OUT = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "74d9606d-6e13-4a54-b63a-0003d32cd7fc/scripture_pixels_studio.html"
)

_IMAGE_BYTES_CACHE: dict[Path, tuple[bytes, str, str]] = {}


def optimize_image_bytes(img_path: Path, max_width: int = 1400, quality: int = 80) -> tuple[bytes, str, str]:
    """Return (bytes, mime_type, file_ext) optimized as crisp WebP when Pillow is available."""
    resolved = img_path.resolve()
    if resolved in _IMAGE_BYTES_CACHE:
        return _IMAGE_BYTES_CACHE[resolved]

    if Image is not None:
        with Image.open(resolved) as im:
            rgb = im.convert("RGB")
            if rgb.width > max_width:
                ratio = max_width / float(rgb.width)
                rgb = rgb.resize((max_width, max(1, int(rgb.height * ratio))), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            rgb.save(buf, format="WEBP", quality=quality, method=4)
            data = buf.getvalue()
            result = (data, "image/webp", ".webp")
            _IMAGE_BYTES_CACHE[resolved] = result
            return result

    mime, _ = mimetypes.guess_type(str(resolved))
    if not mime:
        mime = "image/jpeg" if resolved.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    result = (resolved.read_bytes(), mime, resolved.suffix.lower() or ".jpg")
    _IMAGE_BYTES_CACHE[resolved] = result
    return result


def encode_image_data_uri(img_path: Path) -> str:
    data, mime, _ = optimize_image_bytes(img_path)
    b64 = base64.b64encode(data).decode("ascii")
    return f"data:{mime};base64,{b64}"


def resolve_candidate_path(val: str) -> Path | None:
    if not isinstance(val, str) or not val or val.startswith(("http://", "https://", "data:")):
        return None
    p = Path(val)
    candidates = [
        DATA_DIR / val,
        ROOT / val,
        p,
        DATA_DIR / "pilot_jonah" / "web_images" / p.name,
        DATA_DIR / "pilot_jonah" / "images" / p.name,
        DATA_DIR / "pilot_1john" / "web_images" / p.name,
        DATA_DIR / "pilot_1john" / "images" / p.name,
        DATA_DIR / "images" / p.name,
    ]
    for cand in candidates:
        if cand.exists() and cand.is_file():
            return cand
    return None


def resolve_image_for_surface(doc: dict, surface: dict, bundle_item: dict | None = None) -> Path | None:
    sid = surface.get("surface_id", "")
    candidates: list[Path] = []

    if bundle_item:
        for map_key in ("surface_images", "images_by_surface", "surfaceImages"):
            smap = bundle_item.get(map_key)
            if isinstance(smap, dict) and sid in smap:
                val = smap[sid]
                if isinstance(val, str):
                    p = resolve_candidate_path(val)
                    if p:
                        return p

        if sid == doc.get("surface", {}).get("surface_id", ""):
            for key in ("web_image_path", "web_image_rel", "image_path", "image_rel", "imagePath", "image_file", "image"):
                val = bundle_item.get(key)
                if isinstance(val, str):
                    p = resolve_candidate_path(val)
                    if p:
                        candidates.append(p)

    for key in ("web_image_url", "image_path", "fallback_image_url"):
        val = surface.get(key)
        if isinstance(val, str):
            p = resolve_candidate_path(val)
            if p:
                candidates.append(p)

    wid = doc.get("witness", {}).get("witness_id", "")
    search_dirs = [
        DATA_DIR / "pilot_jonah" / "web_images",
        DATA_DIR / "pilot_jonah" / "images",
        DATA_DIR / "pilot_1john" / "web_images",
        DATA_DIR / "pilot_1john" / "images",
        DATA_DIR / "images",
    ]
    for img_dir in search_dirs:
        if not img_dir.exists():
            continue
        for p in sorted(img_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                stem = p.stem.lower()
                if sid and sid.lower() in stem:
                    candidates.append(p)
                elif wid and wid.lower() in stem and sid == doc.get("surface", {}).get("surface_id", ""):
                    candidates.append(p)

    for cand in candidates:
        if cand.exists() and cand.is_file():
            return cand
    return None


def resolve_surface_image_paths(doc: dict, bundle_item: dict | None = None) -> dict[str, Path]:
    """Resolve surface_id -> local Path for every surface in doc."""
    surface_paths: dict[str, Path] = {}
    surfaces = doc.get("surfaces")
    if not isinstance(surfaces, list) or not surfaces:
        surfaces = [doc["surface"]] if doc.get("surface") else []

    if bundle_item:
        if isinstance(bundle_item.get("surfaces_web"), list):
            for sw in bundle_item["surfaces_web"]:
                if not isinstance(sw, dict):
                    continue
                sid = sw.get("surface_id")
                val = sw.get("web_image_rel") or sw.get("image_path") or sw.get("web_image_path")
                if sid and isinstance(val, str):
                    p = resolve_candidate_path(val)
                    if p:
                        surface_paths[sid] = p

        for map_key in ("surface_images", "images_by_surface", "surfaceImages"):
            smap = bundle_item.get(map_key)
            if isinstance(smap, dict):
                for k, v in smap.items():
                    if isinstance(v, str) and not v.startswith("data:"):
                        p = resolve_candidate_path(v)
                        if p:
                            surface_paths[k] = p

    for surf in surfaces:
        sid = surf.get("surface_id")
        if not sid or sid in surface_paths:
            continue
        img_path = resolve_image_for_surface(doc, surf, bundle_item)
        if img_path:
            surface_paths[sid] = img_path

    return surface_paths


def resolve_surface_images(doc: dict, bundle_item: dict | None = None) -> tuple[str, dict[str, str], dict[str, Path]]:
    surface_paths = resolve_surface_image_paths(doc, bundle_item)
    surface_images: dict[str, str] = {}

    if bundle_item:
        for map_key in ("surface_images", "images_by_surface", "surfaceImages"):
            smap = bundle_item.get(map_key)
            if isinstance(smap, dict):
                for k, v in smap.items():
                    if isinstance(v, str) and v.startswith("data:"):
                        surface_images[k] = v

    for sid, img_path in surface_paths.items():
        if sid not in surface_images:
            surface_images[sid] = encode_image_data_uri(img_path)

    primary_sid = doc.get("surface", {}).get("surface_id", "")
    primary_uri = ""
    if bundle_item and isinstance(bundle_item.get("imageDataUri"), str) and bundle_item["imageDataUri"]:
        primary_uri = bundle_item["imageDataUri"]
    elif primary_sid and primary_sid in surface_images:
        primary_uri = surface_images[primary_sid]
    elif surface_images:
        primary_uri = next(iter(surface_images.values()))

    if primary_sid and primary_uri and primary_sid not in surface_images:
        surface_images[primary_sid] = primary_uri

    return primary_uri, surface_images, surface_paths


def load_bundles() -> tuple[dict, dict, dict[str, tuple[bytes, str]]]:
    """Return (inline_bundle, pages_bundle, pages_image_assets)."""
    inline_witnesses = []
    pages_witnesses = []
    pages_images: dict[str, tuple[bytes, str]] = {}  # filename -> (bytes, source_path_str)

    bundle_json = DATA_DIR / "studio_bundle.json"
    items = []
    if bundle_json.exists():
        raw_bundle = json.loads(bundle_json.read_text(encoding="utf-8"))
        items = raw_bundle.get("witnesses", raw_bundle if isinstance(raw_bundle, list) else [])

    if not items:
        spix_files = sorted(DATA_DIR.glob("*.spix.json"))
        items = [{"spix": json.loads(p.read_text(encoding="utf-8"))} for p in spix_files]

    for item in items:
        if "spix" in item and isinstance(item["spix"], dict):
            doc = item["spix"]
        elif "doc" in item and isinstance(item["doc"], dict):
            doc = item["doc"]
        elif "spix_path" in item:
            p = Path(item["spix_path"])
            if not p.is_absolute():
                p = ROOT / p
            doc = json.loads(p.read_text(encoding="utf-8"))
        elif "schema_version" in item and "words" in item:
            doc = item
        else:
            continue

        primary_uri, surface_images, surface_paths = resolve_surface_images(doc, item)

        inline_entry = {
            "doc": doc,
            "surfaceImages": surface_images,
        }
        if primary_uri and not surface_images:
            inline_entry["imageDataUri"] = primary_uri

        pages_surface_images: dict[str, str] = {}
        wid = re.sub(r"[^a-zA-Z0-9_-]+", "_", doc.get("witness", {}).get("witness_id", "witness"))
        for sid, img_path in surface_paths.items():
            raw_bytes, _mime, ext = optimize_image_bytes(img_path)
            safe_sid = re.sub(r"[^a-zA-Z0-9._-]+", "_", sid)
            out_name = f"{wid}_{safe_sid}{ext}"
            pages_images[out_name] = (raw_bytes, str(img_path))
            pages_surface_images[sid] = f"images/{out_name}"

        primary_sid = doc.get("surface", {}).get("surface_id", "")
        pages_entry = {
            "doc": doc,
            "surfaceImages": pages_surface_images,
        }
        if primary_sid and primary_sid in pages_surface_images:
            pages_entry["image_rel"] = pages_surface_images[primary_sid]

        for passthrough in (
            "default_focus_bbox",
            "surface_focus_bboxes",
            "passage_label",
            "metrics",
        ):
            if passthrough in item:
                inline_entry[passthrough] = item[passthrough]
                pages_entry[passthrough] = item[passthrough]

        inline_witnesses.append(inline_entry)
        pages_witnesses.append(pages_entry)

    return {"witnesses": inline_witnesses}, {"witnesses": pages_witnesses}, pages_images


def make_browser_exporters_inline(src: str) -> str:
    """Make browser_exporters.js safe as a classic inline <script> even if it uses ES module exports."""
    cleaned = src
    cleaned = re.sub(r"^\s*export\s*\{[^}]*\}\s*;?\s*$", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*export\s+default\s+", "const __defaultExport = ", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*export\s+(?=(?:async\s+)?function|const|let|var|class)\b", "", cleaned, flags=re.MULTILINE)
    return cleaned


def safe_inline_script(code: str) -> str:
    return code.replace("</script>", "<\\/script>")


def build() -> None:
    html_src = (APP_DIR / "index.html").read_text(encoding="utf-8")
    css_src = (APP_DIR / "styles.css").read_text(encoding="utf-8")
    studio_js_src = (APP_DIR / "studio.js").read_text(encoding="utf-8")

    exporters_src = ""
    if EXPORTERS_JS.exists():
        exporters_src = make_browser_exporters_inline(EXPORTERS_JS.read_text(encoding="utf-8"))

    inline_bundle, pages_bundle, pages_images = load_bundles()
    bundle_json_str = json.dumps(inline_bundle, ensure_ascii=False, separators=(",", ":"))
    studio_data_js = f"window.SCRIPTURE_PIXELS_BUNDLE = {bundle_json_str};"

    # Update local dev copies
    (APP_DIR / "studio_data.js").write_text(studio_data_js, encoding="utf-8")
    if exporters_src:
        (APP_DIR / "browser_exporters.js").write_text(exporters_src, encoding="utf-8")

    # 1. Single-file self-contained build (app/dist/index.html + ARTIFACT_OUT)
    inline_html = html_src.replace(
        '<link rel="stylesheet" href="styles.css">',
        f"<style>\n{css_src}\n</style>",
    )
    scripts_block = (
        f"<script>\n{safe_inline_script(exporters_src)}\n</script>\n"
        f"  <script>\n{safe_inline_script(studio_data_js)}\n</script>\n"
        f"  <script>\n{safe_inline_script(studio_js_src)}\n</script>"
    )
    pattern = re.compile(
        r'\s*<script src="browser_exporters\.js"></script>\s*'
        r'<script src="studio_data\.js"></script>\s*'
        r'<script src="studio\.js"></script>',
        flags=re.MULTILINE,
    )
    if not pattern.search(inline_html):
        raise RuntimeError("Could not find external script tags in app/index.html to inline.")

    standalone_html = pattern.sub(lambda _m: "\n  " + scripts_block, inline_html)

    DIST_OUT.parent.mkdir(parents=True, exist_ok=True)
    DIST_OUT.write_text(standalone_html, encoding="utf-8")

    ARTIFACT_OUT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT_OUT.write_text(standalone_html, encoding="utf-8")

    # 2. Web-hosted GitHub Pages build (app/dist-pages/)
    if PAGES_OUT_DIR.exists():
        shutil.rmtree(PAGES_OUT_DIR)
    PAGES_OUT_DIR.mkdir(parents=True, exist_ok=True)
    (PAGES_OUT_DIR / "images").mkdir(parents=True, exist_ok=True)

    pages_html = html_src.replace('  <script src="studio_data.js"></script>\n', "")
    (PAGES_OUT_DIR / "index.html").write_text(pages_html, encoding="utf-8")
    (PAGES_OUT_DIR / "styles.css").write_text(css_src, encoding="utf-8")
    (PAGES_OUT_DIR / "studio.js").write_text(studio_js_src, encoding="utf-8")
    if exporters_src:
        (PAGES_OUT_DIR / "browser_exporters.js").write_text(exporters_src, encoding="utf-8")
    (PAGES_OUT_DIR / ".nojekyll").write_text("", encoding="utf-8")

    pages_bundle_str = json.dumps(pages_bundle, ensure_ascii=False, separators=(",", ":"))
    (PAGES_OUT_DIR / "studio_bundle.json").write_text(pages_bundle_str, encoding="utf-8")

    img_total_kb = 0.0
    for out_name, (raw_bytes, _src_path) in pages_images.items():
        (PAGES_OUT_DIR / "images" / out_name).write_bytes(raw_bytes)
        img_total_kb += len(raw_bytes) / 1024.0

    size_kb = len(standalone_html.encode("utf-8")) / 1024.0
    bundle_kb = len(pages_bundle_str.encode("utf-8")) / 1024.0
    print(f"Built standalone Scripture Pixels Studio ({size_kb:.1f} KB)")
    print(f"  Witnesses bundled: {len(inline_bundle['witnesses'])}")
    for w in inline_bundle["witnesses"]:
        d = w["doc"]
        surf_count = len(w.get("surfaceImages", {}))
        has_img = "yes" if (w.get("imageDataUri") or w.get("surfaceImages")) else "NO"
        print(f"    - {d['witness']['name']} ({len(d['words'])} words, surfaces={surf_count}, image={has_img})")
    print(f"  dist:       {DIST_OUT}")
    print(f"  artifact:   {ARTIFACT_OUT}")
    print(f"  dist-pages: {PAGES_OUT_DIR} (studio_bundle.json={bundle_kb:.1f} KB, {len(pages_images)} images={img_total_kb:.1f} KB)")


if __name__ == "__main__":
    build()
