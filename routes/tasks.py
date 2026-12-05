from flask import Blueprint, request, jsonify
from models import db, Course, Task, parse_date
from routes.auth import login_required, current_user_id

tasks_bp = Blueprint("tasks", __name__, url_prefix="/api/tasks")
PRIORITIES = {"low", "normal", "high"}
STATUSES = {"todo", "done"}


def own_task(task_id):
    return (Task.query.join(Course)
            .filter(Task.id == task_id, Course.user_id == current_user_id()).first())


def own_course(course_id):
    return Course.query.filter_by(id=course_id, user_id=current_user_id()).first()


@tasks_bp.get("")
@login_required
def list_tasks():
    query = Task.query.join(Course).filter(Course.user_id == current_user_id())
    if request.args.get("course_id", type=int):
        query = query.filter(Task.course_id == request.args.get("course_id", type=int))
    tasks = query.order_by(Task.due_date.is_(None), Task.due_date, Task.id).all()
    return jsonify([t.to_dict() for t in tasks])


@tasks_bp.post("")
@login_required
def create_task():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    if not title:
        return jsonify(error="Write what needs to be done."), 400
    if not own_course(data.get("course_id")):
        return jsonify(error="Pick a course for this task."), 400
    try:
        due = parse_date(data.get("due_date"))
    except ValueError:
        return jsonify(error="Use the date format YYYY-MM-DD."), 400
    priority = data.get("priority", "normal")
    task = Task(course_id=data["course_id"], title=title[:200], due_date=due,
                priority=priority if priority in PRIORITIES else "normal")
    db.session.add(task)
    db.session.commit()
    return jsonify(task.to_dict()), 201


@tasks_bp.patch("/<int:task_id>")
@login_required
def update_task(task_id):
    task = own_task(task_id)
    if not task:
        return jsonify(error="Task not found."), 404
    data = request.get_json(silent=True) or {}
    if "title" in data and str(data["title"]).strip():
        task.title = str(data["title"]).strip()[:200]
    if "status" in data and data["status"] in STATUSES:
        task.status = data["status"]
    if "priority" in data and data["priority"] in PRIORITIES:
        task.priority = data["priority"]
    if "due_date" in data:
        try:
            task.due_date = parse_date(data["due_date"])
        except ValueError:
            return jsonify(error="Use the date format YYYY-MM-DD."), 400
    if "course_id" in data and own_course(data["course_id"]):
        task.course_id = data["course_id"]
    db.session.commit()
    return jsonify(task.to_dict())


@tasks_bp.delete("/<int:task_id>")
@login_required
def delete_task(task_id):
    task = own_task(task_id)
    if not task:
        return jsonify(error="Task not found."), 404
    db.session.delete(task)
    db.session.commit()
    return "", 204
