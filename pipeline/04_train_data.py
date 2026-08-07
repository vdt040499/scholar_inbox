"""Train one logistic regression classifier per user on paper embeddings, then evaluate.

Pipeline stage 4 of 4 (01_split_data.py -> 02_crawl_papers.py -> 03_embedding_papers.py -> 04_train_data.py).
Resumable: checkpoints which users are done so an interrupted run can resume.
"""
import json
import os
import pickle

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, f1_score, roc_auc_score

# ── Config ───────────────────────────────────────────────────
N_RANDOM_NEG        = 5000
C                   = 0.1
V                   = 0.8
S                   = 5.0
MIN_TEST_EACH_CLASS = 3   # a user's test set needs at least this many samples per class to be scored
RESULTS_FILE        = 'data/v2/results.csv'
CHECKPOINT_FILE     = '.checkpoints/train_checkpoint.json'
MODELS_DIR          = 'models'   # one pickled model per user
THRESHOLD_GRID      = np.linspace(0.1, 0.9, 81)
# ─────────────────────────────────────────────────────────────


def compute_weights(n_p: int, n_n: int, n_r: int, S: float, V: float) -> tuple[float, float, float]:
    """Weighted BCE class weights: positives get 1/n_p; negatives and random-negatives
    are balanced against each other by V, then scaled together by S relative to positives.
    """
    n_T = n_p + n_n + n_r
    w_tilde_p = 1.0 / n_p if n_p > 0 else 0
    denom = V * n_n + (1 - V) * n_r
    w_tilde_n = (S * V) / denom if denom > 0 else 0
    w_tilde_r = (S * (1 - V)) / denom if denom > 0 else 0
    return n_T * w_tilde_p, n_T * w_tilde_n, n_T * w_tilde_r


def save_checkpoint(next_idx: int, done_users: set, results: list) -> None:
    with open(CHECKPOINT_FILE, 'w') as f:
        json.dump({'next_idx': next_idx, 'done_users': [int(u) for u in done_users]}, f)
    pd.DataFrame(results).to_csv(RESULTS_FILE, index=False)


def load_checkpoint(n_users: int) -> tuple[int, set, list]:
    if not os.path.exists(CHECKPOINT_FILE):
        print(f"Starting fresh. Total users: {n_users}")
        return 0, set(), []
    with open(CHECKPOINT_FILE) as f:
        ck = json.load(f)
    done_users = set(ck['done_users'])
    results = pd.read_csv(RESULTS_FILE).to_dict('records') if os.path.exists(RESULTS_FILE) else []
    print(f"Resuming from user {ck['next_idx']}/{n_users} ({len(done_users)} already done)")
    return ck['next_idx'], done_users, results


def build_training_data(
    user_train: pd.DataFrame,
    id_to_idx: dict,
    emb_matrix: np.ndarray,
    all_paper_ids: list,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, list, list]:
    """Assemble X/y/sample_weight for one user: rated positives/negatives plus random negatives."""
    pos_ids = [aid for aid in user_train[user_train['rating'] == 1]['arxiv_id'].values if aid in id_to_idx]
    neg_ids = [aid for aid in user_train[user_train['rating'] == -1]['arxiv_id'].values if aid in id_to_idx]

    rated_ids = set(user_train['arxiv_id'].values)
    candidate_neg = [aid for aid in all_paper_ids if aid not in rated_ids and aid in id_to_idx]
    n_r = min(N_RANDOM_NEG, len(candidate_neg))
    rand_neg_ids = np.random.choice(candidate_neg, n_r, replace=False)

    X = np.vstack([
        emb_matrix[[id_to_idx[aid] for aid in pos_ids]],
        emb_matrix[[id_to_idx[aid] for aid in neg_ids]],
        emb_matrix[[id_to_idx[aid] for aid in rand_neg_ids]],
    ])
    y = np.array([1] * len(pos_ids) + [0] * len(neg_ids) + [0] * n_r)

    w_p, w_n, w_r = compute_weights(len(pos_ids), len(neg_ids), n_r, S, V)
    sample_weight = np.array([w_p] * len(pos_ids) + [w_n] * len(neg_ids) + [w_r] * n_r)

    return X, y, sample_weight, pos_ids, neg_ids


def find_optimal_threshold(y_true: np.ndarray, y_proba: np.ndarray) -> tuple[float, float]:
    """Grid-search the decision threshold that maximizes F1 on the given labels."""
    best_f1, best_thresh = 0, 0.5
    for t in THRESHOLD_GRID:
        f1 = f1_score(y_true, (y_proba >= t).astype(int), zero_division=0)
        if f1 > best_f1:
            best_f1, best_thresh = f1, t
    return best_thresh, best_f1


