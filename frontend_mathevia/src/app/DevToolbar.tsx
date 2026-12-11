import { useQueryClient } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import { flags } from '@/shared/lib/featureFlags'
import { ROLES, ROLE_HOME, ROLE_LABELS, type Role } from '@/shared/lib/roles'
import { useSession } from '@/features/auth/useSession'
import { router } from './router'

/** Barre de test, visible seulement quand l'authentification est désactivée (VITE_DISABLE_AUTH, `npm run dev` uniquement). */
export function DevToolbar() {
  const qc = useQueryClient()
  const { data: user } = useSession()
  if (!flags.authDisabled) return null

  async function changerDeRole(role: Role) {
    await api('/dev/role', { method: 'POST', json: { role } })
    await qc.resetQueries()
    await router.navigate(ROLE_HOME[role])
  }

  return (
    <div className="fixed bottom-4 left-4 z-50 flex items-center gap-2.5 rounded-full bg-ink px-4 py-2 text-sm text-white shadow-lg">
      <span className="font-bold">Auth désactivée</span>
      <label htmlFor="dev-role" className="text-white/80">Rôle</label>
      <select
        id="dev-role"
        value={user?.role ?? 'APPRENANT'}
        onChange={(e) => void changerDeRole(e.target.value as Role)}
        className="rounded-md border-0 bg-white px-2 py-1 text-ink"
      >
        {ROLES.map((r) => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
      </select>
    </div>
  )
}
