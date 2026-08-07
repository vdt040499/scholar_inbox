"""On-demand "recommend new papers" for a single user: crawl today's arXiv papers,
retrain that user's model on their existing rating history, score the new candidates,
and write today's digest_items — all in a background task so the trigger returns
immediately and the frontend polls for status.
"""
import pickle
import traceback
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status

from server import config, db
from server.api.deps import is_valid_user
from server.api.jobs import get_job, set_job
from server.api.schemas import RecommendJobOut
from server.run_nightly import (
    append_to_live_pool,
    build_query,
    crawl_new_papers,
    dedupe_against_known,
    embed_new_papers,
    load_combined_pool,
    load_offline_train_module,
    load_user_model,
    retrain_users,
    to_scaled_score,
)

router = APIRouter()


def _run_recommend_job(user_id: int) -> None:
    conn = db.get_connection()
    try:
        now = datetime.now(timezone.utc)
        since = now - timedelta(hours=config.RECOMMEND_CRAWL_WINDOW_HOURS)
        digest_date = now.date().isoformat()

        query = build_query(config.ARXIV_CATEGORIES, since, now)
        papers = dedupe_against_known(crawl_new_papers(query, config.RECOMMEND_MAX_RESULTS), conn)

        if papers:
            import torch
            from sentence_transformers import SentenceTransformer

            with open(config.PCA_PATH, 'rb') as f:
                pca = pickle.load(f)
            device = 'mps' if torch.backends.mps.is_available() else 'cpu'
            model = SentenceTransformer(config.GTE_MODEL_NAME, device=device)
            embeddings_256 = embed_new_papers(papers, pca, model)
            append_to_live_pool(papers, embeddings_256, digest_date, conn)

        train_mod = load_offline_train_module()
        retrain_users([user_id], conn, train_mod)

        candidates = conn.execute(
            'SELECT arxiv_id FROM papers WHERE crawled_date = ?', (digest_date,)
        ).fetchall()
        emb_matrix, id_to_idx, _ = load_combined_pool()
        candidate_ids = [row['arxiv_id'] for row in candidates if row['arxiv_id'] in id_to_idx]

        # Scoped by user_id too (unlike run_nightly's score_and_build_digest, which deletes
        # every user's rows for the date) so this on-demand run never touches other users' digests.
        conn.execute('DELETE FROM digest_items WHERE digest_date = ? AND user_id = ?', (digest_date, user_id))

        clf = load_user_model(user_id)
        if clf is not None and candidate_ids:
            X_candidates = emb_matrix[[id_to_idx[aid] for aid in candidate_ids]]
            proba = clf.predict_proba(X_candidates)[:, 1]

            results_df = pd.read_csv(config.V2_DATA_DIR / 'results.csv')
            threshold = dict(zip(results_df['user_id'], results_df['threshold'])).get(user_id, 0.5)
            scaled = to_scaled_score(proba, threshold)

            order = np.argsort(-proba)[:config.DIGEST_SIZE]
            rows = [
                (digest_date, user_id, candidate_ids[i], float(proba[i]), float(scaled[i]), rank + 1)
                for rank, i in enumerate(order)
            ]
            conn.executemany(
                'INSERT INTO digest_items (digest_date, user_id, arxiv_id, score_proba, score_scaled, rank) '
                'VALUES (?, ?, ?, ?, ?, ?)',
                rows,
            )
        conn.commit()
        set_job(user_id, status='done', digest_date=digest_date, error=None)
    except Exception:
        set_job(user_id, status='error', digest_date=None, error=traceback.format_exc())
    finally:
        conn.close()


@router.post('/users/{user_id}/recommend', response_model=RecommendJobOut, status_code=status.HTTP_202_ACCEPTED)
def trigger_recommend(user_id: int, request: Request, background_tasks: BackgroundTasks) -> RecommendJobOut:
    if not is_valid_user(request, user_id):
        raise HTTPException(status_code=404, detail='Unknown user_id')

    existing = get_job(user_id)
    if existing and existing['status'] == 'running':
        return RecommendJobOut(status='running')

    set_job(user_id, status='running', digest_date=None, error=None)
    background_tasks.add_task(_run_recommend_job, user_id)
    return RecommendJobOut(status='running')


@router.get('/users/{user_id}/recommend/status', response_model=RecommendJobOut)
def recommend_status(user_id: int) -> RecommendJobOut:
    job = get_job(user_id)
    if job is None:
        return RecommendJobOut(status='idle')
    return RecommendJobOut(status=job['status'], digest_date=job.get('digest_date'), error=job.get('error'))
