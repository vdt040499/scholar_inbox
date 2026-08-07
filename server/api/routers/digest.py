from typing import Optional

from fastapi import APIRouter, HTTPException, Request

from server.api.deps import is_valid_user
from server.api.schemas import DigestItemOut, DigestOut

router = APIRouter()


@router.get('/users/{user_id}/digest', response_model=DigestOut)
def get_digest(user_id: int, request: Request, date: Optional[str] = None) -> DigestOut:
    if not is_valid_user(request, user_id):
        raise HTTPException(status_code=404, detail='Unknown user_id')

    conn = request.app.state.db
    available_dates = [
        row[0] for row in conn.execute(
            'SELECT DISTINCT digest_date FROM digest_items WHERE user_id = ? ORDER BY digest_date DESC',
            (user_id,),
        ).fetchall()
    ]

    digest_date = date or (available_dates[0] if available_dates else None)
    if digest_date is None or digest_date not in available_dates:
        return DigestOut(
            user_id=user_id, digest_date=digest_date or '', status='no_digest_yet',
            available_dates=available_dates, items=[],
        )

    rows = conn.execute(
        '''
        SELECT di.arxiv_id AS arxiv_id, p.title AS title, p.abstract AS abstract, p.url AS url,
               di.score_scaled AS score_scaled, di.score_proba AS score_proba, di.rank AS rank,
               r.rating AS user_rating
        FROM digest_items di
        JOIN papers p ON p.arxiv_id = di.arxiv_id
        LEFT JOIN ratings r ON r.arxiv_id = di.arxiv_id AND r.user_id = di.user_id
        WHERE di.user_id = ? AND di.digest_date = ?
        ORDER BY di.rank ASC
        ''',
        (user_id, digest_date),
    ).fetchall()

    items = [DigestItemOut(**dict(row)) for row in rows]
    return DigestOut(user_id=user_id, digest_date=digest_date, status='ok', available_dates=available_dates, items=items)
