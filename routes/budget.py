import calendar
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from flask import Blueprint, request, jsonify
from models import db, Course, BudgetCategory, Transaction, SavingsGoal, RecurringIncome, parse_date
from routes.auth import login_required, current_user_id

budget_bp = Blueprint("budget", __name__, url_prefix="/api/budget")
MAX_CENTS = 10 ** 10  # PHP 100 million: a sanity limit, not a real one


# ---------- helpers ----------
def to_cents(value):
    """Exact pesos -> centavos (no floating-point drift). Raises ValueError on bad input."""
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError("amount")
    if not amount.is_finite():
        raise ValueError("amount")
    cents = int((amount * 100).to_integral_value(ROUND_HALF_UP))
    if abs(cents) > MAX_CENTS:
        raise ValueError("amount")
    return cents


def pesos(cents):
    return round(cents / 100, 2)


def period_range(period, anchor):
    if period == "week":
        start = anchor - timedelta(days=anchor.weekday())
        return start, start + timedelta(days=6)
    start = anchor.replace(day=1)
    return start, anchor.replace(day=calendar.monthrange(anchor.year, anchor.month)[1])


def scaled_budget(cat, view, anchor):
    """A category's budget expressed for the period being viewed."""
    days = calendar.monthrange(anchor.year, anchor.month)[1]
    if cat.period == view:
        return cat.budget_cents
    if view == "month":
        return round(cat.budget_cents * days / 7)
    return round(cat.budget_cents * 7 / days)


def add_month(day, anchor_day):
    year, month = (day.year + (day.month == 12), day.month % 12 + 1)
    return date(year, month, min(anchor_day, calendar.monthrange(year, month)[1]))


def apply_recurring(user_id):
    """Turn every due recurring-income occurrence into a real income transaction."""
    today, changed = date.today(), False
    for rule in RecurringIncome.query.filter_by(user_id=user_id):
        made = 0
        while rule.next_date <= today and made < 60:
            db.session.add(Transaction(user_id=user_id, kind="income", amount_cents=rule.amount_cents,
                                       date=rule.next_date, note=rule.name, recurring_id=rule.id))
            rule.next_date = (rule.next_date + timedelta(days=7) if rule.frequency == "weekly"
                              else add_month(rule.next_date, rule.anchor_day))
            made, changed = made + 1, True
    if changed:
        db.session.commit()


def own_category(category_id):
    return BudgetCategory.query.filter_by(id=category_id, user_id=current_user_id()).first()


def own_course(course_id):
    return Course.query.filter_by(id=course_id, user_id=current_user_id()).first()


def category_dict(cat):
    return {"id": cat.id, "name": cat.name, "budget": pesos(cat.budget_cents), "period": cat.period}


def read_budget(data):
    raw = data.get("budget")
    cents = 0 if raw in (None, "") else to_cents(raw)
    if cents < 0:
        raise ValueError("budget")
    period = data.get("period", "month")
    if period not in ("month", "week"):
        raise ValueError("period")
    return cents, period


# ---------- categories ----------
@budget_bp.get("/categories")
@login_required
def list_categories():
    cats = BudgetCategory.query.filter_by(user_id=current_user_id()).order_by(BudgetCategory.name).all()
    return jsonify([category_dict(c) for c in cats])


@budget_bp.post("/categories")
@login_required
def create_category():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()[:60]
    if not name:
        return jsonify(error="Name the category, for example Food."), 400
    if BudgetCategory.query.filter(BudgetCategory.user_id == current_user_id(),
                                   db.func.lower(BudgetCategory.name) == name.lower()).first():
        return jsonify(error="You already have a category with that name."), 400
    try:
        cents, period = read_budget(data)
    except ValueError:
        return jsonify(error="Budget must be a positive amount, per month or per week."), 400
    cat = BudgetCategory(user_id=current_user_id(), name=name, budget_cents=cents, period=period)
    db.session.add(cat)
    db.session.commit()
    return jsonify(category_dict(cat)), 201


@budget_bp.patch("/categories/<int:category_id>")
@login_required
def update_category(category_id):
    cat = own_category(category_id)
    if not cat:
        return jsonify(error="Category not found."), 404
    data = request.get_json(silent=True) or {}
    if str(data.get("name", "")).strip():
        cat.name = str(data["name"]).strip()[:60]
    if "budget" in data or "period" in data:
        try:
            cat.budget_cents, cat.period = read_budget({"budget": data.get("budget", pesos(cat.budget_cents)),
                                                        "period": data.get("period", cat.period)})
        except ValueError:
            return jsonify(error="Budget must be a positive amount, per month or per week."), 400
    db.session.commit()
    return jsonify(category_dict(cat))


