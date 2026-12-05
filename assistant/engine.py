"""The BesPren assistant: understand the message, look the answer up in the user's own data, reply.
Everything runs locally in plain Python. Anything that changes data is returned as a 'confirm' action
that the browser only performs after the user clicks Confirm."""
import difflib
import re
from datetime import date, timedelta

from app_info import APP_NAME
from models import db, User, Course, Task, Note, Flashcard, BudgetCategory, Transaction, AssistantExample, AssistantLog
from routes.grades import build_report
from routes.budget import build_summary
from assistant.classifier import Model
from assistant.entities import parse, nice, When
from assistant.training import EXAMPLES, LABELS

THRESHOLD = 0.30            # below this the assistant says it is not sure
MARGIN = 0.03               # ...and so does a near-tie between two intents
TEACHABLE = list(LABELS)
_base = None


def base_model():
    global _base
    if _base is None:
        _base = Model([(i, parse(t).masked, 1.0) for i, texts in EXAMPLES.items() for t in texts])
    return _base


def user_model(user_id, courses, cats):
    taught = AssistantExample.query.filter_by(user_id=user_id).all()
    if not taught:
        return base_model()
    rows = [(i, parse(t).masked, 1.0) for i, texts in EXAMPLES.items() for t in texts]
    rows += [(x.intent, parse(x.text, courses, cats).masked, 1.1) for x in taught]
    return Model(rows)


def confident(conf, ranked):
    margin = conf - (ranked[1][1] if len(ranked) > 1 else 0.0)
    return conf >= THRESHOLD and margin >= MARGIN


def peso(n):
    return f"₱{n:,.2f}"


def reply(text, items=None, actions=None, **extra):
    return {"reply": text, "items": items or [], "actions": actions or [], **extra}


def nav(label, page="study", course_id=None, view="tasks"):
    return {"type": "navigate", "label": label, "page": page, "course_id": course_id, "view": view}


def confirm(label, summary, method, url, body):
    return {"type": "confirm", "label": label, "summary": summary, "request": {"method": method, "url": url, "body": body}}


def clean_title(text, p, extra_triggers=""):
    """What is left of the message once the command words and the date/course/money are removed."""
    t = text
    for s, e, ph in sorted(p.spans, reverse=True):
        if ph in ("<date>", "<course>", "<money>"):
            t = t[:s] + " " + t[e:]
    t = re.sub(r"(?i)^\s*(please|pls|can you|could you|kindly)\b[\s,]*", "", t)
    t = re.sub(r"(?i)^\s*(add|create|make|new|put|log|record|mark|set|check off|remind me to|remind me|idagdag|magdagdag(?: ka)?|lagyan(?: mo)?|gawa(?: ng)?|i-mark mo na|i finished|i have finished|finished|done with|complete|i need to|i spent|spent|paid for|paid|bought|gumastos ako ng|nagbayad ako ng)\b[\s,]*", "", t)
    t = re.sub(r"(?i)^\s*(an?|the|ng|ang|na|to|task|todo|to-do|assignment|reminder|gawain|expense|income|called|named|sa|for|on|as)\b[\s:,-]*", "", t)
    t = re.sub(r"(?i)^\s*(an?|the|ng|ang|na|to|task|todo|to-do|assignment|reminder|gawain|called|named|for|on)\b[\s:,-]*", "", t)
    if extra_triggers:
        t = re.sub(extra_triggers, " ", t, flags=re.I)
    t = re.sub(r"(?i)\b(urgent|important|high priority|asap|mahalaga|importante)\b", " ", t)
    t = re.sub(r"(?i)(\s+(due|by|on|for|in|sa|para sa|until|before|at|na))+\s*[.!?]*\s*$", "", t)
    t = re.sub(r"\s+", " ", t).strip(" .,!?:-")
    return t[:1].upper() + t[1:] if t else ""


class Ctx:
    def __init__(self, user, text, p, today, courses, cats, context):
        self.user, self.text, self.p, self.today = user, text, p, today
        self.courses, self.cats, self.context = courses, cats, context or {}


