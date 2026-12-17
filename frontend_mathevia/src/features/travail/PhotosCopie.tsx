import type { ReactNode } from 'react'

/** Pages photographiées, dans l'ordre. Un clic ouvre la page en grand. */
export function PhotosCopie({ adresses, action }: { adresses: string[]; action?: (index: number) => ReactNode }) {
  if (!adresses.length) return null
  return (
    <ul className={`grid gap-3 ${adresses.length > 1 ? 'sm:grid-cols-2' : ''}`}>
      {adresses.map((adresse, i) => (
        <li key={adresse} className="rounded-lg border border-line p-2">
          <a href={adresse} target="_blank" rel="noreferrer" aria-label={`Ouvrir la page ${i + 1} en grand`}>
            <img src={adresse} alt={`Page ${i + 1} de la copie`} loading="lazy" className="max-h-[560px] w-full rounded object-contain" />
          </a>
          <div className="mt-2 flex items-center justify-between gap-2 text-sm text-muted"><span>Page {i + 1}</span>{action?.(i)}</div>
        </li>
      ))}
    </ul>
  )
}
