import os
import uuid
from flask import Blueprint, request, jsonify, current_app, send_from_directory
from werkzeug.utils import secure_filename
from models import db, Course, Attachment
from routes.auth import login_required, current_user_id

files_bp = Blueprint("files", __name__, url_prefix="/api")

ALLOWED = {"pdf", "png", "jpg", "jpeg", "gif", "webp", "txt", "md", "csv",
           "doc", "docx", "ppt", "pptx", "xls", "xlsx", "ino", "py", "c", "cpp", "h"}
# Types the browser may show directly. Everything else downloads. SVG and HTML are never allowed.
INLINE = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg",
          "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}


def upload_dir(user_id):
    return os.path.join(current_app.instance_path, "uploads", str(user_id))


def own_course(course_id):
    return Course.query.filter_by(id=course_id, user_id=current_user_id()).first()


def own_attachment(file_id):
    return (Attachment.query.join(Course)
            .filter(Attachment.id == file_id, Course.user_id == current_user_id()).first())


def remove_from_disk(user_id, attachment):
    try:
        os.remove(os.path.join(upload_dir(user_id), attachment.stored_name))
    except OSError:
        pass


def delete_course_files(course):
    """Called before a course is deleted so its uploaded files don't linger on disk."""
    for att in course.attachments:
        remove_from_disk(course.user_id, att)


@files_bp.get("/courses/<int:course_id>/files")
@login_required
def list_files(course_id):
    if not own_course(course_id):
        return jsonify(error="Course not found."), 404
    items = Attachment.query.filter_by(course_id=course_id).order_by(Attachment.uploaded_at.desc()).all()
    return jsonify([a.to_dict() for a in items])


@files_bp.post("/courses/<int:course_id>/files")
@login_required
def upload_file(course_id):
    if not own_course(course_id):
        return jsonify(error="Course not found."), 404
    upload = request.files.get("file")
    if not upload or not upload.filename:
        return jsonify(error="Choose a file to upload."), 400
    name = secure_filename(upload.filename) or "file"
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in ALLOWED:
        return jsonify(error="That file type isn't supported. Allowed: " + ", ".join(sorted(ALLOWED)) + "."), 400
    folder = upload_dir(current_user_id())
    os.makedirs(folder, exist_ok=True)
    stored = uuid.uuid4().hex + "." + ext
    path = os.path.join(folder, stored)
    upload.save(path)
    att = Attachment(course_id=course_id, filename=name[:255], stored_name=stored,
                     size=os.path.getsize(path))
    db.session.add(att)
    db.session.commit()
    return jsonify(att.to_dict()), 201


@files_bp.get("/files/<int:file_id>")
@login_required
def download_file(file_id):
    att = own_attachment(file_id)
    if not att:
        return jsonify(error="File not found."), 404
    ext = att.to_dict()["ext"]
    inline_type = INLINE.get(ext)
    response = send_from_directory(
        upload_dir(current_user_id()), att.stored_name,
        as_attachment=inline_type is None, download_name=att.filename,
        mimetype=inline_type or "application/octet-stream")
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@files_bp.delete("/files/<int:file_id>")
@login_required
def delete_file(file_id):
    att = own_attachment(file_id)
    if not att:
        return jsonify(error="File not found."), 404
    remove_from_disk(current_user_id(), att)
    db.session.delete(att)
    db.session.commit()
    return "", 204
