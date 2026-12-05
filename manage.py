"""Admin commands.  Examples:
    python manage.py check                      is the setup ready for the internet?
    python manage.py invite-create --uses 5 --note "Alpha"
    python manage.py invite-list
    python manage.py invite-off BES-XXXX-XXXX
    python manage.py users                      who has registered
    python manage.py reset-password someone@example.com
    python manage.py backup                     zip of the database + uploaded files (kept in instance/backups)
"""
import argparse
import os
import secrets
import sys

from app import create_app
from app_info import APP_NAME, APP_VERSION
from backup import db_file, make_backup
from invites import new_invite
from models import db, User, Invite


def main():
    parser = argparse.ArgumentParser(description=f"{APP_NAME} admin commands")
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("invite-create"); c.add_argument("--uses", type=int, default=1); c.add_argument("--note", default="")
    sub.add_parser("invite-list")
    c = sub.add_parser("invite-off"); c.add_argument("code")
    sub.add_parser("users")
    c = sub.add_parser("reset-password"); c.add_argument("email")
    sub.add_parser("backup")
    sub.add_parser("check")
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        cfg = app.config
        if args.command == "invite-create":
            i = new_invite(args.note, args.uses)
            print(f"Invite code: {i.code}   (can be used {i.max_uses} time{'s' if i.max_uses != 1 else ''})")
        elif args.command == "invite-list":
            for i in Invite.query.order_by(Invite.id):
                print(f"{i.code}  used {i.uses}/{i.max_uses}  {'active' if i.active else 'OFF'}  {i.note}")
        elif args.command == "invite-off":
            i = Invite.query.filter_by(code=args.code.upper()).first()
            if not i:
                sys.exit("No such code.")
            i.active = False
            db.session.commit()
            print("Turned off.")
        elif args.command == "users":
            users = User.query.order_by(User.id).all()
            print(f"{len(users)} user(s)" + (f" of {cfg['MAX_USERS']} allowed" if cfg["MAX_USERS"] else ""))
            for u in users:
                print(f"  {u.id}: {u.name} <{u.email}>")
        elif args.command == "reset-password":
            u = User.query.filter_by(email=args.email.strip().lower()).first()
            if not u:
                sys.exit("No user with that email.")
            temp = secrets.token_urlsafe(9)
            u.set_password(temp)
            db.session.commit()
            print(f"Temporary password for {u.email}: {temp}\nTell them to change it from the account menu after signing in.")
        elif args.command == "backup":
            print("Backup written to", make_backup(app))
        elif args.command == "check":
            problems = []
            print(f"{APP_NAME} {APP_VERSION}")
            print("mode:            ", "production" if cfg["PRODUCTION"] else "development (not for the internet)")
            if not cfg["PRODUCTION"]:
                problems.append("BESPREN_ENV is not 'production'")
            print("secret key:      ", "set" if cfg["PRODUCTION"] else "default (fine on your own PC)")
            print("invite required: ", cfg["INVITE_REQUIRED"])
            print("consent box:     ", cfg["REQUIRE_CONSENT"])
            print("user limit:      ", cfg["MAX_USERS"] or "none")
            print("admin emails:    ", ", ".join(sorted(cfg["ADMIN_EMAILS"])) or "NONE")
            if cfg["PRODUCTION"] and not cfg["ADMIN_EMAILS"]:
                problems.append("ADMIN_EMAILS is empty, so nobody can open /admin")
            if cfg["PRODUCTION"] and not cfg["INVITE_REQUIRED"]:
                problems.append("INVITE_REQUIRED is off: anyone with the link can register")
            if cfg["PRODUCTION"] and not cfg["MAX_USERS"]:
                problems.append("MAX_USERS is 0 (no limit)")
            if cfg["PRODUCTION"] and not cfg["CONTACT_EMAIL"]:
                problems.append("CONTACT_EMAIL is empty, so the privacy notice has no contact")
            path = db_file(app)
            print("database:        ", path, "(exists)" if path and os.path.exists(path) else "(will be created)")
            print("users registered:", User.query.count())
            print("\n" + ("Ready." if not problems else "Fix these before inviting people:\n  - " + "\n  - ".join(problems)))


if __name__ == "__main__":
    main()
