import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Field, Input } from '@/shared/ui/Field'
import { Notice } from '@/shared/ui/Notice'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { dateHeure } from '@/shared/lib/libelles'
import { libelleNiveau } from '@/shared/lib/niveaux'
import { messageErreur } from '@/features/encadrement/messages'
import type { BattleVue, EspaceBattles } from '@/shared/api/types'
import { BATTLES_KEY, battleApi } from './api'
import { issue, titreBattle } from './libelles'

/** Battles de l'élève : participation volontaire, duels, Battles de classe, badges, classement. */
export function BattlesPage() {
  const { data: espace, isLoading, error } = useQuery({ queryKey: BATTLES_KEY, queryFn: battleApi.espace })
  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (!espace) return <Notice tone="warn">{messageErreur(error, 'Les Battles ne sont pas disponibles pour le moment.')}</Notice>
  return (
    <>
      <h1 className="text-[32px] font-extrabold">Battles</h1>
      <p className="mb-5 text-muted">Cinq questions de maths, une minute par question. La justesse compte d’abord, la rapidité donne un bonus.</p>
      {espace.pseudonyme === null ? <Inscription aRejoindre={espace.a_rejoindre.length} /> : <Espace espace={espace} />}
    </>
  )
}

function useActualiser() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: BATTLES_KEY })
}

function Inscription({ aRejoindre }: { aRejoindre: number }) {
  const actualiser = useActualiser()
  const participer = useMutation({ mutationFn: battleApi.participer, onSuccess: actualiser })
  return (
    <Card title="Voulez-vous participer ?" className="max-w-[640px]">
      {aRejoindre > 0 && <p className="mb-3"><Chip>Une Battle attend dans votre classe</Chip></p>}
      <ul className="mb-4 list-disc pl-5 text-muted">
        <li>C’est facultatif, et cela ne compte pas dans votre progression ni dans vos notes.</li>
        <li>Les autres joueurs voient un pseudonyme tiré au hasard, jamais votre nom. Seul l’enseignant de votre classe le voit.</li>
        <li>Pendant une Battle, l’assistant IA est coupé.</li>
        <li>Vous pouvez arrêter quand vous voulez : vos résultats de Battles sont alors effacés.</li>
      </ul>
      {participer.isError && <Erreur e={participer.error} />}
      <Button disabled={participer.isPending} onClick={() => participer.mutate()}>Participer aux Battles</Button>
    </Card>
  )
}

const Erreur = ({ e }: { e: unknown }) => (
  <p role="alert" className="mb-3 text-sm font-semibold text-danger-ink">{messageErreur(e, 'L’action a échoué. Réessayez.')}</p>
)

