import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useSession, useInvalidateSession } from '@/features/auth/useSession'
import { authApi } from '@/features/auth/api'
import { Button } from '@/shared/ui/Button'
import { Wordmark } from '@/shared/components/Wordmark'
import { ROLE_HOME, ROLE_LABELS } from '@/shared/lib/roles'
import { NAV_BY_ROLE } from '../navigation'

export function AppLayout() {
  const { data: user } = useSession()
  const navigate = useNavigate()
  const invalidate = useInvalidateSession()
  if (!user) return null

  async function deconnecter() {
    await authApi.logout()
    await invalidate()
    navigate('/')
  }

  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <aside className="flex flex-col gap-4 bg-brand px-4 py-4 text-white md:sticky md:top-0 md:h-screen md:w-60 md:gap-7 md:px-[18px] md:py-7">
        <div className="px-1.5"><Wordmark to={ROLE_HOME[user.role]} invert size={28} /></div>
        <nav aria-label="Navigation de l'espace" className="flex flex-wrap gap-1.5 md:flex-col">
          {NAV_BY_ROLE[user.role].map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end
              className={({ isActive }) =>
                `block rounded-[10px] px-3.5 py-3 font-bold no-underline ${isActive ? 'bg-white text-brand' : 'text-white hover:bg-white/15 hover:text-white'}`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="flex items-center justify-between gap-3 px-1.5 text-sm text-[#DCE6FA] md:mt-auto md:block md:px-0">
          <p>{user.prenom} · {ROLE_LABELS[user.role]}</p>
          <Button variant="secondary" size="sm" className="md:mt-2.5" onClick={deconnecter}>Se déconnecter</Button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 bg-paper px-4 py-6 md:px-9 md:py-8"><Outlet /></main>
    </div>
  )
}
