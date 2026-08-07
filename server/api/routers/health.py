from fastapi import APIRouter, Request

from server.api.schemas import HealthOut

router = APIRouter()


@router.get('/health', response_model=HealthOut)
def health(request: Request) -> HealthOut:
    conn = request.app.state.db
    n_papers = conn.execute('SELECT COUNT(*) FROM papers').fetchone()[0]
    last_digest = conn.execute('SELECT MAX(digest_date) FROM digest_items').fetchone()[0]
    return HealthOut(status='ok', live_pool_size=n_papers, last_digest_date=last_digest)
