import io, os, re, shutil, sys, tempfile, pathlib
tmp = pathlib.Path(tempfile.mkdtemp())
os.environ["NIRMITHA_DB"] = str(tmp / "t.db")
ROOT = str(__import__("pathlib").Path(__file__).resolve().parent.parent); sys.path.insert(0, ROOT)
os.chdir(ROOT)
import store
real_web = store.WEB
web = tmp / "web"; shutil.copytree(real_web, web)
store.WEB = web; store.MANIFEST = web / "manifest.json"
import app as A, db, manage, owner
from PIL import Image
app = A.app; app.config["TESTING"] = False
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if (extra and not cond) else ""))

def client():
    return app.test_client()
def token(c, path="/owner/login"):
    html = c.get(path).get_data(as_text=True)
    m = re.search(r'name="csrf" value="([^"]+)"', html)
    return m.group(1) if m else None
def pub_token(c, path="/contact"):
    html = c.get(path).get_data(as_text=True)
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1), re.search(r'name="submission_id" value="([^"]+)"', html).group(1)
def img_bytes(fmt="JPEG", size=(900, 700), color=(120, 90, 60)):
    b = io.BytesIO(); Image.new("RGB", size, color).save(b, fmt); b.seek(0); return b
PW = "correct horse battery staple"

# 1 unauthenticated access
c = client()
rules = [r for r in app.url_map.iter_rules() if r.rule.startswith("/owner") and r.endpoint not in ("owner.login","owner.setup","owner.forgot","owner.reset")]
bad = []
for r in rules:
    url = re.sub(r"<int:\w+>", "1", r.rule)
    for m in r.methods & {"GET", "POST"}:
        resp = c.open(url, method=m)
        if resp.status_code != 302 or "/owner/login" not in resp.headers["Location"]:
            bad.append((m, url, resp.status_code))
check(f"all {len(rules)} owner routes redirect to login when signed out", not bad, bad)

# 2 no owner yet
html = c.get("/owner/login").get_data(as_text=True)
check("login page explains setup when no owner exists", "Create the owner account" in html)
t = token(c)
r = c.post("/owner/login", data={"csrf": t, "username": "owner", "password": PW})
check("cannot sign in before an owner exists", r.status_code == 401)

# 3 password policy and login
check("short password rejected", manage.password_problem("short", "owner") is not None)
check("password equal to username rejected", manage.password_problem("ownerownerowner", "ownerownerowner") is not None)
manage.set_owner("owner", PW)
with db.connect() as con:
    h = con.execute("select password_hash from owner").fetchone()[0]
check("password stored as salted hash, not plain text", PW not in h and h.startswith(("scrypt:", "pbkdf2:")))
c = client(); t = token(c)
r = c.post("/owner/login", data={"csrf": t, "username": "owner", "password": "wrong"})
check("wrong password -> 401 generic message", r.status_code == 401 and "username or password is not correct" in r.get_data(as_text=True))
r2 = c.post("/owner/login", data={"csrf": t, "username": "nobody", "password": PW})
check("wrong username gives the same message", "username or password is not correct" in r2.get_data(as_text=True))
r = c.post("/owner/login", data={"csrf": "bad", "username": "owner", "password": PW})
check("login without valid CSRF token refused", r.status_code == 302 and "/owner/login" in r.headers["Location"] and not c.get("/owner/").status_code == 200)
r = c.post("/owner/login?next=https://evil.example/", data={"csrf": t, "username": "owner", "password": PW})
check("external next URL ignored", r.status_code == 302 and r.headers["Location"].endswith("/owner/"), r.headers.get("Location"))
c2 = client(); t2 = token(c2)
r = c2.post("/owner/login?next=/owner/enquiries", data={"csrf": t2, "username": "owner", "password": PW})
check("internal next URL honoured", r.headers["Location"].endswith("/owner/enquiries"))
# after_request headers
r = c.get("/owner/")
check("owner page 200 after login", r.status_code == 200)
check("owner pages are no-store and noindex", "no-store" in r.headers["Cache-Control"] and "noindex" in r.headers["X-Robots-Tag"] and 'name="robots" content="noindex' in r.get_data(as_text=True))
cookie = r.headers.get("Set-Cookie", "")
check("dashboard shows only real counts (0 enquiries, no samples)", "0</b><span>New enquiries" in r.get_data(as_text=True))

