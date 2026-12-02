"""Private owner dashboard (one account). Mounted at /owner.

Security model
- Exactly one account, stored in the `owner` table with a salted scrypt hash. No sign-up route exists.
- Every route except the login page requires a valid session (checked in before_request, so a new route
  cannot be added without protection).
- Every POST requires the CSRF token of the session.
- Failed logins are rate limited per connection and overall. The error message never says whether the
  username or the password was wrong.
- Changing the password signs every other session out.
- Uploaded pictures are decoded and re-encoded (see store.process_upload); originals are never served.
- Owner pages are never cached and are excluded from search engines.
"""
import hashlib
import hmac
import math
import pathlib
import re
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta
from urllib.parse import urlparse

from flask import (Blueprint, abort, flash, g, redirect, render_template, request,
                   session, url_for, get_flashed_messages)
from werkzeug.security import check_password_hash, generate_password_hash

import db
import mailer
import manage
import site_data
import store

bp = Blueprint("owner", __name__)

PUBLIC_ENDPOINTS = {"owner.login", "owner.setup", "owner.forgot", "owner.reset"}
ICONS = [("i-interior", "Interior"), ("i-3d", "3D view"), ("i-execution", "Execution"), ("i-civil", "Construction"),
         ("i-plan", "Plan"), ("i-vastu", "Vastu"), ("i-elevation", "Elevation"), ("i-land", "Land"),
         ("i-survey", "Survey"), ("i-structure", "Structure")]
DRAWINGS = [("civil", "Construction"), ("plan", "Plan"), ("land", "Land"), ("survey", "Survey"),
            ("structure", "Structure"), ("elevation", "Elevation")]
GROUPS = [(g["slug"], g["name"]) for g in site_data.SERVICE_GROUPS]
CATEGORIES = [(c["slug"], c["label"]) for c in site_data.CATEGORIES]
STATUSES = ["new", "contacted", "completed"]
PAGE_SIZE = 50
MAX_PHOTOS_PER_UPLOAD = 10

# --- failed-login limiter (counts failures only) ----------------------------------------------------
_fails = defaultdict(deque)
IP_LIMIT, GLOBAL_LIMIT, WINDOW = 8, 30, 15 * 60
DUMMY_HASH = generate_password_hash("not-the-password")


def _recent(key):
    q, now = _fails[key], time.time()
    while q and now - q[0] > WINDOW:
        q.popleft()
    return q


def _locked(ip):
    return len(_recent(("ip", ip))) >= IP_LIMIT or len(_recent("all")) >= GLOBAL_LIMIT


def _record_failure(ip):
    now = time.time()
    _fails[("ip", ip)].append(now)
    _fails["all"].append(now)


def _clear_failures(ip):
    _fails.pop(("ip", ip), None)


# --- helpers ----------------------------------------------------------------------------------------
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.\-]{3,40}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SETUP_FILE = pathlib.Path(db.DB_PATH).parent / "setup_code"
_resets = defaultdict(deque)
RESET_REQ_IP, RESET_REQ_ALL, RESET_WINDOW = 3, 6, 3600
CODE_TTL, CODE_TRIES = 600, 5


def setup_code():
    """One-time code that proves the person setting up the account controls the server."""
    import os
    env = os.getenv("NIRMITHA_SETUP_CODE", "").strip()
    if env:
        return env
    SETUP_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not SETUP_FILE.exists():
        SETUP_FILE.write_text(secrets.token_hex(4).upper())
        SETUP_FILE.chmod(0o600)
    return SETUP_FILE.read_text().strip()


def announce_setup_code(logger_print=print):
    if get_owner() is None:
        logger_print(f"\n  Owner account not created yet. Open /owner/setup and enter this setup code: {setup_code()}\n")


def code_hash(code):
    return hmac.new(current_secret().encode(), code.encode(), "sha256").hexdigest()


def current_secret():
    from flask import current_app
    return current_app.config["SECRET_KEY"]


def mask_email(e):
    if not e or "@" not in e:
        return ""
    name, dom = e.split("@", 1)
    return name[:1] + "***@" + dom


def reset_throttled(ip):
    now = time.time()
    for key in (("ip", ip), "all"):
        q = _resets[key]
        while q and now - q[0] > RESET_WINDOW:
            q.popleft()
    if len(_resets[("ip", ip)]) >= RESET_REQ_IP or len(_resets["all"]) >= RESET_REQ_ALL:
        return True
    _resets[("ip", ip)].append(now)
    _resets["all"].append(now)
    return False


def fingerprint(pw_hash):
    return hashlib.sha256(pw_hash.encode()).hexdigest()[:20]


def get_owner():
    with db.connect() as con:
        return con.execute("SELECT * FROM owner WHERE id=1").fetchone()


def safe_next(target):
    if not target:
        return None
    u = urlparse(target)
    if u.scheme or u.netloc or not target.startswith("/owner") or target.startswith("//"):
        return None
    return target


def msg(text, kind="ok"):
    flash(text, kind)


def clean(name, limit):
    return " ".join((request.form.get(name) or "").split())[:limit]


def clean_block(name, limit):
    v = (request.form.get(name) or "").replace("\r\n", "\n").strip()
    return v[:limit]


