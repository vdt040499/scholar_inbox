"""In-memory status tracking for the on-demand "recommend new papers" background job.

One job per user at a time, tracked in a plain dict — good enough for a single-process
demo server; a real multi-worker deployment would need a shared store (Redis, DB row) instead.
"""
import threading

_jobs: dict[int, dict] = {}
_lock = threading.Lock()


def get_job(user_id: int) -> dict | None:
    with _lock:
        return _jobs.get(user_id)


def set_job(user_id: int, **fields) -> None:
    with _lock:
        _jobs[user_id] = {**_jobs.get(user_id, {}), **fields}
