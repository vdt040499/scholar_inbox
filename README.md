# Scholar Inbox — Per-User Paper Recommendation

Personalized paper recommendation on top of arxiv paper embeddings: one
logistic regression classifier is trained per user on their upvote/downvote
history, and used to score how likely they are to like a new paper.

## Pipeline

Four scripts, run in order, each resumable via a checkpoint file so an
interrupted run can pick back up instead of restarting from scratch:


| Stage               | Script                             | Input                                    | Output                                                           |
| ------------------- | ----------------------------------- | ---------------------------------------- | ---------------------------------------------------------------- |
| 1. Select & split   | `pipeline/01_split_data.py`        | `data/vN/rated_papers.csv` (raw ratings) | `train.csv`, `test.csv`, `papers_list.csv`, `selected_users.csv` |
| 2. Crawl            | `pipeline/02_crawl_papers.py`      | `papers_list.csv`                        | `papers_metadata.csv` (title + abstract)                         |
| 3. Embed            | `pipeline/03_embedding_papers.py`  | `papers_metadata.csv`                    | `embeddings_256.npy`, `embedding_ids.npy`                        |
| 4. Train & evaluate | `pipeline/04_train_data.py`        | all of the above                         | `models/user_{id}.pkl`, `results.csv`                            |

Run from the repo root:

```bash
python pipeline/01_split_data.py
python pipeline/02_crawl_papers.py
python pipeline/03_embedding_papers.py
python pipeline/04_train_data.py
```

## Live demo

On top of the offline pipeline above, `server/` + `frontend/` run a small live
demo: a daily digest UI (FastAPI + React) for the ~200 users already trained
in `models/`, refreshed by a nightly job that crawls new arXiv papers, embeds
them into the *same* vector space the existing models were trained on, and
retrains any user who rated something through the UI.

**One-time setup** (re-derives and freezes the PCA transform so new papers
land in the same 256-dim space as the existing models — see
`pipeline/05_persist_pca.py`'s docstring for why this step exists):

```bash
python pipeline/05_persist_pca.py
```

This writes `server/store/pca_256.pkl` and a `server/store/pca_fit_report.json`
you should check (`mean_abs_diff` should be well under the tolerance) before
trusting it.

**Run the nightly job** (plain script, no built-in scheduler — trigger it by
hand, or hook it into cron/launchd/a hosted scheduler yourself):

```bash
python server/run_nightly.py                                    # picks up from last run automatically
python server/run_nightly.py --since ... --until ... --digest-date ...   # explicit window, e.g. for testing
```

**Run the API**:

```bash
python -m uvicorn server.api.main:app --reload --port 8000
```

**Run the frontend**:

```bash
cd frontend && npm install && npm run dev
```

## Data versions


|                   | v1                                           | v2                                                                           |
| ----------------- | -------------------------------------------- | ---------------------------------------------------------------------------- |
| Users             | 100                                          | 100                                                                          |
| Ratings/user      | 66 – 96 (mean 79.9)                          | 149 – 296 (mean 199.8)                                                       |
| Papers in pool    | 10,000 (8,379 rated + 1,621 unrated padding) | 18,455 (all rated — pool already exceeded the 10k target, no padding needed) |
| Train / test rows | 6,310 / 1,678                                | 15,898 / 4,077                                                               |
| Train/test split  | 80/20 by time (whole history at once)        | 80/20 by time, **per class**                                                 |
| Eval threshold    | fixed at 0.5                                 | per-user optimal-F1 threshold                                                |


`v1` is the original run. `v2` re-selects a larger, more active user pool
(150–300 ratings instead of ~66–96) from `rated_papers.csv` and fixes the
train/test split to be class-balanced (see above), which is what eliminated
evaluation failures for users whose most recent ratings had drifted to one
class.

Both versions' user pool, embeddings, and paper lists are self-consistent by  
construction: `papers_list.csv`, `papers_metadata.csv`, and  
`embeddings_256.npy`/`embedding_ids.npy` all cover exactly the same set of  
arxiv ids, and every row in `train.csv`/`test.csv` has a matching embedding  
(100% coverage, verified).

## Results

Aggregate metrics across all 100 users, from each version's `results.csv`:


| Metric            | v1                            | v2                            |
| ----------------- | ----------------------------- | ----------------------------- |
| F1                | 0.610 ± 0.235 (0.000 – 1.000) | 0.784 ± 0.088 (0.522 – 0.981) |
| AUC               | 0.789 ± 0.188 (0.012 – 1.000) | 0.773 ± 0.134 (0.330 – 0.988) |
| Balanced accuracy | 0.683 ± 0.166 (0.143 – 1.000) | 0.747 ± 0.115 (0.431 – 0.977) |


## Repository layout

```
pipeline/
  01_split_data.py       # stage 1: user selection + train/test/papers_list
  02_crawl_papers.py     # stage 2: arxiv metadata crawl
  03_embedding_papers.py # stage 3: GTE-Large embeddings + PCA to 256 dims
  04_train_data.py       # stage 4: per-user model training + evaluation
  05_persist_pca.py      # one-off: freeze the PCA transform for the live demo (see below)
data/v1/, data/v2/       # one folder per experiment version (see table above)
models/                  # pickled per-user LogisticRegression models
.checkpoints/            # transient resume state written by the scripts (gitignored)
server/                  # live demo: FastAPI API + nightly arXiv refresh job (see "Live demo")
  config.py, db.py, run_nightly.py
  api/                   # FastAPI app (routers: users, digest, papers, ratings, health)
  store/                 # gitignored — live.db, frozen PCA, growing embedding pool, live models
frontend/                # live demo UI: Vite + React + TypeScript + Tailwind
requirements.txt
```

