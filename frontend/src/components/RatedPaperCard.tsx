import type { RatedPaperOut } from '../api/types'

export function RatedPaperCard({ item }: { item: RatedPaperOut }) {
  return (
    <a
      href={item.url}
      target="_blank"
      rel="noreferrer"
      className="group flex flex-col gap-1.5 rounded-lg border border-[#f0f0f0] bg-white p-4 shadow-[0_1px_4px_0_rgba(0,0,0,0.10)] transition hover:border-[#3b79ee]/40 hover:shadow-md dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700"
    >
      <div className="flex items-start justify-between gap-2">
        <h3 className="text-sm font-semibold leading-snug text-[#111827] group-hover:text-[#3b79ee] dark:text-slate-100 dark:group-hover:text-indigo-400">
          {item.title}
        </h3>
        <span
          className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${
            item.rating === 1
              ? 'bg-[#007e1c]/10 text-[#007e1c] dark:bg-emerald-500/10 dark:text-emerald-400'
              : 'bg-[#ca2828]/10 text-[#ca2828] dark:bg-rose-500/10 dark:text-rose-400'
          }`}
        >
          {item.rating === 1 ? 'Liked' : 'Passed'}
        </span>
      </div>
      <p className="line-clamp-3 text-xs text-[#474d66] dark:text-slate-400">{item.abstract}</p>
    </a>
  )
}
