import { ThumbsDown, ThumbsUp } from 'lucide-react'
import type { OnboardingPaperOut } from '../api/types'

export function OnboardingCard({
  paper,
  rating,
  onRate,
}: {
  paper: OnboardingPaperOut
  rating: 1 | -1 | undefined
  onRate: (rating: 1 | -1) => void
}) {
  return (
    <div
      className={`flex flex-col gap-2 rounded-2xl border p-4 shadow-sm transition ${
        rating
          ? rating === 1
            ? 'border-emerald-300 bg-emerald-50 dark:border-emerald-800 dark:bg-emerald-950/30'
            : 'border-rose-300 bg-rose-50 dark:border-rose-800 dark:bg-rose-950/30'
          : 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900'
      }`}
    >
      <h3 className="text-sm font-semibold leading-snug text-slate-900 dark:text-slate-100">{paper.title}</h3>
      <p className="line-clamp-3 text-sm text-slate-600 dark:text-slate-400">{paper.abstract}</p>
      <div className="mt-1 flex items-center gap-2">
        <button
          type="button"
          onClick={() => onRate(1)}
          className={`flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm font-medium transition ${
            rating === 1
              ? 'border-emerald-500 bg-emerald-500 text-white'
              : 'border-slate-200 text-slate-500 hover:border-emerald-400 hover:text-emerald-600 dark:border-slate-700 dark:text-slate-400'
          }`}
        >
          <ThumbsUp size={14} fill={rating === 1 ? 'currentColor' : 'none'} />
          Thích
        </button>
        <button
          type="button"
          onClick={() => onRate(-1)}
          className={`flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm font-medium transition ${
            rating === -1
              ? 'border-rose-500 bg-rose-500 text-white'
              : 'border-slate-200 text-slate-500 hover:border-rose-400 hover:text-rose-600 dark:border-slate-700 dark:text-slate-400'
          }`}
        >
          <ThumbsDown size={14} fill={rating === -1 ? 'currentColor' : 'none'} />
          Không thích
        </button>
      </div>
    </div>
  )
}
