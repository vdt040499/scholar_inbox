import { Inbox } from 'lucide-react'

export function EmptyState({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-dashed border-slate-300 py-20 text-center dark:border-slate-700">
      <Inbox size={36} className="text-slate-300 dark:text-slate-600" />
      <p className="text-base font-medium text-slate-600 dark:text-slate-300">{title}</p>
      {subtitle && <p className="max-w-sm text-sm text-slate-400">{subtitle}</p>}
    </div>
  )
}