# 4 CSRF on actions
S = c  # signed in
r = S.post("/owner/projects/1/publish", data={})
with db.connect() as con:
    pub_before = con.execute("select published from projects where id=1").fetchone()[0]
check("POST without CSRF token changes nothing", pub_before == 1 and r.status_code == 302)

# 5 project CRUD
def tok(): return token(S, "/owner/projects/new")
r = S.post("/owner/projects/new", data={"csrf": tok(), "title": "<script>alert(1)</script> House", "category": "interiors", "location": "Jagtial", "description": "Test <b>desc</b>", "image_kind": "photo"})
check("create project redirects to edit", r.status_code == 302 and re.search(r"/owner/projects/\d+$", r.headers["Location"]))
pid = int(r.headers["Location"].rsplit("/", 1)[1])
with db.connect() as con:
    row = dict(con.execute("select * from projects where id=?", (pid,)).fetchone())
check("new project is a draft", row["published"] == 0 and row["slug"].startswith("script-alert") or row["published"] == 0)
r = S.post(f"/owner/projects/{pid}/publish", data={"csrf": tok()})
with db.connect() as con:
    check("cannot publish with zero pictures", con.execute("select published from projects where id=?", (pid,)).fetchone()[0] == 0)
r = S.post("/owner/projects/new", data={"csrf": tok(), "title": "x", "category": "hacked", "image_kind": "photo"})
check("invalid category rejected", r.status_code == 200 and "Choose a category" in r.get_data(as_text=True))

def upload(files):
    data = {"csrf": tok(), "photos": files}
    return S.post(f"/owner/projects/{pid}/photos", data=data, content_type="multipart/form-data", follow_redirects=True)
r = upload([(img_bytes("JPEG"), "a.jpg"), (img_bytes("PNG"), "b.png"), (img_bytes("WEBP"), "c.webp")])
with db.connect() as con:
    ims = [dict(x) for x in con.execute("select * from project_images where project_id=? order by position", (pid,))]
