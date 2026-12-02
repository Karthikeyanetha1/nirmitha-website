"""Shared helpers: image library, safe image uploads, services loader."""
import io
import json
import os
import pathlib
import re
import secrets
from collections import defaultdict

from PIL import Image, ImageOps

import db
import site_data

BASE = pathlib.Path(__file__).resolve().parent
WEB = BASE / "static" / "img" / "web"
MANIFEST = WEB / "manifest.json"
WIDTHS = [480, 800, 1200, 1600]
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
MAX_WIDTH = 2000
MIN_SIDE = 400
Image.MAX_IMAGE_PIXELS = 60_000_000  # larger images raise DecompressionBombError

_cache = {"mtime": None, "data": {}}


def manifest():
    """Image manifest, reloaded whenever the file changes."""
    try:
        mt = MANIFEST.stat().st_mtime_ns
    except FileNotFoundError:
        return {}
    if _cache["mtime"] != mt:
        _cache["data"] = json.loads(MANIFEST.read_text())
        _cache["mtime"] = mt
    return _cache["data"]


def _write_manifest(data):
    tmp = MANIFEST.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    os.replace(tmp, MANIFEST)


def slugify(text, fallback="item"):
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:60].strip("-")
    return s or fallback


def unique_slug(con, table, base):
    slug, n = base, 2
    while con.execute(f"SELECT 1 FROM {table} WHERE slug=?", (slug,)).fetchone():
        slug = f"{base}-{n}"
        n += 1
    return slug


