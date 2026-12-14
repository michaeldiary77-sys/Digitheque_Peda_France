import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Input, MultiChoice, Select, Textarea } from '@/shared/ui/Field'
import { api } from '@/shared/api/client'
import { dateCourte, ACCES_LABELS, STATUT_RESSOURCE_LABELS, TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import { NIVEAUX, libelleNiveau } from '@/shared/lib/niveaux'
import type { NiveauCode, Referentiel, TypeConception } from '@/shared/api/types'
import { conceptionApi, CONCEPTION_KEY, useMesRessources } from './api'

/** Atelier du concepteur : ses brouillons, versions, quiz (cycle C31). */
export function AtelierPage() {
  const { data, isLoading } = useMesRessources()
  const { data: referentiel } = useQuery({ queryKey: ['referentiel'], queryFn: () => api<Referentiel>('/referentiel') })
  const qc = useQueryClient()
  const [onglet, setOnglet] = useState<'document' | 'quiz'>('document')
  const [erreur, setErreur] = useState<string>()

  const [type, setType] = useState<TypeConception>('FICHE_METHODE')
  const [titre, setTitre] = useState('')
  const [resume, setResume] = useState('')
  const [niveau, setNiveau] = useState<NiveauCode>('4E')
  const [notions, setNotions] = useState<string[]>([])
  const [contenu, setContenu] = useState('')
  const [objectif, setObjectif] = useState('')
  const [etapes, setEtapes] = useState('')
  const [acces, setAcces] = useState<'PUBLIC' | 'CONNECTE' | 'ABONNE'>('CONNECTE')

  const [quizTitre, setQuizTitre] = useState('')
  const [quizResume, setQuizResume] = useState('')

  const creerDoc = useMutation({
    mutationFn: () =>
      conceptionApi.creer({
        type_ressource: type,
        titre: titre.trim(),
        resume: resume.trim(),
        niveau,
        notions,
        contenu_latex: contenu,
        acces,
        objectif: type === 'FICHE_METHODE' ? objectif.trim() : null,
        etapes: type === 'FICHE_METHODE' ? etapes.split('\n').map((e) => e.trim()).filter(Boolean) : [],
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: CONCEPTION_KEY }),
  })
  const creerQuiz = useMutation({
    mutationFn: () =>
      conceptionApi.creerQuiz({ titre: quizTitre.trim(), resume: quizResume.trim(), niveau, notions, acces }),
    onSuccess: () => qc.invalidateQueries({ queryKey: CONCEPTION_KEY }),
  })

  const notionsOptions = referentiel?.notions.map((n) => n.code) ?? []

  async function soumettreDocument() {
    setErreur(undefined)
    if (!titre.trim() || !resume.trim() || !contenu.trim()) return setErreur('Titre, résumé et contenu LaTeX sont obligatoires.')
    if (notions.length === 0) return setErreur('Choisissez au moins une notion.')
    if (type === 'FICHE_METHODE' && (!objectif.trim() || !etapes.trim())) return setErreur('Une fiche méthode demande un objectif et au moins une étape.')
    try {
      await creerDoc.mutateAsync()
      setTitre(''); setResume(''); setContenu(''); setObjectif(''); setEtapes(''); setNotions([])
    } catch (e) {
      setErreur(e instanceof Error ? e.message : 'La création a échoué.')
    }
  }

  async function soumettreQuiz() {
    setErreur(undefined)
    if (!quizTitre.trim() || !quizResume.trim()) return setErreur('Titre et résumé sont obligatoires.')
    if (notions.length === 0) return setErreur('Choisissez au moins une notion.')
    try {
      await creerQuiz.mutateAsync()
      setQuizTitre(''); setQuizResume('')
    } catch (e) {
      setErreur(e instanceof Error ? e.message : 'La création a échoué.')
    }
  }

  return (
    <>
      <h1 className="mb-1 text-[32px] font-extrabold">Atelier</h1>
      <p className="mb-4 text-muted">Créez des fiches, livres et quiz, compilez-les puis soumettez-les à la relecture.</p>

      <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
        <Card title="Mes contenus">
          {isLoading && <p className="text-muted" role="status">Chargement…</p>}
          {data?.length === 0 && <p className="text-muted">Aucun contenu pour le moment.</p>}
          <ul className="flex flex-col gap-2.5">
            {data?.map((r) => (
              <li key={r.id_ressource}>
                <Link
                  to={r.type_ressource === 'QUIZ' ? `/app/atelier/quiz/${r.id_ressource}` : `/app/atelier/${r.id_ressource}`}
                  className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-3 no-underline"
                >
                  <span className="flex-1 font-semibold text-ink">{r.titre}</span>
                  <Chip tone="plain">{TYPE_RESSOURCE_LABELS[r.type_ressource]}</Chip>
                  <Chip tone={r.statut === 'PUBLIE' ? 'ok' : r.statut === 'REFUSE' ? 'danger' : 'brand'}>
                    {STATUT_RESSOURCE_LABELS[r.statut]}
                  </Chip>
                  <span className="text-sm text-muted">{r.niveau.libelle} · {r.nombre_versions} version{r.nombre_versions > 1 ? 's' : ''} · {dateCourte(r.date_creation)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>

        <Card title="Nouveau contenu">
          <div className="mb-3 flex gap-2">
            <Button size="sm" variant={onglet === 'document' ? 'primary' : 'secondary'} onClick={() => setOnglet('document')}>Document</Button>
            <Button size="sm" variant={onglet === 'quiz' ? 'primary' : 'secondary'} onClick={() => setOnglet('quiz')}>Quiz</Button>
          </div>
          <div className="mb-3 flex flex-col gap-2.5">
            <Field label="Niveau" htmlFor="atelier-niveau">
              <Select id="atelier-niveau" value={niveau} onChange={(e) => setNiveau(e.target.value as NiveauCode)}>
                {NIVEAUX.map((n) => <option key={n} value={n}>{libelleNiveau(n)}</option>)}
              </Select>
            </Field>
            <Field label="Accès" htmlFor="atelier-acces">
              <Select id="atelier-acces" value={acces} onChange={(e) => setAcces(e.target.value as 'PUBLIC' | 'CONNECTE' | 'ABONNE')}>
                {Object.entries(ACCES_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </Select>
            </Field>
            <MultiChoice legend="Notions" options={notionsOptions} value={notions} onChange={setNotions} />
          </div>

          {onglet === 'document' ? (
            <div className="flex flex-col gap-2.5">
              <Field label="Type" htmlFor="atelier-type">
                <Select id="atelier-type" value={type} onChange={(e) => setType(e.target.value as TypeConception)}>
                  <option value="FICHE_METHODE">Fiche méthode</option>
                  <option value="LIVRE">Livre</option>
                </Select>
              </Field>
              <Field label="Titre" htmlFor="atelier-titre"><Input id="atelier-titre" value={titre} onChange={(e) => setTitre(e.target.value)} /></Field>
              <Field label="Résumé" htmlFor="atelier-resume"><Textarea id="atelier-resume" rows={2} value={resume} onChange={(e) => setResume(e.target.value)} /></Field>
              {type === 'FICHE_METHODE' && (
                <>
                  <Field label="Objectif" htmlFor="atelier-objectif"><Input id="atelier-objectif" value={objectif} onChange={(e) => setObjectif(e.target.value)} /></Field>
                  <Field label="Étapes (une par ligne)" htmlFor="atelier-etapes"><Textarea id="atelier-etapes" rows={2} value={etapes} onChange={(e) => setEtapes(e.target.value)} /></Field>
                </>
              )}
              <Field label="Contenu LaTeX" htmlFor="atelier-contenu">
                <Textarea id="atelier-contenu" rows={6} value={contenu} onChange={(e) => setContenu(e.target.value)} placeholder={'\\section{...}\n...'} />
              </Field>
              {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
              <Button disabled={creerDoc.isPending} onClick={soumettreDocument}>Créer le brouillon</Button>
            </div>
          ) : (
            <div className="flex flex-col gap-2.5">
              <Field label="Titre" htmlFor="quiz-titre"><Input id="quiz-titre" value={quizTitre} onChange={(e) => setQuizTitre(e.target.value)} /></Field>
              <Field label="Résumé" htmlFor="quiz-resume"><Textarea id="quiz-resume" rows={2} value={quizResume} onChange={(e) => setQuizResume(e.target.value)} /></Field>
              {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
              <Button disabled={creerQuiz.isPending} onClick={soumettreQuiz}>Créer le quiz</Button>
            </div>
          )}
        </Card>
      </div>
      <Notice>Un contenu doit être compilé sans erreur avant de pouvoir être soumis. Le relecteur valide les notions et la correction.</Notice>
    </>
  )
}
