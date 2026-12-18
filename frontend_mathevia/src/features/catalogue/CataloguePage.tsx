import { useQuery } from '@tanstack/react-query'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Field, Input, Select } from '@/shared/ui/Field'
import { useSession } from '@/features/auth/useSession'
import { NIVEAUX, libelleNiveau } from '@/shared/lib/niveaux'
import { ACCES_LABELS, TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import type { NiveauCode, TypeRessource } from '@/shared/api/types'
import { catalogueApi } from './api'

const TAILLE_PAGE = 12
const TYPES: TypeRessource[] = ['COURS', 'EXERCICE', 'QUIZ', 'FICHE_METHODE', 'LIVRE']

/** Recherche et filtres (US-30, US-31). Le visiteur ne voit que les ressources publiques (C30). */
export function CataloguePage() {
  const { data: user } = useSession()
  const base = useLocation().pathname.startsWith('/app') ? '/app/ressources' : '/ressources'
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const niveau = (params.get('niveau') ?? '') as NiveauCode | ''
  const type = (params.get('type') ?? '') as TypeRessource | ''
  const mention = (params.get('mention') ?? '') as 'GRATUIT' | 'ABONNES' | ''
  const page = Math.max(1, Number(params.get('page') ?? '1') || 1)
  const decalage = (page - 1) * TAILLE_PAGE

  const { data, isLoading } = useQuery({
    queryKey: ['ressources', q, niveau, type, mention, decalage, !!user],
    queryFn: () => catalogueApi.list({ q, niveau, type_ressource: type, mention, limite: TAILLE_PAGE, decalage }),
  })

  function filtrer(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const next = new URLSearchParams()
    for (const k of ['q', 'niveau', 'type', 'mention']) {
      const v = String(f.get(k) ?? '').trim()
      if (v) next.set(k, v)
    }
    setParams(next)
  }

  function allerPage(n: number) {
    const next = new URLSearchParams(params)
    next.set('page', String(n))
    setParams(next)
  }

  const total = data?.total ?? 0
  const nbPages = Math.max(1, Math.ceil(total / TAILLE_PAGE))

  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">Ressources</h1>
      <form onSubmit={filtrer} className="grid gap-3 rounded-2xl border border-line bg-surface p-5 sm:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr_1fr_auto] lg:items-end">
        <Field label="Recherche" htmlFor="q"><Input id="q" name="q" defaultValue={q} placeholder="Titre, notion, mot-clé" /></Field>
        <Field label="Niveau" htmlFor="niveau">
          <Select id="niveau" name="niveau" defaultValue={niveau}>
            <option value="">Tous</option>
            {NIVEAUX.map((n) => <option key={n} value={n}>{libelleNiveau(n)}</option>)}
          </Select>
        </Field>
        <Field label="Type" htmlFor="type">
          <Select id="type" name="type" defaultValue={type}>
            <option value="">Tous</option>
            {TYPES.map((t) => <option key={t} value={t}>{TYPE_RESSOURCE_LABELS[t]}</option>)}
          </Select>
        </Field>
        <Field label="Accès" htmlFor="mention">
          <Select id="mention" name="mention" defaultValue={mention}>
            <option value="">Tous</option>
            <option value="GRATUIT">Gratuit</option>
            <option value="ABONNES">Abonnés</option>
          </Select>
        </Field>
        <Button type="submit">Filtrer</Button>
      </form>

      <Card className="mt-4">
        {isLoading && <p className="text-muted" role="status">Chargement…</p>}
        {!isLoading && total === 0 && !data?.message && (
          <p className="text-muted">Aucun résultat. Essayez de changer les filtres.</p>
        )}
        {data?.message && <p className="mb-3 text-sm text-muted">{data.message}</p>}
        {data?.ressources.map((r, i) => (
          <div key={r.id_ressource} className={`flex flex-wrap items-center gap-3 py-3 ${i > 0 ? 'border-t border-line' : ''}`}>
            <div className="min-w-[200px] flex-1">
              <b>{r.titre}</b>
              <p className="text-sm text-muted">{r.resume}</p>
              <p className="mt-1 flex flex-wrap gap-1.5">
                <Chip>{TYPE_RESSOURCE_LABELS[r.type_ressource]}</Chip>
                <Chip tone="plain">{r.niveau.libelle}</Chip>
                <Chip tone={r.mention === 'GRATUIT' ? 'ok' : 'danger'}>{r.mention === 'GRATUIT' ? 'Gratuit' : 'Abonnés'}</Chip>
              </p>
            </div>
            <ButtonLink to={`${base}/${r.id_ressource}`} variant="secondary" size="sm">Ouvrir</ButtonLink>
          </div>
        ))}
        {total > TAILLE_PAGE && (
          <div className="mt-4 flex items-center justify-between gap-3 border-t border-line pt-4">
            <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => allerPage(page - 1)}>Précédent</Button>
            <span className="text-sm text-muted">Page {page} sur {nbPages} · {total} résultat{total > 1 ? 's' : ''}</span>
            <Button variant="secondary" size="sm" disabled={page >= nbPages} onClick={() => allerPage(page + 1)}>Suivant</Button>
          </div>
        )}
      </Card>

      {!user && (
        <p className="mt-3.5 text-muted">
          Connectez-vous pour voir toutes les ressources. <Link to="/connexion">Se connecter</Link>
        </p>
      )}
      {user && <p className="mt-3.5 text-sm text-muted">Accès : {Object.values(ACCES_LABELS).join(' · ')}.</p>}
    </>
  )
}
