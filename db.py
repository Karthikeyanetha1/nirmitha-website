"""SQLite storage for projects, project photos and client feedback.

The owner dashboard (Stage 7) edits these tables. Seed data is inserted once, only when the
projects table is empty, and contains no descriptions, locations or reviews.
"""
import os
import pathlib
import sqlite3

BASE = pathlib.Path(__file__).resolve().parent
DB_PATH = pathlib.Path(os.getenv("NIRMITHA_DB", BASE / "instance" / "nirmitha.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT NOT NULL UNIQUE,
  title TEXT,              -- NULL until the owner confirms a title
  category TEXT NOT NULL,  -- category slug, see CATEGORIES in site_data
  location TEXT,           -- NULL until approved by the owner
  description TEXT,        -- NULL until supplied by the owner
  published INTEGER NOT NULL DEFAULT 0,
  featured INTEGER NOT NULL DEFAULT 0,
  position INTEGER NOT NULL DEFAULT 0,
  image_kind TEXT NOT NULL DEFAULT 'render',  -- 'render' or 'photo', controls the image labels
  needs_review INTEGER NOT NULL DEFAULT 0,  -- 1 = text is a placeholder the owner has not confirmed
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS project_images(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  image TEXT NOT NULL,     -- stem of a processed image in static/img/web
  alt TEXT NOT NULL,
  position INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS feedback(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
  body TEXT NOT NULL,
  name TEXT,               -- optional name the visitor chose to show; owner cannot edit it
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','hidden')),
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS enquiries(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  submission_id TEXT NOT NULL UNIQUE,   -- one per rendered form; blocks duplicate submissions
  name TEXT, phone TEXT, email TEXT,
  service TEXT, location TEXT, property_type TEXT,
  status TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new','contacted','completed')),
  notified INTEGER NOT NULL DEFAULT 0,  -- 1 = notification email was sent
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS owner(
  id INTEGER PRIMARY KEY CHECK(id=1),    -- exactly one owner account
  username TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS settings(
  key TEXT PRIMARY KEY,      -- 'logo', 'favicon', 'video': file names set from the owner area
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS owner_reset(
  id INTEGER PRIMARY KEY CHECK(id=1),    -- at most one pending password reset code
  code_hash TEXT NOT NULL,
  expires_at REAL NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS services(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT NOT NULL UNIQUE,
  group_slug TEXT NOT NULL,
  name TEXT NOT NULL,
  tagline TEXT,
  description TEXT NOT NULL,
  icon TEXT NOT NULL DEFAULT 'i-civil',
  image TEXT,            -- image stem from static/img/web, or NULL to use a line illustration
  image_alt TEXT,
  drawing TEXT,          -- illustration key used when image is NULL
  enabled INTEGER NOT NULL DEFAULT 1,
  position INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_enquiries_status ON enquiries(status, created_at);
CREATE INDEX IF NOT EXISTS idx_feedback_project ON feedback(project_id, status);
"""


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def init_db(seed, location=None, services=None):
    with connect() as con:
        con.executescript(SCHEMA)
        cols = {r["name"] for r in con.execute("PRAGMA table_info(projects)")}
        if "image_kind" not in cols:  # older databases
            con.execute("ALTER TABLE projects ADD COLUMN image_kind TEXT NOT NULL DEFAULT 'render'")
        fcols = {r["name"] for r in con.execute("PRAGMA table_info(feedback)")}
        if "name" not in fcols:
            con.execute("ALTER TABLE feedback ADD COLUMN name TEXT")
        ocols = {r["name"] for r in con.execute("PRAGMA table_info(owner)")}
        if "email" not in ocols:
            con.execute("ALTER TABLE owner ADD COLUMN email TEXT")
        if services and con.execute("SELECT COUNT(*) FROM services").fetchone()[0] == 0:
            for pos, s in enumerate(services):
                photo = s.get("photo")
                con.execute(
                    "INSERT INTO services(slug,group_slug,name,tagline,description,icon,image,image_alt,drawing,enabled,position)"
                    " VALUES(?,?,?,?,?,?,?,?,?,1,?)",
                    (s["slug"], s["group"], s["name"], s.get("tagline"), s["desc"], s["icon"],
                     photo[0] if photo else None, photo[1] if photo else None, s.get("drawing"), pos))
        if con.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0:
            for pos, p in enumerate(seed):
                cur = con.execute(
                    "INSERT INTO projects(slug,title,category,location,description,needs_review,published,featured,position) VALUES(?,?,?,?,?,?,?,?,?)",
                    (p["slug"], p.get("title"), p["category"], p.get("location", location), p.get("description"),
                     1 if p.get("description") else 0, 1, p.get("featured", 0), pos),
                )
                for i, (img, alt) in enumerate(p["images"]):
                    con.execute(
                        "INSERT INTO project_images(project_id,image,alt,position) VALUES(?,?,?,?)",
                        (cur.lastrowid, img, alt, i),
                    )
