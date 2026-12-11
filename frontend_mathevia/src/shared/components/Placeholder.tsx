import { Card } from '@/shared/ui/Card'

/** Écran à construire. Indique la zone, le responsable et les cas d'utilisation concernés. */
export function Placeholder({ titre, zone, responsable, notes }: { titre: string; zone: string; responsable: string; notes?: string }) {
  return (
    <Card title={titre}>
      <p className="text-sm text-muted">{zone} · responsable : {responsable}</p>
      {notes && <p className="mt-2 text-sm">{notes}</p>}
    </Card>
  )
}
