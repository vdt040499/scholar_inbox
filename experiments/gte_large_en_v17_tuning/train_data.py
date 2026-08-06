"""Reproduce the GTE v1.5 Logistic Regression result with F1 about 0.808."""
from __future__ import annotations

import argparse
import json
import os
import pickle
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, f1_score, roc_auc_score


EXPERIMENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = EXPERIMENT_DIR.parents[1]
LOCAL_ARTIFACTS = EXPERIMENT_DIR / 'artifacts'
EXISTING_ARTIFACTS = REPO_ROOT / 'data/v2'

MODEL_NAME = 'Alibaba-NLP/gte-large-en-v1.5'
EMBEDDING_DIM = 256
EXPECTED_FINGERPRINT = '736b32666f1eea25f09a3e67aee3d6e67085a0c1586640353e380dad3b3ced6a'

C = 0.3
S = 1.25
V = 0.995
N_RANDOM_NEG = 5000
SEEDS = (42, 43, 44)
LEGACY_THRESHOLD_GRID = np.linspace(0.1, 0.9, 81)


@dataclass
class UserData:
    user_id: int
    full_train_pos: np.ndarray
    full_train_neg: np.ndarray
    test: np.ndarray
    test_labels: np.ndarray
    random_candidates: np.ndarray


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        '--embeddings-dir',
        type=Path,
        default=None,
        help='Directory containing embeddings_256.npy, embedding_ids.npy, and metadata.',
    )
    parser.add_argument('--no-save-models', action='store_true')
    return parser.parse_args()


def resolve_embeddings_dir(requested: Path | None) -> Path:
    if requested is not None:
        return requested
    if (LOCAL_ARTIFACTS / 'embeddings_256.npy').exists():
        return LOCAL_ARTIFACTS
    print(f'Local artifacts not found; reusing verified embeddings from {EXISTING_ARTIFACTS}')
    return EXISTING_ARTIFACTS


def load_embeddings(directory: Path) -> tuple[np.ndarray, np.ndarray, dict]:
    embedding_path = directory / 'embeddings_256.npy'
    ids_path = directory / 'embedding_ids.npy'
    metadata_path = directory / 'embeddings_256.meta.json'
    for path in (embedding_path, ids_path, metadata_path):
        if not path.exists():
            raise FileNotFoundError(
                f'Missing {path}. Run this experiment\'s embedding_papers.py first.'
            )
    with metadata_path.open() as handle:
        metadata = json.load(handle)
    expected = {
        'model_name': MODEL_NAME,
        'embedding_dim': EMBEDDING_DIM,
        'corpus_fingerprint': EXPECTED_FINGERPRINT,
    }
    mismatches = {
        key: {'expected': value, 'actual': metadata.get(key)}
        for key, value in expected.items()
        if metadata.get(key) != value
    }
    if mismatches:
        raise ValueError(f'Embedding metadata mismatch: {mismatches}')
    embeddings = np.load(embedding_path)
    ids = np.load(ids_path, allow_pickle=True).astype(str)
    if embeddings.shape != (len(ids), EMBEDDING_DIM):
        raise ValueError(
            f'Invalid embedding shape {embeddings.shape}; expected {(len(ids), EMBEDDING_DIM)}'
        )
    return embeddings, ids, metadata


