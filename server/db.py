"""SQLite schema + connection helper for the live demo store.

Shared by server/api/ (reads only, per-request short-lived connections) and
server/run_nightly.py (the only writer of papers/digest_items/run_log; also
consumes+marks ratings written by the API).
"""
import sqlite3

from server.config import DB_PATH, STORE_DIR

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id    INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS papers (
    arxiv_id       TEXT PRIMARY KEY,
    title          TEXT NOT NULL,
    abstract       TEXT NOT NULL,
    categories     TEXT,
    submitted_date TEXT NOT NULL,
    crawled_date   TEXT NOT NULL,
    url            TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ratings (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL,
    arxiv_id     TEXT NOT NULL REFERENCES papers(arxiv_id),
    rating       INTEGER NOT NULL CHECK (rating IN (-1, 1)),
    rated_at     TEXT NOT NULL,
    processed_at TEXT,
    UNIQUE(user_id, arxiv_id)
);
CREATE INDEX IF NOT EXISTS idx_ratings_pending ON ratings(processed_at) WHERE processed_at IS NULL;

CREATE TABLE IF NOT EXISTS digest_items (
    digest_date  TEXT NOT NULL,
    user_id      INTEGER NOT NULL,
    arxiv_id     TEXT NOT NULL REFERENCES papers(arxiv_id),
    score_proba  REAL NOT NULL,
    score_scaled REAL NOT NULL,
    rank         INTEGER NOT NULL,
    PRIMARY KEY (digest_date, user_id, arxiv_id)
);
CREATE INDEX IF NOT EXISTS idx_digest_lookup ON digest_items(user_id, digest_date);

CREATE TABLE IF NOT EXISTS run_log (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at             TEXT NOT NULL,
    crawl_since        TEXT,
    crawl_until        TEXT,
    n_new_papers       INTEGER,
    n_users_retrained  INTEGER,
    n_ratings_ingested INTEGER,
    status             TEXT,
    error_message      TEXT
);
"""


def get_connection() -> sqlite3.Connection:
    """Open a WAL-mode connection with a lock-wait timeout, and ensure the schema exists."""
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.executescript(SCHEMA)
    return conn


def init_db() -> None:
    """Ensure the database file and schema exist (idempotent). Callable standalone for setup."""
    get_connection().close()


if __name__ == '__main__':
    init_db()
    print(f"Initialized {DB_PATH}")
