import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Input, Select } from '@/shared/ui/Field'
import { NIVEAUX, libelleNiveau } from '@/shared/lib/niveaux'
import type { GroupeDetail, NiveauCode } from '@/shared/api/types'
import { encadrementApi } from './api'
import { messageErreur } from './messages'

/** Renommer la classe ou changer son niveau (EN-01). */
export function ModifierClasse({ groupe, onChange }: { groupe: GroupeDetail; onChange: () => Promise<void> }) {
  const [ouvert, setOuvert] = useState(false)
  const [nom, setNom] = useState(groupe.nom)
  const [niveau, setNiveau] = useState<NiveauCode | ''>(groupe.niveau ?? '')
  const enregistrer = useMutation({
    mutationFn: () => encadrementApi.modifierGroupe(groupe.id_groupe, { nom: nom.trim(), niveau: niveau || null }),
    onSuccess: async () => {
      await onChange()
      setOuvert(false)
    },
  })

  if (!ouvert) return <Button variant="secondary" size="sm" onClick={() => setOuvert(true)}>Modifier</Button>
  return (
    <form
      className="flex flex-wrap items-center gap-2"
      onSubmit={(e) => { e.preventDefault(); if (nom.trim()) enregistrer.mutate() }}
    >
      <Input aria-label="Nom de la classe" value={nom} onChange={(e) => setNom(e.target.value)} />
      <Select aria-label="Niveau de la classe" value={niveau} onChange={(e) => setNiveau(e.target.value as NiveauCode | '')}>
        <option value="">Niveau non précisé</option>
        {NIVEAUX.map((n) => <option key={n} value={n}>{libelleNiveau(n)}</option>)}
      </Select>
      <Button type="submit" size="sm" disabled={!nom.trim() || enregistrer.isPending}>Enregistrer</Button>
      <Button variant="ghost" size="sm" onClick={() => setOuvert(false)}>Annuler</Button>
      {enregistrer.isError && <p role="alert" className="w-full text-sm font-semibold text-danger-ink">{messageErreur(enregistrer.error, 'La modification a échoué.')}</p>}
    </form>
  )
}