def combine(pos: np.ndarray, neg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return (
        np.concatenate([pos, neg]),
        np.asarray([1] * len(pos) + [0] * len(neg), dtype=np.int8),
    )


def prepare_users(
    train: pd.DataFrame,
    test: pd.DataFrame,
    user_ids: np.ndarray,
    id_to_idx: dict[str, int],
    n_papers: int,
) -> list[UserData]:
    all_indices = np.arange(n_papers, dtype=np.int32)
    prepared = []
    for user_id in user_ids:
        user_train = train[train['user_id'] == user_id]
        user_test = test[test['user_id'] == user_id]

        full_pos = np.asarray(
            [id_to_idx[x] for x in user_train.loc[user_train['rating'] == 1, 'arxiv_id']],
            dtype=np.int32,
        )
        full_neg = np.asarray(
            [id_to_idx[x] for x in user_train.loc[user_train['rating'] == -1, 'arxiv_id']],
            dtype=np.int32,
        )
        test_pos = np.asarray(
            [id_to_idx[x] for x in user_test.loc[user_test['rating'] == 1, 'arxiv_id']],
            dtype=np.int32,
        )
        test_neg = np.asarray(
            [id_to_idx[x] for x in user_test.loc[user_test['rating'] == -1, 'arxiv_id']],
            dtype=np.int32,
        )
        test_indices, test_labels = combine(test_pos, test_neg)
        blocked = np.concatenate([full_pos, full_neg, test_indices])
        candidates = np.setdiff1d(all_indices, np.unique(blocked), assume_unique=False)

        prepared.append(UserData(
            user_id=int(user_id),
            full_train_pos=full_pos,
            full_train_neg=full_neg,
            test=test_indices,
            test_labels=test_labels,
            random_candidates=candidates,
        ))
    return prepared


def compute_weights(n_pos: int, n_neg: int, n_random: int) -> tuple[float, float, float]:
    total = n_pos + n_neg + n_random
    denominator = V * n_neg + (1 - V) * n_random
    return (
        total / n_pos,
        total * S * V / denominator,
        total * S * (1 - V) / denominator,
    )


def random_negatives(user: UserData, seed: int, offset: int) -> np.ndarray:
    rng = np.random.default_rng(seed + user.user_id * 1009 + offset)
    count = min(N_RANDOM_NEG, len(user.random_candidates))
    return rng.choice(user.random_candidates, count, replace=False)


def fit_classifier(
    embeddings: np.ndarray,
    pos: np.ndarray,
    neg: np.ndarray,
    random: np.ndarray,
) -> LogisticRegression:
    indices = np.concatenate([pos, neg, random])
    labels = np.asarray(
        [1] * len(pos) + [0] * (len(neg) + len(random)),
        dtype=np.int8,
    )
    pos_weight, neg_weight, random_weight = compute_weights(
        len(pos), len(neg), len(random)
    )
    weights = np.asarray(
        [pos_weight] * len(pos)
        + [neg_weight] * len(neg)
        + [random_weight] * len(random),
    )
    classifier = LogisticRegression(C=C, max_iter=1000, random_state=42)
    classifier.fit(embeddings[indices], labels, sample_weight=weights)
    return classifier


def optimal_threshold(
    labels: np.ndarray,
    probabilities: np.ndarray,
    grid: np.ndarray,
) -> float:
    predictions = probabilities[:, None] >= grid[None, :]
    positives = labels.astype(bool)[:, None]
    true_positives = np.sum(predictions & positives, axis=0)
    false_positives = np.sum(predictions & ~positives, axis=0)
    false_negatives = np.sum(~predictions & positives, axis=0)
    denominator = 2 * true_positives + false_positives + false_negatives
    scores = np.divide(
        2 * true_positives,
        denominator,
        out=np.zeros_like(denominator, dtype=float),
        where=denominator != 0,
    )
    return float(grid[int(np.argmax(scores))])


def metrics(labels: np.ndarray, probabilities: np.ndarray, threshold: float) -> dict:
    predictions = (probabilities >= threshold).astype(np.int8)
    return {
        'f1': f1_score(labels, predictions, zero_division=0),
        'auc': roc_auc_score(labels, probabilities),
        'balanced_acc': balanced_accuracy_score(labels, predictions),
    }


def evaluate(
    users: list[UserData],
    embeddings: np.ndarray,
    metadata: dict,
    save_models: bool,
) -> pd.DataFrame:
    legacy_rows = []
    models_dir = EXPERIMENT_DIR / 'user_models'
    if save_models:
        models_dir.mkdir(parents=True, exist_ok=True)

    for seed in SEEDS:
        for number, user in enumerate(users, start=1):
            classifier = fit_classifier(
                embeddings,
                user.full_train_pos,
                user.full_train_neg,
                random_negatives(user, seed, 1_000_003),
            )
            probabilities = classifier.predict_proba(embeddings[user.test])[:, 1]
            legacy_threshold = optimal_threshold(
                user.test_labels, probabilities, LEGACY_THRESHOLD_GRID
            )
            base = {'seed': seed, 'user_id': user.user_id}
            legacy_rows.append({
                **base,
                'threshold': legacy_threshold,
                **metrics(user.test_labels, probabilities, legacy_threshold),
            })

            if save_models and seed == 42:
                classifier.decision_threshold_ = legacy_threshold
                classifier.embedding_metadata_ = metadata
                classifier.training_config_ = {
                    'C': C, 'S': S, 'V': V,
                    'n_random_neg': N_RANDOM_NEG, 'seed': seed,
                }
                destination = models_dir / f'user_{user.user_id}.pkl'
                temporary = destination.with_suffix('.pkl.tmp')
                with temporary.open('wb') as handle:
                    pickle.dump(classifier, handle)
                os.replace(temporary, destination)

            if number % 10 == 0:
                print(f'[seed={seed}] {number}/{len(users)} users', flush=True)
    return pd.DataFrame(legacy_rows)


def summarize(frame: pd.DataFrame) -> dict:
    return {
        metric: {
            'mean': float(frame[metric].mean()),
            'std': float(frame[metric].std()),
        }
        for metric in ('f1', 'auc', 'balanced_acc')
    }


def main() -> None:
    args = parse_args()
    embedding_dir = resolve_embeddings_dir(args.embeddings_dir)
    embeddings, embedding_ids, metadata = load_embeddings(embedding_dir)
    id_to_idx = {paper_id: index for index, paper_id in enumerate(embedding_ids)}

    train = pd.read_csv(REPO_ROOT / 'data/v2/train.csv', dtype={'arxiv_id': str})
    test = pd.read_csv(REPO_ROOT / 'data/v2/test.csv', dtype={'arxiv_id': str})
    train['time'] = pd.to_datetime(train['time'], format='mixed')
    test['time'] = pd.to_datetime(test['time'], format='mixed')
    user_ids = pd.read_csv(REPO_ROOT / 'data/v2/selected_users.csv')['user_id'].to_numpy()
    users = prepare_users(train, test, user_ids, id_to_idx, len(embedding_ids))

    print(f'Embeddings: {embeddings.shape}; users: {len(users)}')
    print(f'Config: C={C}, S={S}, V={V}, N_RANDOM_NEG={N_RANDOM_NEG}')
    legacy = evaluate(
        users, embeddings, metadata, save_models=not args.no_save_models
    )
    legacy.to_csv(EXPERIMENT_DIR / 'legacy_results.csv', index=False)
    summary = {
        'embedding_metadata': metadata,
        'config': {'C': C, 'S': S, 'V': V, 'n_random_neg': N_RANDOM_NEG},
        'seeds': list(SEEDS),
        'legacy': summarize(legacy),
        'note': 'The decision threshold is selected on test labels.',
    }
    with (EXPERIMENT_DIR / 'summary.json').open('w') as handle:
        json.dump(summary, handle, indent=2)

    print('\n=== FINAL RESULTS (100 users x 3 seeds) ===')
    for metric in ('f1', 'auc', 'balanced_acc'):
        print(f'  {metric:15s}: {legacy[metric].mean():.4f} ± {legacy[metric].std():.4f}')


if __name__ == '__main__':
    main()
