import { useNavigate } from 'react-router-dom'
import { Sparkles, UserPlus } from 'lucide-react'
import { useUsers } from '../api/hooks'
import { setStoredUserId } from '../lib/identity'
import { LoadingSkeleton } from './LoadingSkeleton'

export function UserPicker() {
  const { data: users, isLoading } = useUsers()
  const navigate = useNavigate()

  const chooseUser = (userId: number) => {
    setStoredUserId(userId)
    navigate(`/u/${userId}`)
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      <header className="bg-gradient-to-br from-indigo-600 via-violet-600 to-fuchsia-600 px-6 py-10 text-center text-white shadow-lg sm:px-10">
        <div className="mx-auto flex max-w-2xl flex-col items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/15 backdrop-blur-sm">
            <Sparkles size={24} />
          </div>
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Scholar Inbox Demo</h1>
          <p className="text-white/70">Chọn một user có sẵn để xem digest, hoặc tạo user mới và tự chọn sở thích.</p>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-6 py-8 sm:px-10">
        <button
          type="button"
          onClick={() => navigate('/new')}
          className="mb-6 flex w-full items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-indigo-300 bg-indigo-50 px-4 py-4 font-medium text-indigo-700 transition hover:border-indigo-400 hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950/40 dark:text-indigo-300"
        >
          <UserPlus size={18} />
          Tôi là user mới — chọn paper yêu thích để bắt đầu
        </button>

        {isLoading ? (
          <LoadingSkeleton />
        ) : (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
            {users?.map((u) => (
              <button
                key={u.user_id}
                type="button"
                onClick={() => chooseUser(u.user_id)}
                className="flex flex-col items-start gap-1 rounded-xl border border-slate-200 bg-white p-3 text-left shadow-sm transition hover:-translate-y-0.5 hover:shadow-md dark:border-slate-800 dark:bg-slate-900"
              >
                <span className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                  User {u.user_id}
                  {u.is_new && <span className="ml-1 rounded-full bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-700 dark:bg-amber-900 dark:text-amber-300">mới</span>}
                </span>
                <span className="text-xs text-slate-400">
                  {u.baseline_f1 ? `F1 ${u.baseline_f1.toFixed(2)}` : `${u.n_ratings} rating`}
                </span>
              </button>
            ))}
          </div>
        )}
      </main>
    </div>
  )
}
