from fastapi import APIRouter, HTTPException, Request

from server.api.schemas import PaperOut

router = APIRouter()


@router.get('/papers/{arxiv_id}', response_model=PaperOut)
def get_paper(arxiv_id: str, request: Request) -> PaperOut:
    conn = request.app.state.db
    row = conn.execute('SELECT * FROM papers WHERE arxiv_id = ?', (arxiv_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail='Unknown arxiv_id')
    return PaperOut(**dict(row))
