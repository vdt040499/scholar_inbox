import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CheckCircle2 } from 'lucide-react'
import { useCreateUser, useOnboardingPapers } from '../api/hooks'
import { api } from '../api/client'
import { setStoredUserId } from '../lib/identity'
import { OnboardingCard } from './OnboardingCard'
import { LoadingSkeleton } from './LoadingSkeleton'

const MIN_UPVOTES = 3

export function Onboarding() {
  const navigate = useNavigate()
  const createUser = useCreateUser()
  const createdRef = useRef(false)
  const [userId, setUserId] = useState<number | undefined>(undefined)
  const [ratings, setRatings] = useState<Record<string, 1 | -1>>({})

  useEffect(() => {
    if (createdRef.current) return
    createdRef.current = true
    createUser.mutate(undefined, {
      onSuccess: (data) => {
        setUserId(data.user_id)
        setStoredUserId(data.user_id)
      },
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const { data: papers, isLoading: papersLoading } = useOnboardingPapers(userId)

  const handleRate = async (arxivId: string, rating: 1 | -1) => {
    if (userId === undefined) return
    setRatings((prev) => ({ ...prev, [arxivId]: rating }))
    try {
      await api.post('/api/ratings', { user_id: userId, arxiv_id: arxivId, rating })
    } catch {
      setRatings((prev) => {
        const next = { ...prev }
        delete next[arxivId]
        return next
      })
    }
  }

  const upvotes = Object.values(ratings).filter((r) => r === 1).length
  const rated = Object.keys(ratings).length
  const canFinish = upvotes >= MIN_UPVOTES

  if (userId === undefined || papersLoading) {
    return (
      <div className="mx-auto max-w-4xl px-6 py-16">
        <p className="mb-6 text-center text-slate-500">Đang tạo tài khoản của bạn…</p>
        <LoadingSkeleton />
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/90 px-6 py-4 backdrop-blur-sm dark:border-slate-800 dark:bg-slate-950/90 sm:px-10">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Chọn paper bạn thích</h1>
            <p className="text-sm text-slate-500">
              Đã đánh giá {rated}/{papers?.length ?? 0} · cần ít nhất {MIN_UPVOTES} lượt thích để bắt đầu
            </p>
          </div>
          <button
            type="button"
            disabled={!canFinish}
            onClick={() => navigate(`/u/${userId}`)}
            className="flex items-center gap-2 rounded-full bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300 dark:disabled:bg-slate-700"
          >
            <CheckCircle2 size={16} />
            Hoàn tất ({upvotes}/{MIN_UPVOTES})
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-6 py-6 sm:px-10">
        <p className="mb-4 rounded-xl bg-indigo-50 px-4 py-3 text-sm text-indigo-700 dark:bg-indigo-950/40 dark:text-indigo-300">
          Gợi ý của bạn sẽ sẵn sàng sau lần cập nhật tiếp theo (chạy mỗi đêm) — không hiện ngay lập tức.
        </p>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {papers?.map((p) => (
            <OnboardingCard key={p.arxiv_id} paper={p} rating={ratings[p.arxiv_id]} onRate={(r) => handleRate(p.arxiv_id, r)} />
          ))}
        </div>
      </main>
    </div>
  )
}