def open_tasks(uid, course_id=None):
    q = Task.query.join(Course).filter(Course.user_id == uid, Task.status == "todo")
    if course_id:
        q = q.filter(Task.course_id == course_id)
    return q.order_by(Task.due_date.is_(None), Task.due_date, Task.id).all()


def code_of(c, courses):
    course = next((x for x in courses if x.id == c.course_id), None)
    return (course.code or course.name) if course else ""


# ---------- handlers ----------
def h_due_tasks(c):
    p, today = c.p, c.today
    course = p.course
    tasks = [t for t in open_tasks(c.user.id, course.id if course else None) if t.due_date]
    if p.when:
        start, end, label = p.when.start, p.when.end, p.when.label
    else:
        start, end, label = today, today + timedelta(days=7), "in the next 7 days"
    overdue = [t for t in tasks if t.due_date < today] if start <= today <= end else []
    due = [t for t in tasks if start <= t.due_date <= end and t not in overdue]
    where = f" for {course.code or course.name}" if course else ""
    items = [{"text": f"{t.title} ({code_of(t, c.courses)}) was due {nice(t.due_date, today)}", "kind": "late"} for t in overdue]
    items += [{"text": f"{t.title} ({code_of(t, c.courses)}), {nice(t.due_date, today)}"} for t in due]
    if not items:
        return reply(f"Nothing is due {label}{where}.", actions=[nav("Open tasks", course_id=course.id if course else None)])
    head = f"You have {len(items)} task{'s' if len(items) != 1 else ''} to look at{where}"
    head += f" ({len(overdue)} overdue)." if overdue else f", due {label}."
    return reply(head, items, [nav("Open tasks", course_id=course.id if course else None)])


def h_add_task(c):
    p, today = c.p, c.today
    pending = c.context.get("pending") or {}
    title = pending.get("title") or clean_title(c.text, p)
    if not title:
        return reply("What should the task be called? For example: add task Lab 3 due Friday for CPE-301.")
    due = pending.get("due") or (p.when.start.isoformat() if p.when and p.when.single else None)
    high = pending.get("high") or p.high
    course = p.course or (next((x for x in c.courses if x.id == pending.get("course_id")), None))
    if not course and len(c.courses) == 1:
        course = c.courses[0]
    if not course:
        if not c.courses:
            return reply("Add a course first (use + Course at the top), then I can add tasks to it.")
        return reply(f"Which course is “{title}” for?", [{"text": x.code or x.name} for x in c.courses],
                     context_pending={"intent": "add_task", "title": title, "due": due, "high": high})
    when = f", due {nice(date.fromisoformat(due), today)}" if due else ", with no due date"
    return reply(f"I can add this to {course.code or course.name}: “{title}”{when}{' (high priority)' if high else ''}.",
                 actions=[confirm("Add task", f"Add “{title}”", "POST", "/api/tasks",
                                  {"title": title, "course_id": course.id, "due_date": due, "priority": "high" if high else "normal"})])


def h_complete_task(c):
    tasks = open_tasks(c.user.id, c.p.course.id if c.p.course else None)
    if not tasks:
        return reply("You have no open tasks, so there's nothing to mark done.")
    phrase = clean_title(c.text, c.p, r"\b(as done|as complete|as finished|done|complete|finished|tapos na|tapos|natapos ko na|natapos ko|na|yung|ang|ko)\b").lower()
    scored = sorted(((difflib.SequenceMatcher(None, phrase, t.title.lower()).ratio() + (0.4 if t.title.lower() in c.text.lower() else 0), t) for t in tasks), key=lambda x: -x[0])
    if phrase and scored[0][0] >= 0.55:
        t = scored[0][1]
        return reply(f"Mark “{t.title}” ({code_of(t, c.courses)}) as done?",
                     actions=[confirm("Mark done", f"Mark “{t.title}” done", "PATCH", f"/api/tasks/{t.id}", {"status": "done"})])
    return reply("I couldn't tell which task you finished. Your open tasks are:", [{"text": f"{t.title} ({code_of(t, c.courses)})"} for t in tasks[:6]])


