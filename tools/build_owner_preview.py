"""Layout-only previews of the owner area, rendered from a throwaway database with clearly labelled example rows.
The real database is never touched. Usage: python tools/build_owner_preview.py OUT_DIR"""
import base64, os, pathlib, re, sys, tempfile
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
BASE = pathlib.Path(__file__).resolve().parent.parent
tmp = pathlib.Path(tempfile.mkdtemp())
os.environ["NIRMITHA_DB"] = str(tmp / "p.db")
sys.path.insert(0, str(BASE)); os.chdir(BASE)
import app as A, db, manage

os.environ["NIRMITHA_QUIET"] = "1"
_c0 = A.app.test_client()
setup_html = _c0.get("/owner/setup").get_data(as_text=True)
manage.set_owner("owner", "preview-only-passphrase-123", "owner@example.com")
with db.connect() as con:
    ex = [("Example only: Name One", "+91 90000 00001", "one@example.com", "Interior Design", "Jagtial", "Apartment", "new"),
          ("Example only: Name Two", None, "two@example.com", "Digital Surveys", "Karimnagar", "Plot or land", "contacted"),
          ("Example only: Name Three", "+91 90000 00003", None, None, None, "Independent house", "completed")]
    for i, e in enumerate(ex):
        con.execute("insert into enquiries(submission_id,name,phone,email,service,location,property_type,status) values(?,?,?,?,?,?,?,?)",
                    (f"example{i}xxxxxxxxxxxxxxxx",) + e)
    con.execute("update projects set published=0 where id=9")
    for pid, rt, body, st in [(1, 5, "Example only: a sample feedback text, shown here to preview the layout.", "pending"),
                              (2, 4, "Example only: another sample text to show how a longer piece of feedback wraps across several lines on small screens.", "pending"),
                              (2, 3, "Example only: an approved sample.", "approved")]:
        con.execute("insert into feedback(project_id,rating,body,status) values(?,?,?,?)", (pid, rt, body, st))
app = A.app; c = app.test_client()
tok = re.search(r'name="csrf" value="([^"]+)"', c.get("/owner/login").get_data(as_text=True)).group(1)
login_html = c.get("/owner/login").get_data(as_text=True)
c.post("/owner/login", data={"csrf": tok, "username": "owner", "password": "preview-only-passphrase-123"})
pages = {"owner-login": login_html, "owner-setup": setup_html,
         "owner-forgot": A.app.test_client().get("/owner/forgot").get_data(as_text=True),
         "owner-reset": A.app.test_client().get("/owner/reset").get_data(as_text=True)}
for name, url in [("owner-dashboard", "/owner/"), ("owner-projects", "/owner/projects"), ("owner-project-edit", "/owner/projects/1"),
                  ("owner-services", "/owner/services"), ("owner-service-edit", "/owner/services/1"),
                  ("owner-enquiries", "/owner/enquiries"), ("owner-feedback", "/owner/feedback"), ("owner-account", "/owner/account")]:
    pages[name] = c.get(url).get_data(as_text=True)

css = (BASE / "static/css/main.css").read_text() + "\n" + (BASE / "static/css/owner.css").read_text()
def uri(p): return "data:image/webp;base64," + base64.b64encode(pathlib.Path(p).read_bytes()).decode()
for name, html in pages.items():
    html = re.sub(r'(<img [^>]*?src=")(/static/img/web/[^"]+)"', lambda m: m.group(1) + uri(BASE / m.group(2).lstrip("/")) + '"', html)
    html = re.sub(r'<link rel="stylesheet" href="/static/css/[^"]+">', "", html, count=0)
    html = re.sub(r'<script src="[^"]+"[^>]*></script>', "", html)
    html = re.sub(r'href="/(?!static)[^"]*"', 'href="#"', html)
    html = re.sub(r'action="[^"]*"', 'action="#"', html)
    note = '<p class="ow-flash ow-flash-ok" style="margin:0 0 16px">Layout preview only. Rows marked "Example only" exist just in this preview. Buttons do nothing here.</p>'
    html = html.replace('<main id="main" class="ow-wrap ow-main">', '<main id="main" class="ow-wrap ow-main">' + note, 1)
    inert = '<script>document.addEventListener("submit",function(e){e.preventDefault()});document.addEventListener("click",function(e){var a=e.target.closest("a[href=\'#\']");if(a)e.preventDefault()})</script>'
    title = re.search(r"<title>.*?</title>", html, re.S).group(0)
    fonts = "".join(re.findall(r'<link rel="(?:preconnect|stylesheet)" href="https://fonts[^>]*>', html))
    body = re.search(r"<body[^>]*>(.*)</body>", html, re.S).group(1)
    (out / f"{name}.html").write_text(f'{title}\n<meta name="claude:viewport-fit-sides" content="cover">\n{fonts}\n<style>\n{css}\n</style>\n<div class="ow">{body}</div>{inert}')
    print(name, (out / f"{name}.html").stat().st_size // 1024, "KB")
