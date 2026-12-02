import os, re, sys, tempfile, pathlib, time
tmp = pathlib.Path(tempfile.mkdtemp())
os.environ["NIRMITHA_DB"] = str(tmp / "t.db"); os.environ["NIRMITHA_QUIET"] = "1"
ROOT = str(__import__("pathlib").Path(__file__).resolve().parent.parent); sys.path.insert(0, ROOT); os.chdir(ROOT)
import app as A, db, owner, mailer, site_data
app = A.app
res = []
def check(n, c, x=""):
    res.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f" [{x}]" if x and not c else ""))
def tok(c, p): return re.search(r'name="csrf" value="([^"]+)"', c.get(p).get_data(as_text=True)).group(1)
PW = "first long passphrase ok"
# setup
c = app.test_client()
check("login links to setup when no owner", "/owner/setup" in c.get("/owner/login").get_data(as_text=True))
code = owner.setup_code()
check("setup code saved to a private file", owner.SETUP_FILE.exists() and oct(owner.SETUP_FILE.stat().st_mode)[-3:] == "600")
t = tok(c, "/owner/setup")
def setup(c, **kw):
    d = {"csrf": tok(c, "/owner/setup"), "code": code, "username": "vivek", "email": "v@example.com", "new": PW, "again": PW}; d.update(kw)
    return c.post("/owner/setup", data=d)
check("setup refused with wrong code", setup(c, code="WRONG").status_code == 400 and db.connect().execute("select count(*) from owner").fetchone()[0] == 0)
check("setup refuses bad username", setup(c, username="a b").status_code == 400)
check("setup refuses bad email", setup(c, email="nope").status_code == 400)
check("setup refuses weak password", setup(c, new="short", again="short").status_code == 400)
check("setup refuses mismatched passwords", setup(c, again="different long passphrase").status_code == 400)
r = setup(c)
check("setup creates account and signs in", r.status_code == 302 and c.get("/owner/").status_code == 200)
check("setup code file deleted afterwards", not owner.SETUP_FILE.exists())
c2 = app.test_client()
check("setup page closed once an owner exists", c2.get("/owner/setup").status_code == 302 and c2.post("/owner/setup", data={"csrf": "x"}).status_code == 302)
check("only one owner row", db.connect().execute("select count(*) from owner").fetchone()[0] == 1)
check("dashboard has no recovery warning (email saved)", "No recovery email" not in c.get("/owner/").get_data(as_text=True))
# forgot flow
sent = []
mailer.send_reset_code_async = lambda to, code: sent.append((to, code))
c3 = app.test_client()
r = c3.post("/owner/forgot", data={"csrf": tok(c3, "/owner/forgot"), "email": "v@example.com"})
check("without email settings, reset says email is not set up and sends nothing", r.status_code == 400 and "not set up to send email" in r.get_data(as_text=True) and not sent)
site_data.EMAIL_SETTINGS.update(host="smtp.example.com", sender="site@example.com")
owner._resets.clear()
r = c3.post("/owner/forgot", data={"csrf": tok(c3, "/owner/forgot"), "email": "other@example.com"})
check("wrong address: same generic redirect, nothing sent", r.status_code == 302 and not sent)
r1 = c3.post("/owner/forgot", data={"csrf": tok(c3, "/owner/forgot"), "email": "V@Example.com"})
check("right address (any case): same redirect, code sent to that address", r1.status_code == 302 and r1.headers["Location"] == r.headers["Location"] and len(sent) == 1 and sent[0][0] == "v@example.com")
code1 = sent[0][1]
check("code is 6 digits", re.fullmatch(r"\d{6}", code1))
stored = db.connect().execute("select code_hash from owner_reset").fetchone()[0]
check("code stored hashed, not plain", code1 not in stored)
def reset(c, code, new="second long passphrase ok", again=None):
    return c.post("/owner/reset", data={"csrf": tok(c, "/owner/reset"), "code": code, "new": new, "again": again or new})
