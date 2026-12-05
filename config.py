"""All settings come from environment variables (or a .env file), so the same code runs on your PC and on the host.
On your PC nothing needs to be set. On the host set BESPREN_ENV=production and the rest (see .env.example)."""
import os
from datetime import timedelta


def load_dotenv(path):
    """Reads KEY=VALUE lines from a .env file into the environment. Variables that are already set win."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def env_bool(name, default):
    value = os.environ.get(name)
    return default if value is None else value.strip().lower() in ("1", "true", "yes", "on")


def build_config():
    production = os.environ.get("BESPREN_ENV", "development").strip().lower() == "production"
    secret = os.environ.get("SECRET_KEY", "")
    if production:
        if len(secret) < 32 or secret.startswith("dev-"):
            raise RuntimeError(
                "SECRET_KEY must be a long random value (32+ characters) when BESPREN_ENV=production.\n"
                'Make one with:  python -c "import secrets; print(secrets.token_hex(32))"')
    else:
        secret = secret or "dev-only-change-me"
    return dict(
        PRODUCTION=production,
        SECRET_KEY=secret,
        SQLALCHEMY_DATABASE_URI=os.environ.get("BESPREN_DB", "sqlite:///studyhub.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=production,                  # cookies only travel over HTTPS on the live site
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
        MAX_CONTENT_LENGTH=25 * 1024 * 1024,               # 25 MB per upload
        SEND_FILE_MAX_AGE_DEFAULT=timedelta(days=365),     # safe: static URLs carry a version, see app.py
        INVITE_REQUIRED=env_bool("INVITE_REQUIRED", production),
        REQUIRE_CONSENT=env_bool("REQUIRE_CONSENT", production),
        MAX_USERS=int(os.environ.get("MAX_USERS", "30")),  # 0 = no limit
        ADMIN_EMAILS=frozenset(e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()),
        CONTACT_EMAIL=os.environ.get("CONTACT_EMAIL", ""),
        TRUST_PROXY=env_bool("TRUST_PROXY", False),        # set to 1 on hosts that forward the visitor's real IP
        ALLOWED_HOSTS=frozenset(h.strip().lower() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()),
    )
