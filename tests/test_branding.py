"""The app name must come from app_info.py everywhere a user can see it.  Run:  python tests/test_branding.py"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app
from app_info import APP_NAME

assert APP_NAME == "BesPren"
app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
c = app.test_client()
for path in ("/login", "/register"):
    html = c.get(path).get_data(as_text=True)
    assert "BesPren" in html and "StudyHub" not in html, path
c.post("/register", data={"name": "B", "email": "b@x.com", "password": "password1"})
home = c.get("/").get_data(as_text=True)
assert "<title>BesPren</title>" in home and 'class="brand">BesPren<' in home and ">Ask BesPren<" in home and "BesPren assistant" in home
assert "StudyHub" not in home
help_text = c.post("/api/assistant/chat", json={"text": "help"}).json["reply"]
assert "BesPren" in help_text and "StudyHub" not in help_text
print("branding tests passed")
