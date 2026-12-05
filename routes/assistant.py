from flask import Blueprint, request, jsonify
from models import db, User, AssistantExample, AssistantLog
from routes.auth import login_required, current_user_id
from assistant.engine import respond, TEACHABLE

assistant_bp = Blueprint("assistant", __name__, url_prefix="/api/assistant")
MAX_TAUGHT = 300


@assistant_bp.post("/chat")
@login_required
def chat():
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()[:300]
    if not text:
        return jsonify(error="Type a message first."), 400
    context = data.get("context") if isinstance(data.get("context"), dict) else {}
    user = db.session.get(User, current_user_id())
    return jsonify(respond(user, text, context))


@assistant_bp.post("/teach")
@login_required
def teach():
    """'When I say this, I mean that.' Takes effect on the very next message."""
    data = request.get_json(silent=True) or {}
    text, intent = str(data.get("text", "")).strip()[:300], data.get("intent")
    if not text or intent not in TEACHABLE:
        return jsonify(error="Choose what that message meant."), 400
    uid = current_user_id()
    if not AssistantExample.query.filter_by(user_id=uid, text=text, intent=intent).first():
        if AssistantExample.query.filter_by(user_id=uid).count() >= MAX_TAUGHT:
            oldest = AssistantExample.query.filter_by(user_id=uid).order_by(AssistantExample.id).first()
            db.session.delete(oldest)
        db.session.add(AssistantExample(user_id=uid, text=text, intent=intent))
        db.session.commit()
    return jsonify(ok=True)


@assistant_bp.post("/feedback")
@login_required
def feedback():
    data = request.get_json(silent=True) or {}
    log = AssistantLog.query.filter_by(id=data.get("log_id"), user_id=current_user_id()).first()
    if not log or not isinstance(data.get("helpful"), bool):
        return jsonify(error="Nothing to rate."), 400
    log.helpful = data["helpful"]
    db.session.commit()
    return jsonify(ok=True)
