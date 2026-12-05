from flask import Blueprint, request, jsonify
from models import db, Course, Transaction
from routes.auth import login_required, current_user_id
from routes.files import delete_course_files

courses_bp = Blueprint("courses", __name__, url_prefix="/api/courses")


def own_course(course_id):
    return Course.query.filter_by(id=course_id, user_id=current_user_id()).first()


def apply_fields(course, data):
    if "name" in data:
        course.name = str(data["name"]).strip()[:120]
    for field in ("code", "instructor"):
        if field in data:
            setattr(course, field, str(data[field]).strip()[:120])
    if "color" in data:
        course.color = str(data["color"])[:7]
    if "target_grade" in data:
        course.target_grade = float(data["target_grade"]) if data["target_grade"] not in ("", None) else None


@courses_bp.get("")
@login_required
def list_courses():
    courses = Course.query.filter_by(user_id=current_user_id()).order_by(Course.name).all()
    return jsonify([c.to_dict() for c in courses])


@courses_bp.post("")
@login_required
def create_course():
    data = request.get_json(silent=True) or {}
    if not str(data.get("name", "")).strip():
        return jsonify(error="Give the course a name."), 400
    course = Course(user_id=current_user_id(), name="")
    try:
        apply_fields(course, data)
    except ValueError:
        return jsonify(error="Target grade must be a number."), 400
    db.session.add(course)
    db.session.commit()
    return jsonify(course.to_dict()), 201


@courses_bp.patch("/<int:course_id>")
@login_required
def update_course(course_id):
    course = own_course(course_id)
    if not course:
        return jsonify(error="Course not found."), 404
    try:
        apply_fields(course, request.get_json(silent=True) or {})
    except ValueError:
        return jsonify(error="Target grade must be a number."), 400
    db.session.commit()
    return jsonify(course.to_dict())


@courses_bp.delete("/<int:course_id>")
@login_required
def delete_course(course_id):
    course = own_course(course_id)
    if not course:
        return jsonify(error="Course not found."), 404
    delete_course_files(course)
    Transaction.query.filter_by(course_id=course.id).update({"course_id": None})
    db.session.delete(course)
    db.session.commit()
    return "", 204
