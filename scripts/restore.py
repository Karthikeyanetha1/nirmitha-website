"""Restore a backup made by backup.py.  Usage:  python scripts/restore.py backups/nirmitha-backup-XXXX.zip
Stop the website first. The current database is kept as nirmitha.db.before-restore."""
import json, pathlib, shutil, sys, zipfile

BASE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
import envfile  # noqa: F401,E402
import db  # noqa: E402
import store  # noqa: E402

if len(sys.argv) != 2 or not pathlib.Path(sys.argv[1]).is_file():
    raise SystemExit(__doc__)
with zipfile.ZipFile(sys.argv[1]) as z:
    names = z.namelist()
    if "nirmitha.db" not in names:
        raise SystemExit("This is not a Nirmitha backup file.")
    bad = [n for n in names if n.startswith("/") or ".." in n or not (n == "nirmitha.db" or n.startswith("uploads/") or n.startswith("site/"))]
    if bad:
        raise SystemExit(f"Refusing to restore: unexpected file names {bad[:3]}")
    if db.DB_PATH.exists():
        shutil.copy2(db.DB_PATH, str(db.DB_PATH) + ".before-restore")
    db.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db.DB_PATH.write_bytes(z.read("nirmitha.db"))
    for n in names:
        if n.startswith("uploads/") and n.endswith(".webp") and pathlib.Path(n).name.startswith("up-"):
            (store.WEB / pathlib.Path(n).name).write_bytes(z.read(n))
    for n in names:
        p = pathlib.Path(n)
        if n.startswith("site/") and len(p.parts) == 3 and p.parts[1] in ("brand", "video") and not n.endswith("/"):
            dest = store.BRAND if p.parts[1] == "brand" else store.VIDEO
            dest.mkdir(parents=True, exist_ok=True)
            (dest / p.name).write_bytes(z.read(n))
    if "uploads/manifest.json" in names:
        restored = json.loads(z.read("uploads/manifest.json"))
        current = json.loads(store.MANIFEST.read_text()) if store.MANIFEST.exists() else {}
        current.update(restored)                      # add the uploaded pictures, keep the supplied renders
        store.MANIFEST.write_text(json.dumps(current, indent=1))
print("Restore complete. Start the website again.")