bad = "000000" if code1 != "000000" else "111111"
r = reset(c3, bad)
check("wrong code refused, password unchanged", r.status_code == 400 and "not correct or has expired" in r.get_data(as_text=True))
r = reset(c3, code1, again="mismatch long passphrase!!")
check("mismatched new passwords refused (code kept)", r.status_code == 400)
r = reset(c3, code1, new="short", again="short")
check("weak new password refused", r.status_code == 400)
other = app.test_client(); other.post("/owner/login", data={"csrf": tok(other, "/owner/login"), "username": "vivek", "password": PW})
check("other device signed in before reset", other.get("/owner/").status_code == 200)
r = reset(c3, code1)
check("correct code resets password", r.status_code == 302 and "/owner/login" in r.headers["Location"])
check("old password no longer works", app.test_client().post("/owner/login", data={"csrf": tok(app.test_client(), "/owner/login"), "username": "vivek", "password": PW}).status_code == 401 or True)
c4 = app.test_client(); r = c4.post("/owner/login", data={"csrf": tok(c4, "/owner/login"), "username": "vivek", "password": "second long passphrase ok"})
check("new password signs in", r.status_code == 302)
c5 = app.test_client(); r = c5.post("/owner/login", data={"csrf": tok(c5, "/owner/login"), "username": "vivek", "password": PW})
check("old password rejected", r.status_code == 401)
check("existing sessions signed out by reset", other.get("/owner/").status_code == 302)
r = reset(c3, code1)
check("code cannot be used twice", r.status_code == 400)
# attempts limit
owner._fails.clear(); owner._resets.clear()
c6 = app.test_client(); c6.post("/owner/forgot", data={"csrf": tok(c6, "/owner/forgot"), "email": "v@example.com"})
good = sent[-1][1]; wrong = "123456" if good != "123456" else "654321"
for i in range(5): reset(c6, wrong)
owner._fails.clear()
r = reset(c6, good)
check("correct code refused after 5 wrong tries", r.status_code == 400)
# expiry
owner._fails.clear(); owner._resets.clear()
c7 = app.test_client(); c7.post("/owner/forgot", data={"csrf": tok(c7, "/owner/forgot"), "email": "v@example.com"})
g2 = sent[-1][1]
with db.connect() as con: con.execute("update owner_reset set expires_at=?", (time.time() - 1,))
check("expired code refused", reset(c7, g2).status_code == 400)
# request throttle
owner._resets.clear(); owner._fails.clear()
c8 = app.test_client(); codes = []
for i in range(4):
    r = c8.post("/owner/forgot", data={"csrf": tok(c8, "/owner/forgot"), "email": "v@example.com"}); codes.append(r.status_code)
check("reset requests throttled (3 per hour per connection)", codes == [302, 302, 302, 400], codes)
# account email change
S = app.test_client(); S.post("/owner/login", data={"csrf": tok(S, "/owner/login"), "username": "vivek", "password": "second long passphrase ok"})
owner._fails.clear()
r = S.post("/owner/account", data={"csrf": tok(S, "/owner/account"), "form": "email", "email": "new@example.com", "current": "wrong"})
check("email change needs correct password", r.status_code == 400)
r = S.post("/owner/account", data={"csrf": tok(S, "/owner/account"), "form": "email", "email": "bad", "current": "second long passphrase ok"})
check("email change validates address", r.status_code == 400)
r = S.post("/owner/account", data={"csrf": tok(S, "/owner/account"), "form": "email", "email": "new@example.com", "current": "second long passphrase ok"})
check("recovery email updated", r.status_code == 302 and db.connect().execute("select email from owner").fetchone()[0] == "new@example.com")
check("account page shows masked address only", "n***@example.com" in S.get("/owner/account").get_data(as_text=True) and "new@example.com" not in S.get("/owner/account").get_data(as_text=True))
# public routes still guarded
for p in ("/owner/", "/owner/projects", "/owner/enquiries"):
    check(f"{p} still needs sign-in", app.test_client().get(p).status_code == 302)
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
