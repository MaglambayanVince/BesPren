from flask import Blueprint, request, jsonify
from models import db, Course, GradeCategory, GradeItem
from routes.auth import login_required, current_user_id

grades_bp = Blueprint("grades", __name__, url_prefix="/api")


def own_course(course_id):
    return Course.query.filter_by(id=course_id, user_id=current_user_id()).first()


def own_category(category_id):
    return (GradeCategory.query.join(Course)
            .filter(GradeCategory.id == category_id, Course.user_id == current_user_id()).first())


def own_item(item_id):
    return (GradeItem.query.join(GradeCategory).join(Course)
            .filter(GradeItem.id == item_id, Course.user_id == current_user_id()).first())


def number(data, key, default=None):
    value = data.get(key, default)
    if value is None or value == "":
        raise ValueError(key)
    return float(value)


def category_percent(cat):
    total_max = sum(i.max_score for i in cat.items)
    if not cat.items or total_max <= 0:
        return None
    return sum(i.score for i in cat.items) / total_max * 100


def build_report(course):
    cats = GradeCategory.query.filter_by(course_id=course.id).order_by(GradeCategory.id).all()
    total_weight = sum(c.weight for c in cats)
    rows, graded = [], []
    for c in cats:
        pct = category_percent(c)
        rows.append({
            "id": c.id, "name": c.name, "weight": c.weight, "percent": pct,
            "items": [{"id": i.id, "name": i.name, "score": i.score, "max_score": i.max_score} for i in c.items],
        })
        if pct is not None:
            graded.append((c, pct))

    summary = {"total_weight": total_weight, "target": course.target_grade,
               "current": None, "earned": None, "remaining_weight": None,
               "needed": None, "ungraded": [c.name for c in cats if category_percent(c) is None]}
    if total_weight > 0 and graded:
        earned = sum(c.weight * pct for c, pct in graded) / total_weight   # points out of 100
        graded_share = sum(c.weight for c, _ in graded) / total_weight * 100
        summary["earned"] = round(earned, 2)
        summary["current"] = round(earned / graded_share * 100, 2)
        summary["remaining_weight"] = round(100 - graded_share, 2)
        if course.target_grade is not None and summary["remaining_weight"] > 0.01:
            summary["needed"] = round((course.target_grade - earned) / summary["remaining_weight"] * 100, 2)
    elif total_weight > 0:
        summary["remaining_weight"] = 100.0
        if course.target_grade is not None:
            summary["needed"] = round(course.target_grade, 2)
    return {"categories": rows, "summary": summary}


@grades_bp.get("/courses/<int:course_id>/grades")
@login_required
def get_grades(course_id):
    course = own_course(course_id)
    if not course:
        return jsonify(error="Course not found."), 404
    return jsonify(build_report(course))


@grades_bp.post("/courses/<int:course_id>/categories")
@login_required
def add_category(course_id):
    if not own_course(course_id):
        return jsonify(error="Course not found."), 404
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    if not name:
        return jsonify(error="Name the category, for example Quizzes."), 400
    try:
        weight = number(data, "weight")
    except (ValueError, TypeError):
        return jsonify(error="Weight must be a number."), 400
    if not 0 <= weight <= 100:
        return jsonify(error="Weight must be between 0 and 100."), 400
    cat = GradeCategory(course_id=course_id, name=name[:80], weight=weight)
    db.session.add(cat)
    db.session.commit()
    return jsonify(id=cat.id), 201


@grades_bp.patch("/categories/<int:category_id>")
@login_required
def update_category(category_id):
    cat = own_category(category_id)
    if not cat:
        return jsonify(error="Category not found."), 404
    data = request.get_json(silent=True) or {}
    if "name" in data and str(data["name"]).strip():
        cat.name = str(data["name"]).strip()[:80]
    if "weight" in data:
        try:
            weight = number(data, "weight")
        except (ValueError, TypeError):
            return jsonify(error="Weight must be a number."), 400
        if not 0 <= weight <= 100:
            return jsonify(error="Weight must be between 0 and 100."), 400
        cat.weight = weight
    db.session.commit()
    return jsonify(id=cat.id)


@grades_bp.delete("/categories/<int:category_id>")
@login_required
def delete_category(category_id):
    cat = own_category(category_id)
    if not cat:
        return jsonify(error="Category not found."), 404
    db.session.delete(cat)
    db.session.commit()
    return "", 204


@grades_bp.post("/categories/<int:category_id>/items")
@login_required
def add_item(category_id):
    if not own_category(category_id):
        return jsonify(error="Category not found."), 404
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    if not name:
        return jsonify(error="Name the item, for example Quiz 1."), 400
    try:
        score, max_score = number(data, "score"), number(data, "max_score", 100)
    except (ValueError, TypeError):
        return jsonify(error="Score and maximum must be numbers."), 400
    if score < 0 or max_score <= 0:
        return jsonify(error="Score cannot be negative, and the maximum must be above 0."), 400
    item = GradeItem(category_id=category_id, name=name[:120], score=score, max_score=max_score)
    db.session.add(item)
    db.session.commit()
    return jsonify(id=item.id), 201


@grades_bp.delete("/items/<int:item_id>")
@login_required
def delete_item(item_id):
    item = own_item(item_id)
    if not item:
        return jsonify(error="Item not found."), 404
    db.session.delete(item)
    db.session.commit()
    return "", 204
