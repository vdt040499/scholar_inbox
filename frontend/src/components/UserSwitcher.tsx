import { useNavigate } from 'react-router-dom'
import type { UserOut } from '../api/types'

export function UserSwitcher({ users, currentUserId }: { users: UserOut[]; currentUserId: number }) {
  const navigate = useNavigate()

  return (
    <select
      value={currentUserId}
      onChange={(e) => navigate(`/u/${e.target.value}`)}
      className="rounded-full border border-white/30 bg-white/15 px-4 py-2 text-sm font-medium text-white backdrop-blur-sm outline-none transition hover:bg-white/25 focus:ring-2 focus:ring-white/50"
    >
      {users.map((u) => (
        <option key={u.user_id} value={u.user_id} className="text-slate-900">
          User {u.user_id} {u.baseline_f1 ? `· F1 ${u.baseline_f1.toFixed(2)}` : ''}
        </option>
      ))}
    </select>
  )
}
