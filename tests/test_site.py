"""Logo, favicon, video, privacy page."""
import io, os, sys, tempfile, pathlib
d = tempfile.mkdtemp()
os.environ["NIRMITHA_DB"] = d + "/t.db"; os.environ["NIRMITHA_QUIET"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import re
from PIL import Image
import manage, store
from app import app
n = ok = 0
def check(name, cond):
    global n, ok
    n += 1; ok += bool(cond)
    if not cond: print("FAIL", name)
manage.set_owner("vivek", "correct horse battery staple")
store.BRAND = pathlib.Path(d) / "brand"; store.VIDEO = pathlib.Path(d) / "video"
c = app.test_client()
def png(w=300, h=200, mode="RGBA"):
    b = io.BytesIO(); Image.new(mode, (w, h), (200, 100, 50, 255) if mode == "RGBA" else (200, 100, 50)).save(b, "PNG"); b.seek(0); return b
# public
r = c.get("/"); t = r.get_data(as_text=True)
check("home uses placeholder favicon", "favicon-placeholder.svg" in t)
check("home has no video section by default", 'class="work-video"' not in t)
check("home shows text wordmark by default", "brand-name" in t and "brand-logo" not in t)
r = c.get("/privacy"); check("privacy page ok", r.status_code == 200 and "Enquiries" in r.get_data(as_text=True))
check("footer links privacy", 'href="/privacy"' in c.get("/about").get_data(as_text=True))
# signed out
check("site page needs sign-in", c.get("/owner/site").status_code in (302, 303))
r = c.post("/owner/site/logo/upload", data={"file": (png(), "l.png")}); check("signed-out upload refused", r.status_code in (302, 303) and "/owner/login" in r.headers["Location"])
# sign in
r = c.get("/owner/login"); tok = re.search(r'name="csrf" value="([^"]+)"', r.get_data(as_text=True)).group(1)
c.post("/owner/login", data={"csrf": tok, "username": "vivek", "password": "correct horse battery staple"})
def csrf():
    return re.search(r'name="csrf" value="([^"]+)"', c.get("/owner/site").get_data(as_text=True)).group(1)
check("site page opens", c.get("/owner/site").status_code == 200)
def up(kind, f, name):
    return c.post(f"/owner/site/{kind}/upload", data={"csrf": csrf(), "file": (f, name)}, content_type="multipart/form-data", follow_redirects=True).get_data(as_text=True)
check("logo upload without csrf refused", c.post("/owner/site/logo/upload", data={"file": (png(), "l.png")}, content_type="multipart/form-data").status_code == 302 and not list(store.BRAND.glob("logo-*")))
t = up("logo", io.BytesIO(b"<svg onload=alert(1)></svg>"), "x.svg"); check("svg/non-image logo rejected", "not a PNG" in t)
t = up("logo", png(20, 20), "tiny.png"); check("tiny logo rejected", "too small" in t)
t = up("logo", png(), "l.png"); check("logo accepted", "Logo saved" in t)
t = c.get("/").get_data(as_text=True); check("logo shown on home", "brand-logo" in t and "brand/logo-" in t)
logos = list(store.BRAND.glob("logo-*.png")); check("one logo file on disk", len(logos) == 1)
up("logo", png(400, 300), "l2.png"); check("replacing logo removes old file", len(list(store.BRAND.glob("logo-*.png"))) == 1)
t = up("favicon", png(300, 200), "f.png"); check("favicon accepted and cropped", "Favicon saved" in t and len(list(store.BRAND.glob("fav-*.png"))) == 2)
fav = sorted(store.BRAND.glob("fav-*-32.png"))[0]; check("favicon is 32x32", Image.open(fav).size == (32, 32))
check("favicon link in page", 'rel="apple-touch-icon"' in c.get("/").get_data(as_text=True))
# video
t = up("video", io.BytesIO(b"hello not a video" * 500), "v.mp4"); check("fake video rejected", "not an MP4" in t)
mp4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00" + b"\x00" * 5000
t = up("video", io.BytesIO(mp4), "v.mp4"); check("mp4 accepted", "Video saved" in t)
t = c.get("/").get_data(as_text=True); check("video shown on home", 'class="work-video"' in t and 'type="video/mp4"' in t)
v = list(store.VIDEO.glob("work-*.mp4")); check("video file saved, no .part left", len(v) == 1 and not list(store.VIDEO.glob("*.part")))
big = io.BytesIO(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * (store.MAX_VIDEO_BYTES + 10))
t = up("video", big, "big.mp4"); check("oversize video rejected", "larger than 50 MB" in t or "too large" in t.lower())
check("old video kept after rejected upload", len(list(store.VIDEO.glob("work-*.mp4"))) == 1)
# remove
check("remove asks first", "Remove the video" in c.get("/owner/site/video/remove").get_data(as_text=True))
c.post("/owner/site/video/remove", data={"csrf": csrf()}); check("video removed", not list(store.VIDEO.glob("work-*")) and 'class="work-video"' not in c.get("/").get_data(as_text=True))
c.post("/owner/site/logo/remove", data={"csrf": csrf()}); check("logo removed -> wordmark", "brand-logo" not in c.get("/").get_data(as_text=True))
check("unknown kind 404", c.get("/owner/site/evil/remove").status_code == 404)
print(f"{ok}/{n} passed"); sys.exit(0 if ok == n else 1)
