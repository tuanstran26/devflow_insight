-- DevFlow Insight database schema
-- SQLite (works locally and is easy to ship; can be swapped for PostgreSQL later)

CREATE TABLE IF NOT EXISTS commits (
    sha          TEXT PRIMARY KEY,
    repo         TEXT NOT NULL,
    author_login TEXT,
    author_name  TEXT,
    date         TEXT NOT NULL,   -- ISO 8601 timestamp
    message      TEXT
);

CREATE TABLE IF NOT EXISTS pull_requests (
    id            INTEGER PRIMARY KEY,
    repo          TEXT NOT NULL,
    number        INTEGER NOT NULL,
    title         TEXT,
    author_login  TEXT,
    state         TEXT,           -- open / closed
    created_at    TEXT,
    merged_at     TEXT,            -- NULL if never merged
    closed_at     TEXT,
    additions     INTEGER,
    deletions     INTEGER,
    changed_files INTEGER
);

CREATE TABLE IF NOT EXISTS issues (
    id           INTEGER PRIMARY KEY,
    repo         TEXT NOT NULL,
    number       INTEGER NOT NULL,
    title        TEXT,
    author_login TEXT,
    state        TEXT,
    created_at   TEXT,
    closed_at    TEXT
);

CREATE INDEX IF NOT EXISTS idx_commits_repo ON commits(repo);
CREATE INDEX IF NOT EXISTS idx_pr_repo ON pull_requests(repo);
CREATE INDEX IF NOT EXISTS idx_issues_repo ON issues(repo);
