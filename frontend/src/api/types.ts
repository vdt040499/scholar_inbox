export interface UserOut {
  user_id: number
  n_ratings: number
  has_live_model: boolean
  baseline_f1: number | null
  is_new: boolean
}

export interface UserCreateOut {
  user_id: number
  created_at: string
}

export interface OnboardingPaperOut {
  arxiv_id: string
  title: string
  abstract: string
  url: string
}

export interface DigestItemOut {
  arxiv_id: string
  title: string
  abstract: string
  url: string
  score_scaled: number
  score_proba: number
  rank: number
  user_rating: 1 | -1 | null
}

export interface DigestOut {
  user_id: number
  digest_date: string
  status: 'ok' | 'no_digest_yet'
  available_dates: string[]
  items: DigestItemOut[]
}

export interface PaperOut {
  arxiv_id: string
  title: string
  abstract: string
  url: string
  submitted_date: string
  categories: string | null
}

export interface RatingIn {
  user_id: number
  arxiv_id: string
  rating: 1 | -1
}

export interface RatedPaperOut {
  arxiv_id: string
  title: string
  abstract: string
  url: string
  rating: 1 | -1
  rated_at: string
}

export interface RatedPapersOut {
  items: RatedPaperOut[]
  has_more: boolean
}

export interface RecommendJobOut {
  status: 'idle' | 'running' | 'done' | 'error'
  digest_date: string | null
  error: string | null
}

export interface HealthOut {
  status: 'ok'
  live_pool_size: number
  last_digest_date: string | null
}