def _graded_courses(c):
    out = []
    for course in c.courses:
        rep = build_report(course)
        if rep["categories"]:
            out.append((course, rep["summary"]))
    return out


def h_grade_status(c):
    graded = _graded_courses(c)
    if c.p.course:
        graded = [g for g in graded if g[0].id == c.p.course.id]
    if not graded:
        return reply("I don't see any grading categories yet. Add them in a course's Grades tab and I can tell you your standing.",
                     actions=[nav("Open grades", course_id=c.p.course.id if c.p.course else None, view="grades")] if c.p.course else [])
    items = []
    for course, s in graded:
        line = f"{course.code or course.name}: " + (f"{s['current']:g}% so far" if s["current"] is not None else "no scores yet")
        if s["target"] is not None:
            line += f" (target {s['target']:g})"
        items.append({"text": line, "action": nav("Open", course_id=course.id, view="grades")})
    return reply("Here is where you stand:", items, context_course=graded[0][0].id if len(graded) == 1 else None)


def h_grade_needed(c):
    p = c.p
    graded = _graded_courses(c)
    course = p.course or next((x for x in c.courses if x.id == c.context.get("course_id")), None)
    if not course and len(graded) == 1:
        course = graded[0][0]
    if not course:
        if not graded:
            return reply("Add grading categories in a course's Grades tab first, then I can work out what you need.")
        return reply("Which course? Say it like “what do I need in CPE-301 to get 90?”", [{"text": x[0].code or x[0].name} for x in graded])
    rep = build_report(course)
    s = rep["summary"]
    if not rep["categories"]:
        return reply(f"{course.code or course.name} has no grading categories yet. Add them in its Grades tab.", actions=[nav("Open grades", course_id=course.id, view="grades")])
    target = next((n for n in p.numbers if 50 <= n <= 100), None)
    target = target if target is not None else course.target_grade
    if target is None:
        return reply(f"What grade are you aiming for in {course.code or course.name}? Say “I want 90”, or set a target in its Grades tab.", context_course=course.id)
    earned = s["earned"] or 0.0
    remaining = s["remaining_weight"]
    name = course.code or course.name
    if not remaining:
        return reply(f"Every category in {name} already has scores, so your final result is {s['current']:g}%.", context_course=course.id)
    need = (target - earned) / remaining * 100
    where = ", ".join(s["ungraded"]) or "what's left"
    if need <= 0:
        msg = f"You've already secured {target:g} in {name}. Anything you score from here keeps you at or above it."
    elif need > 100:
        msg = f"To reach {target:g} in {name} you'd need {need:.1f}% on what's left ({where}), which is above 100%. That target is out of reach, so try a lower one."
    else:
        msg = f"To reach {target:g} in {name}, you need an average of {need:.1f}% on what's left ({where})."
    return reply(msg, actions=[nav("Open grades", course_id=course.id, view="grades")], context_course=course.id)


def _budget_period(c):
    label = c.p.when.label if c.p.when else ""
    return ("week", "this week") if "week" in label else ("month", "this month")


def h_budget_status(c):
    period, label = _budget_period(c)
    s = build_summary(c.user.id, period, c.today)
    if not s["transactions"] and not s["categories"]:
        return reply(f"Nothing recorded {label} yet. Log an expense and I'll keep track.", actions=[nav("Open budget", page="budget")])
    items = [{"text": f"Income {peso(s['income'])}"}, {"text": f"Spent {peso(s['spent'])}"}, {"text": f"Balance {peso(s['balance'])}"}]
    if s["budget_left_per_day"] is not None:
        items.append({"text": f"Budget left per day: {peso(s['budget_left_per_day'])}"})
    for r in s["categories"]:
        if r["percent"] is not None and r["percent"] >= 80:
            items.append({"text": f"{r['name']} is {'over budget' if r['percent'] > 100 else 'at ' + format(r['percent'], 'g') + '% of its budget'}", "kind": "late" if r["percent"] > 100 else ""})
    return reply(f"Here is your budget {label}:", items, [nav("Open budget", page="budget")])


