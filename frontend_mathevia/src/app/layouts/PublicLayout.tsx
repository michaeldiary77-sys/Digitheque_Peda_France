import { Link, Outlet } from 'react-router-dom'
import { useSession } from '@/features/auth/useSession'
import { ROLE_HOME } from '@/shared/lib/roles'
import { flags } from '@/shared/lib/featureFlags'
import { Wordmark } from '@/shared/components/Wordmark'
import { ButtonLink } from '@/shared/ui/Button'

export function PublicLayout() {
  const { data: user } = useSession()
  return (
    <div className="min-h-screen">
      <header className="flex flex-wrap items-center gap-5 border-b border-line bg-surface px-4 py-3 md:px-10 md:py-0 md:h-[72px]">
        <Wordmark to={user?.profil_complet ? ROLE_HOME[user.role] : '/'} />
        <nav className="flex flex-1 gap-6 font-semibold" aria-label="Navigation principale">
          <Link to="/ressources" className="text-ink no-underline hover:text-danger">Ressources</Link>
          {flags.abonnement && <Link to="/offres" className="text-ink no-underline hover:text-danger">Offres</Link>}
        </nav>
        {user ? (
          <ButtonLink to={ROLE_HOME[user.role]} size="sm">Mon espace</ButtonLink>
        ) : (
          <>
            <ButtonLink to="/connexion" variant="secondary" size="sm">Se connecter</ButtonLink>
            <ButtonLink to="/inscription" size="sm">Créer un compte</ButtonLink>
          </>
        )}
      </header>
      <main className="mx-auto max-w-[1180px] px-4 py-8 md:px-10"><Outlet /></main>
      <footer className="border-t border-line px-4 py-4 text-center text-sm md:px-10">
        <Link to="/confidentialite" className="text-muted">Règles de confidentialité</Link>
      </footer>
    </div>
  )
}
