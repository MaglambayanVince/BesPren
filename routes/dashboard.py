from datetime import date, timedelta
from flask import Blueprint, jsonify
from sqlalchemy import func
from models import db, Course, Task, Flashcard, BudgetCategory
from routes.auth import login_required, current_user_id
from routes.grades import build_report
from routes.budget import build_summary

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api")


@dashboard_bp.get("/dashboard")
@login_required
def dashboard():
    uid, today = current_user_id(), date.today()
    courses = Course.query.filter_by(user_id=uid).order_by(Course.name).all()
    label = {c.id: {"course": c.name, "code": c.code, "color": c.color} for c in courses}

    # tasks: everything overdue, plus what is due in the next 7 days
    due = (Task.query.join(Course)
           .filter(Course.user_id == uid, Task.status == "todo", Task.due_date.isnot(None),
                   Task.due_date <= today + timedelta(days=7))
           .order_by(Task.due_date, Task.id).limit(40).all())
    tasks = [{**t.to_dict(), **label[t.course_id]} for t in due]

    # flashcards due per course
    due_counts = dict(db.session.query(Flashcard.course_id, func.count(Flashcard.id)).join(Course)
                      .filter(Course.user_id == uid, Flashcard.due_date <= today)
                      .group_by(Flashcard.course_id).all())
    total_counts = dict(db.session.query(Flashcard.course_id, func.count(Flashcard.id)).join(Course)
                        .filter(Course.user_id == uid).group_by(Flashcard.course_id).all())
    card_rows = [{"course_id": c.id, **label[c.id], "due": due_counts.get(c.id, 0), "total": total_counts.get(c.id, 0)}
                 for c in courses if total_counts.get(c.id)]

    # grades for courses that have grading categories
    grades = []
    for c in courses:
        report = build_report(c)
        if report["categories"]:
            s = report["summary"]
            grades.append({"course_id": c.id, **label[c.id], "current": s["current"], "target": s["target"],
                           "needed": s["needed"], "remaining_weight": s["remaining_weight"],
                           "ungraded": s["ungraded"]})

    # budget: this month
    month = build_summary(uid, "month", today)
    alerts = [{"name": r["name"], "percent": r["percent"], "over": r["percent"] > 100}
              for r in month["categories"] if r["percent"] is not None and r["percent"] >= 80]
    budget = {"income": month["income"], "spent": month["spent"], "balance": month["balance"],
              "left_per_day": month["budget_left_per_day"], "alerts": alerts,
              "has_activity": bool(month["transactions"] or month["categories"])}

    categories = [{"id": c.id, "name": c.name}
                  for c in BudgetCategory.query.filter_by(user_id=uid).order_by(BudgetCategory.name)]
    return jsonify(tasks=tasks, cards={"total_due": sum(r["due"] for r in card_rows), "courses": card_rows},
                   grades=grades, budget=budget, categories=categories)