def thumb(stem):
    sizes = store.manifest().get(stem, {}).get("sizes") or [800]
    pick = next((s for s in sizes if s >= 480), sizes[-1])
    return url_for("static", filename=f"img/web/{stem}-{pick}.webp")


def ist(value):
    """Database times are UTC. Show them in Indian Standard Time."""
    try:
        dt = datetime.strptime(value, "%Y-%m-%d %H:%M:%S") + timedelta(hours=5, minutes=30)
    except (TypeError, ValueError):
        return value or ""
    return dt.strftime("%d %b %Y, %I:%M %p").lstrip("0")


def swap_position(con, table, row_id, direction, where="", args=()):
    """Move a row one step up (-1) or down (+1) inside its list. Positions are renumbered first."""
    ids = [r["id"] for r in con.execute(f"SELECT id FROM {table} {where} ORDER BY position, id", args)]
    if row_id not in ids:
        return
    for pos, i in enumerate(ids):
        con.execute(f"UPDATE {table} SET position=? WHERE id=?", (pos, i))
    idx = ids.index(row_id)
    j = idx + direction
    if 0 <= j < len(ids):
        con.execute(f"UPDATE {table} SET position=? WHERE id=?", (j, row_id))
        con.execute(f"UPDATE {table} SET position=? WHERE id=?", (idx, ids[j]))


def next_position(con, table, where="", args=()):
    r = con.execute(f"SELECT COALESCE(MAX(position),-1)+1 AS n FROM {table} {where}", args).fetchone()
    return r["n"]


# --- request guards ---------------------------------------------------------------------------------
@bp.before_request
def guard():
    if request.endpoint is None:
        return None
    if request.endpoint not in PUBLIC_ENDPOINTS and not session.get("owner"):
        return redirect(url_for("owner.login", next=request.full_path.rstrip("?") if request.method == "GET" else None))
    if request.method == "POST":
        sent = request.form.get("csrf", "")
        if not sent or not secrets.compare_digest(sent, session.get("csrf", "x")):
            msg("That page had expired. Please try again.", "err")
            return redirect(url_for("owner.login") if request.endpoint == "owner.login" else url_for("owner.home"))
    if request.endpoint in PUBLIC_ENDPOINTS:
        return None
    owner = get_owner()
    if not owner or session.get("pwv") != fingerprint(owner["password_hash"]):
        session.clear()
        msg("Please sign in again.", "err")
        return redirect(url_for("owner.login"))
    g.owner = owner
    return None


@bp.after_request
def no_cache(resp):
    resp.headers["Cache-Control"] = "no-store, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    return resp


@bp.context_processor
def helpers():
    return {"thumb": thumb, "ist": ist, "owner_user": getattr(g, "owner", None),
            "owner_flashes": get_flashed_messages(with_categories=True)}


@bp.errorhandler(413)
def too_big(_e):
    msg("The upload was too large. Send fewer pictures at once (each picture can be up to 15 MB).", "err")
    return redirect(request.referrer and urlparse(request.referrer).path.startswith("/owner")
                    and urlparse(request.referrer).path or url_for("owner.home"))


# --- login / logout ---------------------------------------------------------------------------------
@bp.route("/login", methods=["GET", "POST"])
def login():
    owner = get_owner()
    if session.get("owner") and owner and session.get("pwv") == fingerprint(owner["password_hash"]):
        return redirect(url_for("owner.home"))
    error = None
    if request.method == "POST":
        ip = request.remote_addr or "?"
        if _locked(ip):
            error = "Too many failed attempts. Please wait 15 minutes and try again."
        else:
            username = (request.form.get("username") or "").strip()
            password = request.form.get("password") or ""
            ok = False
            if owner:
                pw_ok = check_password_hash(owner["password_hash"], password)
                ok = pw_ok and secrets.compare_digest(username.encode(), owner["username"].encode())
            else:
                check_password_hash(DUMMY_HASH, password)  # same work, so timing does not reveal state
            if ok:
                _clear_failures(ip)
                nxt = safe_next(request.args.get("next"))
                session.clear()
                session["csrf"] = secrets.token_urlsafe(24)
                session["owner"] = True
                session["pwv"] = fingerprint(owner["password_hash"])
                session.permanent = True
                return redirect(nxt or url_for("owner.home"))
            _record_failure(ip)
            error = "The username or password is not correct."
    return render_template("owner/login.html", error=error, no_owner=owner is None), (401 if error else 200)


@bp.post("/logout")
def logout():
    session.clear()
    msg("You have signed out.")
    return redirect(url_for("owner.login"))


