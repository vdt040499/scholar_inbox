from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request, status

from server.api.deps import is_valid_user, paper_exists
from server.api.schemas import RatedPaperOut, RatedPapersOut, RatingIn, RatingOut

router = APIRouter()


@router.post('/ratings', response_model=RatingOut, status_code=status.HTTP_202_ACCEPTED)
def create_rating(rating: RatingIn, request: Request) -> RatingOut:
    """Queue a thumbs up/down for the next nightly retrain — never touches a model directly."""
    if not is_valid_user(request, rating.user_id):
        raise HTTPException(status_code=404, detail='Unknown user_id')
    if not paper_exists(request, rating.arxiv_id):
        raise HTTPException(status_code=404, detail='Unknown arxiv_id')

    conn = request.app.state.db

    conn.execute(
        '''
        INSERT INTO ratings (user_id, arxiv_id, rating, rated_at, processed_at)
        VALUES (?, ?, ?, ?, NULL)
        ON CONFLICT(user_id, arxiv_id) DO UPDATE SET
            rating = excluded.rating, rated_at = excluded.rated_at, processed_at = NULL
        ''',
        (rating.user_id, rating.arxiv_id, rating.rating, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    return RatingOut(status='queued', user_id=rating.user_id, arxiv_id=rating.arxiv_id, rating=rating.rating)


@router.get('/users/{user_id}/ratings', response_model=RatedPapersOut)
def list_user_ratings(user_id: int, request: Request, limit: int = 20, offset: int = 0) -> RatedPapersOut:
    """Rated papers for a user, most recently rated first — paginated for infinite scroll.

    Merges live ratings (server/store/live.db) with the offline ratings the user's
    baseline model was trained on (data/v2/train.csv). Live ratings win on overlap.
    """
    if not is_valid_user(request, user_id):
        raise HTTPException(status_code=404, detail='Unknown user_id')

    conn = request.app.state.db
    live_rows = conn.execute(
        'SELECT arxiv_id, rating, rated_at FROM ratings WHERE user_id = ?', (user_id,)
    ).fetchall()

    combined: dict[str, tuple[int, str]] = {row['arxiv_id']: (row['rating'], row['rated_at']) for row in live_rows}
    for train_row in request.app.state.train_ratings_by_user.get(user_id, []):
        combined.setdefault(train_row['arxiv_id'], (train_row['rating'], train_row['time']))

    ordered = sorted(combined.items(), key=lambda kv: kv[1][1], reverse=True)
    has_more = len(ordered) > offset + limit
    page = ordered[offset:offset + limit]

    v2_papers_df = request.app.state.v2_papers_df

    items = []
    for arxiv_id, (rating, rated_at) in page:
        paper = conn.execute('SELECT title, abstract, url FROM papers WHERE arxiv_id = ?', (arxiv_id,)).fetchone()
        if paper is not None:
            title, abstract, url = paper['title'], paper['abstract'], paper['url']
        else:
            v2_match = v2_papers_df[v2_papers_df['arxiv_id'] == arxiv_id]
            if v2_match.empty:
                continue
            title, abstract = v2_match.iloc[0]['title'], v2_match.iloc[0]['abstract']
            url = f'https://arxiv.org/abs/{arxiv_id}'

        items.append(RatedPaperOut(
            arxiv_id=arxiv_id, title=title, abstract=abstract, url=url, rating=rating, rated_at=rated_at,
        ))

    return RatedPapersOut(items=items, has_more=has_more)
