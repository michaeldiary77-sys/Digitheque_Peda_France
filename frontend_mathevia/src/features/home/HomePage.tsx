import { ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Tagline } from '@/shared/components/Wordmark'

const FEATURES = [
  { titre: 'Quiz corrigés', texte: 'Entraînez-vous question par question, puis consultez une correction détaillée.' },
  { titre: 'Assistant IA sourcé', texte: 'Chaque réponse indique les ressources utilisées, pour pouvoir la vérifier.' },
  { titre: 'Suivi de progression', texte: 'Apprenants, parents et enseignants voient les notions acquises et à renforcer.' },
]

export function HomePage() {
  return (
    <>
      <section className="flex flex-wrap items-center gap-12">
        <div className="min-w-[300px] flex-1">
          <span className="inline-block rounded-full bg-tint px-3.5 py-1 text-sm font-bold text-brand"><Tagline /></span>
          <h1 className="mb-4 mt-5 text-[clamp(32px,5vw,52px)] font-extrabold leading-[1.1] tracking-tight">
            Progressez en mathématiques avec une IA qui <span className="text-danger">explique et cite ses sources</span>
          </h1>
          <p className="max-w-[520px] text-lg text-muted">Des quiz corrigés, des ressources relues par des enseignants et un suivi clair de votre progression.</p>
          <p className="mt-6 flex flex-wrap gap-3.5">
            <ButtonLink to="/inscription">Créer un compte</ButtonLink>
            <ButtonLink to="/ressources" variant="secondary">Explorer les ressources</ButtonLink>
          </p>
        </div>
        <div className="w-full max-w-[480px] rounded-2xl border border-line bg-surface p-6 shadow-[0_18px_40px_rgba(11,58,158,.14)]">
          <p className="ml-auto max-w-[80%] rounded-2xl rounded-br bg-brand px-[18px] py-3.5 text-brand-ink">Comment résoudre 2x + 3 = 11 ?</p>
          <div className="mt-3.5 rounded-2xl rounded-bl bg-tint p-4">
            <p>On isole x : 2x = 8, donc <b>x = 4</b>.</p>
            <p className="mb-1.5 mt-2.5 text-[13px] font-bold text-muted">Sources</p>
            <p className="flex flex-wrap gap-2"><Chip tone="plain">Équations du 1er degré</Chip><Chip tone="plain">Fiche 4e</Chip></p>
          </div>
        </div>
      </section>
      <section className="mt-9 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {FEATURES.map((f) => (
          <Card key={f.titre}>
            <h3 className="text-lg font-bold">{f.titre}</h3>
            <p className="mt-1 text-muted">{f.texte}</p>
          </Card>
        ))}
      </section>
    </>
  )
}