# --- first-time setup and password recovery ---------------------------------------------------------
@bp.route("/setup", methods=["GET", "POST"])
def setup():
    if get_owner() is not None:
        return redirect(url_for("owner.login"))
    errors, form = [], {}
    if request.method == "POST":
        ip = request.remote_addr or "?"
        form = {"username": (request.form.get("username") or "").strip(), "email": (request.form.get("email") or "").strip()}
        pw, again = request.form.get("new", ""), request.form.get("again", "")
        if _locked(ip):
            errors.append("Too many failed attempts. Please wait 15 minutes and try again.")
        elif not secrets.compare_digest((request.form.get("code") or "").strip().upper().encode(), setup_code().upper().encode()):
            _record_failure(ip)
            errors.append("The setup code is not correct. It is shown in the server's start-up messages and saved in the file instance/setup_code.")
        else:
            if not USERNAME_RE.match(form["username"]):
                errors.append("The username must be 3 to 40 characters: letters, numbers, dot, dash or underscore.")
            if not EMAIL_RE.match(form["email"]) or len(form["email"]) > 150:
                errors.append("Enter a valid recovery email address. Password reset codes are sent there.")
            if pw != again:
                errors.append("The two passwords do not match.")
            else:
                problem = manage.password_problem(pw, form["username"])
                if problem:
                    errors.append(problem)
        if not errors:
            manage.set_owner(form["username"], pw, form["email"])
            SETUP_FILE.unlink(missing_ok=True)
            owner = get_owner()
            session.clear()
            session["csrf"] = secrets.token_urlsafe(24)
            session["owner"] = True
            session["pwv"] = fingerprint(owner["password_hash"])
            session.permanent = True
            msg("Your owner account has been created. You are signed in.")
            return redirect(url_for("owner.home"))
    return render_template("owner/setup.html", errors=errors, form=form, min_len=manage.MIN_LEN), (400 if errors else 200)


@bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    if get_owner() is None:
        return redirect(url_for("owner.setup"))
    ready = mailer.smtp_ready()
    errors = []
    if request.method == "POST":
        if not ready:
            errors.append("This website is not set up to send email yet, so a code cannot be sent. Ask your developer, or run python manage.py set-owner on the server to choose a new password.")
        elif reset_throttled(request.remote_addr or "?"):
            errors.append("Too many reset requests. Please wait an hour and try again.")
        else:
            email = (request.form.get("email") or "").strip().lower()
            owner = get_owner()
            if owner["email"] and secrets.compare_digest(email.encode(), owner["email"].lower().encode()):
                code = f"{secrets.randbelow(1_000_000):06d}"
                with db.connect() as con:
                    con.execute("INSERT INTO owner_reset(id,code_hash,expires_at,attempts) VALUES(1,?,?,0) "
                                "ON CONFLICT(id) DO UPDATE SET code_hash=excluded.code_hash, expires_at=excluded.expires_at, attempts=0",
                                (code_hash(code), time.time() + CODE_TTL))
                mailer.send_reset_code_async(owner["email"], code)
            # Same answer whether or not the address matched, so nobody can test addresses.
            msg("If that address belongs to the owner account, a 6-digit code has been sent. It works for 10 minutes.")
            return redirect(url_for("owner.reset"))
    return render_template("owner/forgot.html", errors=errors, ready=ready), (400 if errors else 200)


@bp.route("/reset", methods=["GET", "POST"])
def reset():
    if get_owner() is None:
        return redirect(url_for("owner.setup"))
    errors = []
    if request.method == "POST":
        ip = request.remote_addr or "?"
        code = re.sub(r"\D", "", request.form.get("code") or "")
        pw, again = request.form.get("new", ""), request.form.get("again", "")
        if _locked(ip):
            errors.append("Too many failed attempts. Please wait 15 minutes and try again.")
        else:
            with db.connect() as con:
                row = con.execute("SELECT * FROM owner_reset WHERE id=1").fetchone()
                valid = bool(row) and row["expires_at"] > time.time() and row["attempts"] < CODE_TRIES
                good = valid and len(code) == 6 and hmac.compare_digest(code_hash(code), row["code_hash"])
                if not good:
                    if row:
                        if row["attempts"] + 1 >= CODE_TRIES:
                            con.execute("DELETE FROM owner_reset WHERE id=1")
                        else:
                            con.execute("UPDATE owner_reset SET attempts=attempts+1 WHERE id=1")
                    _record_failure(ip)
                    errors.append("The code is not correct or has expired. Ask for a new code.")
                elif pw != again:
                    errors.append("The two passwords do not match.")
                else:
                    problem = manage.password_problem(pw, get_owner()["username"])
                    if problem:
                        errors.append(problem)
                    else:
                        con.execute("UPDATE owner SET password_hash=?, updated_at=datetime('now') WHERE id=1", (generate_password_hash(pw),))
                        con.execute("DELETE FROM owner_reset WHERE id=1")
                        session.clear()
                        msg("Your password has been changed. Sign in with the new password.")
                        return redirect(url_for("owner.login"))
    return render_template("owner/reset.html", errors=errors, min_len=manage.MIN_LEN), (400 if errors else 200)


# --- dashboard home ---------------------------------------------------------------------------------
@bp.get("/")
def home():
    with db.connect() as con:
        one = lambda sql: con.execute(sql).fetchone()[0]
        stats = {
            "enq_new": one("SELECT COUNT(*) FROM enquiries WHERE status='new'"),
            "enq_all": one("SELECT COUNT(*) FROM enquiries"),
            "proj_pub": one("SELECT COUNT(*) FROM projects WHERE published=1"),
            "proj_draft": one("SELECT COUNT(*) FROM projects WHERE published=0"),
            "proj_review": one("SELECT COUNT(*) FROM projects WHERE needs_review=1"),
            "svc_on": one("SELECT COUNT(*) FROM services WHERE enabled=1"),
            "svc_off": one("SELECT COUNT(*) FROM services WHERE enabled=0"),
            "fb_pending": one("SELECT COUNT(*) FROM feedback WHERE status='pending'"),
        }
        latest = [dict(r) for r in con.execute("SELECT * FROM enquiries ORDER BY id DESC LIMIT 5")]
    return render_template("owner/dashboard.html", stats=stats, latest=latest, email_on=mailer.configured(), no_recovery=not g.owner["email"], mail_ready=mailer.smtp_ready())


