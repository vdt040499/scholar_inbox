import { ThumbsDown, ThumbsUp } from 'lucide-react'
import { useRatePaper } from '../api/hooks'
import type { DigestItemOut } from '../api/types'

export function RatingButtons({
  userId,
  date,
  item,
}: {
  userId: number
  date: string | undefined
  item: DigestItemOut
}) {
  const rate = useRatePaper(userId, date)
  const rated = item.user_rating !== null && item.user_rating !== undefined
  const disabled = rated || rate.isPending

  const handleRate = (rating: 1 | -1) => {
    if (disabled) return
    rate.mutate({ user_id: userId, arxiv_id: item.arxiv_id, rating })
  }

  return (
    <div className="flex items-center gap-2">
      <button
        type="button"
        disabled={disabled}
        onClick={() => handleRate(1)}
        className={`rounded-full border p-1.5 transition ${
          item.user_rating === 1
            ? 'border-emerald-500 bg-emerald-500 text-white'
            : 'border-slate-200 text-slate-500 hover:border-emerald-400 hover:text-emerald-600 dark:border-slate-700 dark:text-slate-400'
        } disabled:cursor-not-allowed disabled:opacity-60`}
        aria-label="Thumbs up"
      >
        <ThumbsUp size={16} fill={item.user_rating === 1 ? 'currentColor' : 'none'} />
      </button>
      <button
        type="button"
        disabled={disabled}
        onClick={() => handleRate(-1)}
        className={`rounded-full border p-1.5 transition ${
          item.user_rating === -1
            ? 'border-rose-500 bg-rose-500 text-white'
            : 'border-slate-200 text-slate-500 hover:border-rose-400 hover:text-rose-600 dark:border-slate-700 dark:text-slate-400'
        } disabled:cursor-not-allowed disabled:opacity-60`}
        aria-label="Thumbs down"
      >
        <ThumbsDown size={16} fill={item.user_rating === -1 ? 'currentColor' : 'none'} />
      </button>
      {rated && (
        <span className="text-xs text-slate-400">reflected in tomorrow's digest</span>
      )}
    </div>
  )
}
