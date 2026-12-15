# Test de bout en bout contre le vrai backend

`src/e2e/backend.e2e.test.ts` appelle les fonctions d'API du front (`features/*/api.ts`), comme les écrans, à travers le proxy Vite et sans aucun mock. Il couvre chaque rôle : visiteur, apprenant, enseignant (classe, contenus, copies, tutorat), parent, concepteur, relecteur, administrateurs, abonnement particulier et établissement. Une route, une méthode ou un nom de champ faux renvoie un 4xx et fait échouer le test.

`npm test` l'ignore tant que `E2E_URL` n'est pas défini.

## 1. Backend (depuis `backend_mathevia`, environnement virtuel actif)

Utilisez une base dédiée ou de développement, jamais la production : le test crée des comptes `@exemple.invalid` et, si aucune n'existe, publie une version de CGV de test.

```bash
alembic upgrade head
python scripts/ressources_depart.py
python scripts/offres_depart.py
python scripts/creer_admin.py admin-e2e@exemple.invalid Admin E2E   # mot de passe demandé au clavier

ABONNEMENTS_OUVERTS=oui PAIEMENT_PRESTATAIRE=simulateur LIMITATION_REQUETES=non \
  VERIFICATION_EMAIL_OBLIGATOIRE=non \
  uvicorn app.main:app --port 8010
```

`VERIFICATION_EMAIL_OBLIGATOIRE=non` : le test crée des comptes sans passer par le code envoyé par e-mail (il ne lit pas les e-mails). Ce parcours est couvert par `tests/test_verification_email.py` (backend) et `src/app/inscription.test.tsx` (front).

Avec `LATEX_COMPILATEUR=local` (voir `docs/INSTALLATION.md`, « Compilation LaTeX en local »), la compilation d'une fiche est aussi testée ; sinon cette étape est sautée.

## 2. Front (depuis `frontend_mathevia`)

```bash
VITE_USE_MOCKS=false VITE_API_PROXY_TARGET=http://localhost:8010 npm run dev
```

## 3. Lancement

```bash
E2E_URL=http://localhost:5173 \
E2E_ADMIN_EMAIL=admin-e2e@exemple.invalid \
E2E_ADMIN_MOT_DE_PASSE='…' \
npm run test:e2e
```

Ne mettez pas le mot de passe dans un fichier suivi par git.

## En production

Le front appelle `/api/...`. Le serveur web qui le sert doit retirer ce préfixe avant de relayer vers FastAPI. Avec nginx, la barre finale de `proxy_pass` fait ce travail :

```nginx
location /api/ { proxy_pass http://127.0.0.1:8000/; }
```
