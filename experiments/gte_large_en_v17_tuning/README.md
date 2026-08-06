# Reproducible GTE v1.5 training snapshot

Despite the directory's historical `v17` label, the embedding model used here
is `Alibaba-NLP/gte-large-en-v1.5`, matching the experiment that produced the
reported results.

## Install

The requirements file pins the exact library versions used for the verified
run below.

```bash
uv pip install --python .venv/bin/python \
  -r experiments/gte_large_en_v17_tuning/requirements.txt
```

## Run training with the existing verified embeddings

```bash
.venv/bin/python experiments/gte_large_en_v17_tuning/train_data.py
```

The script automatically uses `data/v2/embeddings_256.npy` when local artifacts
have not been generated. Expected results across 100 users and seeds 42-44:

```text
F1 ~= 0.8080
```

This is the historical evaluation method requested. It chooses the threshold
using test labels.

## Rebuild embeddings, then train

```bash
.venv/bin/python experiments/gte_large_en_v17_tuning/embedding_papers.py
.venv/bin/python experiments/gte_large_en_v17_tuning/train_data.py
```

Embedding configuration:

- `Alibaba-NLP/gte-large-en-v1.5`
- title and abstract combined
- normalized 1024-dimensional raw vectors
- PCA to 256 dimensions with `random_state=42`
- expected corpus fingerprint:
  `736b32666f1eea25f09a3e67aee3d6e67085a0c1586640353e380dad3b3ced6a`

Training configuration:

- Logistic Regression `C=0.3`
- negative scale `S=1.25`
- explicit-negative share `V=0.995`
- 5,000 random negatives per user
- seeds 42, 43, and 44

Outputs stay inside this directory: `legacy_results.csv`, `summary.json`, and
`user_models/`.
