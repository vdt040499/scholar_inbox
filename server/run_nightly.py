"""The live demo's nightly refresh job: crawl new arXiv papers, embed them into the
frozen PCA space, ingest any ratings submitted through the UI, retrain the affected
users, and build each user's digest for the day.

Plain triggerable CLI, not a daemon — one pass per invocation, then exits.
Scheduling (cron/launchd/hosted scheduler/manual) is entirely up to the caller;
that's why every run takes an explicit or auto-resumed time window rather than
assuming "now" is midnight.

Usage:
    python server/run_nightly.py
    python server/run_nightly.py --since 2026-08-05T00:00:00 --until 2026-08-06T00:00:00 --digest-date 2026-08-06
    python server/run_nightly.py --dry-run
"""
import argparse
import importlib.util
import json
import os
import re
import sqlite3
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server import config, db  # noqa: E402

# ── Config ───────────────────────────────────────────────────
MAX_RESULTS_DEFAULT = 2000
PAGE_SIZE            = 200
DELAY_SECONDS         = 3.0
MAX_RETRIES            = 5
BACKOFF_FACTOR          = 2.0
# ─────────────────────────────────────────────────────────────


def load_offline_train_module():
    """Dynamically import pipeline/04_train_data.py to reuse its functions/constants unmodified."""
    repo_root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location('train_data_04', repo_root / 'pipeline' / '04_train_data.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def parse_arxiv_id(entry_id: str) -> str:
    """Same convention as pipeline/02_crawl_papers.py's parse_arxiv_id."""
    return re.sub(r'v\d+$', '', entry_id.split('/abs/')[-1])


def build_query(categories: list[str], since: datetime, until: datetime) -> str:
    """arXiv search query for papers in the given categories submitted within [since, until) UTC."""
    since_utc = since.astimezone(timezone.utc)
    until_utc = until.astimezone(timezone.utc)
    cat_clause = ' OR '.join(f'cat:{c}' for c in categories)
    return (
        f"({cat_clause}) AND submittedDate:"
        f"[{since_utc:%Y%m%d%H%M} TO {until_utc:%Y%m%d%H%M}]"
    )


def crawl_new_papers(query: str, max_results: int) -> list[dict]:
    """Fetch arXiv papers matching `query`, newest first, with retry/backoff on failure."""
    import arxiv

    client = arxiv.Client(page_size=PAGE_SIZE, delay_seconds=DELAY_SECONDS, num_retries=3)
    search = arxiv.Search(
        query=query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.SubmittedDate,
        sort_order=arxiv.SortOrder.Descending,
    )

    delay = DELAY_SECONDS
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            papers = []
            for r in client.results(search):
                papers.append({
                    'arxiv_id':       parse_arxiv_id(r.entry_id),
                    'title':          r.title,
                    'abstract':       r.summary.replace('\n', ' '),
                    'categories':     ','.join(r.categories),
                    'submitted_date': r.published.astimezone(timezone.utc).isoformat(),
                })
            return papers
        except Exception as e:
            print(f"  Attempt {attempt}/{MAX_RETRIES} failed: {e} | waiting {delay:.0f}s...")
            time.sleep(delay)
            delay *= BACKOFF_FACTOR
    print("  All retries exhausted — treating this run as zero new papers.")
    return []


def dedupe_against_known(papers: list[dict], conn: sqlite3.Connection) -> list[dict]:
    known = {row[0] for row in conn.execute('SELECT arxiv_id FROM papers')}
    return [p for p in papers if p['arxiv_id'] not in known]


def embed_new_papers(papers: list[dict], pca, model) -> np.ndarray:
    """Embed title+abstract exactly like pipeline/03 (same [SEP] join, normalize_embeddings=True),
    then transform with the frozen PCA — never refit.
    """
    texts = [p['title'] + ' [SEP] ' + p['abstract'] for p in papers]
    raw = model.encode(texts, batch_size=64, show_progress_bar=False, normalize_embeddings=True)
    return pca.transform(raw)


def atomic_save_npy(path: Path, arr: np.ndarray) -> None:
    tmp_path = path.with_suffix(path.suffix + '.tmp')
    with open(tmp_path, 'wb') as f:
        np.save(f, arr)
    os.replace(tmp_path, path)


def append_to_live_pool(papers: list[dict], embeddings_256: np.ndarray, crawled_date: str, conn: sqlite3.Connection) -> None:
    """Persist new papers' embeddings to the growing live pool (.npy) and metadata (SQLite)."""
    config.LIVE_EMB_PATH.parent.mkdir(parents=True, exist_ok=True)

    new_ids = np.array([p['arxiv_id'] for p in papers])
    if config.LIVE_EMB_PATH.exists():
        existing_emb = np.load(config.LIVE_EMB_PATH)
        existing_ids = np.load(config.LIVE_EMB_IDS_PATH, allow_pickle=True)
        combined_emb = np.vstack([existing_emb, embeddings_256])
        combined_ids = np.concatenate([existing_ids, new_ids])
    else:
        combined_emb, combined_ids = embeddings_256, new_ids

    atomic_save_npy(config.LIVE_EMB_PATH, combined_emb)
    atomic_save_npy(config.LIVE_EMB_IDS_PATH, combined_ids)

    conn.executemany(
        'INSERT INTO papers (arxiv_id, title, abstract, categories, submitted_date, crawled_date, url) '
        'VALUES (?, ?, ?, ?, ?, ?, ?)',
        [
            (p['arxiv_id'], p['title'], p['abstract'], p['categories'], p['submitted_date'],
             crawled_date, f"https://arxiv.org/abs/{p['arxiv_id']}")
            for p in papers
        ],
    )
    conn.commit()


def load_combined_pool() -> tuple[np.ndarray, dict, list]:
    """Retrain candidate pool = frozen data/v2 embeddings unioned with the growing live pool."""
    v2_emb = np.load(config.V2_DATA_DIR / 'embeddings_256.npy')
    v2_ids = np.load(config.V2_DATA_DIR / 'embedding_ids.npy', allow_pickle=True)

    if config.LIVE_EMB_PATH.exists():
        live_emb = np.load(config.LIVE_EMB_PATH)
        live_ids = np.load(config.LIVE_EMB_IDS_PATH, allow_pickle=True)
        emb_matrix = np.vstack([v2_emb, live_emb])
        all_ids = np.concatenate([v2_ids, live_ids])
    else:
        emb_matrix, all_ids = v2_emb, v2_ids

    id_to_idx = {aid: i for i, aid in enumerate(all_ids)}
    return emb_matrix, id_to_idx, list(all_ids)


def load_user_thresholds() -> dict[int, float]:
    results_path = config.V2_DATA_DIR / 'results.csv'
    results_df = pd.read_csv(results_path)
    return dict(zip(results_df['user_id'], results_df['threshold']))


def ingest_pending_ratings(conn: sqlite3.Connection) -> list[int]:
    rows = conn.execute('SELECT DISTINCT user_id FROM ratings WHERE processed_at IS NULL').fetchall()
    return [row['user_id'] for row in rows]


def user_rating_history(user_id: int, conn: sqlite3.Connection) -> pd.DataFrame:
    """Union of this user's data/v2 train+test history and their SQLite ratings (live overrides)."""
    v2_train = pd.read_csv(config.V2_DATA_DIR / 'train.csv')
    v2_test = pd.read_csv(config.V2_DATA_DIR / 'test.csv')
    v2_history = pd.concat([v2_train, v2_test])
    offline = v2_history[v2_history['user_id'] == user_id][['arxiv_id', 'rating']]

    live_rows = conn.execute(
        'SELECT arxiv_id, rating FROM ratings WHERE user_id = ?', (user_id,)
    ).fetchall()
    live = pd.DataFrame([dict(r) for r in live_rows], columns=['arxiv_id', 'rating'])

    combined = pd.concat([offline, live])
    return combined.drop_duplicates(subset='arxiv_id', keep='last')


def retrain_users(user_ids: list[int], conn: sqlite3.Connection, train_mod) -> None:
    if not user_ids:
        return
    config.LIVE_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    emb_matrix, id_to_idx, all_paper_ids = load_combined_pool()

    for user_id in user_ids:
        user_train = user_rating_history(user_id, conn)
        X, y, sample_weight, pos_ids, neg_ids = train_mod.build_training_data(
            user_train, id_to_idx, emb_matrix, all_paper_ids
        )
        if len(pos_ids) == 0:
            print(f"  Skipping retrain for user {user_id}: no positive ratings.")
            continue

        clf = LogisticRegression(C=train_mod.C, max_iter=1000, random_state=42)
        clf.fit(X, y, sample_weight=sample_weight)

        import pickle
        with open(config.LIVE_MODELS_DIR / f'user_{user_id}.pkl', 'wb') as f:
            pickle.dump(clf, f)

        conn.execute(
            "UPDATE ratings SET processed_at = ? WHERE user_id = ? AND processed_at IS NULL",
            (datetime.now(timezone.utc).isoformat(), user_id),
        )
        print(f"  Retrained user {user_id} ({len(pos_ids)} pos / {len(neg_ids)} neg ratings).")
    conn.commit()


def load_user_model(user_id: int):
    import pickle
    live_path = config.LIVE_MODELS_DIR / f'user_{user_id}.pkl'
    path = live_path if live_path.exists() else config.BASELINE_MODELS_DIR / f'user_{user_id}.pkl'
    if not path.exists():
        return None
    with open(path, 'rb') as f:
        return pickle.load(f)


def to_scaled_score(proba: np.ndarray, threshold: float) -> np.ndarray:
    """Piecewise-linear scale to [-100, 100], centered on the user's own decision threshold."""
    threshold = min(max(threshold, 1e-6), 1 - 1e-6)
    scaled = np.where(
        proba >= threshold,
        100 * (proba - threshold) / (1 - threshold),
        -100 * (threshold - proba) / threshold,
    )
    return scaled


def score_and_build_digest(user_ids: list[int], digest_date: str, conn: sqlite3.Connection, thresholds: dict) -> int:
    candidates = conn.execute(
        'SELECT arxiv_id FROM papers WHERE crawled_date = ?', (digest_date,)
    ).fetchall()
    if not candidates:
        print(f"  No candidate papers crawled for {digest_date}; skipping digest build.")
        return 0

    emb_matrix, id_to_idx, _ = load_combined_pool()
    candidate_ids = [row['arxiv_id'] for row in candidates if row['arxiv_id'] in id_to_idx]
    if not candidate_ids:
        return 0

    X_candidates = emb_matrix[[id_to_idx[aid] for aid in candidate_ids]]

    conn.execute('DELETE FROM digest_items WHERE digest_date = ?', (digest_date,))

    n_users_scored = 0
    for user_id in user_ids:
        clf = load_user_model(user_id)
        if clf is None:
            continue
        proba = clf.predict_proba(X_candidates)[:, 1]
        threshold = thresholds.get(user_id, 0.5)
        scaled = to_scaled_score(proba, threshold)

        order = np.argsort(-proba)[:config.DIGEST_SIZE]
        rows = [
            (digest_date, int(user_id), candidate_ids[i], float(proba[i]), float(scaled[i]), rank + 1)
            for rank, i in enumerate(order)
        ]
        conn.executemany(
            'INSERT INTO digest_items (digest_date, user_id, arxiv_id, score_proba, score_scaled, rank) '
            'VALUES (?, ?, ?, ?, ?, ?)',
            rows,
        )
        n_users_scored += 1
    conn.commit()
    return n_users_scored


def load_state() -> dict:
    if config.STATE_PATH.exists():
        return json.loads(config.STATE_PATH.read_text())
    return {}


def save_state(state: dict) -> None:
    config.STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.STATE_PATH.write_text(json.dumps(state, indent=2))


def resolve_window(args) -> tuple[datetime, datetime]:
    if args.since and args.until:
        return datetime.fromisoformat(args.since), datetime.fromisoformat(args.until)
    state = load_state()
    now = datetime.now(timezone.utc)
    since = datetime.fromisoformat(state['last_crawl_until']) if 'last_crawl_until' in state else now - timedelta(hours=24)
    return since, now


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--since', help='ISO8601 start of crawl window (local or with tz offset)')
    parser.add_argument('--until', help='ISO8601 end of crawl window')
    parser.add_argument('--categories', default=','.join(config.ARXIV_CATEGORIES))
    parser.add_argument('--digest-date', help='YYYY-MM-DD; defaults to --until\'s local date')
    parser.add_argument('--max-results', type=int, default=MAX_RESULTS_DEFAULT)
    parser.add_argument('--dry-run', action='store_true', help='Crawl/embed but do not write to the store')
    args = parser.parse_args()

    since, until = resolve_window(args)
    categories = args.categories.split(',')
    digest_date = args.digest_date or until.date().isoformat()

    conn = db.get_connection()
    run_started = datetime.now(timezone.utc).isoformat()
    n_new_papers = n_users_retrained = n_ratings_ingested = 0
    status, error_message = 'ok', None

    try:
        print(f"Crawling {categories} for [{since.isoformat()} .. {until.isoformat()}]...")
        query = build_query(categories, since, until)
        papers = crawl_new_papers(query, args.max_results)
        papers = dedupe_against_known(papers, conn)
        n_new_papers = len(papers)
        print(f"Found {n_new_papers} new papers.")

        if papers and not args.dry_run:
            print(f"Loading PCA ({config.PCA_PATH}) and embedding model ({config.GTE_MODEL_NAME})...")
            import pickle
            import torch
            from sentence_transformers import SentenceTransformer

            with open(config.PCA_PATH, 'rb') as f:
                pca = pickle.load(f)
            device = 'mps' if torch.backends.mps.is_available() else 'cpu'
            model = SentenceTransformer(config.GTE_MODEL_NAME, device=device)

            embeddings_256 = embed_new_papers(papers, pca, model)
            append_to_live_pool(papers, embeddings_256, digest_date, conn)

        pending_user_ids = ingest_pending_ratings(conn)
        n_ratings_ingested = len(pending_user_ids)
        print(f"Pending ratings from {n_ratings_ingested} user(s).")

        if pending_user_ids and not args.dry_run:
            train_mod = load_offline_train_module()
            retrain_users(pending_user_ids, conn, train_mod)
            n_users_retrained = len(pending_user_ids)

        if not args.dry_run:
            offline_users = pd.read_csv(config.V2_DATA_DIR / 'selected_users.csv')['user_id'].tolist()
            live_users = [row['user_id'] for row in conn.execute('SELECT user_id FROM users').fetchall()]
            all_users = list({*offline_users, *live_users})
            thresholds = load_user_thresholds()
            n_scored = score_and_build_digest(all_users, digest_date, conn, thresholds)
            print(f"Built digest for {digest_date}: {n_scored} users scored.")

        if not args.dry_run:
            save_state({'last_crawl_until': until.isoformat(), 'last_digest_date': digest_date})

    except Exception:
        status = 'error'
        error_message = traceback.format_exc()
        print(error_message, file=sys.stderr)
    finally:
        conn.execute(
            'INSERT INTO run_log (run_at, crawl_since, crawl_until, n_new_papers, n_users_retrained, '
            'n_ratings_ingested, status, error_message) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (run_started, since.isoformat(), until.isoformat(), n_new_papers, n_users_retrained,
             n_ratings_ingested, status, error_message),
        )
        conn.commit()
        conn.close()

    if status == 'error':
        sys.exit(1)


if __name__ == '__main__':
    main()