@budget_bp.delete("/categories/<int:category_id>")
@login_required
def delete_category(category_id):
    cat = own_category(category_id)
    if not cat:
        return jsonify(error="Category not found."), 404
    Transaction.query.filter_by(category_id=cat.id).update({"category_id": None})
    db.session.delete(cat)
    db.session.commit()
    return "", 204


# ---------- transactions ----------
@budget_bp.post("/transactions")
@login_required
def create_transaction():
    data = request.get_json(silent=True) or {}
    kind = data.get("kind")
    if kind not in ("income", "expense"):
        return jsonify(error="Choose income or expense."), 400
    try:
        cents = to_cents(data.get("amount"))
        when = parse_date(data.get("date")) or date.today()
    except ValueError:
        return jsonify(error="Enter a valid amount and a date like 2026-11-10."), 400
    if cents <= 0:
        return jsonify(error="The amount must be more than zero."), 400
    category_id = course_id = None
    if kind == "expense":
        if data.get("category_id") not in (None, ""):
            if not own_category(data["category_id"]):
                return jsonify(error="Category not found."), 400
            category_id = int(data["category_id"])
        if data.get("course_id") not in (None, ""):
            if not own_course(data["course_id"]):
                return jsonify(error="Course not found."), 400
            course_id = int(data["course_id"])
    tx = Transaction(user_id=current_user_id(), kind=kind, amount_cents=cents, category_id=category_id,
                     course_id=course_id, date=when, note=str(data.get("note", "")).strip()[:200])
    db.session.add(tx)
    db.session.commit()
    return jsonify(id=tx.id), 201


@budget_bp.delete("/transactions/<int:tx_id>")
@login_required
def delete_transaction(tx_id):
    tx = Transaction.query.filter_by(id=tx_id, user_id=current_user_id()).first()
    if not tx:
        return jsonify(error="Transaction not found."), 404
    db.session.delete(tx)
    db.session.commit()
    return "", 204


# ---------- summary for a month or a week ----------
def build_summary(uid, period, anchor):
    apply_recurring(uid)
    start, end = period_range(period, anchor)

    txs = (Transaction.query.filter(Transaction.user_id == uid, Transaction.date >= start, Transaction.date <= end)
           .order_by(Transaction.date.desc(), Transaction.id.desc()).all())
    cats = BudgetCategory.query.filter_by(user_id=uid).order_by(BudgetCategory.name).all()
    cat_names = {c.id: c.name for c in cats}
    course_names = {c.id: c.name for c in Course.query.filter_by(user_id=uid)}

    income = sum(t.amount_cents for t in txs if t.kind == "income")
    expenses = [t for t in txs if t.kind == "expense"]
    spent = sum(t.amount_cents for t in expenses)
    by_cat, by_course = {}, {}
    for t in expenses:
        by_cat[t.category_id] = by_cat.get(t.category_id, 0) + t.amount_cents
        if t.course_id:
            by_course[t.course_id] = by_course.get(t.course_id, 0) + t.amount_cents

    rows, total_budget, budgeted_spent = [], 0, 0
    for c in cats:
        budget, used = scaled_budget(c, period, anchor), by_cat.get(c.id, 0)
        if c.budget_cents > 0:
            total_budget += budget
            budgeted_spent += used
        rows.append({**category_dict(c), "period_budget": pesos(budget), "spent": pesos(used),
                     "remaining": pesos(budget - used) if budget else None,
                     "percent": round(used / budget * 100, 1) if budget else None})

    left_per_day = None
    today = date.today()
    if total_budget > 0 and start <= today <= end:
        left_per_day = pesos(max(0, total_budget - budgeted_spent) / ((end - today).days + 1))

    return dict(
        range={"start": start.isoformat(), "end": end.isoformat(), "period": period},
        income=pesos(income), spent=pesos(spent), balance=pesos(income - spent),
        budget_left_per_day=left_per_day, categories=rows,
        uncategorized=pesos(by_cat.get(None, 0)),
        by_course=[{"course_id": cid, "name": course_names.get(cid, "Course"), "spent": pesos(v)}
                   for cid, v in sorted(by_course.items(), key=lambda kv: -kv[1])],
        transactions=[{"id": t.id, "kind": t.kind, "amount": pesos(t.amount_cents), "date": t.date.isoformat(),
                       "note": t.note, "category": cat_names.get(t.category_id),
                       "course": course_names.get(t.course_id), "recurring": t.recurring_id is not None}
                      for t in txs[:300]])