# --- projects ---------------------------------------------------------------------------------------
def project_rows():
    with db.connect() as con:
        return [dict(r) for r in con.execute(
            "SELECT p.*, (SELECT image FROM project_images WHERE project_id=p.id ORDER BY position LIMIT 1) AS cover,"
            " (SELECT COUNT(*) FROM project_images WHERE project_id=p.id) AS n_images,"
            " (SELECT COUNT(*) FROM feedback WHERE project_id=p.id) AS n_feedback"
            " FROM projects p ORDER BY p.position, p.id")]


@bp.get("/projects")
def projects():
    return render_template("owner/projects.html", items=project_rows(), categories=dict(CATEGORIES))


def read_project_form(existing=None):
    f = {
        "title": clean("title", 120),
        "category": request.form.get("category", ""),
        "location": clean("location", 120),
        "description": clean_block("description", 3000),
        "image_kind": request.form.get("image_kind", "render"),
        "featured": 1 if request.form.get("featured") else 0,
    }
    errors = []
    if f["category"] not in dict(CATEGORIES):
        errors.append("Choose a category.")
    if f["image_kind"] not in ("render", "photo"):
        f["image_kind"] = "render"
    return f, errors


@bp.route("/projects/new", methods=["GET", "POST"])
def project_new():
    form, errors = {"category": "interiors", "image_kind": "photo"}, []
    if request.method == "POST":
        form, errors = read_project_form()
        if not errors:
            with db.connect() as con:
                base = store.slugify(form["title"], "project")
                slug = store.unique_slug(con, "projects", base)
                cur = con.execute(
                    "INSERT INTO projects(slug,title,category,location,description,image_kind,featured,published,position,needs_review)"
                    " VALUES(?,?,?,?,?,?,?,0,?,0)",
                    (slug, form["title"] or None, form["category"], form["location"] or None,
                     form["description"] or None, form["image_kind"], form["featured"],
                     next_position(con, "projects")))
            msg("Project created as a draft. Add photographs below, then publish it.")
            return redirect(url_for("owner.project_edit", pid=cur.lastrowid))
    return render_template("owner/project_form.html", p=None, form=form, errors=errors, images=[],
                           categories=CATEGORIES)


def get_project(con, pid):
    p = con.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p:
        abort(404)
    return p


@bp.route("/projects/<int:pid>", methods=["GET", "POST"])
def project_edit(pid):
    errors = []
    with db.connect() as con:
        p = get_project(con, pid)
        form = dict(p)
        if request.method == "POST":
            form, errors = read_project_form(p)
            if not errors:
                review = 0 if request.form.get("text_final") else p["needs_review"]
                con.execute(
                    "UPDATE projects SET title=?,category=?,location=?,description=?,image_kind=?,featured=?,needs_review=? WHERE id=?",
                    (form["title"] or None, form["category"], form["location"] or None, form["description"] or None,
                     form["image_kind"], form["featured"], review, pid))
                msg("Project saved.")
                return redirect(url_for("owner.project_edit", pid=pid))
        images = [dict(r) for r in con.execute(
            "SELECT * FROM project_images WHERE project_id=? ORDER BY position, id", (pid,))]
    return render_template("owner/project_form.html", p=dict(p), form=form, errors=errors, images=images,
                           categories=CATEGORIES), (400 if errors else 200)


@bp.post("/projects/<int:pid>/publish")
def project_publish(pid):
    with db.connect() as con:
        p = get_project(con, pid)
        if p["published"]:
            con.execute("UPDATE projects SET published=0 WHERE id=?", (pid,))
            msg("The project is now hidden from the public website.")
        else:
            n = con.execute("SELECT COUNT(*) FROM project_images WHERE project_id=?", (pid,)).fetchone()[0]
            if n == 0:
                msg("Add at least one photograph before publishing this project.", "err")
            else:
                con.execute("UPDATE projects SET published=1 WHERE id=?", (pid,))
                msg("The project is now visible on the public website.")
    return redirect(request.form.get("back") if safe_next(request.form.get("back")) else url_for("owner.projects"))


@bp.post("/projects/<int:pid>/move")
def project_move(pid):
    d = -1 if request.form.get("dir") == "up" else 1
    with db.connect() as con:
        get_project(con, pid)
        swap_position(con, "projects", pid, d)
    return redirect(url_for("owner.projects") + f"#p{pid}")


