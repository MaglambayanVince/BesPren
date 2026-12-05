"""Checks every color theme for readability (WCAG contrast) and tests saving a theme.
Run:  python tests/test_themes.py"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


css = open(os.path.join(ROOT, "static/css/themes.css")).read()
blocks = {"campus": re.search(r":root \{(.*?)\n\}", css, re.S).group(1)}
for m in re.finditer(r'html\[data-theme="(\w+)"\] \{(.*?)\n\}', css, re.S):
    blocks[m.group(1)] = m.group(2)
base = dict(re.findall(r"(--[\w-]+): (#[0-9A-Fa-f]{6})", blocks["campus"]))

# (foreground, background, minimum ratio, what it is)
CHECKS = [("--ink", "--paper", 4.5, "text on page"), ("--ink", "--card", 4.5, "text on cards"),
          ("--muted", "--card", 4.5, "secondary text on cards"), ("--muted", "--paper", 4.5, "secondary text on page"),
          ("--on-primary", "--primary", 4.5, "button text"), ("--on-mark", "--mark", 4.5, "highlight text"),
          ("--accent", "--card", 4.5, "links on cards"), ("--on-hero", "--hero", 4.5, "banner text"),
          ("--mark", "--hero", 3.0, "banner number"), ("--danger", "--card", 4.5, "overdue text"),
          ("--good", "--card", 4.5, "income text"), ("--field", "--card", 3.0, "input borders"),
          ("--ink", "--tint", 4.5, "text on selected note"), ("--muted", "--tint", 4.5, "secondary text on selected note")]
problems = 0
for name, block in blocks.items():
    t = {**base, **dict(re.findall(r"(--[\w-]+): (#[0-9A-Fa-f]{6})", block))}
    for fg, bg, need, what in CHECKS:
        r = ratio(t[fg], t[bg])
        if r < need:
            problems += 1
            print(f"LOW  {name}: {what} ({fg} on {bg}) = {r:.2f}, needs {need}")
assert set(blocks) == {"campus", "notebook", "focus", "forest", "sunset", "berry", "contrast"}, blocks.keys()
assert not problems, f"{problems} contrast problems"
print(f"all {len(blocks)} themes pass {len(CHECKS)} readability checks")

from app import create_app
app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
c = app.test_client()
assert c.get("/api/settings/theme").status_code == 401
c.post("/register", data={"name": "T", "email": "t@x.com", "password": "password1"})
assert c.get("/api/settings/theme").json == {"theme": None}
assert "window.__theme = null" in c.get("/").get_data(as_text=True)
assert c.put("/api/settings/theme", json={"preset": "forest"}).json == {"theme": {"preset": "forest"}}
assert 'window.__theme = {"preset": "forest"}' in c.get("/").get_data(as_text=True)
custom = {"preset": "custom", "colors": {"primary": "#112233", "accent": "#abcdef", "mark": "#FFEE00", "bg": "#FFFFFF", "card": "#FAFAFA", "text": "#000000"}}
saved = c.put("/api/settings/theme", json=custom).json["theme"]
assert saved["colors"]["accent"] == "#ABCDEF" and c.get("/api/settings/theme").json["theme"] == saved
for bad in ({"preset": "nope"}, {"preset": "custom"}, {"preset": "custom", "colors": {**custom["colors"], "bg": "red"}},
            {"preset": "custom", "colors": {**custom["colors"], "bg": "#12345"}}, {"preset": "custom", "colors": {k: v for k, v in custom["colors"].items() if k != "text"}},
            "forest", None, {"preset": "custom", "colors": {**custom["colors"], "text": "#000000;background:url(x)"}}):
    assert c.put("/api/settings/theme", json=bad).status_code == 400, bad
assert c.get("/api/settings/theme").json["theme"] == saved                      # rejected requests changed nothing
# animation setting travels with the theme
assert c.put("/api/settings/theme", json={"preset": "forest", "motion": "reduced"}).json == {"theme": {"preset": "forest", "motion": "reduced"}}
assert c.get("/api/settings/theme").json["theme"]["motion"] == "reduced"
assert c.put("/api/settings/theme", json={**custom, "motion": "off"}).json["theme"]["motion"] == "off"
assert c.put("/api/settings/theme", json={"preset": "campus"}).json == {"theme": {"preset": "campus"}}      # no motion = follow the device
for bad in ({"preset": "forest", "motion": "wild"}, {"preset": "forest", "motion": 5}, {"motion": "off"}):
    assert c.put("/api/settings/theme", json=bad).status_code == 400, bad
o = app.test_client()
o.post("/register", data={"name": "O", "email": "o@x.com", "password": "password2"})
assert o.get("/api/settings/theme").json == {"theme": None}                     # separate per account
print("theme settings + animation setting tests passed")
