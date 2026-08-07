export interface ScoreTier {
  label: string
  headerBg: string
  accentBorder: string
  textColor: string
  pillBg: string
  pillText: string
}

const TIERS: { min: number; tier: ScoreTier }[] = [
  {
    min: 60,
    tier: {
      label: 'strong match',
      headerBg: 'bg-emerald-50 dark:bg-emerald-950/40',
      accentBorder: 'border-l-emerald-500',
      textColor: 'text-emerald-700 dark:text-emerald-400',
      pillBg: 'bg-emerald-500',
      pillText: 'text-white',
    },
  },
  {
    min: 20,
    tier: {
      label: 'good match',
      headerBg: 'bg-emerald-50/50 dark:bg-emerald-950/20',
      accentBorder: 'border-l-emerald-300',
      textColor: 'text-emerald-600 dark:text-emerald-400',
      pillBg: 'bg-emerald-100 dark:bg-emerald-900',
      pillText: 'text-emerald-700 dark:text-emerald-300',
    },
  },
  {
    min: -20,
    tier: {
      label: 'neutral',
      headerBg: 'bg-slate-50 dark:bg-slate-900/40',
      accentBorder: 'border-l-slate-300 dark:border-l-slate-600',
      textColor: 'text-slate-600 dark:text-slate-400',
      pillBg: 'bg-slate-100 dark:bg-slate-800',
      pillText: 'text-slate-600 dark:text-slate-300',
    },
  },
  {
    min: -60,
    tier: {
      label: 'weak match',
      headerBg: 'bg-rose-50/50 dark:bg-rose-950/20',
      accentBorder: 'border-l-rose-300',
      textColor: 'text-rose-600 dark:text-rose-400',
      pillBg: 'bg-rose-100 dark:bg-rose-900',
      pillText: 'text-rose-700 dark:text-rose-300',
    },
  },
  {
    min: -Infinity,
    tier: {
      label: 'poor match',
      headerBg: 'bg-rose-50 dark:bg-rose-950/40',
      accentBorder: 'border-l-rose-500',
      textColor: 'text-rose-700 dark:text-rose-400',
      pillBg: 'bg-rose-500',
      pillText: 'text-white',
    },
  },
]

export function scoreTier(score: number): ScoreTier {
  return TIERS.find((t) => score >= t.min)!.tier
}

export function formatScore(score: number): string {
  const sign = score >= 0 ? '+' : ''
  return `${sign}${Math.round(score)}`
}