@bp.route("/projects/<int:pid>/delete", methods=["GET", "POST"])
def project_delete(pid):
    with db.connect() as con:
        p = get_project(con, pid)
        n_fb = con.execute("SELECT COUNT(*) FROM feedback WHERE project_id=?", (pid,)).fetchone()[0]
        if request.method == "POST":
            stems = [r["image"] for r in con.execute("SELECT image FROM project_images WHERE project_id=?", (pid,))]
            con.execute("DELETE FROM projects WHERE id=?", (pid,))
            for s in set(stems):
                store.cleanup_image(con, s)
            msg("The project was deleted.")
            return redirect(url_for("owner.projects"))
    title = p["title"] or "this project"
    extra = f" Its {n_fb} piece{'s' if n_fb != 1 else ''} of client feedback will be deleted too." if n_fb else ""
    return render_template("owner/confirm.html", heading=f"Delete {title}?",
                           text="The project and all its photographs will be permanently removed from the website and the server." + extra +
                                " This cannot be undone. To keep it but hide it, use Unpublish instead.",
                           action=url_for("owner.project_delete", pid=pid), back=url_for("owner.project_edit", pid=pid),
                           button="Delete project")


@bp.post("/projects/<int:pid>/photos")
def photo_upload(pid):
    files = [f for f in request.files.getlist("photos") if f and f.filename]
    with db.connect() as con:
        p = get_project(con, pid)
        if not files:
            msg("Choose at least one picture to upload.", "err")
            return redirect(url_for("owner.project_edit", pid=pid) + "#photos")
        if len(files) > MAX_PHOTOS_PER_UPLOAD:
            msg(f"Upload at most {MAX_PHOTOS_PER_UPLOAD} pictures at a time.", "err")
            return redirect(url_for("owner.project_edit", pid=pid) + "#photos")
        added, problems = 0, []
        pos = next_position(con, "project_images", "WHERE project_id=?", (pid,))
        word = "Photograph" if p["image_kind"] == "photo" else "Design render"
        name = p["title"] or "project"
        for f in files:
            try:
                stem = store.process_upload(f)
            except ValueError as e:
                problems.append(f"{f.filename[:60]}: {e}")
                continue
            con.execute("INSERT INTO project_images(project_id,image,alt,position) VALUES(?,?,?,?)",
                        (pid, stem, f"{word} of {name}", pos))
            pos += 1
            added += 1
    if added:
        msg(f"{added} picture{'s' if added != 1 else ''} added. Check the description text under each one.")
    for pr in problems:
        msg("Not added. " + pr, "err")
    return redirect(url_for("owner.project_edit", pid=pid) + "#photos")


def get_photo(con, pid, iid):
    r = con.execute("SELECT * FROM project_images WHERE id=? AND project_id=?", (iid, pid)).fetchone()
    if not r:
        abort(404)
    return r


@bp.post("/projects/<int:pid>/photos/<int:iid>/alt")
def photo_alt(pid, iid):
    alt = clean("alt", 200)
    with db.connect() as con:
        get_photo(con, pid, iid)
        if not alt:
            msg("Describe the picture in a few words. It is read aloud to people using screen readers.", "err")
        else:
            con.execute("UPDATE project_images SET alt=? WHERE id=?", (alt, iid))
            msg("Picture description saved.")
    return redirect(url_for("owner.project_edit", pid=pid) + "#photos")


@bp.post("/projects/<int:pid>/photos/<int:iid>/move")
def photo_move(pid, iid):
    d = -1 if request.form.get("dir") == "up" else 1
    with db.connect() as con:
        get_photo(con, pid, iid)
        swap_position(con, "project_images", iid, d, "WHERE project_id=?", (pid,))
    return redirect(url_for("owner.project_edit", pid=pid) + "#photos")


@bp.route("/projects/<int:pid>/photos/<int:iid>/delete", methods=["GET", "POST"])
def photo_delete(pid, iid):
    with db.connect() as con:
        p = get_project(con, pid)
        im = get_photo(con, pid, iid)
        if request.method == "POST":
            con.execute("DELETE FROM project_images WHERE id=?", (iid,))
            store.cleanup_image(con, im["image"])
            left = con.execute("SELECT COUNT(*) FROM project_images WHERE project_id=?", (pid,)).fetchone()[0]
            if left == 0 and p["published"]:
                con.execute("UPDATE projects SET published=0 WHERE id=?", (pid,))
                msg("Picture removed. The project has no pictures left, so it was hidden from the public website.")
            else:
                msg("Picture removed.")
            return redirect(url_for("owner.project_edit", pid=pid) + "#photos")
    return render_template("owner/confirm.html", heading="Remove this picture?",
                           text="It will be removed from the project and deleted from the server. This cannot be undone.",
                           action=url_for("owner.photo_delete", pid=pid, iid=iid),
                           back=url_for("owner.project_edit", pid=pid) + "#photos", button="Remove picture",
                           preview=thumb(im["image"]), preview_alt=im["alt"])


# --- site: logo, favicon, video ---------------------------------------------------------------------
SITE_KINDS = {
    "logo": ("logo", store.process_logo),
    "favicon": ("favicon", store.process_favicon),
    "video": ("video", store.save_video),
}


