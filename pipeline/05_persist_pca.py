"""One-off: persist the fitted PCA object used by data/v2, so the live server can
transform newly crawled papers into the exact same 256-dim space as the ~200
already-trained per-user models — instead of refitting PCA on tiny nightly
batches, which would silently put new papers in a different vector space.

Additive only: reads data/v2/ (read-only) and writes exclusively under
server/store/. Never touches pipeline/01-04.py or anything in data/.

The raw (pre-PCA) 1024-dim GTE embeddings from the original data/v2 run were
never persisted (pipeline/03_embedding_papers.py deletes its checkpoint/temp
files on success) — so the only way to recover a matching PCA transform is to
deterministically re-embed data/v2's corpus and refit, then verify the refit
reproduces data/v2/embeddings_256.npy closely before trusting it.
"""
import importlib.util
import json
import os
import pickle

import numpy as np
from sklearn.decomposition import PCA

# ── Config ───────────────────────────────────────────────────
V2_PAPERS_METADATA = 'data/v2/papers_metadata.csv'
V2_EMBEDDINGS       = 'data/v2/embeddings_256.npy'
V2_EMBEDDING_IDS    = 'data/v2/embedding_ids.npy'
PCA_OUT             = 'server/store/pca_256.pkl'
REPORT_OUT          = 'server/store/pca_fit_report.json'
VERIFY_TOLERANCE    = 1e-3   # mean_abs_diff below this counts as "verified"
# ─────────────────────────────────────────────────────────────


def load_embedding_module():
    """Dynamically import pipeline/03_embedding_papers.py (not a valid module name for `import`)."""
    spec = importlib.util.spec_from_file_location('embedding_papers_03', 'pipeline/03_embedding_papers.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def reembed_v2_corpus(emb_mod) -> tuple[np.ndarray, np.ndarray]:
    """Re-embed data/v2's corpus exactly as pipeline/03 did (same model, batching, checkpointing),
    just stopping before the PCA step so we can fit-and-verify PCA ourselves.

    Deliberately does NOT clean up emb_mod's checkpoint/raw-temp files here — a ~100-minute
    re-embedding run is expensive to redo, so the checkpoint must survive until the PCA fit
    (main()'s next step) has actually succeeded, in case that step crashes. Only main() clears
    it, and only after server/store/pca_256.pkl is written.
    """
    os.makedirs(os.path.dirname(emb_mod.CHECKPOINT_FILE), exist_ok=True)
    device = emb_mod.detect_device()

    arxiv_ids, texts = emb_mod.load_corpus(V2_PAPERS_METADATA)
    total = len(texts)
    print(f"Re-embedding {total} papers from {V2_PAPERS_METADATA} (device={device})...")

    start_idx, all_embeddings = emb_mod.load_checkpoint(total)
    print(f"Loading {emb_mod.MODEL_NAME}...")
    model = emb_mod.SentenceTransformer(emb_mod.MODEL_NAME, device=device)

    raw = emb_mod.embed_corpus(model, texts, start_idx, all_embeddings)  # shape (N, 1024)
    return np.asarray(arxiv_ids), raw


def fit_and_verify(raw: np.ndarray, ids: np.ndarray) -> tuple[PCA, dict]:
    """Fit PCA on the freshly re-embedded raw vectors, then compare against the
    existing data/v2/embeddings_256.npy (aligned by arxiv_id) to check whether
    the refit lands new papers in essentially the same space as the original.
    """
    pca = PCA(n_components=256, random_state=42)
    refit_256 = pca.fit_transform(raw)

    orig_256 = np.load(V2_EMBEDDINGS)
    orig_ids = np.load(V2_EMBEDDING_IDS, allow_pickle=True)
    orig_by_id = {aid: orig_256[i] for i, aid in enumerate(orig_ids)}

    common = [i for i, aid in enumerate(ids) if aid in orig_by_id]
    refit_common = refit_256[common]
    orig_common = np.array([orig_by_id[ids[i]] for i in common])

    abs_diff = np.abs(refit_common - orig_common)
    mean_abs_diff = float(abs_diff.mean())
    max_abs_diff = float(abs_diff.max())
    verified = mean_abs_diff < VERIFY_TOLERANCE

    report = {
        'n_papers':                     int(len(ids)),
        'n_compared':                   int(len(common)),
        'explained_variance_ratio_sum': float(pca.explained_variance_ratio_.sum()),
        'mean_abs_diff':                mean_abs_diff,
        'max_abs_diff':                 max_abs_diff,
        'tolerance':                    VERIFY_TOLERANCE,
        'verified':                     verified,
    }
    return pca, report


def main() -> None:
    os.makedirs('server/store', exist_ok=True)

    emb_mod = load_embedding_module()
    ids, raw = reembed_v2_corpus(emb_mod)

    print("\nFitting PCA (1024 -> 256) and verifying against data/v2/embeddings_256.npy...")
    pca, report = fit_and_verify(raw, ids)

    with open(PCA_OUT, 'wb') as f:
        pickle.dump(pca, f)
    with open(REPORT_OUT, 'w') as f:
        json.dump(report, f, indent=2)

    print(f"\nSaved: {PCA_OUT}")
    print(f"Saved: {REPORT_OUT}")
    print(json.dumps(report, indent=2))

    # Only now — after the PCA artifacts are safely on disk — is it safe to drop the
    # expensive-to-recompute raw embeddings checkpoint.
    if os.path.exists(emb_mod.CHECKPOINT_FILE):
        os.remove(emb_mod.CHECKPOINT_FILE)
    if os.path.exists(emb_mod.RAW_TEMP_FILE):
        os.remove(emb_mod.RAW_TEMP_FILE)

    if not report['verified']:
        print(
            "\n⚠ WARNING: refit PCA did not closely reproduce data/v2/embeddings_256.npy "
            f"(mean_abs_diff={report['mean_abs_diff']:.6f} >= tolerance={VERIFY_TOLERANCE}).\n"
            "Do NOT assume this PCA is interchangeable with the space the ~200 baseline models\n"
            "were trained on. Fallback: use this PCA only for live-only retrains written to\n"
            "server/store/models/*.pkl — never overwrite models/*.pkl or data/v2/."
        )


if __name__ == '__main__':
    main()
