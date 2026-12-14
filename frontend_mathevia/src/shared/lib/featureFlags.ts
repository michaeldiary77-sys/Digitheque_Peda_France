// Fonctionnalités dont le périmètre n'est pas encore décidé (voir docs/decisions.md) et modes de test.

const dev = import.meta.env.DEV // vrai seulement avec `npm run dev` ou les tests, jamais dans un build de production

/** Lit une variable « true » / « false ». Sans valeur : actif avec `npm run dev`, inactif ailleurs (tests, production). */
const option = (valeur: string | undefined) => (valeur === 'true' ? true : valeur === 'false' ? false : import.meta.env.MODE === 'development')

const authDisabled = dev && option(import.meta.env.VITE_DISABLE_AUTH)

export const flags = {
  /** Zone 7 : abonnement et paiement (activé par défaut, `VITE_FLAG_ABONNEMENT=false` pour le masquer). */
  abonnement: import.meta.env.VITE_FLAG_ABONNEMENT !== 'false',
  /** Authentification désactivée pour tester le frontend. Jamais dans un build de production. */
  authDisabled,
  /** API simulée par MSW (imposée quand l'authentification est désactivée). Jamais dans un build de production. */
  mocks: dev && (option(import.meta.env.VITE_USE_MOCKS) || authDisabled),
} as const
