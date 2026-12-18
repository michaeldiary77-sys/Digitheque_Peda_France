import { useState } from 'react'
import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Field, Input } from '@/shared/ui/Field'
import { libelleNiveau } from '@/shared/lib/niveaux'
import type { ClasseRapport, MesuresRapport } from '@/shared/api/types'
import { jourLocal } from '@/features/encadrement/dates'
import { messageErreur } from '@/features/encadrement/messages'
import { Chiffre } from '@/features/suivi/SuiviEleveVue'
import { etablissementApi } from './api'
import { derniersJours, depuisLaRentree, type Periode } from './periodes'

const RACCOURCIS: [string, () => Periode][] = [
  ['7 jours', () => derniersJours(7)],
  ['30 jours', () => derniersJours(30)],
  ['3 mois', () => derniersJours(91)],
  ['Année scolaire', () => depuisLaRentree()],
]
const nombre = (valeur: number | null) => valeur ?? '—'
const jourFr = (jour: string) => jour.split('-').reverse().join('/')

function Reussite({ mesures: m }: { mesures: MesuresRapport }) {
  if (m.reussite === null) return <>—</>
  const ecart = m.reussite_precedente === null ? null : m.reussite - m.reussite_precedente
  return (
    <>
      {m.reussite} %
      {ecart !== null && (
        <span className={`ml-1.5 text-sm font-semibold ${ecart < 0 ? 'text-danger-ink' : 'text-muted'}`}>
          {ecart > 0 ? `+${ecart}` : ecart} pts
        </span>
      )}
    </>
  )
}

/** Rapport d'activité de l'établissement sur une période, téléchargeable en PDF (ET-04). */
export function RapportPage() {
  const [periode, setPeriode] = useState(() => derniersJours(30))
  const { debut, fin } = periode
  const valide = Boolean(debut && fin && debut <= fin)
  const { data: r, error, isFetching } = useQuery({
    queryKey: ['etablissement', 'rapport', debut, fin],
    queryFn: () => etablissementApi.rapport(debut, fin),
    enabled: valide,
    placeholderData: keepPreviousData,
    retry: false,
  })
  const pdf = useMutation({ mutationFn: () => etablissementApi.rapportPdf(debut, fin) })
  const aujourdhui = jourLocal(new Date().toISOString())

  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">Rapport d’activité</h1>
      <Card>
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Du" htmlFor="rapport-debut">
            <Input id="rapport-debut" type="date" max={fin || aujourdhui} value={debut} onChange={(e) => setPeriode({ debut: e.target.value, fin })} />
          </Field>
          <Field label="Au" htmlFor="rapport-fin">
            <Input id="rapport-fin" type="date" min={debut} max={aujourdhui} value={fin} onChange={(e) => setPeriode({ debut, fin: e.target.value })} />
          </Field>
          <Button disabled={!valide || !r || Boolean(error) || pdf.isPending} onClick={() => pdf.mutate()}>
            {pdf.isPending ? 'Préparation…' : 'Télécharger le PDF'}
          </Button>
        </div>
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Périodes courantes">
          {RACCOURCIS.map(([libelle, choisir]) => (
            <Button key={libelle} size="sm" variant="secondary" onClick={() => setPeriode(choisir())}>{libelle}</Button>
          ))}
        </div>
        {!valide && <p role="alert" className="mt-3 text-sm font-semibold text-danger-ink">La date de début doit précéder la date de fin.</p>}
        {pdf.isError && <p role="alert" className="mt-3 text-sm font-semibold text-danger-ink">{messageErreur(pdf.error, 'Le PDF n’a pas pu être téléchargé.')}</p>}
      </Card>

      {valide && error && <p role="alert" className="mt-5 font-semibold text-danger-ink">{messageErreur(error, 'Le rapport n’a pas pu être chargé.')}</p>}
      {!r && isFetching && <p role="status" className="mt-5 text-muted">Chargement…</p>}
      {r && valide && !error && (
        <div aria-busy={isFetching} className={isFetching ? 'opacity-60' : undefined}>
          <h2 className="mb-3 mt-6 text-xl font-bold">{r.etablissement}, du {jourFr(r.debut)} au {jourFr(r.fin)}</h2>
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Chiffre libelle="Enseignants" valeur={r.enseignants} />
            <Chiffre libelle="Élèves" valeur={r.eleves} />
            <Chiffre libelle="Élèves actifs" valeur={nombre(r.mesures.actifs)} />
            <Chiffre libelle="Travaux donnés" valeur={r.travaux_donnes} />
            <Chiffre libelle="Quiz terminés" valeur={nombre(r.mesures.quiz_termines)} />
            <Chiffre libelle="Copies rendues" valeur={nombre(r.mesures.copies_rendues)} />
            <Chiffre libelle="Réussite aux quiz" valeur={<Reussite mesures={r.mesures} />} />
            {r.places !== null && <Chiffre libelle="Places attribuées" valeur={`${r.places_attribuees} / ${r.places}`} />}
          </dl>
          <Card title="Par classe" className="mt-5">
            {r.classes.length === 0 ? (
              <p className="text-muted">Les classes apparaissent quand un enseignant a rejoint l’équipe.</p>
            ) : (
              <ul className="flex flex-col gap-3">
                {r.classes.map((c) => <Classe key={c.id_groupe} classe={c} effectifMin={r.effectif_min} />)}
              </ul>
            )}
            <p className="mt-4 text-sm text-muted">
              « pts » : écart avec la période précédente, de même durée. Les résultats sont des moyennes, affichées à partir
              de {r.effectif_min} élèves ; les totaux ne comptent que les classes affichées.
            </p>
          </Card>
        </div>
      )}
    </>
  )
}

function Classe({ classe: c, effectifMin }: { classe: ClasseRapport; effectifMin: number }) {
  const m = c.mesures
  return (
    <li className="rounded-lg border border-line p-3">
      <p><b>{c.nom}</b> <span className="text-sm text-muted">{c.niveau ? `${libelleNiveau(c.niveau)} · ` : ''}{c.enseignant} · {c.eleves} élève{c.eleves > 1 ? 's' : ''}</span></p>
      {m.actifs === null ? (
        <p className="mt-1 text-sm text-muted">Résultats non affichés : moins de {effectifMin} élèves.</p>
      ) : (
        <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-5">
          <div><dt className="text-muted">Actifs</dt><dd className="font-bold">{m.actifs}</dd></div>
          <div><dt className="text-muted">Travaux donnés</dt><dd className="font-bold">{c.travaux_donnes}</dd></div>
          <div><dt className="text-muted">Quiz terminés</dt><dd className="font-bold">{m.quiz_termines}</dd></div>
          <div><dt className="text-muted">Copies corrigées</dt><dd className="font-bold">{m.copies_corrigees} / {m.copies_rendues}</dd></div>
          <div><dt className="text-muted">Réussite</dt><dd className="font-bold"><Reussite mesures={m} /></dd></div>
        </dl>
      )}
      {c.a_renforcer.length > 0 && <p className="mt-2 text-sm">À renforcer : {c.a_renforcer.join(', ')}.</p>}
    </li>
  )
}
