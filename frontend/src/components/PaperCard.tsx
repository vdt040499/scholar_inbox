import { useState } from 'react'
import { Bookmark, Check, Copy, ExternalLink } from 'lucide-react'
import type { DigestItemOut } from '../api/types'
import { scoreTier } from '../lib/scoreColor'
import { buildBibtex } from '../lib/bibtex'
import { RatingButtons } from './RatingButtons'
import { ScoreBadge } from './ScoreBadge'

export function PaperCard({
  item,
  userId,
  date,
}: {
  item: DigestItemOut
  userId: number
  date: string | undefined
}) {
  const [expanded, setExpanded] = useState(false)
  const [bookmarked, setBookmarked] = useState(false)
  const [copied, setCopied] = useState(false)
  const tier = scoreTier(item.score_scaled)

  const handleCopyBibtex = async () => {
    await navigator.clipboard.writeText(buildBibtex(item))
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <div
      className={`group flex flex-col rounded-2xl border-l-4 border border-slate-200 bg-white shadow-sm transition hover:-translate-y-0.5 hover:shadow-md dark:border-slate-800 dark:bg-slate-900 ${tier.accentBorder}`}
    >
      <div className={`flex items-center justify-between rounded-t-2xl px-4 py-2.5 ${tier.headerBg}`}>
        <span className="rounded-full bg-white/70 px-2 py-0.5 text-xs font-semibold text-slate-500 shadow-sm dark:bg-slate-800/70 dark:text-slate-400">
          #{item.rank}
        </span>
        <ScoreBadge score={item.score_scaled} />
      </div>

      <div className="flex flex-1 flex-col gap-2 px-4 py-3">
        <h3 className="text-base font-semibold leading-snug text-slate-900 dark:text-slate-100">
          {item.title}
        </h3>
        <p className={`text-sm text-slate-600 dark:text-slate-400 ${expanded ? '' : 'line-clamp-3'}`}>
          {item.abstract}
        </p>
        {item.abstract.length > 220 && (
          <button
            type="button"
            onClick={() => setExpanded((e) => !e)}
            className="self-start text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400"
          >
            {expanded ? 'Show less' : 'Show more'}
          </button>
        )}
      </div>

      <div className="mt-auto flex items-center justify-between gap-2 border-t border-slate-100 px-4 py-2.5 dark:border-slate-800">
        <RatingButtons userId={userId} date={date} item={item} />
        <div className="flex items-center gap-1 text-slate-400">
          <button
            type="button"
            onClick={() => setBookmarked((b) => !b)}
            className={`rounded-full p-1.5 transition hover:bg-slate-100 dark:hover:bg-slate-800 ${bookmarked ? 'text-amber-500' : ''}`}
            aria-label="Bookmark"
            title="Bookmark (local only in this demo)"
          >
            <Bookmark size={16} fill={bookmarked ? 'currentColor' : 'none'} />
          </button>
          <button
            type="button"
            onClick={handleCopyBibtex}
            className="rounded-full p-1.5 transition hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Copy BibTeX"
            title="Copy BibTeX"
          >
            {copied ? <Check size={16} className="text-emerald-500" /> : <Copy size={16} />}
          </button>
          <a
            href={item.url}
            target="_blank"
            rel="noreferrer"
            className="rounded-full p-1.5 transition hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Open on arXiv"
            title="Open on arXiv"
          >
            <ExternalLink size={16} />
          </a>
        </div>
      </div>
    </div>
  )
}
