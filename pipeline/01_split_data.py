"""Select a balanced user pool from rated_papers.csv and build train/test/papers_list for data/v2.

Pipeline stage 1 of 4 (01_split_data.py -> 02_crawl_papers.py -> 03_embedding_papers.py -> 04_train_data.py).
"""
import numpy as np
import pandas as pd

# ── Config ───────────────────────────────────────────────────
DATA_DIR       = 'data/v2'
MIN_RATINGS    = 150
MAX_RATINGS    = 300
MIN_UP_RATIO   = 0.4
MAX_UP_RATIO   = 0.6
N_USERS        = 100
N_TOTAL_PAPERS = 10000
MIN_TEST_EACH_CLASS = 3
USER_SEED      = 86
PAPER_SEED     = 42
# ─────────────────────────────────────────────────────────────


def load_ratings(data_dir: str) -> pd.DataFrame:
    """Load raw ratings and parse timestamps."""
    df = pd.read_csv(f'{data_dir}/rated_papers.csv')
    df['time'] = pd.to_datetime(df['time'], format='mixed')
    return df


def select_users(df: pd.DataFrame) -> np.ndarray:
    """Pick a reproducible pool of users with enough ratings and a balanced upvote ratio."""
    rating_counts = df.groupby('user_id').size()
    candidates = rating_counts[
        (rating_counts >= MIN_RATINGS) & (rating_counts <= MAX_RATINGS)
    ].index
    print(f"Pool: {len(candidates)} users with {MIN_RATINGS}-{MAX_RATINGS} ratings")

    up_ratio = df[df['user_id'].isin(candidates)].groupby('user_id').apply(
        lambda x: (x['rating'] == 1).mean(), include_groups=False
    )
    balanced = up_ratio[(up_ratio >= MIN_UP_RATIO) & (up_ratio <= MAX_UP_RATIO)].index
    print(f"After balance filter: {len(balanced)} users")

    np.random.seed(USER_SEED)
    selected = np.random.choice(balanced, min(N_USERS, len(balanced)), replace=False)

    print(f"Selected: {len(selected)} users")
    print(f"Avg ratings/user: {rating_counts[selected].mean():.1f}")
    return selected


def split_train_test(rated_subset: pd.DataFrame, selected_users: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame]:
    """80/20 time-based split, done separately per rating class.

    Splitting on the user's full timeline at once can leave the most recent 20%
    almost entirely one class if a user's rating behavior shifts over time,
    starving the test set of the other class. Splitting per class keeps the
    train-precedes-test time ordering within each class while guaranteeing
    both classes show up in test for every user that passed the balance filter.
    """
    train_rows, test_rows = [], []
    for user_id in selected_users:
        user_df = rated_subset[rated_subset['user_id'] == user_id]
        for rating_value in (1, -1):
            class_df = user_df[user_df['rating'] == rating_value].sort_values('time')
            split_idx = int(len(class_df) * 0.8)
            train_rows.append(class_df.iloc[:split_idx])
            test_rows.append(class_df.iloc[split_idx:])

    train_df = pd.concat(train_rows).reset_index(drop=True)
    test_df = pd.concat(test_rows).reset_index(drop=True)

    tr_up = (train_df['rating'] == 1).sum()
    te_up = (test_df['rating'] == 1).sum()
    print(f"Train: {len(train_df)} rows | +1={tr_up} ({tr_up / len(train_df) * 100:.1f}%)")
    print(f"Test:  {len(test_df)} rows  | +1={te_up} ({te_up / len(test_df) * 100:.1f}%)")

    _check_time_leakage(train_df, test_df, selected_users)
    _check_test_class_balance(test_df, selected_users)
    return train_df, test_df


def _check_time_leakage(train_df: pd.DataFrame, test_df: pd.DataFrame, selected_users: np.ndarray) -> None:
    """Verify that, per (user, class), every train timestamp precedes every test timestamp."""
    leakage = sum(
        1
        for uid in selected_users
        for rating_value in (1, -1)
        if len(train_df[(train_df['user_id'] == uid) & (train_df['rating'] == rating_value)]) > 0
        and len(test_df[(test_df['user_id'] == uid) & (test_df['rating'] == rating_value)]) > 0
        and train_df[(train_df['user_id'] == uid) & (train_df['rating'] == rating_value)]['time'].max()
        >= test_df[(test_df['user_id'] == uid) & (test_df['rating'] == rating_value)]['time'].min()
    )
    print(f"Time leakage: {leakage} (user, class) pairs (should be 0)")


def _check_test_class_balance(test_df: pd.DataFrame, selected_users: np.ndarray) -> None:
    """Flag users whose test set has fewer than MIN_TEST_EACH_CLASS samples in either class."""
    min_test_class = test_df.groupby(['user_id', 'rating']).size().unstack(fill_value=0).min(axis=1)
    below_threshold = (min_test_class < MIN_TEST_EACH_CLASS).sum()
    print(f"Users with < {MIN_TEST_EACH_CLASS} test samples in either class: {below_threshold}/{len(selected_users)}")


def build_papers_list(df: pd.DataFrame, rated_paper_ids: set) -> pd.DataFrame:
    """Union of rated papers plus a random sample of unrated papers, padded up to N_TOTAL_PAPERS.

    If the rated pool alone already exceeds N_TOTAL_PAPERS, no padding is sampled
    and the list is simply the full rated set.
    """
    all_papers = set(df['arxiv_id'].unique())
    unrated = list(all_papers - rated_paper_ids)
    need = N_TOTAL_PAPERS - len(rated_paper_ids)

    np.random.seed(PAPER_SEED)
    sampled = np.random.choice(unrated, max(need, 0), replace=False)
    all_paper_ids = rated_paper_ids | set(sampled)

    papers_df = pd.DataFrame({
        'arxiv_id': list(all_paper_ids),
        'is_rated': [1 if p in rated_paper_ids else 0 for p in all_paper_ids],
    })
    print(f"Papers list: {len(papers_df)} total")
    return papers_df


def main() -> None:
    print("=== Loading data ===")
    df = load_ratings(DATA_DIR)

    selected_users = select_users(df)
    rated_subset = df[df['user_id'].isin(selected_users)].copy()
    rated_paper_ids = set(rated_subset['arxiv_id'].unique())
    print(f"Unique rated papers: {len(rated_paper_ids)}")

    up = (rated_subset['rating'] == 1).sum()
    down = (rated_subset['rating'] == -1).sum()
    print(f"Upvote: {up} ({up / len(rated_subset) * 100:.1f}%) | Downvote: {down} ({down / len(rated_subset) * 100:.1f}%)")

    print("\n=== Train/test split (80/20 by time, per class) ===")
    train_df, test_df = split_train_test(rated_subset, selected_users)

    papers_df = build_papers_list(df, rated_paper_ids)

    train_df.to_csv(f'{DATA_DIR}/train.csv', index=False)
    test_df.to_csv(f'{DATA_DIR}/test.csv', index=False)
    papers_df.to_csv(f'{DATA_DIR}/papers_list.csv', index=False)
    pd.DataFrame({'user_id': selected_users}).to_csv(f'{DATA_DIR}/selected_users.csv', index=False)

    print(f"\n=== Saved to {DATA_DIR}/: train.csv, test.csv, papers_list.csv, selected_users.csv ===")


if __name__ == '__main__':
    main()
