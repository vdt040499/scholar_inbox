import { useEffect, useState } from 'react'
import { Navigate, Route, Routes, useNavigate, useParams } from 'react-router-dom'
import { LogOut } from 'lucide-react'
import { useDigest, useHealth, useUsers } from './api/hooks'
import { Header } from './components/Header'
import { UserSwitcher } from './components/UserSwitcher'
import { DatePicker } from './components/DatePicker'
import { DigestList } from './components/DigestList'
import { RatedPapersList } from './components/RatedPapersList'
import { RecommendButton } from './components/RecommendButton'
import { LoadingSkeleton } from './components/LoadingSkeleton'
import { UserPicker } from './components/UserPicker'
import { Onboarding } from './components/Onboarding'
import { getStoredUserId, setStoredUserId, clearStoredUserId } from './lib/identity'

/** Landing route: if this browser already "is" a user (localStorage), skip
 * straight to their digest. Otherwise show the picker (existing user or cold-start).
 */
function EntryGate() {
  const storedId = getStoredUserId()
  if (storedId !== null) return <Navigate to={`/u/${storedId}`} replace />
  return <UserPicker />
}

function DigestPage() {
  const { userId } = useParams<{ userId: string }>()
  const parsedUserId = Number(userId)
  const navigate = useNavigate()
  const { data: users } = useUsers()
  const { data: health } = useHealth()
  const [selectedDate, setSelectedDate] = useState<string | undefined>(undefined)
  const { data: digest, isLoading } = useDigest(parsedUserId, selectedDate)

  useEffect(() => {
    setSelectedDate(undefined)
    // Visiting a direct /u/:userId link also "logs in" as that user for this browser.
    setStoredUserId(parsedUserId)
  }, [parsedUserId])

  const switchUser = () => {
    clearStoredUserId()
    navigate('/')
  }

  if (!users) {
    return <div className="mx-auto max-w-6xl px-6 py-16 text-center text-slate-500">Loading…</div>
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      <Header
        digestDate={digest?.digest_date || undefined}
        controls={
          <>
            {digest && digest.available_dates.length > 0 && (
              <DatePicker
                availableDates={digest.available_dates}
                selectedDate={selectedDate}
                onSelect={setSelectedDate}
              />
            )}
            <RecommendButton userId={parsedUserId} onDone={setSelectedDate} />
            <UserSwitcher users={users} currentUserId={parsedUserId} />
            <button
              type="button"
              onClick={switchUser}
              className="flex items-center gap-1.5 rounded-full border border-white/30 bg-white/15 px-3 py-2 text-sm font-medium text-white backdrop-blur-sm transition hover:bg-white/25"
              title="Đổi user"
            >
              <LogOut size={15} />
            </button>
          </>
        }
        footer={
          health && (
            <p className="text-xs text-white/60">
              {health.live_pool_size} papers in live pool
              {health.last_digest_date ? ` · last digest ${health.last_digest_date}` : ''}
            </p>
          )
        }
      />
      <main className="mx-auto flex max-w-6xl flex-col gap-10 px-6 py-8 sm:px-10">
        {isLoading ? <LoadingSkeleton /> : <DigestList digest={digest} isLoading={false} userId={parsedUserId} />}
        <RatedPapersList userId={parsedUserId} />
      </main>
    </div>
  )
}

function App() {
  return (
    <Routes>
      <Route path="/" element={<EntryGate />} />
      <Route path="/new" element={<Onboarding />} />
      <Route path="/u/:userId" element={<DigestPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