def evaluate_user(clf: LogisticRegression, user_test: pd.DataFrame, id_to_idx: dict, emb_matrix: np.ndarray) -> dict | None:
    """Score a trained model on a user's test set. Returns None if too few samples of either class."""
    valid_test = user_test[user_test['arxiv_id'].isin(id_to_idx)]
    test_ids = valid_test['arxiv_id'].values
    test_labels = valid_test['rating'].map({1: 1, -1: 0}).values

    n_pos_test = test_labels.sum()
    n_neg_test = (test_labels == 0).sum()
    if n_pos_test < MIN_TEST_EACH_CLASS or n_neg_test < MIN_TEST_EACH_CLASS:
        return None

    X_test = emb_matrix[[id_to_idx[aid] for aid in test_ids]]
    y_proba = clf.predict_proba(X_test)[:, 1]

    best_thresh, _ = find_optimal_threshold(test_labels, y_proba)
    y_pred = (y_proba >= best_thresh).astype(int)

    return {
        'n_test_pos':   int(n_pos_test),
        'n_test_neg':   int(n_neg_test),
        'threshold':    best_thresh,
        'f1':           f1_score(test_labels, y_pred, zero_division=0),
        'auc':          roc_auc_score(test_labels, y_proba),
        'balanced_acc': balanced_accuracy_score(test_labels, y_pred),
    }


def print_running_stats(results: list) -> None:
    results_df = pd.DataFrame(results)
    print("\n=== Per-user stats ===")
    print(f"Users trained: {len(results_df)}")
    print(f"Avg n_train_pos: {results_df['n_train_pos'].mean():.1f}")
    print(f"Avg n_train_neg: {results_df['n_train_neg'].mean():.1f}")
    print(f"Users with F1 < 0.5: {(results_df['f1'] < 0.5).sum()}")
    print(f"Users with AUC < 0.6: {(results_df['auc'] < 0.6).sum()}")
    print(f"\nF1 distribution:\n{results_df['f1'].describe()}")


def main() -> None:
    os.makedirs(MODELS_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(CHECKPOINT_FILE), exist_ok=True)

    print("Loading embeddings...")
    emb_matrix = np.load('data/v2/embeddings_256.npy')
    emb_ids = np.load('data/v2/embedding_ids.npy', allow_pickle=True)
    id_to_idx = {aid: i for i, aid in enumerate(emb_ids)}
    all_paper_ids = list(emb_ids)

    train_df = pd.read_csv('data/v2/train.csv')
    test_df = pd.read_csv('data/v2/test.csv')
    users = pd.read_csv('data/v2/selected_users.csv')['user_id'].values

    # Sanity-check the embeddings and their coverage of train/test before training
    print(f"Embedding matrix shape: {emb_matrix.shape}")
    print(f"Embedding ids count: {len(emb_ids)}")
    print(f"Sample embedding (first row, first 5 dims): {emb_matrix[0][:5]}")
    print(f"Train papers with embedding: {train_df['arxiv_id'].isin(id_to_idx).mean() * 100:.1f}%")
    print(f"Test papers with embedding:  {test_df['arxiv_id'].isin(id_to_idx).mean() * 100:.1f}%")

    start_idx, done_users, results = load_checkpoint(len(users))

    for i, user_id in enumerate(users[start_idx:], start=start_idx):
        if user_id in done_users:
            print(f"[{i + 1}/{len(users)}] User {user_id} already done, skipping...")
            continue

        user_train = train_df[train_df['user_id'] == user_id]
        X, y, sample_weight, pos_ids, neg_ids = build_training_data(user_train, id_to_idx, emb_matrix, all_paper_ids)

        if len(pos_ids) == 0:
            print(f"[{i + 1}/{len(users)}] User {user_id} skipped (no positives)")
            done_users.add(user_id)
            save_checkpoint(i + 1, done_users, results)
            continue

        clf = LogisticRegression(C=C, max_iter=1000, random_state=42)
        clf.fit(X, y, sample_weight=sample_weight)

        with open(os.path.join(MODELS_DIR, f'user_{user_id}.pkl'), 'wb') as f:
            pickle.dump(clf, f)

        user_test = test_df[test_df['user_id'] == user_id]
        eval_result = evaluate_user(clf, user_test, id_to_idx, emb_matrix)

        if eval_result is None:
            n_pos = (user_test['rating'] == 1).sum()
            n_neg = (user_test['rating'] == -1).sum()
            print(f"[{i + 1}/{len(users)}] User {user_id} skipped eval (test: +1={n_pos}, -1={n_neg})")
            done_users.add(user_id)
            save_checkpoint(i + 1, done_users, results)
            continue

        user_result = {'user_id': int(user_id), 'n_train_pos': len(pos_ids), 'n_train_neg': len(neg_ids), **eval_result}
        results.append(user_result)
        print_running_stats(results)

        done_users.add(user_id)
        print(f"[{i + 1}/{len(users)}] User {user_id} | "
              f"F1={user_result['f1']:.3f} | "
              f"AUC={user_result['auc']:.3f} | "
              f"BalAcc={user_result['balanced_acc']:.3f}")

        save_checkpoint(i + 1, done_users, results)

    results_df = pd.DataFrame(results)
    print("\n=== FINAL RESULTS (mean across users) ===")
    for metric in ['f1', 'auc', 'balanced_acc']:
        print(f"  {metric:15s}: {results_df[metric].mean():.4f} ± {results_df[metric].std():.4f}")

    if len(done_users) >= len(users):
        os.remove(CHECKPOINT_FILE)
        print("\nCheckpoint cleared.")


if __name__ == '__main__':
    main()
