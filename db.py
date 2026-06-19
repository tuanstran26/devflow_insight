"""
db.py
Database access layer for DevFlow Insight.

Responsible for:
- Creating/initializing the SQLite database from schema.sql
- Providing simple insert helpers used by the collector
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "devflow.db"
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Return a SQLite connection with foreign keys / row factory configured."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    """Create tables if they don't exist yet."""
    conn = get_connection(db_path)
    with open(SCHEMA_PATH, "r") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


def upsert_commits(conn: sqlite3.Connection, commits: list[dict]) -> None:
    """Insert or replace a batch of commit records."""
    conn.executemany(
        """
        INSERT OR REPLACE INTO commits (sha, repo, author_login, author_name, date, message)
        VALUES (:sha, :repo, :author_login, :author_name, :date, :message)
        """,
        commits,
    )
    conn.commit()


def upsert_pull_requests(conn: sqlite3.Connection, prs: list[dict]) -> None:
    """Insert or replace a batch of pull request records."""
    conn.executemany(
        """
        INSERT OR REPLACE INTO pull_requests
            (id, repo, number, title, author_login, state, created_at,
             merged_at, closed_at, additions, deletions, changed_files)
        VALUES
            (:id, :repo, :number, :title, :author_login, :state, :created_at,
             :merged_at, :closed_at, :additions, :deletions, :changed_files)
        """,
        prs,
    )
    conn.commit()


def upsert_issues(conn: sqlite3.Connection, issues: list[dict]) -> None:
    """Insert or replace a batch of issue records (PRs excluded)."""
    conn.executemany(
        """
        INSERT OR REPLACE INTO issues
            (id, repo, number, title, author_login, state, created_at, closed_at)
        VALUES
            (:id, :repo, :number, :title, :author_login, :state, :created_at, :closed_at)
        """,
        issues,
    )
    conn.commit()


if __name__ == "__main__":
    init_db()
    print(f"Database initialized at {DB_PATH}")
