import os
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, session, abort, send_file, current_app
from sqlalchemy import func
from models import db, User, Invite, Feedback, AssistantLog
from app_info import APP_VERSION
from invites import new_invite
from backup import make_backup, db_file

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = db.session.get(User, session.get("user_id")) if session.get("user_id") else None
        if not user or user.email not in current_app.config["ADMIN_EMAILS"]:
            abort(404)                                      # don't even reveal that the page exists
        return view(*args, **kwargs)
    return wrapped


@admin_bp.get("")
@admin_required
def dashboard():
    path = db_file(current_app)
    unknown = (db.session.query(AssistantLog.text, func.count(AssistantLog.id).label("n"))
               .filter(AssistantLog.intent.is_(None)).group_by(AssistantLog.text)
               .order_by(func.count(AssistantLog.id).desc()).limit(30).all())
    return render_template(
        "admin.html", users=User.query.count(), max_users=current_app.config["MAX_USERS"], version=APP_VERSION,
        invites=Invite.query.order_by(Invite.id.desc()).all(),
        feedback=Feedback.query.order_by(Feedback.handled, Feedback.id.desc()).limit(60).all(),
        unknown=unknown, unhelpful=AssistantLog.query.filter_by(helpful=False).count(),
        db_mb=round(os.path.getsize(path) / 1048576, 2) if path and os.path.exists(path) else None,
        user_names={u.id: u.name for u in User.query.all()})


@admin_bp.post("/invites")
@admin_required
def create_invite():
    try:
        uses = int(request.form.get("max_uses", "1"))
    except ValueError:
        uses = 1
    new_invite(request.form.get("note", ""), uses)
    return redirect(url_for("admin.dashboard"))


@admin_bp.post("/invites/<int:invite_id>/toggle")
@admin_required
def toggle_invite(invite_id):
    invite = db.session.get(Invite, invite_id) or abort(404)
    invite.active = not invite.active
    db.session.commit()
    return redirect(url_for("admin.dashboard"))


@admin_bp.post("/feedback/<int:item_id>/handled")
@admin_required
def feedback_handled(item_id):
    item = db.session.get(Feedback, item_id) or abort(404)
    item.handled = not item.handled
    db.session.commit()
    return redirect(url_for("admin.dashboard") + "#feedback")


@admin_bp.get("/backup.zip")
@admin_required
def download_backup():
    try:
        path = make_backup(current_app)
    except RuntimeError as e:
        abort(400, str(e))
    return send_file(path, as_attachment=True, download_name=os.path.basename(path), mimetype="application/zip")
