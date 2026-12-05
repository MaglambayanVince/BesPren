from datetime import date, datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    courses = db.relationship("Course", backref="user", cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(30), default="")
    instructor = db.Column(db.String(120), default="")
    target_grade = db.Column(db.Float, nullable=True)
    color = db.Column(db.String(7), default="#2F4B8A")
    tasks = db.relationship("Task", backref="course", cascade="all, delete-orphan")
    categories = db.relationship("GradeCategory", backref="course", cascade="all, delete-orphan")
    notes = db.relationship("Note", backref="course", cascade="all, delete-orphan")
    attachments = db.relationship("Attachment", backref="course", cascade="all, delete-orphan")
    cards = db.relationship("Flashcard", backref="course", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id, "name": self.name, "code": self.code,
            "instructor": self.instructor, "target_grade": self.target_grade,
            "color": self.color,
        }


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    due_date = db.Column(db.Date, nullable=True)
    priority = db.Column(db.String(10), default="normal")  # low | normal | high
    status = db.Column(db.String(10), default="todo")      # todo | done
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id, "course_id": self.course_id, "title": self.title,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "priority": self.priority, "status": self.status,
        }


class GradeCategory(db.Model):
    """A part of the grading system, e.g. Quizzes 20%, Final Exam 30%."""
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    weight = db.Column(db.Float, nullable=False, default=0)
    items = db.relationship("GradeItem", backref="category", cascade="all, delete-orphan",
                            order_by="GradeItem.id")


class GradeItem(db.Model):
    """One scored item inside a category, e.g. Quiz 1: 18/20."""
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey("grade_category.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    score = db.Column(db.Float, nullable=False)
    max_score = db.Column(db.Float, nullable=False, default=100)


class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False, default="Untitled note")
    topic = db.Column(db.String(120), default="")
    content = db.Column(db.Text, default="")
    tags = db.Column(db.String(400), default="")  # comma-separated, lowercase
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def tag_list(self):
        return [t for t in (self.tags or "").split(",") if t]

    def to_dict(self):
        return {
            "id": self.id, "course_id": self.course_id, "title": self.title,
            "topic": self.topic or "", "content": self.content or "",
            "tags": self.tag_list(), "updated_at": self.updated_at.isoformat() + "Z",
        }


class Attachment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    filename = db.Column(db.String(255), nullable=False)      # name shown to the user
    stored_name = db.Column(db.String(80), nullable=False)    # random name on disk
    size = db.Column(db.Integer, default=0)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        ext = self.filename.rsplit(".", 1)[-1].lower() if "." in self.filename else ""
        return {"id": self.id, "filename": self.filename, "size": self.size,
                "uploaded_at": self.uploaded_at.isoformat() + "Z", "ext": ext}


class Flashcard(db.Model):
    """A review card scheduled with the SM-2 spaced-repetition algorithm."""
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    note_id = db.Column(db.Integer, nullable=True)       # note it was made from (a hint only)
    front = db.Column(db.Text, nullable=False)
    back = db.Column(db.Text, nullable=False)
    ease = db.Column(db.Float, default=2.5)
    interval = db.Column(db.Integer, default=0)          # days until next review
    repetitions = db.Column(db.Integer, default=0)       # successful reviews in a row
    due_date = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class BudgetCategory(db.Model):
    """A spending category such as Food, with an optional budget per month or per week."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name = db.Column(db.String(60), nullable=False)
    budget_cents = db.Column(db.Integer, default=0)
    period = db.Column(db.String(5), default="month")  # month | week


class Transaction(db.Model):
    """Money in or out. Amounts are whole centavos so totals never drift."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    kind = db.Column(db.String(7), nullable=False)       # income | expense
    amount_cents = db.Column(db.Integer, nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("budget_category.id"), nullable=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=True)
    date = db.Column(db.Date, nullable=False, default=date.today)
    note = db.Column(db.String(200), default="")
    recurring_id = db.Column(db.Integer, nullable=True)  # set when made by a recurring rule
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SavingsGoal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    target_cents = db.Column(db.Integer, nullable=False)
    saved_cents = db.Column(db.Integer, default=0)


class RecurringIncome(db.Model):
    """e.g. a weekly allowance. Due occurrences are turned into income transactions automatically."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    amount_cents = db.Column(db.Integer, nullable=False)
    frequency = db.Column(db.String(7), nullable=False)  # weekly | monthly
    next_date = db.Column(db.Date, nullable=False)
    anchor_day = db.Column(db.Integer, default=1)        # day of month for monthly rules


class AssistantExample(db.Model):
    """A phrase the user taught the assistant ("this means X")."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    text = db.Column(db.String(300), nullable=False)
    intent = db.Column(db.String(30), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class AssistantLog(db.Model):
    """What was asked and how the assistant understood it. Used to see what to teach it next."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    text = db.Column(db.String(300), nullable=False)
    intent = db.Column(db.String(30))
    confidence = db.Column(db.Float)
    helpful = db.Column(db.Boolean, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class UserSetting(db.Model):
    """Per-account preferences. Right now: the color theme, stored as JSON text."""
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), primary_key=True)
    theme = db.Column(db.Text, nullable=True)


class Invite(db.Model):
    """A code that lets someone register while testing is invite-only."""
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    max_uses = db.Column(db.Integer, nullable=False, default=1)
    uses = db.Column(db.Integer, nullable=False, default=0)
    active = db.Column(db.Boolean, nullable=False, default=True)
    note = db.Column(db.String(80), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Feedback(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    kind = db.Column(db.String(10), nullable=False)       # bug | idea | other
    message = db.Column(db.Text, nullable=False)
    page = db.Column(db.String(100), default="")
    version = db.Column(db.String(30), default="")
    handled = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SchemaInfo(db.Model):
    """One row: which database migrations have already been applied (see migrations.py)."""
    id = db.Column(db.Integer, primary_key=True)
    version = db.Column(db.Integer, nullable=False)


def parse_date(value):
    if not value:
        return None
    return date.fromisoformat(value)
