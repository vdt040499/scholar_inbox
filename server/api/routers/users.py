from datetime import datetime, timezone

from fastapi import APIRouter, Request, status

from server import config
from server.api.schemas import UserCreateOut, UserOut

router = APIRouter()


@router.get('/users', response_model=list[UserOut])
def list_users(request: Request) -> list[UserOut]:
    conn = request.app.state.db
    selected_users = request.app.state.selected_users
    results_by_user = request.app.state.results_by_user

    live_user_ids = {row[0] for row in conn.execute('SELECT user_id FROM users').fetchall()}
    all_user_ids = sorted(selected_users | live_user_ids)

    rating_counts = dict(conn.execute('SELECT user_id, COUNT(*) FROM ratings GROUP BY user_id').fetchall())

    out = []
    for user_id in all_user_ids:
        has_live_model = (config.LIVE_MODELS_DIR / f'user_{user_id}.pkl').exists()
        baseline = results_by_user.get(user_id)
        out.append(UserOut(
            user_id=user_id,
            n_ratings=rating_counts.get(user_id, 0),
            has_live_model=has_live_model,
            baseline_f1=baseline['f1'] if baseline else None,
            is_new=user_id in live_user_ids,
        ))
    return out


@router.post('/users', response_model=UserCreateOut, status_code=status.HTTP_201_CREATED)
def create_user(request: Request) -> UserCreateOut:
    """Cold-start: mint a fresh user_id for someone with no rating history yet.

    Ids start at config.NEW_USER_ID_BASE, safely clear of the offline dataset's
    user_id range (~130-22904), so they can never collide with an existing user.
    """
    conn = request.app.state.db
    row = conn.execute('SELECT COALESCE(MAX(user_id), ?) FROM users', (config.NEW_USER_ID_BASE - 1,)).fetchone()
    new_user_id = max(row[0] + 1, config.NEW_USER_ID_BASE)

    created_at = datetime.now(timezone.utc).isoformat()
    conn.execute('INSERT INTO users (user_id, created_at) VALUES (?, ?)', (new_user_id, created_at))
    conn.commit()

    return UserCreateOut(user_id=new_user_id, created_at=created_at)