@bp.get("/site")
def site():
    return render_template("owner/site.html", brand=store.brand_context(url_for),
                           max_video_mb=store.MAX_VIDEO_BYTES // (1024 * 1024))


@bp.post("/site/<kind>/upload")
def site_upload(kind):
    if kind not in SITE_KINDS:
        abort(404)
    f = request.files.get("file")
    if not f or not f.filename:
        msg("Choose a file first.", "err")
        return redirect(url_for("owner.site") + "#" + kind)
    try:
        result = SITE_KINDS[kind][1](f)
    except ValueError as e:
        msg(str(e), "err")
        return redirect(url_for("owner.site") + "#" + kind)
    value = result[0] if isinstance(result, tuple) else result
    with db.connect() as con:
        old = con.execute("SELECT value FROM settings WHERE key=?", (kind,)).fetchone()
        store.set_setting(con, kind, value)
    if old:
        store.delete_brand_files(kind, old["value"])
    msg({"logo": "Logo saved. It now shows in the header and footer.",
         "favicon": "Favicon saved. Browsers may take a while to show the new icon.",
         "video": "Video saved. It now shows on the home page."}[kind])
    return redirect(url_for("owner.site") + "#" + kind)


@bp.route("/site/<kind>/remove", methods=["GET", "POST"])
def site_remove(kind):
    if kind not in SITE_KINDS:
        abort(404)
    label = {"logo": "logo", "favicon": "favicon", "video": "video"}[kind]
    if request.method == "POST":
        with db.connect() as con:
            old = con.execute("SELECT value FROM settings WHERE key=?", (kind,)).fetchone()
            store.set_setting(con, kind, None)
        if old:
            store.delete_brand_files(kind, old["value"])
        msg(f"The {label} was removed.")
        return redirect(url_for("owner.site") + "#" + kind)
    return render_template("owner/confirm.html", heading=f"Remove the {label}?",
                           text={"logo": "The website goes back to showing the business name as text.",
                                 "favicon": "The browser tab goes back to the stand-in icon.",
                                 "video": "The video section disappears from the home page and the file is deleted."}[kind]
                                + " This cannot be undone.",
                           action=url_for("owner.site_remove", kind=kind), back=url_for("owner.site") + "#" + kind,
                           button=f"Remove {label}")


# --- services ---------------------------------------------------------------------------------------
@bp.get("/services")
def services():
    groups = store.load_groups(only_enabled=False)
    return render_template("owner/services.html", groups=groups)


def get_service(con, sid):
    s = con.execute("SELECT * FROM services WHERE id=?", (sid,)).fetchone()
    if not s:
        abort(404)
    return s


def read_service_form():
    f = {
        "name": clean("name", 80), "group_slug": request.form.get("group_slug", ""),
        "tagline": clean("tagline", 100), "description": clean_block("description", 700),
        "icon": request.form.get("icon", ""), "drawing": request.form.get("drawing", "elevation"),
        "image_alt": clean("image_alt", 200),
        "enabled": 1 if request.form.get("enabled") else 0,
        "remove_image": bool(request.form.get("remove_image")),
    }
    errors = []
    if not f["name"]:
        errors.append("Enter the service name.")
    if not f["description"]:
        errors.append("Enter a short description of the service.")
    if f["group_slug"] not in dict(GROUPS):
        errors.append("Choose a group.")
    if f["icon"] not in dict(ICONS):
        errors.append("Choose an icon.")
    if f["drawing"] not in dict(DRAWINGS):
        f["drawing"] = "elevation"
    return f, errors


@bp.route("/services/new", methods=["GET", "POST"])
def service_new():
    form, errors = {"enabled": 1, "icon": "i-civil", "drawing": "elevation", "group_slug": GROUPS[0][0]}, []
    if request.method == "POST":
        form, errors = read_service_form()
        upload = request.files.get("image")
        stem = None
        if not errors and upload and upload.filename:
            if not form["image_alt"]:
                errors.append("Describe the picture in a few words (used by screen readers).")
            else:
                try:
                    stem = store.process_upload(upload)
                except ValueError as e:
                    errors.append(str(e))
        if not errors:
            with db.connect() as con:
                slug = store.unique_slug(con, "services", store.slugify(form["name"], "service"))
                con.execute(
                    "INSERT INTO services(slug,group_slug,name,tagline,description,icon,image,image_alt,drawing,enabled,position)"
                    " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (slug, form["group_slug"], form["name"], form["tagline"] or None, form["description"], form["icon"],
                     stem, form["image_alt"] if stem else None, form["drawing"], form["enabled"], next_position(con, "services")))
            msg("Service added.")
            return redirect(url_for("owner.services"))
    return render_template("owner/service_form.html", s=None, form=form, errors=errors, groups=GROUPS, icons=ICONS, drawings=DRAWINGS)


@bp.route("/services/<int:sid>", methods=["GET", "POST"])
def service_edit(sid):
    errors = []
    with db.connect() as con:
        s = get_service(con, sid)
        form = dict(s)
        if request.method == "POST":
            form, errors = read_service_form()
            upload = request.files.get("image")
            new_stem = None
            if not errors and upload and upload.filename:
                if not form["image_alt"]:
                    errors.append("Describe the picture in a few words (used by screen readers).")
                else:
                    try:
                        new_stem = store.process_upload(upload)
                    except ValueError as e:
                        errors.append(str(e))
            if not errors:
                image, alt = s["image"], s["image_alt"]
                if new_stem:
                    image, alt = new_stem, form["image_alt"]
                elif form["remove_image"]:
                    image, alt = None, None
                elif image and form["image_alt"]:
                    alt = form["image_alt"]
                con.execute(
                    "UPDATE services SET group_slug=?,name=?,tagline=?,description=?,icon=?,image=?,image_alt=?,drawing=?,enabled=? WHERE id=?",
                    (form["group_slug"], form["name"], form["tagline"] or None, form["description"], form["icon"],
                     image, alt, form["drawing"], form["enabled"], sid))
                if s["image"] and s["image"] != image:
                    store.cleanup_image(con, s["image"])
                msg("Service saved.")
                return redirect(url_for("owner.services"))
    return render_template("owner/service_form.html", s=dict(s), form=form, errors=errors, groups=GROUPS, icons=ICONS,
                           drawings=DRAWINGS), (400 if errors else 200)


