import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import type { ContenuDetail, TypeContenu } from '@/shared/api/types'
import { ContenuFormulaire } from './ContenuFormulaire'
import { QuestionsQuiz } from './QuestionsQuiz'
import { CONTENUS_KEY, encadrementApi } from './api'
import { messageErreur } from './messages'

/** Un contenu de l'enseignant : le modifier, gérer les questions d'un quiz, le supprimer. */
export function ContenuPage() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const navigate = useNavigate()
  const cle = [...CONTENUS_KEY, id]
  const { data, isLoading } = useQuery({ queryKey: cle, queryFn: () => encadrementApi.contenu(id), enabled: !!id, retry: false })
  const [enregistre, setEnregistre] = useState(false)
  const supprimer = useMutation({
    mutationFn: () => encadrementApi.supprimerContenu(id),
    onSuccess: async () => {
      navigate('/app/contenus')
      await qc.invalidateQueries({ queryKey: CONTENUS_KEY, exact: true })
    },
  })

  async function recevoir(contenu: ContenuDetail) {
    qc.setQueryData(cle, contenu)
    await qc.invalidateQueries({ queryKey: CONTENUS_KEY, exact: true })
  }

  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (!data) return <Notice tone="warn">Ce contenu est introuvable.</Notice>

  return (
    <>
      <Link to="/app/contenus" className="text-sm">← Mes contenus</Link>
      <div className="mb-1 mt-1 flex flex-wrap items-center gap-2">
        <h1 className="text-[32px] font-extrabold">{data.titre}</h1>
        <Chip>{TYPE_RESSOURCE_LABELS[data.type_ressource]}</Chip>
      </div>
      <p className="mb-4 text-muted">
        {data.classes.length ? `Donné à ${data.classes.join(', ')}.` : <>Pas encore donné. Ouvrez <Link to="/app/enseignant">une classe</Link>, puis « Donner un travail ».</>}
      </p>

      {data.type_ressource === 'QUIZ' && <div className="mb-5"><QuestionsQuiz contenu={data} onChange={recevoir} /></div>}

      <Card title={data.type_ressource === 'QUIZ' ? 'Informations du quiz' : 'Modifier'}>
        <ContenuFormulaire
          type={data.type_ressource as TypeContenu}
          contenu={data}
          libelleBouton="Enregistrer"
          onEnregistrer={async (payload) => {
            setEnregistre(false)
            await recevoir(await encadrementApi.modifierContenu(id, payload))
            setEnregistre(true)
          }}
        />
        {enregistre && <div className="mt-3"><Notice tone="ok">Modifications enregistrées.{data.classes.length ? ' Vos élèves voient la nouvelle version.' : ''}</Notice></div>}
      </Card>

      <div className="mt-5">
        <Button variant="secondary" size="sm" disabled={supprimer.isPending} onClick={() => { if (confirm(`Supprimer « ${data.titre} » ?`)) supprimer.mutate() }}>
          Supprimer ce contenu
        </Button>
        {supprimer.isError && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">{messageErreur(supprimer.error, 'La suppression a échoué.')}</p>}
      </div>
    </>
  )
}
