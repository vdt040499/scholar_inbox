"""Embed paper title+abstract with GTE-Large, then reduce to 256 dims via PCA.

Pipeline stage 3 of 4 (01_split_data.py -> 02_crawl_papers.py -> 03_embedding_papers.py -> 04_train_data.py).
Resumable: caches raw (pre-PCA) embeddings to disk so an interrupted run can
resume mid-batch instead of re-embedding everything from scratch.
"""
import json
import os

import numpy as np
import pandas as pd
import torch
from sentence_transformers import SentenceTransformer
from sklearn.decomposition import PCA

# ── Config ───────────────────────────────────────────────────
INPUT_FILE       = 'data/v2/papers_metadata.csv'   # output of 02_crawl_papers.py
OUTPUT_EMB       = 'data/v2/embeddings_256.npy'    # embeddings after PCA
OUTPUT_IDS       = 'data/v2/embedding_ids.npy'      # arxiv_ids matching OUTPUT_EMB row-for-row
CHECKPOINT_FILE  = '.checkpoints/embed_checkpoint.json'
RAW_TEMP_FILE    = '.checkpoints/embeddings_raw_temp.npy'
BATCH_SIZE       = 64    # M3 Air: 64 fits comfortably; bump to 128 if not crashing
PCA_DIM          = 256
MODEL_NAME       = 'thenlper/gte-large'
# ─────────────────────────────────────────────────────────────


def detect_device() -> str:
    """Prefer Apple Silicon's MPS backend, otherwise fall back to CPU."""
    if torch.backends.mps.is_available():
        print("Using Apple MPS (Metal) ✓")
        return 'mps'
    print("Using CPU")
    return 'cpu'


def load_corpus(input_file: str) -> tuple[np.ndarray, list[str]]:
    """Load crawled papers and build the "title [SEP] abstract" text used for embedding."""
    df = pd.read_csv(input_file).dropna(subset=['title', 'abstract'])
    df['text'] = df['title'] + ' [SEP] ' + df['abstract']
    return df['arxiv_id'].values, df['text'].tolist()


def atomic_save_npy(path: str, arr: np.ndarray) -> None:
    """Write via a temp file + os.replace() so a mid-write crash can't corrupt the checkpoint.

    np.save() truncates the target file before writing; if the process dies
    mid-write, the entire previous checkpoint is destroyed, not just the
    newest batch.
    """
    tmp_path = path + '.tmp'
    with open(tmp_path, 'wb') as f:
        np.save(f, arr)
    os.replace(tmp_path, path)


def atomic_save_json(path: str, obj: dict) -> None:
    tmp_path = path + '.tmp'
    with open(tmp_path, 'w') as f:
        json.dump(obj, f)
    os.replace(tmp_path, path)


def load_checkpoint(total: int) -> tuple[int, list]:
    """Resume from a previous run's raw embeddings, if any."""
    if not os.path.exists(CHECKPOINT_FILE):
        return 0, []
    with open(CHECKPOINT_FILE) as f:
        start_idx = json.load(f)['next_idx']
    all_embeddings = np.load(RAW_TEMP_FILE).tolist()
    print(f"Resuming from {start_idx}/{total}")
    return start_idx, all_embeddings


def embed_corpus(model: SentenceTransformer, texts: list[str], start_idx: int, all_embeddings: list) -> np.ndarray:
    """Encode all texts in batches, checkpointing raw (pre-PCA) embeddings after each batch."""
    total = len(texts)
    total_batches = (total + BATCH_SIZE - 1) // BATCH_SIZE

    for i in range(start_idx, total, BATCH_SIZE):
        batch_texts = texts[i:i + BATCH_SIZE]
        batch_num = i // BATCH_SIZE + 1

        embeddings = model.encode(
            batch_texts,
            batch_size=BATCH_SIZE,
            show_progress_bar=False,
            normalize_embeddings=True,
        )
        all_embeddings.extend(embeddings.tolist())

        atomic_save_npy(RAW_TEMP_FILE, np.array(all_embeddings))
        next_idx = min(i + BATCH_SIZE, total)
        atomic_save_json(CHECKPOINT_FILE, {'next_idx': next_idx})

        print(f"[Batch {batch_num}/{total_batches}] "
              f"Embedded {next_idx}/{total} papers ({next_idx / total * 100:.1f}%)")

    return np.array(all_embeddings)


def main() -> None:
    os.makedirs(os.path.dirname(CHECKPOINT_FILE), exist_ok=True)
    device = detect_device()

    arxiv_ids, texts = load_corpus(INPUT_FILE)
    total = len(texts)
    print(f"Total papers to embed: {total}")

    start_idx, all_embeddings = load_checkpoint(total)

    print(f"Loading {MODEL_NAME}...")
    model = SentenceTransformer(MODEL_NAME, device=device)

    raw_embeddings = embed_corpus(model, texts, start_idx, all_embeddings)  # shape: (N, 1024)

    print("\nApplying PCA (1024 → 256 dims)...")
    pca = PCA(n_components=PCA_DIM, random_state=42)
    embeddings_256 = pca.fit_transform(raw_embeddings)  # shape: (N, 256)
    print(f"PCA done. Explained variance: {pca.explained_variance_ratio_.sum() * 100:.1f}%")

    np.save(OUTPUT_EMB, embeddings_256)
    np.save(OUTPUT_IDS, arxiv_ids)
    print(f"\nSaved: {OUTPUT_EMB} (shape: {embeddings_256.shape})")
    print(f"Saved: {OUTPUT_IDS}")

    if os.path.exists(CHECKPOINT_FILE):
        os.remove(CHECKPOINT_FILE)
    if os.path.exists(RAW_TEMP_FILE):
        os.remove(RAW_TEMP_FILE)


if __name__ == '__main__':
    main()
