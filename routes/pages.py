import json
import os
from flask import Blueprint, Response, current_app, jsonify, render_template, url_for
from sqlalchemy import text
from models import db
from app_info import APP_NAME, APP_VERSION

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/manifest.webmanifest")
def manifest():
    icon = lambda name, size, purpose="any": {"src": url_for("static", filename="icons/" + name), "sizes": size, "type": "image/png", "purpose": purpose}
    data = {
        "name": APP_NAME, "short_name": APP_NAME, "id": "/", "start_url": "/", "scope": "/", "display": "standalone",
        "description": "Deadlines, grades, notes, flashcards, and your budget in one place.",
        "background_color": "#EAF1F8", "theme_color": "#14213D", "lang": "en",
        "icons": [icon("icon-192.png", "192x192"), icon("icon-512.png", "512x512"), icon("maskable-512.png", "512x512", "maskable")],
    }
    return Response(json.dumps(data), mimetype="application/manifest+json", headers={"Cache-Control": "no-cache"})


def static_assets():
    """Every CSS/JS/image file, as the same versioned URLs the pages use, plus the newest change time."""
    root, urls, newest = current_app.static_folder, [], 0
    for folder, _, files in os.walk(root):
        for name in sorted(files):
            if name.endswith((".css", ".js", ".png", ".svg")):
                full = os.path.join(folder, name)
                urls.append(url_for("static", filename=os.path.relpath(full, root).replace(os.sep, "/")))
                newest = max(newest, int(os.path.getmtime(full)))
    return urls, newest


@pages_bp.get("/sw.js")
def service_worker():
    urls, newest = static_assets()
    body = render_template("sw.js", version=f"{APP_VERSION}-{newest}", assets=urls + ["/offline"])
    return Response(body, mimetype="application/javascript",
                    headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})


@pages_bp.get("/offline")
def offline():
    return render_template("offline.html")


@pages_bp.get("/privacy")
def privacy():
    return render_template("privacy.html", contact=current_app.config["CONTACT_EMAIL"])


@pages_bp.get("/healthz")
def healthz():
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        return jsonify(status="error"), 503
    return jsonify(status="ok", version=APP_VERSION)
