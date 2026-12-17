import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Field, Input, Select } from '@/shared/ui/Field'
import { dateCourte } from '@/shared/lib/libelles'
import { NIVEAUX, libelleNiveau } from '@/shared/lib/niveaux'
import type { NiveauCode } from '@/shared/api/types'
import { MesEtablissements } from './MesEtablissements'
import { useCreerGroupe, useGroupes } from './api'

/** Espace enseignant : ses classes (C21, C22). */
export function EnseignantPage() {
  const { data: groupes, isLoading } = useGroupes()
  const creer = useCreerGroupe()
  const [nom, setNom] = useState('')
  const [niveau, setNiveau] = useState<NiveauCode | ''>('')
  const [erreur, setErreur] = useState<string>()

  async function ajouter() {
    setErreur(undefined)
    if (!nom.trim()) return setErreur('Indiquez un nom de classe.')
    try {
      await creer.mutateAsync({ nom: nom.trim(), niveau: niveau || null })
      setNom('')
    } catch (e) {
      setErreur(e instanceof Error ? e.message : 'La création a échoué.')
    }
  }

  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">Mes classes</h1>
      <MesEtablissements />
      <div className="grid gap-5 lg:grid-cols-[1.4fr_1fr]">
        <Card title="Classes">
          {isLoading && <p className="text-muted" role="status">Chargement…</p>}
          {groupes?.length === 0 && <p className="text-muted">Aucune classe pour le moment.</p>}
          <ul className="flex flex-col gap-2.5">
            {groupes?.map((g) => (
              <li key={g.id_groupe}>
                <Link
                  to={`/app/enseignant/${g.id_groupe}`}
                  className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-3 no-underline"
                >
                  <span className="flex-1 font-semibold text-ink">{g.nom}</span>
                  {g.niveau && <Chip tone="plain">{g.niveau}</Chip>}
                  <span className="text-sm text-muted">
                    {g.nombre_apprenants} élève{g.nombre_apprenants > 1 ? 's' : ''} · {g.nombre_affectations} {g.nombre_affectations > 1 ? 'travaux donnés' : 'travail donné'}
                  </span>
                  <span className="text-sm text-muted">créée le {dateCourte(g.date_creation)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>

        <Card title="Créer une classe">
          <div className="flex flex-col gap-3">
            <Field label="Nom de la classe" htmlFor="groupe-nom">
              <Input id="groupe-nom" value={nom} onChange={(e) => setNom(e.target.value)} placeholder="4e B — Collège Victor Hugo" />
            </Field>
            <Field label="Niveau (facultatif)" htmlFor="groupe-niveau">
              <Select id="groupe-niveau" value={niveau} onChange={(e) => setNiveau(e.target.value as NiveauCode | '')}>
                <option value="">Non précisé</option>
                {NIVEAUX.map((n) => <option key={n} value={n}>{libelleNiveau(n)}</option>)}
              </Select>
            </Field>
            {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
            <Button disabled={creer.isPending} onClick={ajouter}>Créer la classe</Button>
          </div>
        </Card>
      </div>
      <Card title="Cours, exercices et quiz" className="mt-5">
        <p className="text-muted">Écrivez vos propres contenus, puis donnez-les à vos classes. Vos élèves rendent leurs copies ici, et vous les corrigez.</p>
        <div className="mt-4 flex flex-wrap gap-2">
          <ButtonLink to="/app/contenus" size="sm">Gérer mes contenus</ButtonLink>
          <ButtonLink to="/app/copies" variant="secondary" size="sm">Copies à corriger</ButtonLink>
        </div>
      </Card>
      <Card title="Parcours pédagogiques" className="mt-5">
        <p className="text-muted">Enchaînez plusieurs ressources dans un ordre donné, puis donnez le parcours à une classe.</p>
        <ButtonLink to="/app/parcours" variant="secondary" className="mt-4" size="sm">Gérer mes parcours</ButtonLink>
      </Card>
    </>
  )
}
