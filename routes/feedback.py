from flask import Blueprint, request, jsonify
from models import db, Feedback
from app_info import APP_VERSION
from routes.auth import login_required, current_user_id
from security import limiter

feedback_bp = Blueprint("feedback", __name__, url_prefix="/api/feedback")


@feedback_bp.post("")
@login_required
def send_feedback():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    kind = data.get("kind") if data.get("kind") in ("bug", "idea", "other") else "other"
    if len(message) < 3:
        return jsonify(error="Write a few words so we can understand."), 400
    if not limiter.allow(f"feedback:{current_user_id()}", 10, 3600):
        return jsonify(error="That's a lot of feedback in an hour. Thank you! Please try again later."), 429
    db.session.add(Feedback(user_id=current_user_id(), kind=kind, message=message[:1500],
                            page=str(data.get("page", ""))[:100], version=APP_VERSION))
    db.session.commit()
    return jsonify(ok=True), 201