def h_spent_on(c):
    cat = c.p.category
    if not cat:
        if c.p.cat_hit:
            return reply("I don't see a matching category in your budget. Your categories are: " + (", ".join(x.name for x in c.cats) or "none yet") + ".")
        return h_budget_status(c)
    period, label = _budget_period(c)
    s = build_summary(c.user.id, period, c.today)
    if c.p.when and c.p.when.label == "today":
        spent = sum(t["amount"] for t in s["transactions"] if t["kind"] == "expense" and t["category"] == cat.name and t["date"] == c.today.isoformat())
        return reply(f"You've spent {peso(spent)} on {cat.name} today.", actions=[nav("Open budget", page="budget")])
    row = next((r for r in s["categories"] if r["id"] == cat.id), None)
    msg = f"You've spent {peso(row['spent'])} on {cat.name} {label}."
    if row["period_budget"]:
        msg += f" That's {row['percent']:g}% of its {peso(row['period_budget'])} budget" + (f", with {peso(row['remaining'])} left." if row["remaining"] >= 0 else f", so you're {peso(-row['remaining'])} over.")
    return reply(msg, actions=[nav("Open budget", page="budget")])


def _money_request(c, kind):
    p = c.p
    pending = c.context.get("pending") or {}
    amount = p.money if p.money is not None else (p.numbers[0] if p.numbers else pending.get("amount"))
    if not amount or amount <= 0:
        return reply("How much was it? For example: “I spent 150 on food”." if kind == "expense" else "How much did you receive? For example: “I received 500 allowance”.",
                     context_pending={"intent": "log_" + kind})
    day = p.when.start if p.when and p.when.single else c.today
    note = clean_title(c.text, p, r"\b(my|ko|sa|ng)\b")
    cat = p.category if kind == "expense" else None
    if note.lower() in (cat.name.lower() if cat else "", "") or note.replace(".", "").replace(",", "").isdigit():
        note = ""
    body = {"kind": kind, "amount": amount, "date": day.isoformat(), "note": note[:200], "category_id": cat.id if cat else None}
    what = "an expense" if kind == "expense" else "income"
    msg = f"Log {what} of {peso(amount)}" + (f" for {cat.name}" if cat else "") + f" on {nice(day, c.today)}" + (f" (“{note}”)" if note else "") + "?"
    if kind == "expense" and not cat:
        msg += " I didn't match a category, so it will be uncategorized."
    return reply(msg, actions=[confirm("Log it", msg, "POST", "/api/budget/transactions", body)])


def h_log_expense(c): return _money_request(c, "expense")
def h_log_income(c): return _money_request(c, "income")


def h_cards_due(c):
    today = c.today
    rows = []
    for course in c.courses:
        if c.p.course and course.id != c.p.course.id:
            continue
        due = Flashcard.query.filter(Flashcard.course_id == course.id, Flashcard.due_date <= today).count()
        total = Flashcard.query.filter_by(course_id=course.id).count()
        if total:
            rows.append((course, due, total))
    if not rows:
        return reply("You have no flashcards yet. Add some in a course's Flashcards tab, or write Q:/A: lines in a note and use Make flashcards.")
    total_due = sum(r[1] for r in rows)
    if not total_due:
        return reply("No flashcards are due. You're all caught up.")
    items = [{"text": f"{course.code or course.name}: {due} due", "action": nav("Review", course_id=course.id, view="cards")} for course, due, _ in rows if due]
    return reply(f"You have {total_due} flashcard{'s' if total_due != 1 else ''} due today.", items)


