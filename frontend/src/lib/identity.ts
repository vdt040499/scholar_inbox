const STORAGE_KEY = 'scholar_inbox_user_id'

/** Demo-only identity: which user_id this browser is "logged in" as, kept in
 * localStorage instead of a public URL param so a stray link doesn't silently
 * rate papers as someone else. This is NOT real authentication (no password,
 * no server-side session) — anyone can still clear localStorage and pick a
 * different user, which is an accepted trade-off for a local demo.
 */
export function getStoredUserId(): number | null {
  const raw = localStorage.getItem(STORAGE_KEY)
  if (!raw) return null
  const id = Number(raw)
  return Number.isFinite(id) ? id : null
}

export function setStoredUserId(userId: number): void {
  localStorage.setItem(STORAGE_KEY, String(userId))
}

export function clearStoredUserId(): void {
  localStorage.removeItem(STORAGE_KEY)
}
