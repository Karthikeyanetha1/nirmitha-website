"""Production hardening: robots/sitemap, extra security headers, caching, compression, error pages.

Everything here is configured with environment variables (see docs/DEPLOYMENT.md):
  NIRMITHA_SITE_URL      public address, e.g. https://example.com  (used for canonical links, sitemap, social previews)
  NIRMITHA_HTTPS=1       site is served over HTTPS: enables HSTS and secure cookies
  NIRMITHA_BEHIND_PROXY=1  trust X-Forwarded-* headers from one reverse proxy (Nginx, Caddy, a host's router)
"""
import gzip
import logging
import os

from flask import Response, render_template, request, url_for
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

import db
import site_data

log = logging.getLogger("nirmitha")
COMPRESSIBLE = ("text/html", "text/css", "application/javascript", "text/javascript", "image/svg+xml",
                "application/json", "text/xml", "application/xml", "text/plain")
YEAR, MONTH = 31536000, 2592000

ERROR_COPY = {
    400: ("That request could not be processed", "Please go back and try again."),
    403: ("Access not allowed", "You do not have permission to open this page."),
    404: ("Page not found", "The page you were looking for does not exist or has moved."),
    405: ("That action is not available", "Please go back and try again."),
    413: ("That was too large to send", "The request was bigger than this site accepts. Please shorten the text and try again."),
    500: ("Something went wrong on our side", "The page could not be shown. Please try again in a few minutes. Your enquiry or feedback was not lost if you saw a success message."),
}


def site_url():
    fixed = os.getenv("NIRMITHA_SITE_URL", "").strip().rstrip("/")
    return fixed or request.url_root.rstrip("/")


def register(app):
    if os.getenv("NIRMITHA_BEHIND_PROXY") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = MONTH

    @app.url_defaults
    def version_assets(endpoint, values):
        # css/js get ?v=<file time> so a changed file is fetched at once while unchanged files are cached for a year
        fn = values.get("filename", "")
        if endpoint == "static" and fn.endswith((".css", ".js")) and "v" not in values:
            try:
                values["v"] = int(os.path.getmtime(os.path.join(app.static_folder, fn)))
            except OSError:
                pass

    @app.context_processor
    def seo_context():
        fixed = os.getenv("NIRMITHA_SITE_URL", "").strip().rstrip("/")
        return {"site_url": fixed, "canonical": (fixed + request.path) if fixed else None}

    @app.after_request
    def hardening(resp):
        resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
        resp.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        resp.headers["X-Permitted-Cross-Domain-Policies"] = "none"
        if os.getenv("NIRMITHA_HTTPS") == "1":
            resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        if request.endpoint == "static":
            resp.headers["Cache-Control"] = f"public, max-age={YEAR}, immutable" if "v" in request.args else f"public, max-age={MONTH}"
        return resp

    @app.after_request
    def compress(resp):
        """gzip text responses for visitors whose browser accepts it. Skipped for the owner area and for
        anything that carries a security token reflected from user input."""
        if (request.method != "GET" or resp.status_code != 200 or resp.direct_passthrough or "Content-Encoding" in resp.headers
                or request.path.startswith("/owner") or "gzip" not in request.headers.get("Accept-Encoding", "")
                or resp.mimetype not in COMPRESSIBLE):
            return resp
        data = resp.get_data()
        if len(data) < 600:
            return resp
        resp.set_data(gzip.compress(data, compresslevel=6, mtime=0))
        resp.headers["Content-Encoding"] = "gzip"
        resp.headers["Vary"] = "Accept-Encoding"
        resp.headers["Content-Length"] = len(resp.get_data())
        return resp

    @app.get("/robots.txt")
    def robots():
        body = ("User-agent: *\nDisallow: /owner/\n\n" f"Sitemap: {site_url()}/sitemap.xml\n")
        return Response(body, mimetype="text/plain")

    @app.get("/sitemap.xml")
    def sitemap():
        base = site_url()
        paths = [url_for(ep) for _, ep in site_data.NAV] + [url_for("privacy")]
        with db.connect() as con:
            paths += [url_for("project_detail", slug=r["slug"]) for r in
                      con.execute("SELECT slug FROM projects WHERE published=1 ORDER BY position, id")]
        xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        xml += [f"<url><loc>{base}{p}</loc></url>" for p in paths]
        xml.append("</urlset>")
        return Response("\n".join(xml), mimetype="application/xml")

    def show_error(e):
        code = e.code if isinstance(e, HTTPException) else 500
        if code not in ERROR_COPY:
            code = 500 if code >= 500 else 400
        heading, text = ERROR_COPY[code]
        try:
            return render_template("404.html", code=code, heading=heading, text=text), code
        except Exception:  # even the error page failed (for example the database is down)
            return (f"<!doctype html><title>{heading}</title><h1>{heading}</h1><p>{text}</p>", code)

    for c in (400, 403, 404, 405, 413, 500):
        app.register_error_handler(c, show_error)
