"""
Saves a copy of the database to a private file, or puts one back. Run from the backend folder:

    python backup.py                   save the database in .env
    python backup.py restore FILE      put a backup into an empty database
    Add --ask-database to use another database, such as the live one.
    It asks for the address, which stays hidden as you paste it.

Files go to BreadboardBackups in your home folder. They hold everyone's names, emails,
expenses and password hashes, so never share them. Logins are left out: after a
restore, everyone logs in again.
"""
import argparse
import json
from datetime import date, datetime
from decimal import Decimal
from getpass import getpass
from pathlib import Path

from sqlalchemy import Date, DateTime, Numeric, func, insert, select, text

from config import BACKEND_DIR
from database import engine, make_engine
from models import Expense, Invite, User

# In this order, because expenses belong to users
TABLES = [User.__table__, Expense.__table__, Invite.__table__]


def database_version(conn) -> str:
    return conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def from_json(column_type, value):
    """Turns the text in a backup file back into an exact amount, a date or a time."""
    if value is None:
        return None
    if isinstance(column_type, Numeric):
        return Decimal(value)
    if isinstance(column_type, DateTime):
        return datetime.fromisoformat(value)
    if isinstance(column_type, Date):
        return date.fromisoformat(value)
    return value


def save(db, folder: Path) -> Path:
    folder = folder.resolve()
    if folder.is_relative_to(BACKEND_DIR.parent):
        raise SystemExit("Choose a folder outside the project, so a backup can't end up on GitHub.")

    # SERIALIZABLE: every table is read as it was at the same moment
    with db.connect().execution_options(isolation_level="SERIALIZABLE") as conn:
        data = {"version": database_version(conn), "tables": {
            t.name: [dict(row) for row in conn.execute(select(t).order_by(t.c.id)).mappings()]
            for t in TABLES
        }}
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / f"breadboard-{datetime.now():%Y-%m-%d-%H%M%S}.json"
    # str() keeps amounts exact and writes dates as YYYY-MM-DD
    with file.open("x", encoding="utf-8") as f:
        json.dump(data, f, default=str, ensure_ascii=False, indent=1)
    return file


def restore(db, file: Path):
    data = json.loads(file.read_text(encoding="utf-8"))

    with db.begin() as conn:  # all or nothing
        if database_version(conn) != data["version"]:
            raise SystemExit("This backup is from a different version of the app's database.")
        if any(conn.execute(select(func.count()).select_from(t)).scalar() for t in TABLES):
            raise SystemExit("This database already has data. Restore only into an empty one.")

        for t in TABLES:
            rows = [{name: from_json(t.c[name].type, value) for name, value in row.items()}
                    for row in data["tables"][t.name]]
            if not rows:
                continue
            conn.execute(insert(t), rows)
            if conn.dialect.name == "postgresql":
                # New rows must be numbered after the restored ones
                conn.execute(text(f"SELECT setval(pg_get_serial_sequence('\"{t.name}\"', 'id'), :last)"),
                             {"last": rows[-1]["id"]})
    return {t.name: len(data["tables"][t.name]) for t in TABLES}


def main():
    parser = argparse.ArgumentParser(description="Save or restore the Breadboard database.")
    parser.add_argument("action", nargs="?", choices=["save", "restore"], default="save")
    parser.add_argument("file", nargs="?", type=Path, help="the backup to restore")
    parser.add_argument("--folder", type=Path, default=Path.home() / "BreadboardBackups")
    parser.add_argument("--ask-database", action="store_true", help="use a database other than the one in .env")
    args = parser.parse_args()
    if args.action == "restore" and not args.file:
        parser.error("restore needs the backup file")

    db = make_engine(getpass("Database address (hidden): ").strip()) if args.ask_database else engine
    if args.action == "save":
        print(f"Saved to {save(db, args.folder)}")
        print("Keep this file private.")
    else:
        print(f"Restored: {restore(db, args.file)}")


if __name__ == "__main__":
    main()
