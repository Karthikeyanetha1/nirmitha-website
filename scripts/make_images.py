"""Create responsive WebP sizes from static/img/*.jpg and a manifest used by templates."""
import json, pathlib
from PIL import Image
root = pathlib.Path(__file__).resolve().parent.parent / "static" / "img"
out = root / "web"; out.mkdir(exist_ok=True)
WIDTHS = [480, 800, 1200, 1600]
manifest = {}
for src in sorted(root.glob("*.jpg")):
    im = Image.open(src).convert("RGB"); w, h = im.size
    sizes = [x for x in WIDTHS if x < w] + [w]
    for x in sizes:
        r = im.resize((x, round(h * x / w)), Image.LANCZOS) if x != w else im
        r.save(out / f"{src.stem}-{x}.webp", "WEBP", quality=78, method=6)
    manifest[src.stem] = {"w": w, "h": h, "sizes": sizes}
(out / "manifest.json").write_text(json.dumps(manifest, indent=1))
print({k: v["sizes"] for k, v in manifest.items()})
