from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request, status

from server.api.deps import is_valid_user, paper_exists
from server.api.schemas import RatingIn, RatingOut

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
