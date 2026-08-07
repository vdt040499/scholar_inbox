import type { DigestOut } from '../api/types'
import { PaperCard } from './PaperCard'
import { EmptyState } from './EmptyState'
import { LoadingSkeleton } from './LoadingSkeleton'
import { ScoreLegend } from './ScoreBadge'

export function DigestList({
  digest,
  isLoading,
  userId,
}: {
  digest: DigestOut | undefined
  isLoading: boolean
  userId: number
}) {
  if (isLoading) return <LoadingSkeleton />

  if (!digest || digest.status === 'no_digest_yet' || digest.items.length === 0) {
    return (
      <EmptyState
        title="No digest yet for this date"
        subtitle="Run the nightly job to crawl new arXiv papers and build a digest."
      />
    )
  }

  return (
    <div className="flex flex-col gap-4">
      <h2 className="text-base font-semibold text-[#111827] dark:text-slate-100">Paper Recommendations</h2>
      <ScoreLegend />
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {digest.items.map((item) => (
          <PaperCard key={item.arxiv_id} item={item} userId={userId} date={digest.digest_date} />
        ))}
      </div>
    </div>
  )
}