def process_upload(file_storage):
    """Validate an uploaded picture, re-encode it as WebP in several sizes, return its image stem.

    The original bytes are never stored or served. Re-encoding strips metadata (location, camera)
    and anything hidden in the file. Raises ValueError with a message safe to show to the owner.
    """
    raw = file_storage.stream.read(MAX_UPLOAD_BYTES + 1)
    if not raw:
        raise ValueError("The file is empty.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("The file is larger than 15 MB.")
    try:
        probe = Image.open(io.BytesIO(raw))
        fmt = probe.format
        probe.verify()
        if fmt not in ("JPEG", "PNG", "WEBP"):
            raise ValueError
        if probe.size[0] * probe.size[1] > 40_000_000:
            raise OverflowError
        im = Image.open(io.BytesIO(raw))
        im.load()
    except OverflowError:
        raise ValueError("The picture has too many pixels. Please reduce it below 40 megapixels.") from None
    except Exception:
        raise ValueError("This is not a JPEG, PNG or WebP picture.") from None
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert("RGB")
    w, h = im.size
    if min(w, h) < MIN_SIDE:
        raise ValueError(f"The picture is too small. Both sides must be at least {MIN_SIDE} pixels.")
    if w > MAX_WIDTH:
        h = round(h * MAX_WIDTH / w)
        im = im.resize((MAX_WIDTH, h), Image.LANCZOS)
        w = MAX_WIDTH
    stem = "up-" + secrets.token_hex(6)
    sizes = [x for x in WIDTHS if x < w] + [w]
    WEB.mkdir(parents=True, exist_ok=True)
    for x in sizes:
        r = im if x == w else im.resize((x, round(h * x / w)), Image.LANCZOS)
        r.save(WEB / f"{stem}-{x}.webp", "WEBP", quality=80, method=6)
    data = dict(manifest())
    data[stem] = {"w": w, "h": h, "sizes": sizes}
    _write_manifest(data)
    return stem


def image_in_use(con, stem):
    return bool(
        con.execute("SELECT 1 FROM project_images WHERE image=?", (stem,)).fetchone()
        or con.execute("SELECT 1 FROM services WHERE image=?", (stem,)).fetchone()
    )


def cleanup_image(con, stem):
    """Delete an uploaded image's files when nothing uses it. Supplied originals are never deleted."""
    if not stem.startswith("up-") or image_in_use(con, stem):
        return
    data = dict(manifest())
    for x in data.get(stem, {}).get("sizes", []):
        (WEB / f"{stem}-{x}.webp").unlink(missing_ok=True)
    if stem in data:
        del data[stem]
        _write_manifest(data)


def largest_url(stem, url_for):
    sizes = [s for s in manifest().get(stem, {}).get("sizes", []) if s <= 1600] or [800]
    return url_for("static", filename=f"img/web/{stem}-{max(sizes)}.webp")


def load_groups(only_enabled=True):
    """Service groups with their services, in the shape the public templates expect."""
    sql = "SELECT * FROM services" + (" WHERE enabled=1" if only_enabled else "") + " ORDER BY position, id"
    by_group = defaultdict(list)
    with db.connect() as con:
        for r in con.execute(sql):
            s = {"id": r["id"], "slug": r["slug"], "name": r["name"], "icon": r["icon"],
                 "tagline": r["tagline"] or "", "desc": r["description"], "enabled": bool(r["enabled"]),
                 "image": r["image"], "image_alt": r["image_alt"], "drawing": r["drawing"] or "elevation"}
            if r["image"] and r["image"] in manifest():
                s["photo"] = (r["image"], r["image_alt"] or "Design render")
            by_group[r["group_slug"]].append(s)
    groups = [dict(g, services=by_group.get(g["slug"], [])) for g in site_data.SERVICE_GROUPS]
    return [g for g in groups if g["services"]] if only_enabled else groups


def enabled_service_names():
    with db.connect() as con:
        return {r["slug"]: r["name"] for r in con.execute("SELECT slug,name FROM services WHERE enabled=1")}


# --- site settings, logo, favicon and video ------------------------------------------------------
BRAND = BASE / "static" / "brand"
VIDEO = BASE / "static" / "video"
MAX_VIDEO_BYTES = 50 * 1024 * 1024


def get_settings():
    try:
        with db.connect() as con:
            return {r["key"]: r["value"] for r in con.execute("SELECT key, value FROM settings")}
    except Exception:
        return {}


def set_setting(con, key, value):
    if value is None:
        con.execute("DELETE FROM settings WHERE key=?", (key,))
    else:
        con.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


def _open_picture(file_storage, min_side):
    raw = file_storage.stream.read(MAX_UPLOAD_BYTES + 1)
    if not raw:
        raise ValueError("The file is empty.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("The file is larger than 15 MB.")
    try:
        probe = Image.open(io.BytesIO(raw))
        if probe.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError
        if probe.size[0] * probe.size[1] > 40_000_000:
            raise OverflowError
        probe.verify()
        im = Image.open(io.BytesIO(raw))
        im.load()
    except OverflowError:
        raise ValueError("The picture has too many pixels.") from None
    except Exception:
        raise ValueError("This is not a PNG, JPEG or WebP picture.") from None
    im = ImageOps.exif_transpose(im)
    if min(im.size) < min_side:
        raise ValueError(f"The picture is too small. Both sides must be at least {min_side} pixels.")
    return im.convert("RGBA")


def process_logo(file_storage):
    """Logo as a transparent-capable PNG, at most 800 px wide. SVG is not accepted from uploads."""
    im = _open_picture(file_storage, 48)
    if im.width > 800:
        im = im.resize((800, round(im.height * 800 / im.width)), Image.LANCZOS)
    BRAND.mkdir(parents=True, exist_ok=True)
    name = f"logo-{secrets.token_hex(5)}.png"
    im.save(BRAND / name, "PNG", optimize=True)
    return name, im.width, im.height


def process_favicon(file_storage):
    """Square favicon set (32 and 180 px PNG). Non-square pictures are centre-cropped."""
    im = _open_picture(file_storage, 64)
    side = min(im.size)
    left, top = (im.width - side) // 2, (im.height - side) // 2
    im = im.crop((left, top, left + side, top + side))
    BRAND.mkdir(parents=True, exist_ok=True)
    stem = f"fav-{secrets.token_hex(5)}"
    for px in (32, 180):
        im.resize((px, px), Image.LANCZOS).save(BRAND / f"{stem}-{px}.png", "PNG", optimize=True)
    return stem


def save_video(file_storage):
    """MP4 or WebM up to 50 MB. The file type is checked from its first bytes, not its name."""
    stream = file_storage.stream
    head = stream.read(12)
    if head[4:8] == b"ftyp":
        ext = "mp4"
    elif head[:4] == b"\x1a\x45\xdf\xa3":
        ext = "webm"
    else:
        raise ValueError("This is not an MP4 or WebM video.")
    VIDEO.mkdir(parents=True, exist_ok=True)
    name = f"work-{secrets.token_hex(5)}.{ext}"
    tmp = VIDEO / (name + ".part")
    size = len(head)
    try:
        with open(tmp, "wb") as out:
            out.write(head)
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_VIDEO_BYTES:
                    raise ValueError("The video is larger than 50 MB. Compress it or shorten it and try again.")
                out.write(chunk)
        if size < 2048:
            raise ValueError("The video file is too small to be a real video.")
        os.replace(tmp, VIDEO / name)
    finally:
        tmp.unlink(missing_ok=True)
    return name


def delete_brand_files(kind, value):
    """Remove the files behind a setting value."""
    if not value:
        return
    if kind == "logo":
        (BRAND / value).unlink(missing_ok=True)
    elif kind == "favicon":
        for px in (32, 180):
            (BRAND / f"{value}-{px}.png").unlink(missing_ok=True)
    elif kind == "video":
        (VIDEO / value).unlink(missing_ok=True)


def brand_context(url_for):
    s = get_settings()
    out = {"logo": None, "favicon": None, "video": None}
    if s.get("logo") and (BRAND / s["logo"]).exists():
        try:
            w, h = Image.open(BRAND / s["logo"]).size
        except Exception:
            w = h = 0
        out["logo"] = {"url": url_for("static", filename=f"brand/{s['logo']}"), "w": w, "h": h}
    if s.get("favicon") and (BRAND / f"{s['favicon']}-32.png").exists():
        out["favicon"] = {"p32": url_for("static", filename=f"brand/{s['favicon']}-32.png"),
                          "p180": url_for("static", filename=f"brand/{s['favicon']}-180.png")}
    if s.get("video") and (VIDEO / s["video"]).exists():
        out["video"] = {"url": url_for("static", filename=f"video/{s['video']}"),
                        "mime": "video/webm" if s["video"].endswith(".webm") else "video/mp4"}
    return out
