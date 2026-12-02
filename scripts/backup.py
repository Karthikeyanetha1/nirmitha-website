"""Backup the website's own data: database (enquiries, feedback, projects, services, owner login)
uploaded pictures, logo, favicon and video. Usage:  python scripts/backup.py   ->  backups/nirmitha-backup-<date>.zip
The supplied original renders live in the project folder and are not part of the backup.
The secret key is deliberately not included. Keep backup files private: they contain enquiries and the owner's password hash."""
import pathlib, sqlite3, sys, tempfile, zipfile
from datetime import datetime

BASE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
import envfile  # noqa: F401,E402
import db  # noqa: E402
import store  # noqa: E402

out_dir = BASE / "backups"; out_dir.mkdir(exist_ok=True)
name = out_dir / f"nirmitha-backup-{datetime.now():%Y%m%d-%H%M}.zip"
with tempfile.TemporaryDirectory() as t:
    copy = pathlib.Path(t) / "nirmitha.db"
    src = sqlite3.connect(db.DB_PATH); dst = sqlite3.connect(copy)
    src.backup(dst); dst.close(); src.close()      # consistent copy even while the site is running
    with zipfile.ZipFile(name, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(copy, "nirmitha.db")
        n = 0
        for f in sorted(store.WEB.glob("up-*.webp")):
            z.write(f, f"uploads/{f.name}"); n += 1
        z.write(store.MANIFEST, "uploads/manifest.json")
        for folder, pattern in ((store.BRAND, "logo-*.png"), (store.BRAND, "fav-*.png"), (store.VIDEO, "work-*")):
            for f in sorted(folder.glob(pattern)):
                z.write(f, f"site/{folder.name}/{f.name}")
print(f"Backup saved: {name}  ({n} uploaded picture files)")
