"""Starts BesPren on port 5099 with a throwaway database, for tests/smoke_frontend.js."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app
db = os.path.join(tempfile.gettempdir(), "studyhub_smoke.db")
if os.path.exists(db): os.remove(db)
create_app({"SQLALCHEMY_DATABASE_URI": "sqlite:///" + db.replace("\\", "/")}).run(port=5099, debug=False)
