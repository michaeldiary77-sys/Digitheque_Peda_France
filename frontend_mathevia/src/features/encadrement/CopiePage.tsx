import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Input, Select, Textarea } from '@/shared/ui/Field'
import { TexteMath } from '@/shared/components/TexteMath'
import { dateCourte } from '@/shared/lib/libelles'
import type { Appreciations, AppreciationCopie, CopieDetail } from '@/shared/api/types'
import { PhotosCopie } from '@/features/travail/PhotosCopie'
import { noteSaisie } from '@/features/travail/note'
import { APPRECIATION_LABELS, CRITERES } from '@/features/suivi/appreciations'
import { COPIES_KEY, encadrementApi } from './api'
import { messageErreur } from './messages'

/** Lire une copie à côté du corrigé, donner une note et un commentaire. */
export function CopiePage() {
  const { id = '' } = useParams()
  const { data, isLoading } = useQuery({ queryKey: [...COPIES_KEY, id], queryFn: () => encadrementApi.copie(id), enabled: !!id, retry: false })

  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (!data) return <Notice tone="warn">Cette copie est introuvable, ou l’élève a quitté la classe.</Notice>

  return (
    <>
      <Link to="/app/copies" className="text-sm">← Copies</Link>
      <div className="mb-1 mt-1 flex flex-wrap items-center gap-2">
        <h1 className="text-[32px] font-extrabold">{data.prenom} {data.nom}</h1>
        {data.en_retard && <Chip tone="danger">En retard</Chip>}
        {data.date_correction && <Chip tone="ok">Corrigée</Chip>}
      </div>
      <p className="mb-4 text-muted">{data.titre} · {data.classe} · rendue le {dateCourte(data.date_rendu)}</p>

      <div className="grid items-start gap-5 lg:grid-cols-[1.3fr_1fr]">
        <div className="flex flex-col gap-5">
          <Card title="Copie de l'élève">
            {data.texte && <TexteMath texte={data.texte} />}
            {data.pages.length > 0 && (
              <div className={data.texte ? 'mt-4' : ''}><PhotosCopie adresses={data.pages.map((p) => `/api/enseignant/copies/${data.id_copie}/pages/${p}`)} /></div>
            )}
          </Card>
          <Card title="Énoncé"><TexteMath texte={data.enonce} /></Card>
          {data.corrige && <Card title="Corrigé"><TexteMath texte={data.corrige} /></Card>}
        </div>
        <Correction key={data.id_copie} copie={data} />
      </div>
    </>
  )
}

function Correction({ copie }: { copie: CopieDetail }) {
  const qc = useQueryClient()
  const [note, setNote] = useState(noteSaisie(copie.note))
  const [commentaire, setCommentaire] = useState(copie.commentaire ?? '')
  const [avis, setAvis] = useState<Appreciations>({ raisonnement: copie.raisonnement, redaction: copie.redaction, calculs: copie.calculs })
  const [erreur, setErreur] = useState<string>()
  const corriger = useMutation({
    mutationFn: () => encadrementApi.corriger(copie.id_copie, { note: note.trim().replace(',', '.') || null, commentaire: commentaire.trim() || null, ...avis }),
    onSuccess: async (c) => {
      qc.setQueryData([...COPIES_KEY, copie.id_copie], c)
      await qc.invalidateQueries({ queryKey: COPIES_KEY, exact: true })
    },
    onError: (e) => setErreur(messageErreur(e, "L'enregistrement a échoué.")),
  })

  function enregistrer() {
    setErreur(undefined)
    const valeur = note.trim().replace(',', '.')
    if (valeur && !(/^\d{1,2}(\.\d{1,2})?$/.test(valeur) && Number(valeur) <= 20)) return setErreur('La note va de 0 à 20, par exemple 14,5.')
    if (!valeur && !commentaire.trim() && !Object.values(avis).some(Boolean)) return setErreur('Donnez une note, un commentaire ou une appréciation.')
    corriger.mutate()
  }

  return (
    <Card title="Correction">
      <div className="flex flex-col gap-3">
        <Field label="Note sur 20 (facultatif)" htmlFor="correction-note">
          <Input id="correction-note" inputMode="decimal" value={note} onChange={(e) => setNote(e.target.value)} placeholder="14,5" />
        </Field>
        {CRITERES.map(({ champ, libelle }) => (
          <Field key={champ} label={`${libelle} (facultatif)`} htmlFor={`avis-${champ}`}>
            <Select id={`avis-${champ}`} value={avis[champ] ?? ''} onChange={(e) => setAvis({ ...avis, [champ]: (e.target.value || null) as AppreciationCopie | null })}>
              <option value="">Pas d’avis</option>
              {Object.entries(APPRECIATION_LABELS).map(([code, texte]) => <option key={code} value={code}>{texte}</option>)}
            </Select>
          </Field>
        ))}
        <Field label="Commentaire (facultatif)" htmlFor="correction-commentaire">
          <Textarea id="correction-commentaire" rows={5} maxLength={2000} value={commentaire} onChange={(e) => setCommentaire(e.target.value)} placeholder="Ce qui est réussi, ce qu'il faut revoir…" />
        </Field>
        {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
        <Button disabled={corriger.isPending} onClick={enregistrer}>{copie.date_correction ? 'Modifier la correction' : 'Envoyer la correction'}</Button>
        {corriger.isSuccess && !erreur && <Notice tone="ok">Correction enregistrée. L’élève la voit dans son espace{copie.corrige ? ', avec le corrigé' : ''}.</Notice>}
        {!copie.date_correction && <p className="text-sm text-muted">Une fois corrigée, la copie ne peut plus être modifiée par l’élève.</p>}
      </div>
    </Card>
  )
}
