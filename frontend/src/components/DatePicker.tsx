export function DatePicker({
  availableDates,
  selectedDate,
  onSelect,
}: {
  availableDates: string[]
  selectedDate: string | undefined
  onSelect: (date: string) => void
}) {
  if (availableDates.length === 0) return null

  return (
    <select
      value={selectedDate ?? availableDates[0]}
      onChange={(e) => onSelect(e.target.value)}
      className="rounded-full border border-white/30 bg-white/15 px-4 py-2 text-sm font-medium text-white backdrop-blur-sm outline-none transition hover:bg-white/25 focus:ring-2 focus:ring-white/50"
    >
      {availableDates.map((d) => (
        <option key={d} value={d} className="text-slate-900">
          {d}
        </option>
      ))}
    </select>
  )
}
