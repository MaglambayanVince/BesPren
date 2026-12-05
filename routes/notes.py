from flask import Blueprint, request, jsonify
from sqlalchemy import or_
from models import db, Course, Note
from routes.auth import login_required, current_user_id

notes_bp = Blueprint("notes", __name__, url_prefix="/api")


def own_course(course_id):
    return Course.query.filter_by(id=course_id, user_id=current_user_id()).first()


def own_note(note_id):
    return (Note.query.join(Course)
            .filter(Note.id == note_id, Course.user_id == current_user_id()).first())


def clean_tags(raw):
    if isinstance(raw, list):
        raw = ",".join(str(t) for t in raw)
    seen = []
    for part in str(raw or "").split(","):
        tag = part.strip().lower()[:30]
        if tag and tag not in seen:
            seen.append(tag)
    return ",".join(seen[:10])


@notes_bp.get("/courses/<int:course_id>/notes")
@login_required
def list_notes(course_id):
    if not own_course(course_id):
        return jsonify(error="Course not found."), 404
    query = Note.query.filter_by(course_id=course_id)
    q = request.args.get("q", "").strip()
    if q:
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        query = query.filter(or_(*[col.ilike(like, escape="\\")
                                   for col in (Note.title, Note.topic, Note.content, Note.tags)]))
    notes = query.order_by(Note.updated_at.desc(), Note.id.desc()).all()
    tag = request.args.get("tag", "").strip().lower()
    if tag:
        notes = [n for n in notes if tag in n.tag_list()]
    return jsonify([n.to_dict() for n in notes])


@notes_bp.post("/courses/<int:course_id>/notes")
@login_required
def create_note(course_id):
    if not own_course(course_id):
        return jsonify(error="Course not found."), 404
    data = request.get_json(silent=True) or {}
    note = Note(course_id=course_id,
                title=(str(data.get("title", "")).strip() or "Untitled note")[:200],
                topic=str(data.get("topic", "")).strip()[:120],
                content=str(data.get("content", ""))[:200000],
                tags=clean_tags(data.get("tags", "")))
    db.session.add(note)
    db.session.commit()
    return jsonify(note.to_dict()), 201


@notes_bp.patch("/notes/<int:note_id>")
@login_required
def update_note(note_id):
    note = own_note(note_id)
    if not note:
        return jsonify(error="Note not found."), 404
    data = request.get_json(silent=True) or {}
    if "title" in data:
        note.title = (str(data["title"]).strip() or "Untitled note")[:200]
    if "topic" in data:
        note.topic = str(data["topic"]).strip()[:120]
    if "content" in data:
        note.content = str(data["content"])[:200000]
    if "tags" in data:
        note.tags = clean_tags(data["tags"])
    db.session.commit()
    return jsonify(note.to_dict())


@notes_bp.delete("/notes/<int:note_id>")
@login_required
def delete_note(note_id):
    note = own_note(note_id)
    if not note:
        return jsonify(error="Note not found."), 404
    db.session.delete(note)
    db.session.commit()
    return "", 204
