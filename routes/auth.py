import re
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify, current_app
from models import db, User, Invite
from security import limiter, client_ip, password_problem

auth_bp = Blueprint("auth", __name__)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return jsonify(error="Sign in to continue."), 401
        return view(*args, **kwargs)
    return wrapped


def current_user_id():
    return session["user_id"]


def start_session(user):
    session.clear()                         # a fresh session at every sign-in
    session["user_id"] = user.id
    session.permanent = True                # stays signed in for 30 days


def register_page(error=None, status=200, form=None):
    cfg = current_app.config
    return render_template("register.html", error=error, form=form or {}, invite_required=cfg["INVITE_REQUIRED"],
                           consent_required=cfg["REQUIRE_CONSENT"], max_users=cfg["MAX_USERS"]), status


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return register_page()
    cfg = current_app.config
    if not limiter.allow(f"register:{client_ip()}", 15, 3600):
        return register_page("Too many sign-up attempts from this connection. Try again in an hour.", 429)
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    code = request.form.get("invite", "").strip().upper()
    form = {"name": name, "email": email, "invite": code}
    if not name or len(name) > 80 or not EMAIL_RE.match(email) or len(email) > 120:
        return register_page("Enter your name and a valid email address.", 400, form)
    problem = password_problem(password, email, name, strict=cfg["PRODUCTION"])
    if problem:
        return register_page(problem, 400, form)
    if cfg["REQUIRE_CONSENT"] and request.form.get("accept") != "on":
        return register_page("Please tick the box to accept the privacy notice.", 400, form)
    if cfg["MAX_USERS"] and User.query.count() >= cfg["MAX_USERS"]:
        return register_page(f"Sorry, the test is full right now ({cfg['MAX_USERS']} testers). Ask the organizer for a spot.", 403, form)
    invite = None
    if cfg["INVITE_REQUIRED"]:
        invite = Invite.query.filter_by(code=code).first() if code else None
        if not invite or not invite.active or invite.uses >= invite.max_uses:
            return register_page("That invite code isn't valid, or it has already been used up.", 403, form)
    if User.query.filter_by(email=email).first():
        return register_page("That email already has an account. Sign in instead.", 400, form)
    user = User(name=name, email=email)
    user.set_password(password)
    db.session.add(user)
    if invite:
        invite.uses += 1
    db.session.commit()
    start_session(user)
    return redirect(url_for("index"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")
    email = request.form.get("email", "").strip().lower()
    ip_key, user_key = f"login-ip:{client_ip()}", f"login:{client_ip()}:{email}"
    if limiter.blocked(user_key, 8, 600) or limiter.blocked(ip_key, 40, 600):
        return render_template("login.html", error="Too many failed attempts. Wait 10 minutes and try again."), 429
    user = User.query.filter_by(email=email).first()
    if user and user.check_password(request.form.get("password", "")):
        limiter.clear(user_key)
        start_session(user)
        return redirect(url_for("index"))
    limiter.add(user_key, 600)
    limiter.add(ip_key, 600)
    return render_template("login.html", error="Email or password is incorrect."), 401


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
