"""Nirmitha Interios & Constructions: web application."""
import os
import pathlib
import re
import secrets
import sqlite3
import time
from collections import defaultdict, deque
from datetime import date

from flask import Flask, abort, redirect, render_template, request, session, url_for
from markupsafe import Markup, escape

import envfile  # noqa: F401  (must come first: loads .env)
import db
import mailer
import site_data
import store

BASE = pathlib.Path(__file__).resolve().parent


def _secret_key():
    env = os.getenv("NIRMITHA_SECRET_KEY")
    if env:
        return env
    f = BASE / "instance" / "secret_key"
    f.parent.mkdir(exist_ok=True)
    if not f.exists():
        f.write_text(secrets.token_hex(32))
        f.chmod(0o600)
    return f.read_text().strip()


_hits = defaultdict(deque)


def rate_limited(key, limit, window):
    """True when `key` has made `limit` requests inside the last `window` seconds."""
    now = time.time()
    q = _hits[key]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(now)
    return False


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = _secret_key()
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    # Uploads in the owner area may be large. Every other POST is capped at 64 KB below.
    app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024
    app.config["SESSION_COOKIE_SECURE"] = os.getenv("NIRMITHA_HTTPS", "0") == "1"
    app.config["PERMANENT_SESSION_LIFETIME"] = 4 * 3600
    db.init_db(site_data.SEED_PROJECTS, site_data.PLACEHOLDER_LOCATION, site_data.SERVICE_SEED)

    @app.before_request
    def small_posts_only():
        if request.method == "POST" and not request.path.startswith("/owner") \
                and (request.content_length or 0) > 64 * 1024:
            abort(413)

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(24)
        return session["csrf"]

    def img(name, alt, sizes="100vw", eager=False, cls=""):
        """Responsive <img> with WebP srcset and real dimensions (prevents layout shift)."""
        m = store.manifest().get(name)
        if not m:
            return Markup("")
        srcset = ", ".join(
            f"{url_for('static', filename=f'img/web/{name}-{w}.webp')} {w}w" for w in m["sizes"]
        )
        mid = [w for w in m["sizes"] if w >= 800] or m["sizes"][-1:]
        src = url_for("static", filename=f"img/web/{name}-{mid[0]}.webp")
        loading = 'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"'
        return Markup(
            f'<img src="{src}" srcset="{srcset}" sizes="{escape(sizes)}" width="{m["w"]}" '
            f'height="{m["h"]}" alt="{escape(alt)}" {loading} class="{escape(cls)}">'
        )

    @app.context_processor
    def inject():
        return {
            "brand": store.brand_context(url_for),
            "biz": site_data.BUSINESS,
            "nav": site_data.NAV,
            "show_todo": site_data.SHOW_TODO,
            "content": site_data.CONTENT,
            "img": img,
            "csrf_token": csrf_token,
            "year": date.today().year,
        }

    @app.after_request
    def headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; media-src 'self'; style-src 'self' https://fonts.googleapis.com 'unsafe-inline'; "
            "font-src https://fonts.gstatic.com; script-src 'self' 'sha256-Du+OJKJSbdUgz5nrHeWWINvez6XKDDU/tyj/5c2uvwo='; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'"
        )
        return resp

    def gallery(images):
        """Adds a server-built URL for the lightbox to each image."""
        return [dict(i, src=store.largest_url(i["image"], url_for)) for i in images]

    def published_projects(category=None, featured=False):
        sql = ("SELECT p.*, (SELECT image FROM project_images WHERE project_id=p.id ORDER BY position LIMIT 1) AS cover,"
               " (SELECT alt FROM project_images WHERE project_id=p.id ORDER BY position LIMIT 1) AS cover_alt,"
               " (SELECT COUNT(*) FROM project_images WHERE project_id=p.id) AS n_images"
               " FROM projects p WHERE p.published=1")
        args = []
        if category:
            sql += " AND p.category=?"; args.append(category)
        if featured:
            sql += " AND p.featured=1"
        sql += " ORDER BY p.position, p.id"
        with db.connect() as con:
            return [dict(r) for r in con.execute(sql, args)]

    UNTITLED = {"interiors": "Interior design render", "elevations": "Elevation design render",
                "commercial": "Commercial design render"}

    def display_title(p):
        return p["title"] or UNTITLED.get(p["category"], "Design render")

    app.jinja_env.globals["display_title"] = display_title
    app.jinja_env.globals["category_label"] = lambda s: site_data.CATEGORY_LABEL.get(s, s)

    @app.route("/")
    def home():
        featured = published_projects(featured=True)[:4]
        for p, shape in zip(featured, "abcd"):
            p["shape"] = shape
        return render_template("home.html", groups=store.load_groups(), featured=featured)

    def stage_page(endpoint, title, stage):
        def view():
            return render_template("coming.html", title=title, stage=stage)
        view.__name__ = endpoint
        app.add_url_rule(f"/{endpoint}", endpoint, view)

    # These pages are built in later stages. Until then they say so plainly.
    @app.route("/about")
    def about():
        has_portrait = (BASE / "static" / "img" / "owner.jpg").exists()
        return render_template("about.html", about=site_data.ABOUT, has_portrait=has_portrait)

    @app.route("/privacy")
    def privacy():
        return render_template("privacy.html")

    @app.route("/services")
    def services():
        return render_template("services.html", groups=store.load_groups())

    @app.route("/projects")
    def projects():
        cat = request.args.get("category", "")
        if cat not in site_data.CATEGORY_LABEL:
            cat = ""
        items = published_projects(category=cat or None)
        with db.connect() as con:
            counts = {r["category"]: r["n"] for r in con.execute(
                "SELECT category, COUNT(*) n FROM projects WHERE published=1 GROUP BY category")}
        cats = [c for c in site_data.CATEGORIES if counts.get(c["slug"])]
        with db.connect() as con:
            all_renders = not con.execute("SELECT 1 FROM projects WHERE published=1 AND image_kind='photo'").fetchone()
        return render_template("projects.html", items=items, cats=cats, active=cat, total=sum(counts.values()),
                               all_renders=all_renders)

    @app.route("/projects/<slug>")
    def project_detail(slug):
        with db.connect() as con:
            p = con.execute("SELECT * FROM projects WHERE slug=? AND published=1", (slug,)).fetchone()
            if not p:
                abort(404)
            images = [dict(r) for r in con.execute(
                "SELECT image, alt FROM project_images WHERE project_id=? ORDER BY position", (p["id"],))]
            reviews = [dict(r) for r in con.execute(
                "SELECT rating, body, name, created_at FROM feedback WHERE project_id=? AND status='approved' ORDER BY id DESC",
                (p["id"],))]
            others = [dict(r) for r in con.execute(
                "SELECT slug, title, category, (SELECT image FROM project_images WHERE project_id=projects.id ORDER BY position LIMIT 1) AS cover,"
                " (SELECT alt FROM project_images WHERE project_id=projects.id ORDER BY position LIMIT 1) AS cover_alt"
                " FROM projects WHERE published=1 AND id<>? ORDER BY position, id LIMIT 3", (p["id"],))]
        avg = round(sum(r["rating"] for r in reviews) / len(reviews), 1) if reviews else None
        return render_template(
            "project_detail.html", p=dict(p), images=gallery(images), reviews=reviews, avg=avg, others=others,
            sent=session.pop("fb_saved", None) == slug, errors=[], form={},
        )

    @app.post("/projects/<slug>/feedback")
    def project_feedback(slug):
        with db.connect() as con:
            p = con.execute("SELECT * FROM projects WHERE slug=? AND published=1", (slug,)).fetchone()
        if not p:
            abort(404)
        form = {"rating": request.form.get("rating", ""), "body": (request.form.get("body") or "").strip(),
                "name": " ".join((request.form.get("name") or "").split())}
        errors = []
        if not secrets.compare_digest(request.form.get("csrf", ""), session.get("csrf", "x")):
            errors.append("The form expired. Please try again.")
        elif request.form.get("website"):  # honeypot field, hidden from people
            return redirect(url_for("project_detail", slug=slug) + "#feedback")
        elif rate_limited(("fb-try", request.remote_addr), 40, 3600):
            errors.append("Too many submissions from this connection. Please try again later.")
        else:
            try:
                rating = int(form["rating"])
                if not 1 <= rating <= 5:
                    raise ValueError
            except ValueError:
                rating = None
                errors.append("Choose a star rating from 1 to 5.")
            if len(form["name"]) > 60:
                errors.append("Please keep the name under 60 characters.")
            if len(form["body"]) < 5:
                errors.append("Write a few words about your experience.")
            elif len(form["body"]) > 1500:
                errors.append("Please keep feedback under 1500 characters.")
            if not errors and rate_limited(("fb", request.remote_addr), 5, 3600):
                errors.append("Too many submissions from this connection. Please try again later.")
        if errors:
            with db.connect() as con:
                images = [dict(r) for r in con.execute(
                    "SELECT image, alt FROM project_images WHERE project_id=? ORDER BY position", (p["id"],))]
                reviews = [dict(r) for r in con.execute(
                    "SELECT rating, body, name, created_at FROM feedback WHERE project_id=? AND status='approved' ORDER BY id DESC", (p["id"],))]
                others = []
            avg = round(sum(r["rating"] for r in reviews) / len(reviews), 1) if reviews else None
            return render_template("project_detail.html", p=dict(p), images=gallery(images), reviews=reviews, avg=avg,
                                   others=others, sent=False, errors=errors, form=form), 400
        with db.connect() as con:
            con.execute("INSERT INTO feedback(project_id,rating,body,name) VALUES(?,?,?,?)", (p["id"], rating, form["body"], form["name"] or None))
        # Success is shown only after the row above has been committed, once, via the session.
        session["fb_saved"] = slug
        return redirect(url_for("project_detail", slug=slug) + "#feedback")

    PHONE_RE = re.compile(r"^\+?[0-9][0-9 ()\-]{5,19}$")
    EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

    def contact_ctx(**kw):
        ctx = dict(services=store.load_groups(), property_types=site_data.PROPERTY_TYPES,
                   errors={}, values={}, sent=False, email_on=mailer.configured())
        ctx.update(kw)
        return ctx

    @app.get("/contact")
    def contact():
        sel = request.args.get("service", "")
        values = {"service": sel if sel in store.enabled_service_names() else ""}
        return render_template("contact.html", **contact_ctx(
            values=values, sent=session.pop("enq_saved", None) is not None,
            submission_id=secrets.token_urlsafe(16)))

    @app.post("/contact")
    def contact_post():
        f = request.form
        values = {k: " ".join((f.get(k) or "").split()) for k in
                  ("name", "phone", "email", "service", "location", "property_type")}
        sid = f.get("submission_id", "")
        errors = {}
        SERVICE_NAMES = store.enabled_service_names()

        if not secrets.compare_digest(f.get("csrf", ""), session.get("csrf", "x")):
            errors["_form"] = "This form expired. Please check your details and send it again."
        elif f.get("website"):  # honeypot, hidden from people
            return redirect(url_for("contact"))
        elif not re.fullmatch(r"[A-Za-z0-9_\-]{16,32}", sid):
            errors["_form"] = "This form expired. Please check your details and send it again."
        elif rate_limited(("enq-try", request.remote_addr), 40, 3600):
            errors["_form"] = "Too many enquiries were sent from this connection. Please try again later."

        if not errors:
            if len(values["name"]) > 100: errors["name"] = "Please keep the name under 100 characters."
            if values["phone"] and not PHONE_RE.match(values["phone"]): errors["phone"] = "Enter a phone number with digits only, for example +91 98765 43210."
            if values["email"] and (len(values["email"]) > 150 or not EMAIL_RE.match(values["email"])): errors["email"] = "Enter an email address like name@example.com."
            if values["service"] and values["service"] not in SERVICE_NAMES: errors["service"] = "Choose a service from the list."
            if len(values["location"]) > 120: errors["location"] = "Please keep the location under 120 characters."
            if values["property_type"] and values["property_type"] not in site_data.PROPERTY_TYPES: errors["property_type"] = "Choose a property type from the list."
            if not errors and not any(values.values()):
                errors["_form"] = "All fields are optional, but please fill in at least one so there is something to save."

        if errors:
            return render_template("contact.html", **contact_ctx(errors=errors, values=values, submission_id=sid if "_form" not in errors else secrets.token_urlsafe(16))), 400

        row = dict(values, service=SERVICE_NAMES.get(values["service"], ""))
        with db.connect() as con:
            already = con.execute("SELECT 1 FROM enquiries WHERE submission_id=?", (sid,)).fetchone()
        if already:  # same form submitted twice: first copy is already saved
            session["enq_saved"] = 1
            return redirect(url_for("contact") + "#enquiry-result")
        if rate_limited(("enq", request.remote_addr), 5, 3600):
            return render_template("contact.html", **contact_ctx(
                errors={"_form": "Too many enquiries were sent from this connection. Please try again later."},
                values=values, submission_id=sid)), 429
        try:
            with db.connect() as con:
                cur = con.execute(
                    "INSERT INTO enquiries(submission_id,name,phone,email,service,location,property_type) VALUES(?,?,?,?,?,?,?)",
                    (sid, row["name"] or None, row["phone"] or None, row["email"] or None,
                     row["service"] or None, row["location"] or None, row["property_type"] or None))
                new_id = cur.lastrowid
        except sqlite3.IntegrityError:
            # Same form submitted twice: the first one is already saved. Do not store a second copy.
            session["enq_saved"] = 1
            return redirect(url_for("contact") + "#enquiry-result")
        except sqlite3.Error:
            app.logger.exception("Could not save enquiry")
            return render_template("contact.html", **contact_ctx(
                errors={"_form": "Your enquiry could not be saved because of a problem on our side. Nothing was sent. Please try again in a few minutes."},
                values=values, submission_id=sid)), 500
        mailer.notify_async(new_id, row)
        session["enq_saved"] = 1  # success is shown only now that the row is committed
        return redirect(url_for("contact") + "#enquiry-result")

    import owner
    app.register_blueprint(owner.bp, url_prefix="/owner")
    with app.app_context():
        if not os.getenv("NIRMITHA_QUIET"):
            owner.announce_setup_code()
    app.jinja_env.globals["rate_limited"] = rate_limited

    import seo
    seo.register(app)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=5000)
