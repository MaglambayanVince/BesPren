"""Tests for everything that makes the app safe and ready for the internet.  Run:  python tests/test_deploy.py"""
import io, json, os, re, sys, tempfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for k in ("BESPREN_ENV", "SECRET_KEY", "INVITE_REQUIRED", "MAX_USERS", "ADMIN_EMAILS"):
    os.environ.pop(k, None)

from app import create_app
from models import db, User, Invite, Feedback, AssistantLog, SchemaInfo
from security import limiter, password_problem
import migrations, backup

MEM = {"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"}
KEY = "k" * 40


def prod_app(**extra):
    os.environ.update(BESPREN_ENV="production", SECRET_KEY=KEY, ADMIN_EMAILS="boss@x.com", MAX_USERS="3", CONTACT_EMAIL="me@x.com")
    try:
        return create_app({**MEM, **extra})
    finally:
        for k in ("BESPREN_ENV", "SECRET_KEY", "ADMIN_EMAILS", "MAX_USERS", "CONTACT_EMAIL"):
            os.environ.pop(k, None)


def form(client, path, data, **kw):
    return client.post(path, data=data, **kw)


# ---------- production config ----------
os.environ["BESPREN_ENV"] = "production"
try:
    create_app(MEM); raise SystemExit("production start-up accepted a missing secret key")
except RuntimeError as e:
    assert "SECRET_KEY" in str(e)
os.environ["SECRET_KEY"] = "dev-only-change-me"
try:
    create_app(MEM); raise SystemExit("accepted the default key")
except RuntimeError:
    pass
os.environ.pop("BESPREN_ENV"); os.environ.pop("SECRET_KEY")
dev = create_app(MEM)
assert dev.config["INVITE_REQUIRED"] is False and dev.config["SESSION_COOKIE_SECURE"] is False        # your own PC: no extra friction