def h_search_notes(c):
    stop = set("find search look up for my notes note about on in the of show me where are do i have any hanapin ang ko tungkol sa may ba ako ng mo ipakita hanap at to is".split())
    spans = [(s, e) for s, e, ph in c.p.spans if ph in ("<course>", "<date>")]
    low = c.text.lower()
    for s, e in sorted(spans, reverse=True):
        low = low[:s] + " " + low[e:]
    words = [w for w in re.findall(r"[a-z0-9ñ]+", low) if w not in stop and len(w) > 1]
    q = Note.query.join(Course).filter(Course.user_id == c.user.id)
    if c.p.course:
        q = q.filter(Note.course_id == c.p.course.id)
    notes = q.order_by(Note.updated_at.desc()).all()
    if words:
        scored = []
        for n in notes:
            hay = f"{n.title} {n.topic} {n.tags} {n.content}".lower()
            hits = sum(1 for w in words if w in hay)
            if hits:
                scored.append((hits + (2 if any(w in n.title.lower() for w in words) else 0), n))
        notes = [n for _, n in sorted(scored, key=lambda x: -x[0])]
    if not notes:
        return reply("I couldn't find a matching note." + (f" I searched for: {', '.join(words)}." if words else ""))
    names = {x.id: (x.code or x.name) for x in c.courses}
    items = [{"text": f"{n.title} ({names.get(n.course_id, '')})", "action": nav("Open", course_id=n.course_id, view="notes")} for n in notes[:6]]
    topic = f" about {' '.join(words)}" if words else ""
    return reply(f"I found {len(notes)} note{'s' if len(notes) != 1 else ''}{topic}:", items)


def h_study_plan(c):
    today = c.today
    plan, far = {}, 0
    for t in open_tasks(c.user.id):
        if not t.due_date:
            continue
        off = (t.due_date - today).days
        lead = 3 if t.priority == "high" else 2
        day = 0 if off < 0 else max(0, off - lead)
        if off > 6 + lead:
            far += 1
            continue
        plan.setdefault(min(day, 6), []).append(f"{t.title} ({code_of(t, c.courses)}), " + ("overdue" if off < 0 else f"due {nice(t.due_date, today)}"))
    cards = sum(Flashcard.query.join(Course).filter(Course.user_id == c.user.id, Flashcard.due_date <= today).count() for _ in [0])
    if cards:
        plan.setdefault(0, []).append(f"Review {cards} flashcard{'s' if cards != 1 else ''} (about {max(5, cards // 2)} minutes)")
    if not plan:
        return reply("Nothing urgent is coming up, so this is a good time to review notes or get ahead.")
    items = []
    for d in sorted(plan):
        items.append({"text": nice(today + timedelta(days=d), today).capitalize(), "kind": "heading"})
        items += [{"text": x} for x in plan[d]]
    graded = [g for g in _graded_courses(c) if g[1]["current"] is not None]
    if graded:
        low = min(graded, key=lambda g: g[1]["current"])
        items.append({"text": f"Tip: {low[0].code or low[0].name} is your lowest standing ({low[1]['current']:g}%), so it may deserve extra time.", "kind": "tip"})
    head = "Here is a plan that starts each task a couple of days before it's due:"
    return reply(head + (f" ({far} later task{'s' if far != 1 else ''} not shown.)" if far else ""), items)


def h_summary(c):
    today = c.today
    tasks = [t for t in open_tasks(c.user.id) if t.due_date]
    overdue = sum(t.due_date < today for t in tasks)
    now = sum(t.due_date == today for t in tasks)
    week = sum(today < t.due_date <= today + timedelta(days=7) for t in tasks)
    cards = Flashcard.query.join(Course).filter(Course.user_id == c.user.id, Flashcard.due_date <= today).count()
    items = [{"text": f"Tasks: {overdue} overdue, {now} due today, {week} more this week", "kind": "late" if overdue else ""},
             {"text": f"Flashcards: {cards} due"}]
    for course, s in _graded_courses(c):
        if s["current"] is not None:
            items.append({"text": f"{course.code or course.name}: {s['current']:g}%" + (f" (target {s['target']:g})" if s["target"] is not None else "")})
    m = build_summary(c.user.id, "month", today)
    if m["transactions"] or m["categories"]:
        items.append({"text": f"Budget this month: balance {peso(m['balance'])}" + (f", {peso(m['budget_left_per_day'])} left per day" if m["budget_left_per_day"] is not None else "")})
    return reply("Here is your day at a glance:", items, [nav("Open home", page="home")])


