"""FastAPI app for the live demo. Never scores anything at request time — all
scoring happens once nightly in server/run_nightly.py; this only reads
precomputed digest_items, so responses stay fast and the process stays simple.

Run from the repo root with `-m` so `server` resolves as a package:
    python -m uvicorn server.api.main:app --reload --port 8000
"""
from contextlib import asynccontextmanager

import pandas as pd
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from server import config, db
from server.api.routers import digest, health, onboarding, papers, ratings, recommend, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = db.get_connection()

    selected_users_df = pd.read_csv(config.V2_DATA_DIR / 'selected_users.csv')
    app.state.selected_users = set(int(u) for u in selected_users_df['user_id'].tolist())

    results_df = pd.read_csv(config.V2_DATA_DIR / 'results.csv')
    app.state.results_by_user = {int(row['user_id']): row.to_dict() for _, row in results_df.iterrows()}

    # Offline v2 paper pool: doubles as (a) the candidate set for cold-start onboarding
    # (these papers already have embeddings in data/v2/embeddings_256.npy, so rating
    # them is enough for retraining without re-embedding) and (b) a validity check for
    # POST /api/ratings so onboarding ratings aren't rejected as "unknown paper".
    papers_list_df = pd.read_csv(config.V2_DATA_DIR / 'papers_list.csv', dtype={'arxiv_id': str})
    metadata_df = pd.read_csv(config.V2_DATA_DIR / 'papers_metadata.csv', dtype={'arxiv_id': str})
    v2_papers_df = papers_list_df.merge(metadata_df, on='arxiv_id', how='inner')
    app.state.v2_papers_df = v2_papers_df
    app.state.v2_paper_ids = set(v2_papers_df['arxiv_id'])

    # Offline ratings each selected user's baseline model was trained on (data/v2/train.csv).
    # These predate the live SQLite `ratings` table, so they're kept separately and merged
    # in at request time by routers that need "everything this user has ever rated".
    train_df = pd.read_csv(config.V2_DATA_DIR / 'train.csv', dtype={'arxiv_id': str})
    app.state.train_ratings_by_user = {
        int(user_id): group[['arxiv_id', 'rating', 'time']].to_dict('records')
        for user_id, group in train_df.groupby('user_id')
    }

    yield
    app.state.db.close()


app = FastAPI(title='Scholar Inbox Demo API', lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=['http://localhost:5173'],
    allow_methods=['*'],
    allow_headers=['*'],
)

app.include_router(users.router, prefix='/api')
app.include_router(digest.router, prefix='/api')
app.include_router(papers.router, prefix='/api')
app.include_router(ratings.router, prefix='/api')
app.include_router(health.router, prefix='/api')
app.include_router(onboarding.router, prefix='/api')
app.include_router(recommend.router, prefix='/api')
