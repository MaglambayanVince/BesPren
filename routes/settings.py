import json
import re
from flask import Blueprint, request, jsonify
from models import db, UserSetting
from routes.auth import login_required, current_user_id

settings_bp = Blueprint("settings", __name__, url_prefix="/api/settings")
MOTION_MODES = {"full", "reduced", "off"}
PRESET_IDS = {"campus", "notebook", "focus", "forest", "sunset", "berry", "contrast"}
COLOR_KEYS = ("primary", "accent", "mark", "bg", "card", "text")
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def clean_theme(data):
    """Accepts only a known preset or six valid #RRGGBB colors. Anything else is rejected."""
    if not isinstance(data, dict):
        return None
    motion = data.get("motion")
    if motion is not None and motion not in MOTION_MODES:
        return None
    theme, colors = None, data.get("colors")
    if data.get("preset") in PRESET_IDS:
        theme = {"preset": data["preset"]}
    elif data.get("preset") == "custom" and isinstance(colors, dict):
        if all(isinstance(colors.get(k), str) and HEX.match(colors[k]) for k in COLOR_KEYS):
            theme = {"preset": "custom", "colors": {k: colors[k].upper() for k in COLOR_KEYS}}
    if theme and motion:
        theme["motion"] = motion
    return theme


def load_theme(user_id):
    row = db.session.get(UserSetting, user_id)
    try:
        return clean_theme(json.loads(row.theme)) if row and row.theme else None
    except ValueError:
        return None


@settings_bp.get("/theme")
@login_required
def get_theme():
    return jsonify(theme=load_theme(current_user_id()))


@settings_bp.put("/theme")
@login_required
def put_theme():
    theme = clean_theme(request.get_json(silent=True))
    if not theme:
        return jsonify(error="That isn't a valid theme."), 400
    row = db.session.get(UserSetting, current_user_id()) or UserSetting(user_id=current_user_id())
    row.theme = json.dumps(theme)
    db.session.add(row)
    db.session.commit()
    return jsonify(theme=theme)