@bp.post("/services/<int:sid>/toggle")
def service_toggle(sid):
    with db.connect() as con:
        s = get_service(con, sid)
        con.execute("UPDATE services SET enabled=? WHERE id=?", (0 if s["enabled"] else 1, sid))
    msg("The service is now hidden from the public website." if s["enabled"] else "The service is now shown on the public website.")
    return redirect(url_for("owner.services") + f"#s{sid}")


@bp.post("/services/<int:sid>/move")
def service_move(sid):
    d = -1 if request.form.get("dir") == "up" else 1
    with db.connect() as con:
        s = get_service(con, sid)
        swap_position(con, "services", sid, d, "WHERE group_slug=?", (s["group_slug"],))
    return redirect(url_for("owner.services") + f"#s{sid}")


@bp.route("/services/<int:sid>/delete", methods=["GET", "POST"])
def service_delete(sid):
    with db.connect() as con:
        s = get_service(con, sid)
        if request.method == "POST":
            con.execute("DELETE FROM services WHERE id=?", (sid,))
            if s["image"]:
                store.cleanup_image(con, s["image"])
            msg("The service was deleted.")
            return redirect(url_for("owner.services"))
    return render_template("owner/confirm.html", heading=f"Delete {s['name']}?",
                           text="The service will be removed from the website and from the enquiry form. Enquiries that already chose it keep their text. "
                                "This cannot be undone. To keep it but hide it, use Hide instead.",
                           action=url_for("owner.service_delete", sid=sid), back=url_for("owner.services"),
                           button="Delete service")


# --- enquiries --------------------------------------------------------------------------------------
@bp.get("/enquiries")
def enquiries():
    status = request.args.get("status", "")
    if status not in STATUSES:
        status = ""
    try:
        page = max(1, int(request.args.get("page", "1")))
    except ValueError:
        page = 1
    where, args = ("WHERE status=?", [status]) if status else ("", [])
    with db.connect() as con:
        total = con.execute(f"SELECT COUNT(*) FROM enquiries {where}", args).fetchone()[0]
        counts = {r["status"]: r["n"] for r in con.execute("SELECT status, COUNT(*) n FROM enquiries GROUP BY status")}
        pages = max(1, math.ceil(total / PAGE_SIZE))
        page = min(page, pages)
        rows = [dict(r) for r in con.execute(
            f"SELECT * FROM enquiries {where} ORDER BY id DESC LIMIT ? OFFSET ?", args + [PAGE_SIZE, (page - 1) * PAGE_SIZE])]
    return render_template("owner/enquiries.html", rows=rows, status=status, page=page, pages=pages, total=total,
                           counts=counts, all_count=sum(counts.values()), statuses=STATUSES)


@bp.post("/enquiries/<int:eid>/status")
def enquiry_status(eid):
    status = request.form.get("status", "")
    if status not in STATUSES:
        abort(400)
    with db.connect() as con:
        if not con.execute("SELECT 1 FROM enquiries WHERE id=?", (eid,)).fetchone():
            abort(404)
        con.execute("UPDATE enquiries SET status=? WHERE id=?", (status, eid))
    msg(f"Enquiry marked as {status}.")
    back = request.form.get("back", "")
    return redirect(back if safe_next(back) else url_for("owner.enquiries"))


@bp.route("/enquiries/<int:eid>/delete", methods=["GET", "POST"])
def enquiry_delete(eid):
    with db.connect() as con:
        e = con.execute("SELECT * FROM enquiries WHERE id=?", (eid,)).fetchone()
        if not e:
            abort(404)
        if request.method == "POST":
            con.execute("DELETE FROM enquiries WHERE id=?", (eid,))
            msg("The enquiry was deleted.")
            return redirect(url_for("owner.enquiries"))
    who = e["name"] or e["email"] or e["phone"] or f"enquiry {eid}"
    return render_template("owner/confirm.html", heading=f"Delete the enquiry from {who}?",
                           text="It will be permanently deleted. This cannot be undone. If you only want to mark it as dealt with, use the status options instead.",
                           action=url_for("owner.enquiry_delete", eid=eid), back=url_for("owner.enquiries"),
                           button="Delete enquiry")


# --- feedback moderation ----------------------------------------------------------------------------
FB_STATUSES = ["pending", "approved", "hidden"]


