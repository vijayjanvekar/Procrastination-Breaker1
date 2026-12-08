import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


class Database:
    def __init__(self, conn, postgres):
        self.conn = conn
        self.postgres = postgres

    def run(self, sql, params=()):
        return self.conn.execute(
            sql.replace("?", "%s") if self.postgres else sql, params
        )

    def one(self, sql, params=()):
        row = self.run(sql, params).fetchone()
        return dict(row) if row is not None else None

    def all(self, sql, params=()):
        return [dict(row) for row in self.run(sql, params).fetchall()]

    def lock(self, uid):
        # Serialize changes to a user's timer and activity summary across clients.
        if self.postgres:
            self.one("SELECT id FROM users WHERE id=? FOR UPDATE", (uid,))
        else:
            self.run("BEGIN IMMEDIATE")


@contextmanager
def connect():
    url = os.getenv("DATABASE_URL", "").strip()
    pg = url.startswith(("postgres://", "postgresql://"))
    if pg:
        import psycopg
        from psycopg.rows import dict_row

        conn = psycopg.connect(url, row_factory=dict_row, connect_timeout=12)
    else:
        if url and not url.startswith("sqlite:///"):
            raise ValueError("DATABASE_URL must be a PostgreSQL or sqlite:/// URL")
        path = (
            Path(url.removeprefix("sqlite:///"))
            if url
            else ROOT / "productivity.sqlite3"
        )
        conn = sqlite3.connect(path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield Database(conn, pg)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize():
    with connect() as db:
        sql = (ROOT / "schema.sql").read_text(encoding="utf-8")
        identity = (
            "SERIAL PRIMARY KEY" if db.postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"
        )
        for query in sql.replace("AUTO_ID", identity).split(";"):
            if query.strip():
                db.run(query)


if __name__ == "__main__":
    initialize()
    print("Database initialized.")