def h_help(c):
    return reply(f"I can answer questions about your own {APP_NAME} data. Try:", [
        {"text": "What's due this week? / Ano ang due bukas?"}, {"text": "Add task Lab 3 due Friday for CPE-301"},
        {"text": "Mark Lab 2 as done"}, {"text": "What's my grade in CPMICR30?"}, {"text": "What do I need on the final to get 90?"},
        {"text": "How much did I spend on food this month?"}, {"text": "I spent 150 on lunch"}, {"text": "Any flashcards due?"},
        {"text": "Find my notes about interrupts"}, {"text": "Plan my week"}, {"text": "Give me a summary"}])


def h_greeting(c):
    return reply(f"Hi {c.user.name.split()[0]}! Ask me about your deadlines, grades, budget, flashcards, or notes.")


def h_thanks(c):
    return reply("You're welcome! Ask me anything else about your studies.")


HANDLERS = {"due_tasks": h_due_tasks, "add_task": h_add_task, "complete_task": h_complete_task, "grade_status": h_grade_status,
            "grade_needed": h_grade_needed, "budget_status": h_budget_status, "spent_on": h_spent_on, "log_expense": h_log_expense,
            "log_income": h_log_income, "cards_due": h_cards_due, "search_notes": h_search_notes, "study_plan": h_study_plan,
            "summary": h_summary, "help": h_help, "greeting": h_greeting, "thanks": h_thanks}
FOLLOW_UP_OK = {"due_tasks", "grade_status", "grade_needed", "budget_status", "spent_on", "cards_due", "search_notes"}


def respond(user, text, context=None, today=None):
    today = today or date.today()
    context = context or {}
    courses = Course.query.filter_by(user_id=user.id).all()
    cats = BudgetCategory.query.filter_by(user_id=user.id).all()
    p = parse(text, courses, cats, today)
    intent, conf, ranked = user_model(user.id, courses, cats).classify(p.masked)

    pending = context.get("pending") or {}
    answering = False
    if pending and conf < 0.6:                       # a short answer to the assistant's last question
        if (pending["intent"] == "add_task" and p.course) or (pending["intent"] in ("log_expense", "log_income") and p.numbers):
            intent, conf, answering = pending["intent"], 1.0, True
            context = {**context, "pending": {**pending, **({"course_id": p.course.id} if p.course else {}), **({"amount": p.numbers[0]} if p.numbers else {})}}
    followed = False
    sure = confident(conf, ranked)
    if not answering and not sure and context.get("intent") in FOLLOW_UP_OK and (p.course or p.when or p.category):
        intent, conf, followed = context["intent"], 0.6, True      # "and for CPE-301?" or "what about tomorrow?"
        w = context.get("when")
        if not p.when and w:                                       # keep the earlier date range
            p.when = When(date.fromisoformat(w["start"]), date.fromisoformat(w["end"]), w["label"], w["single"], [])
        if not p.course and context.get("course_id"):
            p.course = next((x for x in courses if x.id == context["course_id"]), None)

    teach = [{"intent": k, "label": v} for k, v in LABELS.items()]
    if not (sure or answering or followed) or intent not in HANDLERS:
        guesses = [{"intent": i, "label": LABELS[i]} for i, _ in ranked[:3] if i in LABELS]
        out = reply("I'm not sure I understood that. Did you mean one of these?", chips=guesses, teach=teach, context={"intent": None})
    else:
        ctx = Ctx(user, text, p, today, courses, cats, context)
        out = HANDLERS[intent](ctx)
        out.setdefault("teach", teach)
        out["context"] = {"intent": intent, "course_id": out.pop("context_course", (p.course.id if p.course else (context.get("course_id") if answering else None))),
                          "pending": out.pop("context_pending", None),
                          "when": {"start": p.when.start.isoformat(), "end": p.when.end.isoformat(), "label": p.when.label, "single": p.when.single} if p.when else None}
    out["intent"], out["confidence"] = intent, round(conf, 2)
    log = AssistantLog(user_id=user.id, text=text[:300], intent=intent if (sure or answering or followed) else None, confidence=conf)
    db.session.add(log)
    db.session.commit()
    out["log_id"] = log.id
    old = AssistantLog.query.filter_by(user_id=user.id).order_by(AssistantLog.id.desc()).offset(500).all()
    for row in old:
        db.session.delete(row)
    if old:
        db.session.commit()
    return out
