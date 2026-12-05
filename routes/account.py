import json
from datetime import datetime
from flask import Blueprint, request, jsonify, session, Response, current_app
from models import (db, User, Course, Task, GradeCategory, Note, Flashcard, Attachment, BudgetCategory, Transaction,
                    SavingsGoal, RecurringIncome, AssistantExample, AssistantLog, Feedback, UserSetting)
from app_info import APP_NAME, APP_VERSION
from routes.auth import login_required, current_user_id
from routes.files import delete_course_files, upload_dir
from routes.settings import load_theme
from security import limiter, password_problem

account_bp = Blueprint("account", __name__, url_prefix="/api/account")


def me():
    return db.session.get(User, current_user_id())


@account_bp.post("/password")
@login_required
def change_password():
    user, data = me(), request.get_json(silent=True) or {}
    if not limiter.allow(f"pw:{user.id}", 8, 600):
        return jsonify(error="Too many attempts. Wait a few minutes."), 429
    if not user.check_password(str(data.get("current", ""))):
        return jsonify(error="Your current password isn't right."), 400
    new = str(data.get("new", ""))
    problem = password_problem(new, user.email, user.name, strict=current_app.config["PRODUCTION"])
    if problem:
        return jsonify(error=problem), 400
    user.set_password(new)
    db.session.commit()
    return jsonify(ok=True)


@account_bp.get("/export")
@login_required
def export_data():
    user = me()
    uid = user.id
    courses = Course.query.filter_by(user_id=uid).order_by(Course.id).all()
    names = {c.id: c.name for c in courses}
    cat_names = {c.id: c.name for c in BudgetCategory.query.filter_by(user_id=uid)}
    data = {
        "app": APP_NAME, "version": APP_VERSION, "exported_at": datetime.utcnow().isoformat() + "Z",
        "account": {"name": user.name, "email": user.email},
        "courses": [{
            **c.to_dict(),
            "tasks": [t.to_dict() for t in c.tasks],
            "grading": [{"name": g.name, "weight": g.weight,
                         "items": [{"name": i.name, "score": i.score, "max_score": i.max_score} for i in g.items]}
                        for g in GradeCategory.query.filter_by(course_id=c.id)],
            "notes": [n.to_dict() for n in Note.query.filter_by(course_id=c.id)],
            "flashcards": [{"front": f.front, "back": f.back, "due": f.due_date.isoformat(), "interval_days": f.interval}
                           for f in Flashcard.query.filter_by(course_id=c.id)],
            "files": [a.filename for a in Attachment.query.filter_by(course_id=c.id)],
        } for c in courses],
        "budget": {
            "categories": [{"name": c.name, "budget": c.budget_cents / 100, "period": c.period}
                           for c in BudgetCategory.query.filter_by(user_id=uid)],
            "transactions": [{"date": t.date.isoformat(), "kind": t.kind, "amount": t.amount_cents / 100, "note": t.note,
                              "category": cat_names.get(t.category_id), "course": names.get(t.course_id)}
                             for t in Transaction.query.filter_by(user_id=uid).order_by(Transaction.date)],
            "goals": [{"name": g.name, "target": g.target_cents / 100, "saved": g.saved_cents / 100}
                      for g in SavingsGoal.query.filter_by(user_id=uid)],
            "recurring_income": [{"name": r.name, "amount": r.amount_cents / 100, "frequency": r.frequency,
                                  "next_date": r.next_date.isoformat()} for r in RecurringIncome.query.filter_by(user_id=uid)],
        },
        "assistant_taught_phrases": [{"text": x.text, "meaning": x.intent} for x in AssistantExample.query.filter_by(user_id=uid)],
        "settings": {"theme": load_theme(uid)},
        "note": "Uploaded files are not inside this export. Only their names are listed. Download them from each course.",
    }
    return Response(json.dumps(data, indent=2, ensure_ascii=False), mimetype="application/json",
                    headers={"Content-Disposition": 'attachment; filename="bespren-export.json"', "Cache-Control": "no-store"})


@account_bp.delete("")
@login_required
def delete_account():
    user, data = me(), request.get_json(silent=True) or {}
    if not limiter.allow(f"del:{user.id}", 5, 600):
        return jsonify(error="Too many attempts. Wait a few minutes."), 429
    if not user.check_password(str(data.get("password", ""))):
        return jsonify(error="That password isn't right, so nothing was deleted."), 400
    uid = user.id
    courses = Course.query.filter_by(user_id=uid).all()
    for course in courses:
        delete_course_files(course)                          # uploaded files on disk
    for model in (Transaction, BudgetCategory, SavingsGoal, RecurringIncome, AssistantExample, AssistantLog, Feedback):
        model.query.filter_by(user_id=uid).delete()
    UserSetting.query.filter_by(user_id=uid).delete()
    for course in courses:
        db.session.delete(course)                            # tasks, grades, notes, cards, files rows go with it
    db.session.delete(user)
    db.session.commit()
    try:
        import os
        os.rmdir(upload_dir(uid))
    except OSError:
        pass
    session.clear()
    return "", 204
