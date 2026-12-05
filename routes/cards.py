import re
from datetime import date, timedelta
from flask import Blueprint, request, jsonify
from models import db, Course, Note, Flashcard
from routes.auth import login_required, current_user_id

cards_bp = Blueprint("cards", __name__, url_prefix="/api")
RATINGS = {"again": 1, "hard": 3, "good": 4, "easy": 5}


def own_course(course_id):
    return Course.query.filter_by(id=course_id, user_id=current_user_id()).first()


def own_card(card_id):
    return (Flashcard.query.join(Course)
            .filter(Flashcard.id == card_id, Course.user_id == current_user_id()).first())


def own_note(note_id):
    return (Note.query.join(Course)
            .filter(Note.id == note_id, Course.user_id == current_user_id()).first())


def next_state(ease, interval, reps, rating):
    """SM-2: returns (ease, interval_days, repetitions) after answering with the rating."""
    q = RATINGS[rating]
    if q < 3:                                   # "Again": relearn, due again today
        return max(1.3, ease - 0.2), 0, 0
    ease = max(1.3, ease + 0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    if reps == 0:
        interval = 4 if rating == "easy" else 1
    elif reps == 1:
        interval = 6
    else:
        factor = ease * (1.3 if rating == "easy" else 1)
        interval = max(interval + 1, round(interval * factor))
    return ease, interval, reps + 1


def interval_label(days):
    if days <= 0:
        return "today"
    if days == 1:
        return "1 day"
    if days < 30:
        return f"{days} days"
    if days < 365:
        return f"{round(days / 30)} mo"
    return f"{days / 365:.1f} yr"


def card_dict(card):
    previews = {r: interval_label(next_state(card.ease, card.interval, card.repetitions, r)[1]) for r in RATINGS}
    return {"id": card.id, "course_id": card.course_id, "front": card.front, "back": card.back,
            "due_date": card.due_date.isoformat(), "interval": card.interval,
            "repetitions": card.repetitions, "is_due": card.due_date <= date.today(),
            "previews": previews}


def parse_cards(text):
    """Finds 'Q: ... / A: ...' blocks and 'term :: definition' lines outside code fences."""
    found, lines, i, in_code = [], str(text or "").splitlines(), 0, False
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("```"):
            in_code = not in_code
            i += 1
            continue
        if in_code:
            i += 1
            continue
        q = re.match(r"^Q:\s*(.+)$", line, re.I)
        if q:
            front, i = q.group(1).strip(), i + 1
            if i < len(lines) and re.match(r"^A:\s*", lines[i].strip(), re.I):
                back = [re.sub(r"^A:\s*", "", lines[i].strip(), flags=re.I)]
                i += 1
                while i < len(lines) and lines[i].strip() and not re.match(r"^Q:\s", lines[i].strip(), re.I):
                    back.append(lines[i].strip())
                    i += 1
                if front and any(back):
                    found.append((front, "\n".join(back).strip()))
            continue
        pair = re.match(r"^(.+?)\s+::\s+(.+)$", line)
        if pair:
            found.append((pair.group(1).strip(), pair.group(2).strip()))
        i += 1
    return found[:100]


def clean(value):
    return str(value or "").strip()[:5000]


@cards_bp.get("/courses/<int:course_id>/cards")
@login_required
def list_cards(course_id):
    if not own_course(course_id):
        return jsonify(error="Course not found."), 404
    cards = Flashcard.query.filter_by(course_id=course_id).order_by(Flashcard.due_date, Flashcard.id).all()
    items = [card_dict(c) for c in cards]
    return jsonify(cards=items, summary={"total": len(items), "due": sum(1 for c in items if c["is_due"])})


@cards_bp.get("/courses/<int:course_id>/cards/due")
@login_required
def due_cards(course_id):
    if not own_course(course_id):
        return jsonify(error="Course not found."), 404
    cards = (Flashcard.query.filter(Flashcard.course_id == course_id, Flashcard.due_date <= date.today())
             .order_by(Flashcard.due_date, Flashcard.id).limit(50).all())
    return jsonify([card_dict(c) for c in cards])


@cards_bp.post("/courses/<int:course_id>/cards")
@login_required
def create_card(course_id):
    if not own_course(course_id):
        return jsonify(error="Course not found."), 404
    data = request.get_json(silent=True) or {}
    front, back = clean(data.get("front")), clean(data.get("back"))
    if not front or not back:
        return jsonify(error="A card needs both a front (question) and a back (answer)."), 400
    card = Flashcard(course_id=course_id, front=front, back=back)
    db.session.add(card)
    db.session.commit()
    return jsonify(card_dict(card)), 201


@cards_bp.patch("/cards/<int:card_id>")
@login_required
def update_card(card_id):
    card = own_card(card_id)
    if not card:
        return jsonify(error="Card not found."), 404
    data = request.get_json(silent=True) or {}
    front = clean(data.get("front", card.front))
    back = clean(data.get("back", card.back))
    if not front or not back:
        return jsonify(error="A card needs both a front and a back."), 400
    card.front, card.back = front, back
    db.session.commit()
    return jsonify(card_dict(card))


@cards_bp.delete("/cards/<int:card_id>")
@login_required
def delete_card(card_id):
    card = own_card(card_id)
    if not card:
        return jsonify(error="Card not found."), 404
    db.session.delete(card)
    db.session.commit()
    return "", 204


@cards_bp.post("/cards/<int:card_id>/review")
@login_required
def review_card(card_id):
    card = own_card(card_id)
    if not card:
        return jsonify(error="Card not found."), 404
    rating = (request.get_json(silent=True) or {}).get("rating")
    if rating not in RATINGS:
        return jsonify(error="Rating must be again, hard, good, or easy."), 400
    card.ease, card.interval, card.repetitions = next_state(card.ease, card.interval, card.repetitions, rating)
    card.due_date = date.today() + timedelta(days=card.interval)
    db.session.commit()
    return jsonify(card_dict(card))


@cards_bp.post("/notes/<int:note_id>/cards")
@login_required
def cards_from_note(note_id):
    note = own_note(note_id)
    if not note:
        return jsonify(error="Note not found."), 404
    existing = {c.front.strip().lower() for c in Flashcard.query.filter_by(course_id=note.course_id)}
    created = skipped = 0
    for front, back in parse_cards(note.content):
        key = front[:5000].strip().lower()
        if key in existing:
            skipped += 1
            continue
        db.session.add(Flashcard(course_id=note.course_id, note_id=note.id, front=front[:5000], back=back[:5000]))
        existing.add(key)
        created += 1
    db.session.commit()
    return jsonify(created=created, skipped=skipped)