@bp.get("/feedback")
def feedback():
    status = request.args.get("status", "pending")
    if status not in FB_STATUSES and status != "all":
        status = "pending"
    try:
        page = max(1, int(request.args.get("page", "1")))
    except ValueError:
        page = 1
    where, args = ("WHERE f.status=?", [status]) if status != "all" else ("", [])
    with db.connect() as con:
        counts = {r["status"]: r["n"] for r in con.execute("SELECT status, COUNT(*) n FROM feedback GROUP BY status")}
        total = con.execute(f"SELECT COUNT(*) FROM feedback f {where}", args).fetchone()[0]
        pages = max(1, math.ceil(total / PAGE_SIZE))
        page = min(page, pages)
        rows = [dict(r) for r in con.execute(
            "SELECT f.*, p.title AS ptitle, p.category AS pcat FROM feedback f JOIN projects p ON p.id=f.project_id "
            f"{where} ORDER BY f.id DESC LIMIT ? OFFSET ?", args + [PAGE_SIZE, (page - 1) * PAGE_SIZE])]
        projects_ = [dict(r) for r in con.execute("SELECT id, title, category FROM projects ORDER BY position, id")]
    def label(title, cat):
        return title or {"interiors": "Interior design render", "elevations": "Elevation design render"}.get(cat, "Untitled project")
    for r in rows:
        r["project_name"] = label(r["ptitle"], r["pcat"])
    for p in projects_:
        p["name"] = label(p["title"], p["category"])
    return render_template("owner/feedback.html", rows=rows, status=status, page=page, pages=pages, total=total,
                           counts=counts, all_count=sum(counts.values()), projects=projects_)


def get_feedback(con, fid):
    f = con.execute("SELECT * FROM feedback WHERE id=?", (fid,)).fetchone()
    if not f:
        abort(404)
    return f


def fb_back():
    back = request.form.get("back", "")
    return back if safe_next(back) else url_for("owner.feedback")


@bp.post("/feedback/<int:fid>/status")
def feedback_status(fid):
    status = request.form.get("status", "")
    if status not in FB_STATUSES:
        abort(400)
    with db.connect() as con:
        get_feedback(con, fid)
        con.execute("UPDATE feedback SET status=? WHERE id=?", (status, fid))
    msg({"approved": "Approved. It now shows on the project page.",
         "hidden": "Hidden. It does not show on the website.",
         "pending": "Moved back to waiting."}[status])
    return redirect(fb_back())


@bp.post("/feedback/<int:fid>/project")
def feedback_project(fid):
    try:
        new = int(request.form.get("project", ""))
    except ValueError:
        abort(400)
    with db.connect() as con:
        get_feedback(con, fid)
        if not con.execute("SELECT 1 FROM projects WHERE id=?", (new,)).fetchone():
            abort(400)
        con.execute("UPDATE feedback SET project_id=? WHERE id=?", (new, fid))
    msg("Feedback moved to the chosen project.")
    return redirect(fb_back())


@bp.route("/feedback/<int:fid>/delete", methods=["GET", "POST"])
def feedback_delete(fid):
    with db.connect() as con:
        f = get_feedback(con, fid)
        if request.method == "POST":
            con.execute("DELETE FROM feedback WHERE id=?", (fid,))
            msg("The feedback was deleted.")
            return redirect(url_for("owner.feedback"))
    return render_template("owner/confirm.html", heading="Delete this feedback?",
                           text="It will be permanently deleted, and its rating will no longer count. This cannot be undone. To keep it but not show it, use Hide instead.",
                           action=url_for("owner.feedback_delete", fid=fid), back=url_for("owner.feedback"),
                           button="Delete feedback")


# --- account ----------------------------------------------------------------------------------------
@bp.route("/account", methods=["GET", "POST"])
def account():
    errors = []
    if request.method == "POST" and request.form.get("form") == "email":
        email = (request.form.get("email") or "").strip()
        if _locked(request.remote_addr or "?"):
            errors.append("Too many failed attempts. Please wait 15 minutes.")
        elif not check_password_hash(g.owner["password_hash"], request.form.get("current", "")):
            _record_failure(request.remote_addr or "?")
            errors.append("The current password is not correct.")
        elif not EMAIL_RE.match(email) or len(email) > 150:
            errors.append("Enter a valid email address.")
        else:
            with db.connect() as con:
                con.execute("UPDATE owner SET email=? WHERE id=1", (email,))
            msg("Recovery email saved.")
            return redirect(url_for("owner.account"))
        return render_template("owner/account.html", errors=errors, min_len=manage.MIN_LEN, masked=mask_email(g.owner["email"]),
                               mail_ready=mailer.smtp_ready()), 400
    if request.method == "POST":
        cur = request.form.get("current", "")
        new = request.form.get("new", "")
        again = request.form.get("again", "")
        if _locked(request.remote_addr or "?"):
            errors.append("Too many failed attempts. Please wait 15 minutes.")
        elif not check_password_hash(g.owner["password_hash"], cur):
            _record_failure(request.remote_addr or "?")
            errors.append("The current password is not correct.")
        elif new != again:
            errors.append("The two new passwords do not match.")
        else:
            problem = manage.password_problem(new, g.owner["username"])
            if problem:
                errors.append(problem)
        if not errors:
            h = generate_password_hash(new)
            with db.connect() as con:
                con.execute("UPDATE owner SET password_hash=?, updated_at=datetime('now') WHERE id=1", (h,))
            session["pwv"] = fingerprint(h)
            msg("Password changed. Any other signed-in device has been signed out.")
            return redirect(url_for("owner.account"))
    return render_template("owner/account.html", errors=errors, min_len=manage.MIN_LEN, masked=mask_email(g.owner["email"]),
                           mail_ready=mailer.smtp_ready()), (400 if errors else 200)
