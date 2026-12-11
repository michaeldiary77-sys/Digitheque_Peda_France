import { Link, Outlet } from 'react-router-dom'
import { Wordmark } from '@/shared/components/Wordmark'
import { Notice } from '@/shared/ui/Notice'
import { flags } from '@/shared/lib/featureFlags'

/** Écrans de connexion et d'inscription : panneau bleu de marque + formulaire. */
export function AuthLayout() {
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <aside className="flex flex-col justify-between gap-8 bg-brand p-8 text-white md:w-[42%] md:max-w-[560px] md:p-14">
        <Wordmark invert size={44} />
        <div>
          <h2 className="text-[32px] font-extrabold leading-tight">Apprendre, comprendre, progresser.</h2>
          <p className="mt-3 text-[17px] text-[#DCE6FA]">Quiz corrigés, assistant IA qui cite ses sources et suivi de votre progression.</p>
        </div>
        <p className="text-sm text-[#DCE6FA]">Vos données sont traitées conformément au RGPD.</p>
      </aside>
      <main className="flex flex-1 items-center justify-center p-6 md:p-8">
        <div className="w-full max-w-[420px]">
          {flags.authDisabled && (
            <div className="mb-5"><Notice tone="warn">Authentification désactivée (mode test). <Link to="/app">Entrer dans l'application</Link></Notice></div>
          )}
          <Outlet />
          <p className="mt-6 text-sm"><Link to="/">Retour à l'accueil</Link></p>
        </div>
      </main>
    </div>
  )
}
