# Mathévia : frontend

React 18 + Vite + TypeScript. Le backend est une API FastAPI. L'interface suit les maquettes Mathévia (bleu `#0B3A9E` et rouge `#D7141A` du logo, police Plus Jakarta Sans). Le plan de développement et le product backlog sont dans les documents partagés de l'équipe.

## Démarrage

```bash
npm install
copy .env.example .env.local     # Windows (cmd). Sous macOS ou Linux : cp .env.example .env.local
npm run dev                      # http://localhost:5173
```

Avec `VITE_USE_MOCKS=true` (valeur par défaut de `.env.example`), l'application tourne sans backend grâce à MSW (`src/mocks/`). La base de données des mocks est en mémoire : un rechargement de la page remet tout à zéro.

Avec `VITE_USE_MOCKS=false`, les appels `/api/*` sont relayés vers FastAPI (`VITE_API_PROXY_TARGET`, `http://localhost:8000` par défaut). Même origine pour le navigateur : le cookie de session `HttpOnly` fonctionne sans CORS.

### Comptes de test (mocks)

N'importe quel e-mail et mot de passe fonctionnent. L'e-mail choisit le comportement :

| E-mail contenant | Effet |
|---|---|
| (autre) | Apprenant, profil complet : arrive sur son accueil |
| `suspendu` | Connexion refusée (compte suspendu, C70) |
| `concepteur`, `relecteur`, `administrateur`, `etablissement` | Rôle attribué, profil à compléter à la première connexion |
| `inconnu` (e-mail d'un enfant ou d'un apprenant dans un profil) | Simule un compte inexistant |

Pour tester un formulaire de profil à l'inscription, créez un compte en choisissant le rôle (Apprenant, Parent, Enseignant / Formateur, Tuteur).

## Scripts

| Commande | Rôle |
|---|---|
| `npm run dev` | serveur de développement |
| `npm run typecheck` | vérification TypeScript |
| `npm run lint` | ESLint |
| `npm test` | tests Vitest (unitaires, composants et parcours de bout en bout avec les mocks) |
| `npm run build` | build de production |
| `npm run api:types` | génère `src/shared/api/schema.d.ts` depuis l'OpenAPI de FastAPI |

La CI (`.github/workflows/ci.yml`) lance typecheck, lint, tests et build sur chaque pull request.

## Organisation du code

```
src/
  app/        routeur, gardes (RequireAuth, RequireProfile, RequireRole), layouts, menus par rôle
  shared/     ui/ (Button, Field, Card, Chip, ProgressBar, Notice), components/ (Wordmark, AccessDenied, MathText, Placeholder), api/, lib/
  features/   un dossier par fonctionnalité, chacun exporte ses routes (routes.tsx)
  mocks/      handlers MSW et données d'exemple
docs/
  decisions.md             journal des décisions et points ouverts
  prototype/               prototype HTML navigable d'une page (référence de comportement)
public/logo-mathevia.jpeg  logo
```

Layouts : `PublicLayout` (en-tête public), `AuthLayout` (connexion et inscription, panneau bleu), `AppLayout` (menu latéral bleu par rôle), `FocusLayout` (passage d'un quiz, sans menu).

Pour ajouter un écran : créez la page dans votre `features/<nom>/`, déclarez la route dans `routes.tsx` (avec `RequireRole`), ajoutez l'entrée de menu dans `src/app/navigation.ts`.

## Répartition

| Dev | Fonctionnalités |
|---|---|
| A | `auth`, `profil`, `admin` (zones 1 et 6), socle partagé |
| B | `quiz`, `assistant-ia`, `progression`, `catalogue`, `home` (zones 2, 3, 5 consultation) |
| C | `encadrement`, `atelier` (zones 4 et 5 production) |
| à attribuer | `abonnement` (zone 7, derrière le flag `VITE_FLAG_ABONNEMENT`) |

Chaque `routes.tsx` contient en commentaire les contraintes du dossier de conception (C…, H…) à respecter.

## Déjà en place (d'après les maquettes)

- **Public :** accueil, ressources (le visiteur ne voit que les ressources publiques, C30), consultation d'une ressource avec refus expliqué, page des offres (à construire).
- **Compte :** connexion (compte suspendu géré), inscription (4 rôles libres, accord RGPD), mot de passe oublié (message identique, C72), page d'attente de l'accord parental.
- **Profils des 8 rôles :** un formulaire par rôle, généré depuis `features/profil/config.ts` et validé par `schema.ts` (Zod). Règles du document H26 v2 : âge de 5 à 100 ans, e-mail du parent avant 15 ans, plusieurs enfants pour le parent, téléphone international, limites de caractères, engagements obligatoires. Les 4 rôles attribués voient leur formulaire à la première connexion.
- **Espace apprenant :** accueil, mes quiz (entraînement ou évaluation, reprise), passage du quiz question par question, correction détaillée à la fin (C9), assistant IA (sources, quota, signalement avec motif, bloqué en évaluation), progression par notion.
- **Gardes :** visiteur vers connexion, profil incomplet vers formulaire de profil (C64), compte en attente vers page d'attente, rôle non autorisé vers son accueil.
- **Composants transverses :** `AccessDenied` (refus unique pour connexion, abonnement, quota, évaluation en cours), `MathText` (KaTeX).

Les espaces des autres rôles (enseignant, tuteur, parent, concepteur, relecteur, administrateurs) affichent encore des écrans `Placeholder`, avec le profil déjà fonctionnel.

## Contrat d'API supposé (à confirmer avec le backend)

Toutes les routes sont préfixées par `/api`. Les mocks (`src/mocks/handlers.ts`) servent de spécification de départ.

- `GET /auth/me`, `POST /auth/login`, `POST /auth/register`, `POST /auth/logout`, `POST /auth/password-reset`
- `PUT /profil` : `{ role, values }`. `GET /auth/me` renvoie `profilComplet` (dérivé, C66) et `statutCompte`.
- `GET /quizzes`, `POST /quizzes/:id/attempts` (`mode`), `GET /attempts/current`, `POST /attempts/:id/answers` (`choix`), `GET /attempts/:id/result` (refusé tant que le quiz n'est pas terminé)
- `GET /assistant/quota`, `POST /assistant/questions`, `POST /assistant/signalements`
- `GET /progression`
- `GET /ressources` (filtres `niveau`, `q`), `GET /ressources/:id`
- Refus d'accès : statut 403 avec `{ detail: { motifRefus, message } }`, `motifRefus` valant `CONNEXION_REQUISE`, `ABONNEMENT_REQUIS`, `QUOTA_ATTEINT` ou `EVALUATION_EN_COURS`.
- Un Apprenant de moins de 15 ans reste `EN_ATTENTE_ACTIVATION` jusqu'à la confirmation du parent.

Les chemins et noms de champs seront alignés sur le schéma OpenAPI dès qu'il existe.
