import type { ReactNode } from 'react'

const tones = {
  info: 'bg-tint',
  warn: 'border border-danger/30 bg-danger/10',
  ok: 'border border-ok/30 bg-ok/10',
} as const

export function Notice({ tone = 'info', children }: { tone?: keyof typeof tones; children: ReactNode }) {
  return <div role="status" className={`rounded-xl px-4 py-3 text-sm ${tones[tone]}`}>{children}</div>
}
