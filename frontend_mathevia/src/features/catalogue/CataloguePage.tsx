import { useQuery } from '@tanstack/react-query'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Field, Input, Select } from '@/shared/ui/Field'
import { useSession } from '@/features/auth/useSession'
import { resourcesApi } from './api'

const NIVEAUX_FILTRE = ['5e', '4e', '3e']

/** Recherche et filtres (US-30, US-31). Le visiteur ne voit que les ressources publiques (C30). */
export function CataloguePage() {
  const { data: user } = useSession()
  const base = useLocation().pathname.startsWith('/app') ? '/app/ressources' : '/ressources'
  const [params, setParams] = useSearchParams()
  const niveau = params.get('niveau') ?? ''
  const q = params.get('q') ?? ''
  const { data, isLoading } = useQuery({ queryKey: ['ressources', niveau, q, !!user], queryFn: () => resourcesApi.list({ niveau, q }) })

  function filtrer(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const next = new URLSearchParams()
    for (const k of ['q', 'niveau']) if (f.get(k)) next.set(k, String(f.get(k)))
    setParams(next)
  }

  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">Ressources</h1>
      <form onSubmit={filtrer} className="flex flex-wrap items-end gap-3 rounded-2xl border border-line bg-surface p-5">
        <div className="min-w-[180px] flex-1"><Field label="Recherche" htmlFor="q"><Input id="q" name="q" defaultValue={q} /></Field></div>
        <Field label="Niveau" htmlFor="niveau">
          <Select id="niveau" name="niveau" defaultValue={niveau}>
            <option value="">Tous</option>
            {NIVEAUX_FILTRE.map((n) => <option key={n}>{n}</option>)}
          </Select>
        </Field>
        <Button type="submit">Filtrer</Button>
      </form>
      <Card className="mt-4">
        {isLoading && <p className="text-muted" role="status">Chargement…</p>}
        {data?.length === 0 && <p className="text-muted">Aucun résultat. Essayez de changer les filtres.</p>}
        {data?.map((r, i) => (
          <div key={r.id} className={`flex flex-wrap items-center gap-3 py-3 ${i > 0 ? 'border-t border-line' : ''}`}>
            <b className="min-w-[160px] flex-1">{r.titre}</b>
            <Chip>{r.niveau}</Chip>
            <Chip tone={r.gratuit ? 'ok' : 'danger'}>{r.gratuit ? 'Gratuit' : 'Abonnés'}</Chip>
            <ButtonLink to={`${base}/${r.id}`} variant="secondary" size="sm">Ouvrir</ButtonLink>
          </div>
        ))}
      </Card>
      {!user && <p className="mt-3.5 text-muted">Connectez-vous pour voir toutes les ressources. <Link to="/connexion">Se connecter</Link></p>}
    </>
  )
}
