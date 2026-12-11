import { useNavigate } from 'react-router-dom'
import { Button } from '@/shared/ui/Button'
import { Notice } from '@/shared/ui/Notice'
import { api } from '@/shared/api/client'
import { ROLE_HOME } from '@/shared/lib/roles'
import { flags } from '@/shared/lib/featureFlags'
import { useInvalidateSession, useSession } from '@/features/auth/useSession'

/** Compte d'un apprenant de moins de 15 ans, en attente de l'accord parental (C7, C8). */
export function WaitingPage() {
  const { data: user } = useSession()
  const navigate = useNavigate()
  const invalidate = useInvalidateSession()

  async function simuler() {
    await api('/dev/confirm-parent', { method: 'POST' })
    await invalidate()
    if (user) navigate(ROLE_HOME[user.role])
  }

  return (
    <div className="mx-auto max-w-[560px]">
      <h1 className="mb-4 text-3xl font-extrabold">Compte en attente</h1>
      <Notice tone="warn">Votre compte sera activé dès la confirmation de l'accord parental.</Notice>
      {flags.mocks && (
        <p className="mt-5"><Button onClick={simuler}>Simuler la confirmation du parent</Button></p>
      )}
    </div>
  )
}
