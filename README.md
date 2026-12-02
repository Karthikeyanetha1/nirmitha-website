# Nirmitha Interios & Constructions: website

A fast, secure, responsive website with a private owner dashboard.
Built with Python (Flask), SQLite and plain HTML, CSS and JavaScript. No tracking, no advertising scripts.

## What is in it
- **Public site:** Home, About Us, Services, Our Projects (with a page for each project), Contact & Enquiries.
- **Enquiry form:** every field is optional (name, phone, email, service, location, property type). A success message appears only after the enquiry is saved in the database.
- **Client feedback:** each project page has a 1 to 5 star rating, an optional name and written feedback. Nothing is public until the owner approves it.
- **Owner dashboard** at `/owner`: one owner account; projects and photographs, services, enquiries, feedback moderation, password change and recovery by emailed code.
- Nothing is invented: no fake reviews, leads, statistics, addresses or contact details. Missing information stays hidden until the owner supplies it.

## First run on your own computer (Windows)
See **docs/WINDOWS-GUIDE.md**. In short: install Python, double-click `setup_windows.bat`, then `run_windows.bat`.

## First run (any system)
```
python -m venv .venv
.venv/bin/pip install -r requirements.txt        (Windows: .venv\Scripts\pip ...)
cp .env.example .env
.venv/bin/python serve.py
```
Open http://127.0.0.1:8000. Then open `/owner/setup` and create the owner account. The one-time **setup code** is printed in the window where the server started, and saved in `instance/setup_code`.

## Where things are
| Path | What it is |
|---|---|
| `app.py` | the public website |
| `owner.py` | the owner dashboard |
| `seo.py` | robots.txt, sitemap, security headers, caching, error pages |
| `site_data.py` | business facts, service list, placeholder project text |
| `templates/`, `static/` | pages, styles, scripts, images |
| `static/img/web/` | the supplied renders in web sizes (uploaded pictures are added here too) |
| `instance/` | **private data**: the database, secret key, setup code. Never share or publish it |
| `scripts/backup.py`, `scripts/restore.py` | backup and restore (see docs/BACKUP-RESTORE.md) |
| `tests/` | automated checks: `python tests/run_all.py` |
| `docs/` | guides and the owner information checklist |

## Guides
- docs/WINDOWS-GUIDE.md: run it on your PC and use the dashboard
- docs/DEPLOYMENT.md: put it on the internet with your own domain
- docs/EMAIL-SETUP.md: password reset codes and enquiry notifications
- docs/BACKUP-RESTORE.md: protect the enquiries and uploaded pictures
- docs/SECURITY-AND-TESTING.md: what is protected, what was tested, what was not
- docs/owner-information-checklist.md: what the owner still needs to supply
