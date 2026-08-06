"""Create the exact GTE v1.5 + PCA-256 embeddings used by this experiment."""
from __future__ import annotations

import argparse
import json
import os
import pickle
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import transformers
from sentence_transformers import SentenceTransformer
from sklearn.decomposition import PCA


EXPERIMENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = EXPERIMENT_DIR.parents[1]
DEFAULT_INPUT = REPO_ROOT / 'data/v2/papers_metadata.csv'
DEFAULT_OUTPUT_DIR = EXPERIMENT_DIR / 'artifacts'

MODEL_NAME = 'Alibaba-NLP/gte-large-en-v1.5'
RAW_DIM = 1024
PCA_DIM = 256
MAX_SEQ_LENGTH = 2048
DEFAULT_BATCH_SIZE = 8


def ensure_compatible_transformers() -> None:
    """GTE v1.5 currently requires Transformers 4.x in this pipeline."""
    major = int(transformers.__version__.split('.', maxsplit=1)[0])
    if major >= 5:
        raise RuntimeError(
            'This pipeline requires transformers<5. Install the experiment '
            'environment with: uv pip install --python .venv/bin/python '
            '-r experiments/gte_large_en_v17_tuning/requirements.txt'
        )


def choose_device(requested: str) -> str:
    if requested != 'auto':
        return requested
    if torch.backends.mps.is_available():
        return 'mps'
    if torch.cuda.is_available():
        return 'cuda'
    return 'cpu'


def atomic_save_npy(path: Path, values: np.ndarray) -> None:
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('wb') as handle:
        np.save(handle, values)
    os.replace(temporary, path)


def atomic_save_json(path: Path, values: dict) -> None:
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('w') as handle:
        json.dump(values, handle, indent=2)
    os.replace(temporary, path)


def load_corpus(path: Path) -> tuple[np.ndarray, list[str]]:
    frame = pd.read_csv(path, dtype={'arxiv_id': str})
    frame = frame.dropna(subset=['arxiv_id', 'title', 'abstract'])
    frame = frame.drop_duplicates(subset='arxiv_id', keep='first').reset_index(drop=True)
    texts = ('Title: ' + frame['title'] + '\nAbstract: ' + frame['abstract']).tolist()
    return frame['arxiv_id'].to_numpy(), texts


def fingerprint(arxiv_ids: np.ndarray) -> str:
    return sha256('\n'.join(arxiv_ids.astype(str)).encode()).hexdigest()


def load_checkpoint(
    checkpoint_path: Path,
    raw_path: Path,
    expected: dict,
) -> tuple[int, list[list[float]]]:
    if not checkpoint_path.exists():
        return 0, []
    with checkpoint_path.open() as handle:
        checkpoint = json.load(handle)
    mismatches = {
        key: {'expected': value, 'actual': checkpoint.get(key)}
        for key, value in expected.items()
        if checkpoint.get(key) != value
    }
    if mismatches:
        raise RuntimeError(
            f'Checkpoint does not belong to this corpus/config: {mismatches}. '
            f'Delete {checkpoint_path} and {raw_path}, then retry.'
        )
    if not raw_path.exists():
        raise FileNotFoundError(f'Checkpoint exists but {raw_path} is missing.')
    raw = np.load(raw_path)
    if len(raw) != checkpoint['next_idx']:
        raise RuntimeError('Checkpoint row count does not match raw embedding cache.')
    print(f"Resuming from {checkpoint['next_idx']}/{expected['total']}")
    return int(checkpoint['next_idx']), raw.tolist()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=Path, default=DEFAULT_INPUT)
    parser.add_argument('--output-dir', type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument('--batch-size', type=int, default=DEFAULT_BATCH_SIZE)
    parser.add_argument('--device', choices=('auto', 'cpu', 'mps', 'cuda'), default='auto')
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    ensure_compatible_transformers()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    embedding_path = args.output_dir / 'embeddings_256.npy'
    ids_path = args.output_dir / 'embedding_ids.npy'
    metadata_path = args.output_dir / 'embeddings_256.meta.json'
    pca_path = args.output_dir / 'pca_256.pkl'
    checkpoint_path = args.output_dir / 'embedding_checkpoint.json'
    raw_path = args.output_dir / 'embeddings_raw_checkpoint.npy'

    arxiv_ids, texts = load_corpus(args.input)
    corpus_hash = fingerprint(arxiv_ids)
    expected_checkpoint = {
        'model_name': MODEL_NAME,
        'max_seq_length': MAX_SEQ_LENGTH,
        'total': len(texts),
        'corpus_fingerprint': corpus_hash,
    }
    start, collected = load_checkpoint(
        checkpoint_path, raw_path, expected_checkpoint
    )

    device = choose_device(args.device)
    print(f'Embedding {len(texts)} papers on {device} with {MODEL_NAME}')
    model = SentenceTransformer(MODEL_NAME, device=device, trust_remote_code=True)
    model.max_seq_length = MAX_SEQ_LENGTH

    for index in range(start, len(texts), args.batch_size):
        batch = texts[index:index + args.batch_size]
        vectors = model.encode(
            batch,
            batch_size=args.batch_size,
            show_progress_bar=False,
            normalize_embeddings=True,
        )
        collected.extend(vectors.tolist())
        next_index = min(index + args.batch_size, len(texts))
        atomic_save_npy(raw_path, np.asarray(collected, dtype=np.float32))
        atomic_save_json(
            checkpoint_path,
            expected_checkpoint | {'next_idx': next_index},
        )
        print(f'Embedded {next_index}/{len(texts)}', flush=True)

    raw_embeddings = np.asarray(collected, dtype=np.float32)
    if raw_embeddings.shape != (len(texts), RAW_DIM):
        raise RuntimeError(
            f'Expected raw shape {(len(texts), RAW_DIM)}, got {raw_embeddings.shape}'
        )

    pca = PCA(n_components=PCA_DIM, random_state=42)
    reduced = pca.fit_transform(raw_embeddings)
    explained_variance = float(pca.explained_variance_ratio_.sum())

    atomic_save_npy(embedding_path, reduced)
    atomic_save_npy(ids_path, arxiv_ids)
    atomic_save_json(
        metadata_path,
        {
            'model_name': MODEL_NAME,
            'raw_embedding_dim': RAW_DIM,
            'embedding_dim': PCA_DIM,
            'max_seq_length': MAX_SEQ_LENGTH,
            'normalized_before_pca': True,
            'reduction': 'PCA',
            'pca_explained_variance': explained_variance,
            'corpus_size': len(texts),
            'corpus_fingerprint': corpus_hash,
        },
    )
    with pca_path.with_suffix('.pkl.tmp').open('wb') as handle:
        pickle.dump(pca, handle)
    os.replace(pca_path.with_suffix('.pkl.tmp'), pca_path)

    checkpoint_path.unlink(missing_ok=True)
    raw_path.unlink(missing_ok=True)
    print(f'Saved {embedding_path}: {reduced.shape}')
    print(f'PCA explained variance: {explained_variance:.2%}')


if __name__ == '__main__':
    main()
