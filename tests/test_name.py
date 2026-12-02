import os, re, sys, tempfile, pathlib
tmp = pathlib.Path(tempfile.mkdtemp())
os.environ["NIRMITHA_DB"] = str(tmp / "t.db"); os.environ["NIRMITHA_QUIET"] = "1"
ROOT = str(__import__("pathlib").Path(__file__).resolve().parent.parent); sys.path.insert(0, ROOT); os.chdir(ROOT)
import app as A, db, manage
app = A.app; res = []
def check(n, c, x=""):
    res.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f" [{x}]" if x and not c else ""))
def tok(c, p): return re.search(r'name="csrf" value="([^"]+)"', c.get(p).get_data(as_text=True)).group(1)
manage.set_owner("owner", "a long enough passphrase")
S = app.test_client(); S.post("/owner/login", data={"csrf": tok(S, "/owner/login"), "username": "owner", "password": "a long enough passphrase"})
def submit(name, ip, body="Good work and clear communication", rating="4"):
    c = app.test_client(); t = tok(c, "/projects/hakim-house")
    return c.post("/projects/hakim-house/feedback", data={"csrf": t, "rating": rating, "body": body, "name": name}, environ_base={"REMOTE_ADDR": ip})
check("form has an optional name field", 'name="name"' in app.test_client().get("/projects/hakim-house").get_data(as_text=True))
check("name over 60 chars refused", submit("x" * 61, "9.9.9.1").status_code == 400)
submit("  Ravi   <b>Kumar</b> ", "9.9.9.2"); submit("", "9.9.9.3")
with db.connect() as con:
    rows = [dict(r) for r in con.execute("select id,name from feedback order by id")]
check("name saved with spaces tidied; empty name saved as none", rows[0]["name"] == "Ravi <b>Kumar</b>" and rows[1]["name"] is None, rows)
oh = S.get("/owner/feedback").get_data(as_text=True)
check("owner sees name (escaped) and 'no name' note", "Ravi &lt;b&gt;Kumar&lt;/b&gt;" in oh and "<b>Kumar</b>" not in oh and "shows as Anonymous" in oh)
pub = lambda: app.test_client().get("/projects/hakim-house").get_data(as_text=True)
check("name not public while pending", "Ravi" not in pub())
for r in rows:
    S.post(f"/owner/feedback/{r['id']}/status", data={"csrf": tok(S, "/owner/feedback"), "status": "approved"})
h = pub()
check("approved review shows name, escaped", "Ravi &lt;b&gt;Kumar&lt;/b&gt;" in h and "<b>Kumar</b>" not in h)
check("review without name shows Anonymous", "Anonymous" in h)
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
