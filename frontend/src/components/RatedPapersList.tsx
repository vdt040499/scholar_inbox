import { useEffect, useRef } from 'react'
import { useRatedPapers } from '../api/hooks'
import { RatedPaperCard } from './RatedPaperCard'

export function RatedPapersList({ userId }: { userId: number }) {
  const { data, fetchNextPage, hasNextPage, isFetchingNextPage, isLoading } = useRatedPapers(userId)
  const sentinelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const sentinel = sentinelRef.current
    if (!sentinel) return

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting && hasNextPage && !isFetchingNextPage) {
          fetchNextPage()
        }
      },
      { rootMargin: '200px' },
    )
    observer.observe(sentinel)
    return () => observer.disconnect()
  }, [fetchNextPage, hasNextPage, isFetchingNextPage])

  const items = data?.pages.flatMap((page) => page.items) ?? []

  if (isLoading) {
    return <p className="text-sm text-[#7b8192] dark:text-slate-400">Loading rated papers…</p>
  }

  if (items.length === 0) {
    return <p className="text-sm text-[#7b8192] dark:text-slate-400">No rated papers yet.</p>
  }

  return (
    <div className="flex flex-col gap-4">
      <h2 className="text-base font-semibold text-[#111827] dark:text-slate-100">Rated papers</h2>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
        {items.map((item) => (
          <RatedPaperCard key={item.arxiv_id} item={item} />
        ))}
      </div>
      <div ref={sentinelRef} className="h-1" />
      {isFetchingNextPage && (
        <p className="py-2 text-center text-xs text-[#7b8192] dark:text-slate-500">Loading more…</p>
      )}
    </div>
  )
}
