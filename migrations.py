"""Safe database changes for an app that already has users.

db.create_all() only creates NEW tables; it never changes a table that already exists. When you need a new
column (or to fill in data), add a numbered migration below. On start-up the app:
  1. makes a backup (if the database already has users),
  2. runs every migration newer than the version stored in the database,
  3. records the new version.
A brand-new database is created at the latest version, so no migrations run for it.

To add one, append to MIGRATIONS and raise LATEST_VERSION:

    @migration(2, "add a nickname to users")
    def add_nickname(conn):
        add_column(conn, "user", "nickname VARCHAR(40) DEFAULT ''")

Also add the same column to the model in models.py. Migrations must be safe to run twice.
"""
import os

from sqlalchemy import inspect, text

from models import db, SchemaInfo

MIGRATIONS = []          # (version, description, function(conn))
LATEST_VERSION = 1       # version 1 = the schema as it is today


def migration(version, description):
    def register(fn):
        MIGRATIONS.append((version, description, fn))
        return fn
    return register


def add_column(conn, table, column_ddl):
    """ALTER TABLE ... ADD COLUMN, skipped if the column is already there."""
    name = column_ddl.split()[0]
    existing = [row[1] for row in conn.execute(text(f'PRAGMA table_info("{table}")'))]
    if name not in existing:
        conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN {column_ddl}'))


def run_migrations(app, latest=None):
    """Creates missing tables and applies pending migrations. Returns the list of versions applied."""
    latest = LATEST_VERSION if latest is None else latest
    applied = []
    with app.app_context():
        had_users = "user" in inspect(db.engine).get_table_names()
        db.create_all()
        row = db.session.get(SchemaInfo, 1)
        if row is None:
            row = SchemaInfo(id=1, version=latest if not had_users else 1 if latest >= 1 else 0)
            db.session.add(row)
            db.session.commit()
        pending = sorted((m for m in MIGRATIONS if row.version < m[0] <= latest), key=lambda m: m[0])
        if not pending:
            return applied
        from backup import db_file, make_backup
        if had_users and db_file(app) and os.path.exists(db_file(app)):
            make_backup(app)                                # a safety copy before anything changes
        for version, description, fn in pending:
            with db.engine.begin() as conn:                 # one transaction per migration
                fn(conn)
            row.version = version
            db.session.commit()
            applied.append(version)
    return applied
