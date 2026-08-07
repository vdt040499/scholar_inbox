"""Pydantic response/request models for the live demo API."""
from typing import Literal, Optional

from pydantic import BaseModel


class UserOut(BaseModel):
    user_id: int
    n_ratings: int
    has_live_model: bool
    baseline_f1: Optional[float] = None
    is_new: bool = False


class UserCreateOut(BaseModel):
    user_id: int
    created_at: str


class OnboardingPaperOut(BaseModel):
    arxiv_id: str
    title: str
    abstract: str
    url: str


class DigestItemOut(BaseModel):
    arxiv_id: str
    title: str
    abstract: str
    url: str
    score_scaled: float
    score_proba: float
    rank: int
    user_rating: Optional[int] = None


class DigestOut(BaseModel):
    user_id: int
    digest_date: str
    status: Literal['ok', 'no_digest_yet']
    available_dates: list[str]
    items: list[DigestItemOut]


class PaperOut(BaseModel):
    arxiv_id: str
    title: str
    abstract: str
    url: str
    submitted_date: str
    categories: Optional[str] = None


class RatingIn(BaseModel):
    user_id: int
    arxiv_id: str
    rating: Literal[-1, 1]


class RatingOut(BaseModel):
    status: Literal['queued']
    user_id: int
    arxiv_id: str
    rating: int


class RatedPaperOut(BaseModel):
    arxiv_id: str
    title: str
    abstract: str
    url: str
    rating: Literal[-1, 1]
    rated_at: str


class RatedPapersOut(BaseModel):
    items: list[RatedPaperOut]
    has_more: bool


class RecommendJobOut(BaseModel):
    status: Literal['idle', 'running', 'done', 'error']
    digest_date: Optional[str] = None
    error: Optional[str] = None


class HealthOut(BaseModel):
    status: Literal['ok']
    live_pool_size: int
    last_digest_date: Optional[str] = None
