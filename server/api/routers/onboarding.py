from typing import Optional

from fastapi import APIRouter, Request

from server import config
from server.api.schemas import OnboardingPaperOut

router = APIRouter()


@router.get('/onboarding/papers', response_model=list[OnboardingPaperOut])
def get_onboarding_papers(request: Request, n: int = config.ONBOARDING_PAPER_COUNT, user_id: Optional[int] = None) -> list[OnboardingPaperOut]:
    """Sample candidate papers for a new user to rate during cold-start.

    Drawn from the offline data/v2 pool, restricted to papers that real users
    historically rated (is_rated == 1) rather than the random unrated padding —
    a more representative "pick what you like" set for a brand-new user. These
    papers already have embeddings in data/v2/embeddings_256.npy, so rating them
    is enough for the next nightly retrain — no re-embedding needed.
    """
    df = request.app.state.v2_papers_df
    pool = df[df['is_rated'] == 1]

    if user_id is not None:
        conn = request.app.state.db
        already_rated = {
            row[0] for row in conn.execute('SELECT arxiv_id FROM ratings WHERE user_id = ?', (user_id,)).fetchall()
        }
        pool = pool[~pool['arxiv_id'].isin(already_rated)]

    sample = pool.sample(n=min(n, len(pool)))
    return [
        OnboardingPaperOut(
            arxiv_id=row.arxiv_id,
            title=row.title,
            abstract=row.abstract,
            url=f'https://arxiv.org/abs/{row.arxiv_id}',
        )
        for row in sample.itertuples()
    ]
