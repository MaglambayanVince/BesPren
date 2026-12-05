import os
from flask import Flask, render_template, session, redirect, url_for, jsonify
from config import build_config, load_dotenv
from models import db, User
from app_info import APP_NAME, APP_VERSION
from security import init_security
from migrations import run_migrations
from routes.auth import auth_bp
from routes.courses import courses_bp
from routes.tasks import tasks_bp
from routes.grades import grades_bp
from routes.notes import notes_bp
from routes.files import files_bp
from routes.cards import cards_bp
from routes.budget import budget_bp
from routes.dashboard import dashboard_bp
from routes.assistant import assistant_bp
from routes.settings import settings_bp, load_theme
from routes.account import account_bp
from routes.feedback import feedback_bp
from routes.admin import admin_bp
from routes.pages import pages_bp


def create_app(test_config=None):
    if test_config is None:                                   # real run: read the .env file if there is one
        load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
    app = Flask(__name__)
    app.config.update(build_config())
    if test_config:
        app.config.update(test_config)

    app.jinja_env.globals.update(APP_NAME=APP_NAME, APP_VERSION=APP_VERSION)
    db.init_app(app)
    init_security(app)
    for blueprint in (auth_bp, courses_bp, tasks_bp, grades_bp, notes_bp, files_bp, cards_bp, budget_bp,
                      dashboard_bp, assistant_bp, settings_bp, account_bp, feedback_bp, admin_bp, pages_bp):
        app.register_blueprint(blueprint)

    @app.url_defaults
    def version_static_files(endpoint, values):
        """/static/app.js becomes /static/app.js?v=<time it changed>, so browsers always get new versions."""
        if endpoint == "static" and "filename" in values and "v" not in values:
            try:
                values["v"] = int(os.path.getmtime(os.path.join(app.static_folder, values["filename"])))
            except OSError:
                pass

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(error="That file is larger than the 25 MB limit."), 413

    @app.route("/")
    def index():
        user = db.session.get(User, session.get("user_id")) if "user_id" in session else None
        if not user:
            session.clear()
            return redirect(url_for("auth.login"))
        return render_template("index.html", user=user, theme=load_theme(user.id),
                               is_admin=user.email in app.config["ADMIN_EMAILS"])

    run_migrations(app)
    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=not app.config["PRODUCTION"])
