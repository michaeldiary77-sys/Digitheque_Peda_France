import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Input, Select } from '@/shared/ui/Field'
import { ROLES, ROLE_LABELS, type Role } from '@/shared/lib/roles'
import {
  dateCourte,
  dateHeure,
  euros,
  NATURE_DROITS_LABELS,
  STATUT_COMPTE_LABELS,
  STATUT_RESSOURCE_LABELS,
  TYPE_DROIT_LABELS,
} from '@/shared/lib/libelles'
import type { NatureDroits, StatutCompte, StatutRessource } from '@/shared/api/types'
import {
  adminApi,
  ADMIN_COMPTES_KEY,
  ADMIN_CONTENUS_KEY,
  ADMIN_JOURNAL_KEY,
  ADMIN_RGPD_KEY,
  useAdminComptes,
  useAdminJournal,
} from './api'
import { FinancesTab } from './FinancesTab'

type Onglet = 'tableau' | 'comptes' | 'journal' | 'rgpd' | 'contenus' | 'finances'

const ONGLETS: { id: Onglet; label: string }[] = [
  { id: 'tableau', label: 'Tableau de bord' },
  { id: 'comptes', label: 'Comptes' },
  { id: 'journal', label: 'Journal' },
  { id: 'rgpd', label: 'Droits RGPD' },
  { id: 'contenus', label: 'Contenus' },
  { id: 'finances', label: 'Abonnements et finances' },
]

/** Administration : comptes, audit, droits RGPD, contenus et offres (C35-C39). */
export function AdminPage() {
  const [onglet, setOnglet] = useState<Onglet>('tableau')
  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">Administration</h1>
      <div className="mb-5 flex flex-wrap gap-2">
        {ONGLETS.map((o) => (
          <Button key={o.id} size="sm" variant={onglet === o.id ? 'primary' : 'secondary'} onClick={() => setOnglet(o.id)}>
            {o.label}
          </Button>
        ))}
      </div>
      {onglet === 'tableau' && <TableauDeBord />}
      {onglet === 'comptes' && <Comptes />}
      {onglet === 'journal' && <Journal />}
      {onglet === 'rgpd' && <Droits />}
      {onglet === 'contenus' && <Contenus />}
      {onglet === 'finances' && <FinancesTab />}
    </>
  )
}

function TableauDeBord() {
  const { data, isLoading } = useQuery({ queryKey: ['admin', 'tableau'], queryFn: adminApi.tableauDeBord })
  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (!data) return null
  const stats = [
    { label: 'Encaissé (mois)', value: euros(data.encaisse_mois_centimes) },
    { label: 'Remboursé (mois)', value: euros(data.rembourse_mois_centimes) },
    { label: 'Paiements refusés (30 j)', value: String(data.paiements_refuses_30_jours) },
    { label: 'Renouvellements (7 j)', value: String(data.renouvellements_7_jours) },
    { label: 'Litiges ouverts', value: String(data.litiges_ouverts) },
    { label: 'Places attribuées', value: `${data.places_attribuees}/${data.places_total}` },
  ]
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {stats.map((s) => (
          <Card key={s.label}>
            <p className="text-sm text-muted">{s.label}</p>
            <p className="text-2xl font-extrabold">{s.value}</p>
          </Card>
        ))}
      </div>
      <Card title="Derniers événements" className="mt-5">
        {data.derniers_evenements.length === 0 && <p className="text-muted">Aucun événement.</p>}
        <ul className="flex flex-col gap-1.5 text-sm">
          {data.derniers_evenements.map((e, i) => (
            <li key={i} className="flex flex-wrap gap-2">
              <span className="text-muted">{dateHeure(e.date_evenement)}</span>
              <span className="font-semibold">{e.action}</span>
              {e.details && <span className="text-muted">{e.details}</span>}
            </li>
          ))}
        </ul>
      </Card>
    </>
  )
}

