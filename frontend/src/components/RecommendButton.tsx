import { useEffect, useState } from 'react'
import { Loader2, Sparkles } from 'lucide-react'
import { useQueryClient } from '@tanstack/react-query'
import { useRecommendStatus, useTriggerRecommend } from '../api/hooks'

export function RecommendButton({
  userId,
  onDone,
}: {
  userId: number
  onDone: (digestDate: string) => void
}) {
  const [polling, setPolling] = useState(false)
  const trigger = useTriggerRecommend(userId)
  const { data: jobStatus } = useRecommendStatus(userId, polling)
  const queryClient = useQueryClient()

  useEffect(() => {
    if (!jobStatus || jobStatus.status === 'running') return

    setPolling(false)
    if (jobStatus.status === 'done' && jobStatus.digest_date) {
      queryClient.invalidateQueries({ queryKey: ['digest', userId] })
      onDone(jobStatus.digest_date)
    }
  }, [jobStatus, onDone, queryClient, userId])

  const isRunning = trigger.isPending || polling

  return (
    <div className="flex flex-col items-end gap-1">
      <button
        type="button"
        onClick={() => trigger.mutate(undefined, { onSuccess: () => setPolling(true) })}
        disabled={isRunning}
        className="flex items-center gap-1.5 rounded-full bg-[#3b79ee] px-3.5 py-2 text-sm font-medium text-white shadow-sm transition hover:bg-[#3b79ee]/90 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {isRunning ? <Loader2 size={15} className="animate-spin" /> : <Sparkles size={15} />}
        {isRunning ? 'Đang crawl & train lại...' : 'Gợi ý bài mới'}
      </button>
      {jobStatus?.status === 'error' && (
        <span className="text-xs text-[#ca2828]">Không lấy được gợi ý, thử lại sau.</span>
      )}
    </div>
  )
}
