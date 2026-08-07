import type { ReactNode } from 'react'
import { Sparkles } from 'lucide-react'

export function Header({
  digestDate,
  controls,
  footer,
}: {
  digestDate?: string
  controls?: ReactNode
  footer?: ReactNode
}) {
  return (
    <header className="rounded-b-3xl bg-gradient-to-br from-indigo-600 via-violet-600 to-fuchsia-600 px-6 py-8 text-white shadow-lg sm:px-10">
      <div className="mx-auto flex max-w-6xl flex-col gap-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-white/15 backdrop-blur-sm">
              <Sparkles size={22} />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Scholar Inbox Demo</h1>
              <p className="text-sm text-white/70">Personalized daily digest</p>
            </div>
          </div>
          <div className="flex items-center gap-3">{controls}</div>
        </div>
        {digestDate && (
          <div className="flex items-baseline gap-2">
            <span className="text-4xl font-extrabold tracking-tight">{digestDate}</span>
            <span className="text-white/70">today's digest</span>
          </div>
        )}
        {footer}
      </div>
    </header>
  )
}
