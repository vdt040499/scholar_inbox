"""Crawl arxiv metadata (title + abstract) for every paper in papers_list.csv.

Pipeline stage 2 of 4 (01_split_data.py -> 02_crawl_papers.py -> 03_embedding_papers.py -> 04_train_data.py).
Resumable: only fetches ids missing from OUTPUT_FILE, and checkpoints progress
within a single run so it can pick back up after an interruption.
"""
import json
import os
import re
import time

import arxiv
import pandas as pd

# ── Config ──────────────────────────────────────────────────────
PAPERS_LIST     = 'data/v2/papers_list.csv'
OUTPUT_FILE     = 'data/v2/papers_metadata.csv'
CHECKPOINT_FILE = '.checkpoints/checkpoint_missing.json'
BATCH_SIZE      = 20
DELAY_SECONDS   = 5.0
MAX_RETRIES     = 5
BACKOFF_FACTOR  = 2.0
# ────────────────────────────────────────────────────────────────


def parse_arxiv_id(entry_id: str) -> str:
    """Extract a version-less arxiv id from an entry URL.

    entry_id looks like ".../abs/astro-ph/0001098v1" or ".../abs/2403.03542v1" —
    split('/')[-1] alone drops the category prefix on old-style ids, so split
    on '/abs/' first to keep it, then strip only the trailing version suffix.
    """
    return re.sub(r'v\d+$', '', entry_id.split('/abs/')[-1])


def fetch_with_retry(client: arxiv.Client, batch: list[str]) -> list[dict]:
    """Fetch one batch of arxiv ids, retrying with exponential backoff on failure."""
    delay = DELAY_SECONDS
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            search = arxiv.Search(id_list=batch)
            return [
                {
                    'arxiv_id': parse_arxiv_id(r.entry_id),
                    'title':    r.title,
                    'abstract': r.summary.replace('\n', ' '),
                }
                for r in client.results(search)
            ]
        except Exception as e:
            print(f"  Attempt {attempt}/{MAX_RETRIES} failed: {e} | waiting {delay:.0f}s...")
            time.sleep(delay)
            delay *= BACKOFF_FACTOR
    print("  All retries exhausted — skipping batch.")
    return []


def load_missing_ids() -> tuple[list[str], pd.DataFrame]:
    """Diff papers_list.csv against what's already crawled in OUTPUT_FILE."""
    # dtype=str is required: papers_metadata.csv's arxiv_id column is all-numeric-looking
    # (e.g. 2403.03542), so pandas infers it as float64 unless forced to str — silently
    # breaking the set difference against papers_list.csv's string-typed column.
    all_ids = set(pd.read_csv(PAPERS_LIST, dtype={'arxiv_id': str})['arxiv_id'])
    crawled_df = pd.read_csv(OUTPUT_FILE, dtype={'arxiv_id': str}).drop_duplicates(subset='arxiv_id', keep='first')
    crawled_ids = set(crawled_df['arxiv_id'])

    # sorted() keeps ordering stable across runs (set iteration order is randomized
    # per-process, which broke checkpoint resume: index N pointed at a different
    # paper each run, causing duplicate crawls and silently skipped papers).
    missing_ids = sorted(all_ids - crawled_ids)
    print(f"Total: {len(all_ids)} | Crawled: {len(crawled_ids)} | Missing: {len(missing_ids)}")
    return missing_ids, crawled_df


def main() -> None:
    os.makedirs(os.path.dirname(CHECKPOINT_FILE), exist_ok=True)

    missing_ids, crawled_df = load_missing_ids()
    if not missing_ids:
        print("Nothing to re-crawl!")
        return

    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, 'r') as f:
            start_idx = json.load(f)['next_idx']
        print(f"Resuming re-crawl from index {start_idx}/{len(missing_ids)}")
    else:
        start_idx = 0

    results = crawled_df.to_dict('records')
    client = arxiv.Client(page_size=BATCH_SIZE, delay_seconds=DELAY_SECONDS, num_retries=3)

    total = len(missing_ids)
    total_batches = (total + BATCH_SIZE - 1) // BATCH_SIZE

    for i in range(start_idx, total, BATCH_SIZE):
        batch = missing_ids[i:i + BATCH_SIZE]
        batch_num = i // BATCH_SIZE + 1

        batch_results = fetch_with_retry(client, batch)
        results.extend(batch_results)

        pd.DataFrame(results).to_csv(OUTPUT_FILE, index=False)
        next_idx = min(i + BATCH_SIZE, total)
        with open(CHECKPOINT_FILE, 'w') as f:
            json.dump({'next_idx': next_idx}, f)

        print(f"[Batch {batch_num}/{total_batches}] "
              f"Re-crawled {next_idx}/{total} missing papers "
              f"({next_idx / total * 100:.1f}%) | This batch: {len(batch_results)} fetched")

        time.sleep(DELAY_SECONDS)

    total_ids = len(pd.read_csv(PAPERS_LIST, dtype={'arxiv_id': str})['arxiv_id'].unique())
    print(f"\nDone! Total in output: {len(pd.read_csv(OUTPUT_FILE, dtype={'arxiv_id': str}))}/{total_ids}")
    if os.path.exists(CHECKPOINT_FILE):
        os.remove(CHECKPOINT_FILE)


if __name__ == '__main__':
    main()
