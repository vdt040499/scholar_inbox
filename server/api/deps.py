"""Shared validation helpers used across routers.

A "valid" user is either one of the ~200 offline users (data/v2/selected_users.csv,
loaded once at startup) or a live-created user (server/store/live.db's `users`
table, created via POST /api/users during cold-start onboarding).

A "valid" paper is either one already crawled live (SQLite `papers` table) or one
from the offline data/v2 pool (used for onboarding candidates — those papers
already have embeddings in data/v2/embeddings_256.npy, see server/run_nightly.py's
load_combined_pool, so rating them is enough for retraining without re-embedding).
"""
from fastapi import Request


def is_valid_user(request: Request, user_id: int) -> bool:
    if user_id in request.app.state.selected_users:
        return True
    row = request.app.state.db.execute('SELECT 1 FROM users WHERE user_id = ?', (user_id,)).fetchone()
    return row is not None


def paper_exists(request: Request, arxiv_id: str) -> bool:
    if arxiv_id in request.app.state.v2_paper_ids:
        return True
    row = request.app.state.db.execute('SELECT 1 FROM papers WHERE arxiv_id = ?', (arxiv_id,)).fetchone()
    return row is not None
