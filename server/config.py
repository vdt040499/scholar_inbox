"""Shared path/constant definitions for the live demo server (API + nightly job).

Everything mutable lives under STORE_DIR (gitignored). BASELINE_MODELS_DIR and
V2_DATA_DIR are read-only inputs produced by the offline pipeline/01-04.py run
and must never be written to from here.
"""
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

STORE_DIR         = REPO_ROOT / 'server' / 'store'
DB_PATH           = STORE_DIR / 'live.db'
PCA_PATH          = STORE_DIR / 'pca_256.pkl'
PCA_REPORT_PATH   = STORE_DIR / 'pca_fit_report.json'
LIVE_EMB_PATH     = STORE_DIR / 'embeddings' / 'embeddings_256.npy'
LIVE_EMB_IDS_PATH = STORE_DIR / 'embeddings' / 'embedding_ids.npy'
LIVE_MODELS_DIR   = STORE_DIR / 'models'
LOGS_DIR          = STORE_DIR / 'logs'
STATE_PATH        = STORE_DIR / '.state' / 'last_run.json'

BASELINE_MODELS_DIR = REPO_ROOT / 'models'      # read-only, from pipeline/04
V2_DATA_DIR         = REPO_ROOT / 'data' / 'v2'  # read-only, from pipeline/01-03

DIGEST_SIZE       = 30
N_RANDOM_NEG_LIVE = 5000   # mirrors pipeline/04_train_data.py's N_RANDOM_NEG
ARXIV_CATEGORIES  = ["cs.CL", "cs.CV", "cs.LG", "cs.AI", "cs.RO"]
GTE_MODEL_NAME    = 'thenlper/gte-large'   # mirrors pipeline/03_embedding_papers.py's MODEL_NAME

# New live-created users (cold-start) get ids starting here — offline user_ids
# from data/v2/selected_users.csv top out around ~22.9k, so this base is safely clear.
NEW_USER_ID_BASE     = 100_000
ONBOARDING_PAPER_COUNT = 20
ONBOARDING_MIN_UPVOTES = 3

# On-demand "recommend new papers" button (server/api/routers/recommend.py): crawls a
# shorter window and fewer results than the nightly job so the button doesn't block for minutes.
RECOMMEND_CRAWL_WINDOW_HOURS = 24
RECOMMEND_MAX_RESULTS         = 500
