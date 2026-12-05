"""Backups: one zip with a consistent copy of the database plus all uploaded files."""
import datetime
import os
import sqlite3
import tempfile
import zipfile

from sqlalchemy.engine.url import make_url


def db_file(app):
    """Path of the SQLite file, or None for in-memory / non-SQLite databases."""
    url = make_url(app.config["SQLALCHEMY_DATABASE_URI"])
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        return None
    return url.database if os.path.isabs(url.database) else os.path.join(app.instance_path, url.database)


def make_backup(app, directory=None, keep=10):
    source = db_file(app)
    if not source or not os.path.exists(source):
        raise RuntimeError("Backups need a database file. There isn't one yet.")
    directory = directory or os.path.join(app.instance_path, "backups")
    os.makedirs(directory, exist_ok=True)
    out = os.path.join(directory, "bespren-backup-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".zip")
    with tempfile.TemporaryDirectory() as tmp:
        snapshot = os.path.join(tmp, "bespren.db")
        src, dst = sqlite3.connect(source), sqlite3.connect(snapshot)
        src.backup(dst)                                     # safe even while the app is in use
        dst.close(); src.close()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(snapshot, "bespren.db")
            uploads = os.path.join(app.instance_path, "uploads")
            for folder, _, files in os.walk(uploads):
                for name in files:
                    full = os.path.join(folder, name)
                    z.write(full, os.path.relpath(full, app.instance_path))
    old = sorted(f for f in os.listdir(directory) if f.startswith("bespren-backup-") and f.endswith(".zip"))
    for name in old[:-keep]:
        os.remove(os.path.join(directory, name))
    return out
