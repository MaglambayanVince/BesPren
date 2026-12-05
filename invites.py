import secrets

from models import db, Invite

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # no 0/O/1/I/L, so codes are easy to read out loud


def new_invite(note="", max_uses=1):
    while True:
        code = "BES-" + "".join(secrets.choice(ALPHABET) for _ in range(4)) + "-" + "".join(secrets.choice(ALPHABET) for _ in range(4))
        if not Invite.query.filter_by(code=code).first():
            break
    invite = Invite(code=code, max_uses=max(1, min(int(max_uses), 500)), note=str(note).strip()[:80])
    db.session.add(invite)
    db.session.commit()
    return invite
