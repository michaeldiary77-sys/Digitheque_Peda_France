export function ProgressBar({ value, label, tone = 'brand' }: { value: number; label: string; tone?: 'brand' | 'danger' }) {
  const v = Math.max(0, Math.min(100, value))
  return (
    <div role="img" aria-label={`${label} : ${v} %`} className="h-2.5 overflow-hidden rounded-full bg-[#E3EBF8]">
      <div className={`h-full rounded-full ${tone === 'danger' ? 'bg-danger' : 'bg-brand'}`} style={{ width: `${v}%` }} />
    </div>
  )
}
