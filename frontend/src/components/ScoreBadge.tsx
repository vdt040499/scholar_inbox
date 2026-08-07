import { formatScore, scoreTier } from '../lib/scoreColor'

export function ScoreBadge({ score }: { score: number }) {
  const tier = scoreTier(score)
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-sm font-semibold ${tier.pillBg} ${tier.pillText}`}
      title={tier.label}
    >
      {score >= 0 ? '▲' : '▼'} {formatScore(score)}
    </span>
  )
}

export function ScoreLegend() {
  return (
    <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
      <span>-100</span>
      <div className="h-2 w-32 rounded-full bg-gradient-to-r from-rose-500 via-slate-300 to-emerald-500" />
      <span>+100</span>
      <span className="ml-1">relevance to your ratings</span>
    </div>
  )
}