@budget_bp.get("/summary")
@login_required
def summary():
    period = request.args.get("period", "month")
    if period not in ("month", "week"):
        return jsonify(error="Period must be month or week."), 400
    try:
        anchor = parse_date(request.args.get("anchor")) or date.today()
    except ValueError:
        return jsonify(error="Use the date format YYYY-MM-DD."), 400
    return jsonify(build_summary(current_user_id(), period, anchor))


# ---------- savings goals ----------
def goal_dict(g):
    return {"id": g.id, "name": g.name, "target": pesos(g.target_cents), "saved": pesos(g.saved_cents)}


@budget_bp.get("/goals")
@login_required
def list_goals():
    goals = SavingsGoal.query.filter_by(user_id=current_user_id()).order_by(SavingsGoal.id).all()
    return jsonify([goal_dict(g) for g in goals])


@budget_bp.post("/goals")
@login_required
def create_goal():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()[:80]
    try:
        target = to_cents(data.get("target"))
    except ValueError:
        target = 0
    if not name or target <= 0:
        return jsonify(error="Give the goal a name and a target amount above zero."), 400
    goal = SavingsGoal(user_id=current_user_id(), name=name, target_cents=target)
    db.session.add(goal)
    db.session.commit()
    return jsonify(goal_dict(goal)), 201


@budget_bp.post("/goals/<int:goal_id>/deposit")
@login_required
def deposit_goal(goal_id):
    goal = SavingsGoal.query.filter_by(id=goal_id, user_id=current_user_id()).first()
    if not goal:
        return jsonify(error="Goal not found."), 404
    try:
        delta = to_cents((request.get_json(silent=True) or {}).get("amount"))
    except ValueError:
        return jsonify(error="Enter an amount."), 400
    if delta == 0:
        return jsonify(error="Enter an amount above zero."), 400
    goal.saved_cents = max(0, goal.saved_cents + delta)   # negative amounts withdraw, never below zero
    db.session.commit()
    return jsonify(goal_dict(goal))


@budget_bp.delete("/goals/<int:goal_id>")
@login_required
def delete_goal(goal_id):
    goal = SavingsGoal.query.filter_by(id=goal_id, user_id=current_user_id()).first()
    if not goal:
        return jsonify(error="Goal not found."), 404
    db.session.delete(goal)
    db.session.commit()
    return "", 204


# ---------- recurring income ----------
def recurring_dict(r):
    return {"id": r.id, "name": r.name, "amount": pesos(r.amount_cents),
            "frequency": r.frequency, "next_date": r.next_date.isoformat()}


@budget_bp.get("/recurring")
@login_required
def list_recurring():
    apply_recurring(current_user_id())
    rules = RecurringIncome.query.filter_by(user_id=current_user_id()).order_by(RecurringIncome.id).all()
    return jsonify([recurring_dict(r) for r in rules])


@budget_bp.post("/recurring")
@login_required
def create_recurring():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()[:80]
    frequency = data.get("frequency")
    try:
        cents = to_cents(data.get("amount"))
        start = parse_date(data.get("start_date")) or date.today()
    except ValueError:
        return jsonify(error="Enter a valid amount and start date."), 400
    if not name or cents <= 0 or frequency not in ("weekly", "monthly"):
        return jsonify(error="Give it a name, an amount above zero, and weekly or monthly."), 400
    rule = RecurringIncome(user_id=current_user_id(), name=name, amount_cents=cents,
                           frequency=frequency, next_date=start, anchor_day=start.day)
    db.session.add(rule)
    db.session.commit()
    return jsonify(recurring_dict(rule)), 201


@budget_bp.delete("/recurring/<int:rule_id>")
@login_required
def delete_recurring(rule_id):
    rule = RecurringIncome.query.filter_by(id=rule_id, user_id=current_user_id()).first()
    if not rule:
        return jsonify(error="Recurring income not found."), 404
    db.session.delete(rule)
    db.session.commit()
    return "", 204
