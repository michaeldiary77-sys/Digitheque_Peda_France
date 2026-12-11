import { Link } from 'react-router-dom'

/** Nom de marque en deux couleurs, repris du logo : « Mathé » (bleu) + « via » (rouge). */
export function Wordmark({ to = '/', size = 28, invert = false }: { to?: string; size?: number; invert?: boolean }) {
  return (
    <Link to={to} aria-label="Mathévia, accueil" className="font-extrabold tracking-tight no-underline hover:no-underline" style={{ fontSize: size }}>
      <span className={invert ? 'text-white' : 'text-brand'}>Mathé</span>
      <span className={invert ? 'text-[#FF9A9A]' : 'text-danger'}>via</span>
    </Link>
  )
}

export function Tagline({ className = '' }: { className?: string }) {
  return (
    <span className={className}>
      Apprendre <span className="text-danger">&#8226;</span> Comprendre <span className="text-danger">&#8226;</span> Progresser
    </span>
  )
}