function Comptes() {
  const qc = useQueryClient()
  const [email, setEmail] = useState('')
  const [role, setRole] = useState<Role | ''>('')
  const [statut, setStatut] = useState<StatutCompte | ''>('')
  const { data, isLoading } = useAdminComptes({ email: email || undefined, role, statut })
  const invalider = () => qc.invalidateQueries({ queryKey: ADMIN_COMPTES_KEY })
  const changerRole = useMutation({ mutationFn: ({ id, nouveau }: { id: string; nouveau: Role }) => adminApi.changerRole(id, nouveau, 'Modification depuis l’administration'), onSuccess: invalider })
  const suspendre = useMutation({ mutationFn: (id: string) => adminApi.changerStatut(id, 'SUSPENDRE', 'Suspension administrative'), onSuccess: invalider })
  const reactiver = useMutation({ mutationFn: (id: string) => adminApi.changerStatut(id, 'REACTIVER', 'Réactivation administrative'), onSuccess: invalider })

  return (
    <Card title="Comptes">
      <div className="mb-4 grid gap-3 sm:grid-cols-3">
        <Field label="Rechercher par e-mail" htmlFor="compte-email">
          <Input id="compte-email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="nom@exemple.fr" />
        </Field>
        <Field label="Rôle" htmlFor="compte-role">
          <Select id="compte-role" value={role} onChange={(e) => setRole(e.target.value as Role | '')}>
            <option value="">Tous</option>
            {ROLES.map((r) => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
          </Select>
        </Field>
        <Field label="Statut" htmlFor="compte-statut">
          <Select id="compte-statut" value={statut} onChange={(e) => setStatut(e.target.value as StatutCompte | '')}>
            <option value="">Tous</option>
            {Object.entries(STATUT_COMPTE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
        </Field>
      </div>
      {isLoading && <p className="text-muted" role="status">Chargement…</p>}
      <p className="mb-2 text-sm text-muted">{data?.total ?? 0} compte{(data?.total ?? 0) > 1 ? 's' : ''}</p>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-line">
              <th className="py-2 pr-3">Nom</th><th className="py-2 pr-3">E-mail</th><th className="py-2 pr-3">Rôle</th><th className="py-2 pr-3">Statut</th><th className="py-2">Actions</th>
            </tr>
          </thead>
          <tbody>
            {data?.comptes.map((c) => (
              <tr key={c.id_utilisateur} className="border-b border-line last:border-0">
                <td className="py-2 pr-3 font-semibold">{c.prenom} {c.nom}</td>
                <td className="py-2 pr-3">{c.email}</td>
                <td className="py-2 pr-3">
                  <Select
                    aria-label={`Rôle de ${c.email}`}
                    value={c.role}
                    onChange={(e) => changerRole.mutate({ id: c.id_utilisateur, nouveau: e.target.value as Role })}
                  >
                    {ROLES.filter((r) => r !== 'ADMINISTRATEUR').map((r) => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
                  </Select>
                </td>
                <td className="py-2 pr-3">
                  <Chip tone={c.statut_compte === 'ACTIF' ? 'ok' : c.statut_compte === 'SUSPENDU' ? 'danger' : 'plain'}>
                    {STATUT_COMPTE_LABELS[c.statut_compte]}
                  </Chip>
                </td>
                <td className="py-2">
                  {c.role !== 'ADMINISTRATEUR' && (
                    c.statut_compte === 'SUSPENDU' ? (
                      <Button size="sm" disabled={reactiver.isPending} onClick={() => reactiver.mutate(c.id_utilisateur)}>Réactiver</Button>
                    ) : (
                      <Button size="sm" variant="secondary" disabled={suspendre.isPending} onClick={() => suspendre.mutate(c.id_utilisateur)}>Suspendre</Button>
                    )
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

function Journal() {
  const qc = useQueryClient()
  const [action, setAction] = useState('')
  const { data, isLoading } = useAdminJournal({ action: action || undefined, limite: 100 })
  return (
    <Card title="Journal d’audit">
      <div className="mb-4 max-w-[320px]">
        <Field label="Filtrer par action" htmlFor="journal-action">
          <Input id="journal-action" value={action} onChange={(e) => setAction(e.target.value)} placeholder="CONNEXION, ROLE, ..." />
        </Field>
      </div>
      <Button size="sm" variant="secondary" onClick={() => qc.invalidateQueries({ queryKey: ADMIN_JOURNAL_KEY })}>Rafraîchir</Button>
      {isLoading && <p className="mt-3 text-muted" role="status">Chargement…</p>}
      <p className="mb-2 mt-3 text-sm text-muted">{data?.total ?? 0} événement{(data?.total ?? 0) > 1 ? 's' : ''}</p>
      <ul className="flex flex-col gap-1.5 text-sm">
        {data?.evenements.map((e) => (
          <li key={e.id_evenement_audit} className="flex flex-wrap gap-2 border-b border-line pb-1.5 last:border-0">
            <span className="text-muted">{dateHeure(e.date_heure)}</span>
            <Chip tone="plain">{e.type_evenement}</Chip>
            <span className="font-semibold">{e.action}</span>
            {e.details && <span className="text-muted">{e.details}</span>}
          </li>
        ))}
      </ul>
    </Card>
  )
}

function Droits() {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({ queryKey: ADMIN_RGPD_KEY, queryFn: () => adminApi.droitsRgpd('ENREGISTREE') })
  const traiter = useMutation({ mutationFn: adminApi.traiterDroit, onSuccess: () => qc.invalidateQueries({ queryKey: ADMIN_RGPD_KEY }) })
  return (
    <Card title="Demandes de droits RGPD">
      <Notice tone="warn">Traiter une demande d’effacement anonymise le compte de façon irréversible.</Notice>
      {isLoading && <p className="mt-3 text-muted" role="status">Chargement…</p>}
      {data?.length === 0 && <p className="mt-3 text-muted">Aucune demande en attente.</p>}
      <ul className="mt-3 flex flex-col gap-2">
        {data?.map((d) => (
          <li key={d.id_demande_droit_rgpd} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-3">
            <span className="flex-1 font-semibold">{d.email}</span>
            <Chip tone="plain">{TYPE_DROIT_LABELS[d.type_droit]}</Chip>
            {d.en_retard && <Chip tone="danger">En retard</Chip>}
            <span className="text-sm text-muted">échéance {dateCourte(d.echeance)}</span>
            <Button size="sm" disabled={traiter.isPending} onClick={() => traiter.mutate(d.id_demande_droit_rgpd)}>Marquer traitée</Button>
          </li>
        ))}
      </ul>
    </Card>
  )
}

function Contenus() {
  const qc = useQueryClient()
  const [statut, setStatut] = useState<StatutRessource>('VALIDE')
  const { data, isLoading } = useQuery({ queryKey: [...ADMIN_CONTENUS_KEY, statut], queryFn: () => adminApi.ressources(statut) })
  const [droitsPour, setDroitsPour] = useState<string | null>(null)
  const [nature, setNature] = useState<NatureDroits>('CREATION_ORIGINALE')
  const [titulaire, setTitulaire] = useState('')
  const [licence, setLicence] = useState('CC BY-SA 4.0')
  const [erreur, setErreur] = useState<string>()
  const invalider = () => qc.invalidateQueries({ queryKey: ADMIN_CONTENUS_KEY })
  const enregistrerDroits = useMutation({
    mutationFn: () => adminApi.droitsAuteur(droitsPour!, { nature, titulaire: titulaire.trim(), licence: licence.trim() }),
    onSuccess: async () => { setDroitsPour(null); setTitulaire(''); await invalider() },
  })
  const publier = useMutation({ mutationFn: adminApi.publier, onSuccess: invalider })

  async function validerDroits() {
    setErreur(undefined)
    if (!titulaire.trim() || !licence.trim()) return setErreur('Titulaire et licence sont obligatoires.')
    try {
      await enregistrerDroits.mutateAsync()
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'enregistrement a échoué.")
    }
  }

  return (
    <Card title="Contenus et droits d’auteur">
      <div className="mb-4 max-w-[280px]">
        <Field label="Statut" htmlFor="contenu-statut">
          <Select id="contenu-statut" value={statut} onChange={(e) => setStatut(e.target.value as StatutRessource)}>
            {Object.entries(STATUT_RESSOURCE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
        </Field>
      </div>
      {isLoading && <p className="text-muted" role="status">Chargement…</p>}
      {data?.length === 0 && <p className="text-muted">Aucune ressource dans ce statut.</p>}
      <ul className="flex flex-col gap-2">
        {data?.map((r) => (
          <li key={r.id_ressource} className="rounded-lg border border-line p-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="flex-1 font-semibold">{r.titre}</span>
              <Chip tone={r.droits ? 'ok' : 'danger'}>{r.droits ? 'Droits renseignés' : 'Droits manquants'}</Chip>
              <Chip tone={r.indexable ? 'ok' : 'plain'}>{r.indexable ? 'Indexable' : 'Non indexable'}</Chip>
            </div>
            <p className="mt-1 text-sm text-muted">{r.licence} · accès {r.acces}{r.date_publication ? ` · publié le ${dateCourte(r.date_publication)}` : ''}</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" onClick={() => { setDroitsPour(r.id_ressource); setTitulaire(r.droits?.titulaire ?? ''); setLicence(r.droits?.licence ?? r.licence) }}>
                Renseigner les droits
              </Button>
              {r.statut === 'VALIDE' && (
                <Button size="sm" disabled={publier.isPending || !r.droits} onClick={() => publier.mutate(r.id_ressource)}>Publier</Button>
              )}
            </div>
            {droitsPour === r.id_ressource && (
              <div className="mt-3 grid gap-2.5 rounded-lg bg-tint p-3 sm:grid-cols-3">
                <Field label="Nature" htmlFor={`nature-${r.id_ressource}`}>
                  <Select id={`nature-${r.id_ressource}`} value={nature} onChange={(e) => setNature(e.target.value as NatureDroits)}>
                    {Object.entries(NATURE_DROITS_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                  </Select>
                </Field>
                <Field label="Titulaire" htmlFor={`titulaire-${r.id_ressource}`}>
                  <Input id={`titulaire-${r.id_ressource}`} value={titulaire} onChange={(e) => setTitulaire(e.target.value)} />
                </Field>
                <Field label="Licence" htmlFor={`licence-${r.id_ressource}`}>
                  <Input id={`licence-${r.id_ressource}`} value={licence} onChange={(e) => setLicence(e.target.value)} />
                </Field>
                {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink sm:col-span-3">{erreur}</p>}
                <div className="sm:col-span-3">
                  <Button size="sm" disabled={enregistrerDroits.isPending} onClick={validerDroits}>Enregistrer</Button>
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
    </Card>
  )
}

