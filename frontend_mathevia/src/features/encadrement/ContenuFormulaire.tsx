import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Field, Input, MultiChoice, Select, Textarea } from '@/shared/ui/Field'
import { TexteMath } from '@/shared/components/TexteMath'
import { api } from '@/shared/api/client'
import { NIVEAUX, libelleNiveau } from '@/shared/lib/niveaux'
import type { ContenuDetail, NiveauCode, Referentiel, TypeContenu } from '@/shared/api/types'
import type { ContenuPayload } from './api'
import { messageErreur } from './messages'

const AIDE_FORMULES = 'Écrivez normalement. Pour une formule, mettez-la entre deux dollars : $\\frac{1}{2}$ ou $x^2$.'

/** Cours, exercice ou quiz : création et modification avec le même formulaire. */
export function ContenuFormulaire({ type, contenu, libelleBouton, onEnregistrer }: {
  type: TypeContenu
  contenu?: ContenuDetail
  libelleBouton: string
  onEnregistrer: (payload: ContenuPayload) => Promise<unknown>
}) {
  const { data: referentiel } = useQuery({ queryKey: ['referentiel'], queryFn: () => api<Referentiel>('/referentiel') })
  const [titre, setTitre] = useState(contenu?.titre ?? '')
  const [resume, setResume] = useState(contenu?.resume ?? '')
  const [niveau, setNiveau] = useState<NiveauCode | ''>(contenu?.niveau.code ?? '')
  const [notions, setNotions] = useState<string[]>(contenu?.notions.map((n) => n.code) ?? [])
  const [texte, setTexte] = useState(contenu?.texte ?? '')
  const [indication, setIndication] = useState(contenu?.indication ?? '')
  const [corrige, setCorrige] = useState(contenu?.corrige ?? '')
  const [duree, setDuree] = useState(contenu?.duree_minutes ? String(contenu.duree_minutes) : '')
  const [erreur, setErreur] = useState<string>()
  const [enCours, setEnCours] = useState(false)

  const cycle = referentiel?.cycles.find((c) => c.niveaux.some((n) => n.code === niveau))?.code
  // Notions du cycle choisi, plus celles déjà cochées (un exercice de révision peut dépasser le cycle).
  const proposees = referentiel?.notions.filter((n) => n.cycle === cycle || notions.includes(n.code)) ?? []

  async function enregistrer() {
    setErreur(undefined)
    if (!titre.trim()) return setErreur('Donnez un titre.')
    if (!niveau) return setErreur('Choisissez un niveau.')
    if (notions.length === 0) return setErreur('Choisissez au moins une notion.')
    if (type !== 'QUIZ' && !texte.trim()) return setErreur(type === 'COURS' ? 'Écrivez le cours.' : "Écrivez l'énoncé.")
    if (duree && !(Number(duree) >= 1 && Number(duree) <= 240)) return setErreur('La durée va de 1 à 240 minutes.')
    setEnCours(true)
    try {
      await onEnregistrer({
        type_ressource: type,
        titre: titre.trim(),
        resume: resume.trim(),
        niveau,
        notions,
        texte: type === 'QUIZ' ? null : texte.trim(),
        indication: type === 'EXERCICE' ? indication.trim() || null : null,
        corrige: type === 'EXERCICE' ? corrige.trim() || null : null,
        duree_minutes: type === 'QUIZ' && duree ? Math.round(Number(duree)) : null,
      })
    } catch (e) {
      setErreur(messageErreur(e, "L'enregistrement a échoué."))
    } finally {
      setEnCours(false)
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <Field label="Titre" htmlFor="contenu-titre">
        <Input id="contenu-titre" maxLength={200} value={titre} onChange={(e) => setTitre(e.target.value)} />
      </Field>
      <Field label="Niveau" htmlFor="contenu-niveau">
        <Select id="contenu-niveau" value={niveau} onChange={(e) => { setNiveau(e.target.value as NiveauCode | ''); setNotions([]) }}>
          <option value="">Choisir…</option>
          {NIVEAUX.map((n) => <option key={n} value={n}>{libelleNiveau(n)}</option>)}
        </Select>
      </Field>
      {niveau && (
        <MultiChoice
          legend="Notions travaillées"
          options={proposees.map((n) => n.code)}
          labels={Object.fromEntries(proposees.map((n) => [n.code, n.libelle]))}
          value={notions}
          onChange={setNotions}
          hint={referentiel && proposees.length === 0 ? 'Aucune notion enregistrée pour ce niveau. Choisissez un autre niveau.' : undefined}
        />
      )}
      <Field label="Présentation (facultatif)" htmlFor="contenu-resume">
        <Input id="contenu-resume" maxLength={1000} value={resume} onChange={(e) => setResume(e.target.value)} />
      </Field>
      {type !== 'QUIZ' && (
        <>
          <Field label={type === 'COURS' ? 'Cours' : 'Énoncé'} htmlFor="contenu-texte" hint={AIDE_FORMULES}>
            <Textarea id="contenu-texte" rows={type === 'COURS' ? 12 : 6} maxLength={50000} value={texte} onChange={(e) => setTexte(e.target.value)} />
          </Field>
          {texte.includes('$') && <Apercu titre="Aperçu" texte={texte} />}
        </>
      )}
      {type === 'EXERCICE' && (
        <>
          <Field label="Indication pour l'élève (facultatif)" htmlFor="contenu-indication">
            <Textarea id="contenu-indication" rows={2} maxLength={2000} value={indication} onChange={(e) => setIndication(e.target.value)} />
          </Field>
          <Field label="Corrigé (facultatif)" htmlFor="contenu-corrige" hint="L'élève ne le voit qu'une fois sa copie corrigée.">
            <Textarea id="contenu-corrige" rows={4} maxLength={20000} value={corrige} onChange={(e) => setCorrige(e.target.value)} />
          </Field>
          {corrige.includes('$') && <Apercu titre="Aperçu du corrigé" texte={corrige} />}
        </>
      )}
      {type === 'QUIZ' && (
        <Field label="Durée conseillée en minutes (facultatif)" htmlFor="contenu-duree">
          <Input id="contenu-duree" type="number" min={1} max={240} value={duree} onChange={(e) => setDuree(e.target.value)} />
        </Field>
      )}
      {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
      <Button disabled={enCours} onClick={enregistrer}>{libelleBouton}</Button>
    </div>
  )
}

function Apercu({ titre, texte }: { titre: string; texte: string }) {
  return (
    <div className="rounded-lg bg-tint px-4 py-3">
      <p className="mb-1 text-sm font-bold">{titre}</p>
      <TexteMath texte={texte} />
    </div>
  )
}