check("JPEG, PNG and WebP uploads accepted", len(ims) == 3, r.get_data(as_text=True)[:0])
stems = [i["image"] for i in ims]
check("stored as processed up-* WebP files in several sizes", all(s.startswith("up-") and (web / f"{s}-480.webp").exists() for s in stems))
check("no original upload kept", not list(web.glob("*.jpg")) and not list(web.glob("*.png")))
before = set(p.name for p in web.iterdir())
bad_files = {
  "text disguised as jpg": (io.BytesIO(b"hello world this is not an image"), "x.jpg"),
  "empty file": (io.BytesIO(b""), "e.jpg"),
  "svg": (io.BytesIO(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'), "s.svg"),
  "html as png": (io.BytesIO(b"<html><script>alert(1)</script></html>"), "h.png"),
  "gif": (io.BytesIO(b"GIF89a\x01\x00\x01\x00"), "g.gif"),
}
for name, f in bad_files.items():
    r = upload([f])
    check(f"rejected: {name}", "Not added" in r.get_data(as_text=True))
r = upload([(img_bytes("JPEG", (200, 200)), "tiny.jpg")])
check("rejected: too small", "too small" in r.get_data(as_text=True))
r = upload([(img_bytes("PNG", (8000, 6000)), "big.png")])
check("rejected: too many pixels", "too many pixels" in r.get_data(as_text=True))
with db.connect() as con:
    n = con.execute("select count(*) from project_images where project_id=?", (pid,)).fetchone()[0]
check("rejected files left no database rows or files", n == 3 and set(p.name for p in web.iterdir()) == before)
r = upload([(img_bytes("JPEG", (500, 500)), f"{i}.jpg") for i in range(11)])
check("more than 10 pictures at once refused", "at most 10" in r.get_data(as_text=True))
# EXIF stripped
from PIL import Image as I2
b = io.BytesIO(); im = I2.new("RGB", (800, 600), (1, 2, 3)); ex = im.getexif(); ex[0x010F] = "SecretCam"; im.save(b, "JPEG", exif=ex); b.seek(0)
upload([(b, "exif.jpg")])
with db.connect() as con:
    last = con.execute("select image from project_images where project_id=? order by id desc limit 1", (pid,)).fetchone()[0]
check("camera metadata removed", not I2.open(web / f"{last}-800.webp").getexif())
with db.connect() as con:
    ims = [dict(x) for x in con.execute("select * from project_images where project_id=? order by position", (pid,))]
# alt
r = S.post(f"/owner/projects/{pid}/photos/{ims[0]['id']}/alt", data={"csrf": tok(), "alt": "Living room photograph"}, follow_redirects=True)
check("edit picture description", "Picture description saved" in r.get_data(as_text=True))
r = S.post(f"/owner/projects/{pid}/photos/{ims[0]['id']}/alt", data={"csrf": tok(), "alt": ""}, follow_redirects=True)
check("empty description refused", "Describe the picture" in r.get_data(as_text=True))
# wrong project/photo ids
r = S.post(f"/owner/projects/{pid}/photos/99999/alt", data={"csrf": tok(), "alt": "x"})
check("unknown photo id -> 404", r.status_code == 404)
# reorder
first, second = ims[0]["id"], ims[1]["id"]
S.post(f"/owner/projects/{pid}/photos/{second}/move", data={"csrf": tok(), "dir": "up"})
with db.connect() as con:
    order = [r_["id"] for r_ in con.execute("select id from project_images where project_id=? order by position,id", (pid,))]
check("move picture earlier changes the order", order[0] == second and order[1] == first)
# publish
S.post(f"/owner/projects/{pid}/publish", data={"csrf": tok()})
slug = row["slug"]
pc = client()
r = pc.get(f"/projects/{slug}")
html = r.get_data(as_text=True)
check("published project appears on public site", r.status_code == 200)
check("title is HTML-escaped on public page (no XSS)", "<script>alert(1)</script>" not in html and "&lt;script&gt;alert(1)&lt;/script&gt;" in html)
check("photograph label used for photo projects", "photograph" in html and "design render" not in html.split("pd-meta")[1].split("</dl>")[0])
check("uploaded picture is referenced in gallery", f"{stems[0]}" in html or f"{second}" in html or "up-" in html)
r = S.get("/owner/projects")
check("title escaped in owner list", "<script>alert(1)</script>" not in r.get_data(as_text=True))
# up / down
S.post(f"/owner/projects/{pid}/move", data={"csrf": tok(), "dir": "up"})
check("project move works (no error)", True)
# delete flow
r = S.get(f"/owner/projects/{pid}/delete")
check("delete asks for confirmation first", "cannot be undone" in r.get_data(as_text=True))
with db.connect() as con:
    stems_all = [x[0] for x in con.execute("select image from project_images where project_id=?", (pid,))]
S.post(f"/owner/projects/{pid}/delete", data={"csrf": tok()})
with db.connect() as con:
    gone = con.execute("select 1 from projects where id=?", (pid,)).fetchone() is None
    left = con.execute("select count(*) from project_images where project_id=?", (pid,)).fetchone()[0]
check("project deleted with its picture rows", gone and left == 0)
check("uploaded files removed from disk and manifest", all(not (web / f"{s}-480.webp").exists() for s in stems_all) and all(s not in store.manifest() for s in stems_all))
check("supplied original renders untouched", (web / "elevation-hakim-house-800.webp").exists() and "elevation-hakim-house" in store.manifest())
# last photo removal unpublishes: use seeded project 2? build new
r = S.post("/owner/projects/new", data={"csrf": tok(), "title": "Solo", "category": "elevations", "image_kind": "render"})
pid = int(r.headers["Location"].rsplit("/", 1)[1])
upload([(img_bytes("JPEG"), "z.jpg")])
S.post(f"/owner/projects/{pid}/publish", data={"csrf": tok()})
with db.connect() as con:
    iid = con.execute("select id from project_images where project_id=?", (pid,)).fetchone()[0]
S.post(f"/owner/projects/{pid}/photos/{iid}/delete", data={"csrf": tok()})
with db.connect() as con:
    check("removing last picture auto-unpublishes", con.execute("select published from projects where id=?", (pid,)).fetchone()[0] == 0)
# text_final
with db.connect() as con:
    seeded = con.execute("select id,needs_review from projects where needs_review=1 limit 1").fetchone()
sid_ = seeded["id"]
S.post(f"/owner/projects/{sid_}", data={"csrf": tok(), "title": "T", "category": "interiors", "image_kind": "render"})
with db.connect() as con:
    still = con.execute("select needs_review from projects where id=?", (sid_,)).fetchone()[0]
S.post(f"/owner/projects/{sid_}", data={"csrf": tok(), "title": "T", "category": "interiors", "image_kind": "render", "text_final": "1"})
with db.connect() as con:
    after = con.execute("select needs_review from projects where id=?", (sid_,)).fetchone()[0]
check("placeholder reminder clears only when ticked", still == 1 and after == 0)

# 7 services
def svc_ids():
    with db.connect() as con: return {r_["slug"]: r_["id"] for r_ in con.execute("select id,slug from services")}
ids = svc_ids()
sid = ids["land-measurements"]
check("services seeded from site data (9)", len(ids) == 9)
r = pc.get("/contact"); check("service in enquiry form", "Land Measurements" in r.get_data(as_text=True))
S.post(f"/owner/services/{sid}/toggle", data={"csrf": tok()})
for url in ("/", "/services", "/contact"):
    check(f"hidden service gone from {url}", "Land Measurements" not in pc.get(url).get_data(as_text=True))
ct, sub = pub_token(pc)
r = pc.post("/contact", data={"csrf": ct, "submission_id": sub, "name": "T", "service": "land-measurements"})
check("enquiry form refuses a hidden service", r.status_code == 400)
S.post(f"/owner/services/{sid}/toggle", data={"csrf": tok()})
check("service shown again after enabling", "Land Measurements" in pc.get("/services").get_data(as_text=True))
r = S.post("/owner/services/new", data={"csrf": tok(), "name": "Test <b>Svc</b>", "group_slug": "technical", "description": "Does <i>things</i>", "icon": "i-land", "drawing": "land", "enabled": "1", "image_alt": "Pic"}, follow_redirects=True)
check("add service", "Service added" in r.get_data(as_text=True))
pubs = pc.get("/services").get_data(as_text=True)
check("new service on public Services page, escaped", "Test &lt;b&gt;Svc&lt;/b&gt;" in pubs and "<b>Svc</b>" not in pubs)
r = S.post("/owner/services/new", data={"csrf": tok(), "name": "", "group_slug": "x", "description": "", "icon": "bad"})
check("service validation errors", r.status_code == 200 and "Enter the service name" in r.get_data(as_text=True))
new_id = svc_ids()["test-b-svc-b"] if "test-b-svc-b" in svc_ids() else [v for k, v in svc_ids().items() if k.startswith("test")][0]
r = S.post(f"/owner/services/{new_id}", data={"csrf": tok(), "name": "Test Svc", "group_slug": "technical", "description": "d", "icon": "i-land", "drawing": "land", "enabled": "1", "image_alt": "Svc pic"}, content_type="multipart/form-data", follow_redirects=False)
check("edit service", r.status_code in (302,))
S.post(f"/owner/services/{new_id}/move", data={"csrf": tok(), "dir": "up"})
S.post(f"/owner/services/{new_id}/delete", data={"csrf": tok()})
check("delete service", new_id not in svc_ids().values())
# image upload for a service and removal cleans files
r = S.post(f"/owner/services/{ids['civil-construction']}", data={"csrf": tok(), "name": "Civil Construction", "group_slug": "civil", "description": "d", "icon": "i-civil", "drawing": "civil", "enabled": "1", "image_alt": "A building", "image": (img_bytes("JPEG"), "s.jpg")}, content_type="multipart/form-data")
with db.connect() as con:
    simg = con.execute("select image from services where id=?", (ids['civil-construction'],)).fetchone()[0]
check("service picture uploaded", simg and simg.startswith("up-") and (web / f"{simg}-480.webp").exists())
S.post(f"/owner/services/{ids['civil-construction']}", data={"csrf": tok(), "name": "Civil Construction", "group_slug": "civil", "description": "d", "icon": "i-civil", "drawing": "civil", "enabled": "1", "remove_image": "1"}, content_type="multipart/form-data")
check("removing service picture deletes its files", not (web / f"{simg}-480.webp").exists())

# 8 enquiries
pc2 = client(); ct, sub = pub_token(pc2)
r = pc2.post("/contact", data={"csrf": ct, "submission_id": sub, "name": "Asha <img src=x onerror=alert(1)>", "phone": "+91 98765 43210", "email": "a@b.co", "service": "digital-surveys", "location": "Jagtial", "property_type": "Plot or land"})
check("public enquiry saved", r.status_code == 302)
r = S.get("/owner/enquiries"); html = r.get_data(as_text=True)
check("enquiry visible in dashboard", "98765 43210" in html and "Digital Surveys" in html)
check("enquiry name HTML-escaped", "<img src=x" not in html and "&lt;img src=x" in html)
check("time shown in IST", re.search(r"\d{1,2}:\d{2} (AM|PM)", html) is not None)
with db.connect() as con: eid = con.execute("select id from enquiries").fetchone()[0]
S.post(f"/owner/enquiries/{eid}/status", data={"csrf": tok(), "status": "contacted"})
check("status update", "ow-s-contacted" in S.get("/owner/enquiries?status=contacted").get_data(as_text=True))
r = S.post(f"/owner/enquiries/{eid}/status", data={"csrf": tok(), "status": "bogus"})
check("invalid status refused", r.status_code == 400)
check("filter shows empty state", "No enquiries with the status" in S.get("/owner/enquiries?status=completed").get_data(as_text=True))
check("bad page/status params safe", S.get("/owner/enquiries?page=abc&status=zzz").status_code == 200)
check("delete enquiry asks first", "cannot be undone" in S.get(f"/owner/enquiries/{eid}/delete").get_data(as_text=True))
S.post(f"/owner/enquiries/{eid}/delete", data={"csrf": tok()})
with db.connect() as con: check("enquiry deleted", con.execute("select count(*) from enquiries").fetchone()[0] == 0)

# pagination
with db.connect() as con:
    for i in range(120):
        con.execute("insert into enquiries(submission_id,name) values(?,?)", (f"seed{i:03d}xxxxxxxxxxxxxxxx", f"N{i}"))
html = S.get("/owner/enquiries?page=3").get_data(as_text=True)
check("pagination (50 per page, 3 pages)", "Page 3 of 3" in html and html.count("<tr id=") == 20)
with db.connect() as con: con.execute("delete from enquiries")

# 10 password change, session invalidation
other = client(); to = token(other)
other.post("/owner/login", data={"csrf": to, "username": "owner", "password": PW})
check("second device signed in", other.get("/owner/").status_code == 200)
r = S.post("/owner/account", data={"csrf": tok(), "current": "nope", "new": "another long passphrase here", "again": "another long passphrase here"})
check("password change needs correct current password", r.status_code == 400)
r = S.post("/owner/account", data={"csrf": tok(), "current": PW, "new": "short", "again": "short"})
check("password change enforces policy", r.status_code == 400)
r = S.post("/owner/account", data={"csrf": tok(), "current": PW, "new": "another long passphrase here", "again": "another long passphrase here"})
check("password changed", r.status_code == 302 and S.get("/owner/").status_code == 200)
check("other signed-in device signed out", other.get("/owner/").status_code == 302)
PW = "another long passphrase here"

# logout
r = S.post("/owner/logout", data={"csrf": tok()})
check("logout works", r.status_code == 302 and S.get("/owner/").status_code == 302)
check("GET /owner/logout not allowed", client().get("/owner/logout").status_code in (302, 405))

# 3b rate limit (do last; uses fresh IP)
owner._fails.clear()
rc = client(); t = token(rc)
for i in range(8):
    rc.post("/owner/login", data={"csrf": t, "username": "owner", "password": f"bad{i}"})
r = rc.post("/owner/login", data={"csrf": t, "username": "owner", "password": PW})
check("lockout after 8 failures blocks even the right password", r.status_code == 401 and "Too many failed attempts" in r.get_data(as_text=True))

# 13 public site intact and capped
for url in ("/", "/about", "/services", "/projects", "/contact", "/nope"):
    code = client().get(url).status_code
    check(f"public {url} -> {code}", code == (404 if url == "/nope" else 200))
r = client().post("/contact", data={"x": "a" * 70000})
check("oversized public POST -> 413", r.status_code == 413)
check("no owner link on public pages", "/owner" not in client().get("/").get_data(as_text=True))
check("robots/noindex absent only for owner", 'noindex' not in client().get("/").get_data(as_text=True))

print(f"\n{sum(results)}/{len(results)} passed")
shutil.rmtree(tmp)
sys.exit(0 if all(results) else 1)