function Espace({ espace }: { espace: EspaceBattles }) {
  const actualiser = useActualiser()
  const navigate = useNavigate()
  const [code, setCode] = useState('')
  const ouvrir = async (b: BattleVue) => {
    await actualiser()
    navigate(`/app/battles/${b.id_battle}`)
  }
  const duel = useMutation({ mutationFn: battleApi.duel, onSuccess: ouvrir })
  const parCode = useMutation({ mutationFn: battleApi.parCode, onSuccess: ouvrir })
  const rejoindre = useMutation({ mutationFn: battleApi.rejoindre, onSuccess: ouvrir })
  const changer = useMutation({ mutationFn: battleApi.participer, onSuccess: actualiser })
  const quitter = useMutation({ mutationFn: battleApi.quitter, onSuccess: actualiser })
  const { bilan } = espace

  return (
    <>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <span>Je joue sous le nom de <b>{espace.pseudonyme}</b></span>
        <Button variant="secondary" size="sm" disabled={changer.isPending} onClick={() => changer.mutate()}>Changer de pseudonyme</Button>
        <span className="text-sm text-muted">
          {bilan.jouees} Battle{bilan.jouees > 1 ? 's' : ''} · {bilan.victoires} victoire{bilan.victoires > 1 ? 's' : ''}
          {bilan.reussite !== null && ` · ${bilan.reussite} % de bonnes réponses`}
        </span>
      </div>

      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Card title="Faire un duel">
          {(duel.isError || parCode.isError) && <Erreur e={duel.error ?? parCode.error} />}
          {!espace.duel_possible && <div className="mb-3"><Notice>Pas encore assez de questions en {libelleNiveau(espace.niveau)} pour un duel. Les Battles de votre classe restent possibles.</Notice></div>}
          <div className="flex flex-wrap gap-2">
            <Button disabled={!espace.duel_possible || duel.isPending} onClick={() => duel.mutate(false)}>Trouver un adversaire</Button>
            <Button variant="secondary" disabled={!espace.duel_possible || duel.isPending} onClick={() => duel.mutate(true)}>Défier un camarade</Button>
          </div>
          <p className="mt-3 text-sm text-muted">Chacun joue quand il veut, dans les 24 heures, sur les mêmes questions de {libelleNiveau(espace.niveau)}.</p>
          <form
            className="mt-4 flex flex-wrap items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              if (code.trim()) parCode.mutate(code)
            }}
          >
            <div className="min-w-[160px] flex-1">
              <Field label="Code reçu d’un camarade" htmlFor="code-duel">
                <Input id="code-duel" autoComplete="off" autoCapitalize="characters" maxLength={20} value={code} onChange={(e) => setCode(e.target.value)} />
              </Field>
            </div>
            <Button type="submit" variant="secondary" disabled={!code.trim() || parCode.isPending}>Rejoindre</Button>
          </form>
        </Card>

        <Card title="À jouer et en attente">
          {rejoindre.isError && <Erreur e={rejoindre.error} />}
          {espace.a_rejoindre.length + espace.en_cours.length === 0 && <p className="text-muted">Aucune Battle en cours.</p>}
          <ul className="flex flex-col gap-2">
            {espace.a_rejoindre.map((b) => (
              <Ligne key={b.id_battle} battle={b}>
                <Button size="sm" aria-label={`Participer à ${titreBattle(b)}`} disabled={rejoindre.isPending} onClick={() => rejoindre.mutate(b.id_battle)}>Participer</Button>
              </Ligne>
            ))}
            {espace.en_cours.map((b) => (
              <Ligne key={b.id_battle} battle={b}>
                <ButtonLink size="sm" variant={b.etat === 'FINI' ? 'secondary' : 'primary'} to={`/app/battles/${b.id_battle}`}>
                  {b.etat === 'FINI' ? 'En attente des autres' : 'Jouer'}
                </ButtonLink>
              </Ligne>
            ))}
          </ul>
        </Card>

        <Card title="Mes badges">
          <ul className="grid gap-3 sm:grid-cols-2">
            {espace.badges.map((b) => (
              <li key={b.code} className={`rounded-lg border p-3 ${b.obtenu ? 'border-brand bg-tint' : 'border-line'}`}>
                <p className="font-bold">{b.titre}{b.obtenu && <span className="text-ok"> ✓ obtenu</span>}</p>
                <p className="mb-2 text-sm text-muted">{b.description}</p>
                {!b.obtenu && <ProgressBar value={(100 * b.valeur) / b.objectif} label={`${b.titre} : ${b.valeur} sur ${b.objectif}`} />}
              </li>
            ))}
          </ul>
        </Card>

        <ClassementMois />
      </div>

      {espace.terminees.length > 0 && (
        <Card title="Battles terminées" className="mt-5">
          <ul className="flex flex-col gap-2">
            {espace.terminees.map((b) => (
              <Ligne key={b.id_battle} battle={b}>
                <Chip tone={b.victoire ? 'ok' : 'brand'}>{issue(b)}</Chip>
                <ButtonLink size="sm" variant="secondary" to={`/app/battles/${b.id_battle}`}>Revoir</ButtonLink>
              </Ligne>
            ))}
          </ul>
        </Card>
      )}

      <p className="mt-6">
        <Button
          variant="ghost"
          size="sm"
          disabled={quitter.isPending}
          onClick={() => {
            if (confirm('Ne plus participer ? Votre pseudonyme, vos résultats de Battles et vos badges seront effacés.')) quitter.mutate()
          }}
        >
          Ne plus participer aux Battles
        </Button>
      </p>
    </>
  )
}

function Ligne({ battle: b, children }: { battle: BattleVue; children: React.ReactNode }) {
  return (
    <li className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5">
      <span className="min-w-[150px] flex-1">
        <span className="font-semibold">{titreBattle(b)}</span>
        {!b.terminee && <span className="block text-sm text-muted">Jusqu’au {dateHeure(b.date_limite)}</span>}
      </span>
      {children}
    </li>
  )
}

function ClassementMois() {
  const { data } = useQuery({ queryKey: [...BATTLES_KEY, 'classement'], queryFn: battleApi.classement })
  return (
    <Card title={`Classement du mois${data ? ` · ${libelleNiveau(data.niveau)}` : ''}`}>
      {data?.lignes.length === 0 && <p className="text-muted">Personne n’est encore classé ce mois-ci. Un duel terminé contre un adversaire suffit.</p>}
      <ol className="flex flex-col gap-1.5">
        {data?.lignes.map((l) => (
          <li key={l.pseudonyme} className={`flex items-center gap-3 rounded-lg px-3 py-2 ${l.moi ? 'bg-tint' : ''}`}>
            <b className="w-7 text-brand">{l.rang}</b>
            <span className="flex-1 font-semibold">{l.pseudonyme}{l.moi && ' (moi)'}</span>
            <span className="text-sm text-muted">{l.victoires} victoire{l.victoires > 1 ? 's' : ''}</span>
            <b>{l.points} pts</b>
          </li>
        ))}
      </ol>
      <p className="mt-3 text-sm text-muted">Seuls les duels contre un adversaire tiré au sort comptent. Le classement repart de zéro chaque mois.</p>
    </Card>
  )
}