app = prod_app()
assert app.config["INVITE_REQUIRED"] and app.config["REQUIRE_CONSENT"] and app.config["SESSION_COOKIE_SECURE"] and app.config["MAX_USERS"] == 3
c = app.test_client()
H = c.get("/login", base_url="https://localhost")
for header, value in (("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "same-origin"), ("Cache-Control", "no-store")):
    assert H.headers[header] == value, header
assert "max-age" in H.headers["Strict-Transport-Security"]

# ---------- sign-up rules: invite, consent, password, cap ----------
with app.app_context():
    from invites import new_invite
    good = new_invite("alpha", 2).code
    spent = new_invite("one", 1)
    off = new_invite("off", 5); off.active = False; db.session.commit(); off_code = off.code
    spent_code = spent.code
S = "https://localhost"
def register(client, email, code, password="Zebra-lamp-42!", accept="on", name="Test Person"):
    data = {"name": name, "email": email, "password": password, "invite": code}
    if accept: data["accept"] = accept
    return client.post("/register", data=data, base_url=S)

assert b"invite code isn" in register(app.test_client(), "a@x.com", "BES-NOPE-NOPE").data
assert register(app.test_client(), "a@x.com", off_code).status_code == 403                       # turned-off code
assert register(app.test_client(), "a@x.com", "").status_code == 403                             # no code
assert b"privacy notice" in register(app.test_client(), "a@x.com", good, accept=None).data
assert b"easy to guess" in register(app.test_client(), "a@x.com", good, password="password123").data
assert b"shouldn" in register(app.test_client(), "tester@x.com", good, password="tester-2026-ok").data   # contains the email name
assert b"at least 8" in register(app.test_client(), "a@x.com", good, password="short").data
r = register(app.test_client(), "a@x.com", good.lower())                                          # codes are not case sensitive
assert r.status_code == 302
cookie = r.headers.get("Set-Cookie", "")
assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Expires" in cookie, cookie   # secure + stays signed in
assert register(app.test_client(), "b@x.com", good).status_code == 302                            # 2nd use
assert register(app.test_client(), "c@x.com", good).status_code == 403                            # used up
assert register(app.test_client(), "c@x.com", spent_code).status_code == 302                      # 3rd user: now at the cap of 3
r = register(app.test_client(), "d@x.com", new_code := None or "BES-NOPE-NOPE")
with app.app_context():
    extra = new_invite("later", 5).code
r = register(app.test_client(), "d@x.com", extra)
assert r.status_code == 403 and b"full" in r.data, r.data[:200]
assert register(app.test_client(), "a@x.com", extra).status_code in (403, 400)

# ---------- login limits ----------
limiter.events.clear()
lc = app.test_client()
for i in range(8):
    assert lc.post("/login", data={"email": "a@x.com", "password": "wrong"}, base_url=S).status_code == 401
r = lc.post("/login", data={"email": "a@x.com", "password": "wrong"}, base_url=S)
assert r.status_code == 429
assert lc.post("/login", data={"email": "a@x.com", "password": "Zebra-lamp-42!"}, base_url=S).status_code == 429   # even the right one is paused
assert app.test_client().post("/login", data={"email": "b@x.com", "password": "Zebra-lamp-42!"}, base_url=S).status_code == 302  # others unaffected
limiter.events.clear()

# ---------- cross-site writes are refused ----------
ok = app.test_client()
register(ok, "e@x.com", "x") if False else None
with app.app_context():
    code2 = new_invite("x", 1).code
# the cap is 3 so use a dev-mode app for the remaining behavior tests
d = create_app(MEM); dc = d.test_client()
dc.post("/register", data={"name": "Dee Dee", "email": "dee@x.com", "password": "password1"})
assert dc.post("/api/courses", json={"name": "A"}, headers={"Origin": "https://evil.example"}).status_code == 403
assert dc.post("/api/courses", json={"name": "A"}, headers={"Origin": "http://localhost"}).status_code == 201
assert dc.post("/api/courses", json={"name": "B"}, headers={"Referer": "http://evil.example/page"}).status_code == 403
assert dc.post("/api/courses", json={"name": "B"}).status_code == 201                              # scripts without Origin still work
assert dc.get("/api/courses", headers={"Origin": "https://evil.example"}).status_code == 200      # reading is unaffected

# ---------- password helper ----------
assert password_problem("abc", strict=False)
assert password_problem("password1", "a@x.com", "Name", strict=False) is None
assert password_problem("password1", "a@x.com", "Name", strict=True)
assert password_problem("aaaaaaaaaa", strict=True)
assert password_problem("Correct-horse-9", "vince@x.com", "Vince M", strict=True) is None

# ---------- account: password, export, delete ----------
c1 = d.test_client()
c1.post("/register", data={"name": "One", "email": "one@x.com", "password": "password1"})
c2 = d.test_client()
c2.post("/register", data={"name": "Two", "email": "two@x.com", "password": "password2"})
cid = c1.post("/api/courses", json={"name": "Micro", "code": "CPMICR30"}).json["id"]
c1.post("/api/tasks", json={"title": "Lab", "course_id": cid, "due_date": "2026-12-01"})
c1.post(f"/api/courses/{cid}/notes", json={"title": "Timers", "content": "text"})
c1.post(f"/api/courses/{cid}/cards", json={"front": "Q", "back": "A"})
food = c1.post("/api/budget/categories", json={"name": "Food", "budget": 100}).json["id"]
c1.post("/api/budget/transactions", json={"kind": "expense", "amount": 25.5, "category_id": food})
c1.post("/api/budget/goals", json={"name": "Laptop", "target": 1000})
up = c1.post(f"/api/courses/{cid}/files", data={"file": (io.BytesIO(b"hello"), "n.txt")}, content_type="multipart/form-data")
assert up.status_code == 201
c1.put("/api/settings/theme", json={"preset": "forest"})
c1.post("/api/assistant/chat", json={"text": "what's due this week"})
c2.post("/api/courses", json={"name": "Other"})

assert c1.post("/api/account/password", json={"current": "wrong", "new": "newpassword9"}).status_code == 400
assert c1.post("/api/account/password", json={"current": "password1", "new": "short"}).status_code == 400
assert c1.post("/api/account/password", json={"current": "password1", "new": "newpassword9"}).status_code == 200
login_new = d.test_client().post("/login", data={"email": "one@x.com", "password": "newpassword9"})
assert login_new.status_code == 302
assert d.test_client().post("/login", data={"email": "one@x.com", "password": "password1"}).status_code == 401

exp = c1.get("/api/account/export")
assert exp.status_code == 200 and "attachment" in exp.headers["Content-Disposition"]
data = json.loads(exp.data)
assert data["account"] == {"name": "One", "email": "one@x.com"} and data["courses"][0]["tasks"][0]["title"] == "Lab"
assert data["courses"][0]["notes"][0]["title"] == "Timers" and data["courses"][0]["files"] == ["n.txt"]
assert data["budget"]["transactions"][0]["amount"] == 25.5 and data["budget"]["goals"][0]["name"] == "Laptop"
assert data["settings"]["theme"] == {"preset": "forest"}
assert "password" not in exp.get_data(as_text=True).lower() or "hash" not in exp.get_data(as_text=True).lower()
assert "other" not in exp.get_data(as_text=True).lower().replace("another", "")                       # nothing from user two

assert c1.delete("/api/account", json={"password": "nope"}).status_code == 400
assert c1.delete("/api/account", json={"password": "newpassword9"}).status_code == 204
assert c1.get("/api/courses").status_code == 401
with d.app_context():
    from models import Course, Task, Note, Flashcard, Transaction, BudgetCategory, SavingsGoal, Attachment, UserSetting
    assert User.query.filter_by(email="one@x.com").count() == 0
    for model in (Task, Note, Flashcard, Transaction, BudgetCategory, SavingsGoal, Attachment, UserSetting, AssistantLog):
        assert model.query.count() == 0, model.__name__
    assert Course.query.count() == 3, Course.query.count()                                            # Dee's 2 + user two's 1
assert c2.get("/api/courses").json[0]["name"] == "Other"                                              # the other user is untouched

# ---------- feedback ----------
assert c2.post("/api/feedback", json={"kind": "bug", "message": "hi"}).status_code == 400
limiter.events.clear()
assert c2.post("/api/feedback", json={"kind": "bug", "message": "The chart is blank", "page": "budget/tasks"}).status_code == 201
for _ in range(9): c2.post("/api/feedback", json={"message": "again again"})
assert c2.post("/api/feedback", json={"message": "one more"}).status_code == 429
assert d.test_client().post("/api/feedback", json={"message": "anonymous"}).status_code == 401

# ---------- admin ----------
admin = prod_app(); a = admin.test_client()
with admin.app_context():
    boss_invite = new_invite("boss", 1).code
r = register(a, "boss@x.com", boss_invite); assert r.status_code == 302
assert a.get("/admin", base_url=S).status_code == 200
page = a.get("/admin", base_url=S).get_data(as_text=True)
assert "BesPren admin" in page and "Invite codes" in page and boss_invite in page
n = a.post("/admin/invites", data={"note": "beta", "max_uses": "4"}, base_url=S, follow_redirects=True).get_data(as_text=True)
assert "beta" in n and "0 / 4" in n
with admin.app_context():
    inv = Invite.query.filter_by(note="beta").first(); iid = inv.id
    db.session.add(Feedback(user_id=1, kind="idea", message="Dark mode <b>please</b>", page="home", version="1"))
    db.session.add(AssistantLog(user_id=1, text="banana smoothie", intent=None, confidence=0.1)); db.session.commit()
assert a.post(f"/admin/invites/{iid}/toggle", base_url=S).status_code == 302
with admin.app_context(): assert db.session.get(Invite, iid).active is False
page = a.get("/admin", base_url=S).get_data(as_text=True)
assert "Dark mode &lt;b&gt;please" in page, "feedback must be escaped"                               # no HTML injection
assert "banana smoothie" in page
nonadmin = admin.test_client(); register(nonadmin, "x@x.com", new_invite_code := None or "BES-NOPE-NOPE")
assert nonadmin.get("/admin", base_url=S).status_code == 404 and admin.test_client().get("/admin", base_url=S).status_code == 404
assert nonadmin.post("/admin/invites", data={}, base_url=S).status_code == 404

# ---------- backup + migrations (needs a real file) ----------
tmp = tempfile.mkdtemp()
dbfile = os.path.join(tmp, "t.db")
file_app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///" + dbfile.replace("\\", "/")})
file_app.instance_path = tmp
fc = file_app.test_client()
fc.post("/register", data={"name": "F", "email": "f@x.com", "password": "password1"})
fcid = fc.post("/api/courses", json={"name": "C"}).json["id"]
fc.post(f"/api/courses/{fcid}/files", data={"file": (io.BytesIO(b"pdfdata"), "a.pdf")}, content_type="multipart/form-data")
out = backup.make_backup(file_app, directory=os.path.join(tmp, "bk"), keep=2)
with zipfile.ZipFile(out) as z:
    names = z.namelist()
    assert "bespren.db" in names and any(n.startswith("uploads/") for n in names), names
    z.extract("bespren.db", tmp)
import sqlite3
assert sqlite3.connect(os.path.join(tmp, "bespren.db")).execute("select email from user").fetchone()[0] == "f@x.com"
for _ in range(3): backup.make_backup(file_app, directory=os.path.join(tmp, "bk"), keep=2)
assert len(os.listdir(os.path.join(tmp, "bk"))) == 2                                                  # old backups are pruned

with file_app.app_context():                                                                          # simulate a release that adds a column
    assert db.session.get(SchemaInfo, 1).version == 1
    migrations.MIGRATIONS.append((2, "add nickname", lambda conn: migrations.add_column(conn, "user", "nickname VARCHAR(40) DEFAULT ''")))
    applied = migrations.run_migrations(file_app, latest=2)
    assert applied == [2], applied
    assert db.session.get(SchemaInfo, 1).version == 2
    cols = [r[1] for r in db.session.execute(db.text('PRAGMA table_info("user")'))]
    assert "nickname" in cols
    assert migrations.run_migrations(file_app, latest=2) == []                                        # running again does nothing
    migrations.add_column(db.engine.connect(), "user", "nickname VARCHAR(40)")                        # and the helper is idempotent
    migrations.MIGRATIONS.pop()
assert any(f.startswith("bespren-backup") for f in os.listdir(os.path.join(tmp, "backups"))), "a backup is made before migrating"
assert fc.post("/api/courses", json={"name": "still works"}).status_code == 201
fresh = create_app(MEM)
with fresh.app_context():
    assert db.session.get(SchemaInfo, 1).version == migrations.LATEST_VERSION                         # new databases start at the latest version

# ---------- PWA ----------
m = json.loads(c.get("/manifest.webmanifest").data)
assert m["short_name"] == "BesPren" and m["display"] == "standalone" and m["start_url"] == "/"
assert {i["sizes"] for i in m["icons"]} == {"192x192", "512x512"} and any(i["purpose"] == "maskable" for i in m["icons"])
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    from PIL import Image                                    # optional: only to check the icon sizes
except ImportError:
    Image = None
for i in m["icons"]:
    path = os.path.join(root, i["src"].split("?")[0].lstrip("/"))
    assert os.path.exists(path), path
    if Image:
        assert Image.open(path).size == tuple(int(x) for x in i["sizes"].split("x")), path
sw = c.get("/sw.js")
assert sw.mimetype == "application/javascript" and sw.headers["Cache-Control"] == "no-cache" and sw.headers["Service-Worker-Allowed"] == "/"
body = sw.get_data(as_text=True)
assert '"/offline"' in body and "/static/css/style.css?v=" in body and "/api/" in body and "bespren-" in body
assert "?v=" in re.search(r'href="(/static/css/style.css[^"]*)"', c.get("/login").get_data(as_text=True)).group(1)
assert c.get("/static/css/style.css?v=1").headers["Cache-Control"].startswith("public, max-age=")   # versioned files can be cached for long
h = c.get("/healthz").json; assert h["status"] == "ok" and h["version"]
login = c.get("/login").get_data(as_text=True)
for needle in ('rel="manifest"', 'name="theme-color"', 'rel="apple-touch-icon"', "viewport-fit=cover", "js/pwa.js"):
    assert needle in login, needle
assert c.get("/privacy").status_code == 200 and "me@x.com" in c.get("/privacy").get_data(as_text=True)
print("deployment tests passed")
