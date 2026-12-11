import type { ReactNode } from 'react'

const tones = {
  brand: 'bg-tint text-brand',
  danger: 'bg-danger/10 text-danger-ink',
  ok: 'bg-ok/10 text-ok',
  plain: 'bg-surface text-brand',
} as const

export function Chip({ tone = 'brand', children }: { tone?: keyof typeof tones; children: ReactNode }) {
  return <span className={`inline-block rounded-full px-3 py-1 text-[13px] font-bold ${tones[tone]}`}>{children}</span>
}
