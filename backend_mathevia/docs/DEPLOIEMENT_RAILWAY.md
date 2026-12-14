# Déploiement sur Railway

Ce guide met AutoPed en ligne sur [Railway](https://railway.com) à partir du dépôt GitHub. Toute la configuration technique est versionnée dans le dépôt ; il ne reste à faire dans l'interface de Railway que la création des services et la saisie des variables.

## À savoir avant d'ouvrir aux utilisateurs

| Fonction | État en production | Conséquence |
|---|---|---|
| Envoi d'e-mails | **aucun prestataire branché** : les messages ne partent pas (un avertissement est journalisé) | pas de réinitialisation de mot de passe ; un apprenant de moins de 15 ans reste en attente, faute de consentement parental |
| Paiement | seul le simulateur existe, et il est **désactivé en production** | laisser `ABONNEMENTS_OUVERTS=non` tant qu'un vrai prestataire n'est pas intégré |
| Compilation LaTeX | le bac à sable `bwrap` n'est pas disponible sur Railway | `LATEX_COMPILATEUR=aucun` : les fiches s'enregistrent, sans PDF |
| Sauvegardes | `scripts.sauvegarde` demande `pg_dump`, absent de l'image | utiliser les sauvegardes de la base proposées par Railway (offres payantes) |
| Assistant IA | `IA_FOURNISSEUR=aucun` | l'assistant répond qu'il est indisponible |

Le déploiement convient donc tout de suite pour une **recette en ligne** : comptes créés par l'administrateur, catalogue, quiz, espaces par rôle. L'ouverture au public demande l'envoi d'e-mails.

## Architecture

```
Navigateur ──HTTPS──▶ frontend (Caddy, domaine public)
                         ├── /            fichiers du front (application monopage)
                         └── /api/*  ──▶  backend (FastAPI, réseau privé, préfixe /api retiré)
                                              └──▶ Postgres (réseau privé)
cron-echeances ─┐
cron-purge ─────┴──▶ Postgres        (tâches quotidiennes, même image que le backend)
```

Le navigateur ne voit qu'une seule origine. Le cookie de session `HttpOnly; Secure; SameSite=lax` fonctionne donc sans CORS. Le backend **n'a pas de domaine public**.

Fichiers du dépôt utilisés :

| Service | Dossier racine | Fichier de configuration |
|---|---|---|
| backend | `/backend_mathevia` | `/backend_mathevia/railway.json` (migrations avant chaque déploiement, contrôle `/sante`) |
| frontend | `/frontend_mathevia` | `/frontend_mathevia/railway.json` (image Caddy, voir `Caddyfile`) |
| cron-echeances | `/backend_mathevia` | `/backend_mathevia/railway.echeances.json` (tous les jours à 02:15 UTC) |
| cron-purge | `/backend_mathevia` | `/backend_mathevia/railway.purge.json` (tous les jours à 02:30 UTC) |

## 1. Projet et base de données

1. Sur Railway, créez un projet vide.
2. Ajoutez une base **PostgreSQL** (*Create → Database → PostgreSQL*) et gardez le nom de service `Postgres`.
3. Choisissez une **région en Europe** pour la base et pour tous les services. La plateforme accueille des données de mineurs (RGPD).

## 2. Service `backend`

1. *Create → GitHub Repo* : choisissez le dépôt `Digitheque_Peda_France`, puis renommez le service **`backend`**. Le nom compte : le front s'y réfère.
2. Dans *Settings* :
   - *Root Directory* : `/backend_mathevia`
   - *Config-as-code / Railway Config File* : `/backend_mathevia/railway.json`
   - *Networking* : **ne générez pas** de domaine public.
3. Dans *Variables* :

   | Variable | Valeur |
   |---|---|
   | `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` |
   | `ENVIRONNEMENT` | `production` |
   | `PORT` | `8000` |
   | `PROXY_DE_CONFIANCE` | `oui` |
   | `URL_FRONTEND` | `https://${{frontend.RAILWAY_PUBLIC_DOMAIN}}` (à saisir une fois le front créé) |
   | `ABONNEMENTS_OUVERTS` | `non` |
   | `LATEX_COMPILATEUR` | `aucun` |

   L'adresse `postgresql://…` fournie par Railway est convertie automatiquement pour le pilote psycopg 3.

À chaque déploiement, Railway construit l'image (`Dockerfile`) puis lance `alembic upgrade head`. Il démarre l'API seulement si les migrations réussissent, et ne bascule le trafic qu'une fois que `/sante` répond.

## 3. Service `frontend`

1. *Create → GitHub Repo* : même dépôt, service renommé **`frontend`**.
2. Dans *Settings* :
   - *Root Directory* : `/frontend_mathevia`
   - *Railway Config File* : `/frontend_mathevia/railway.json`
   - *Networking → Generate Domain* : c'est l'adresse publique du site.
3. Dans *Variables* :

   | Variable | Valeur |
   |---|---|
   | `BACKEND_URL` | `http://${{backend.RAILWAY_PRIVATE_DOMAIN}}:8000` |

Ensuite, revenez sur `backend` et vérifiez `URL_FRONTEND`. Cette adresse sert à construire les liens envoyés par e-mail.

## 4. Tâches quotidiennes

Créez deux services de plus à partir du même dépôt : `cron-echeances` et `cron-purge`. Pour chacun :

- *Root Directory* : `/backend_mathevia`
- *Railway Config File* : `/backend_mathevia/railway.echeances.json` ou `/backend_mathevia/railway.purge.json`
- *Variables* : `DATABASE_URL=${{Postgres.DATABASE_URL}}` et `ENVIRONNEMENT=production`.

Railway lance la commande à l'heure prévue (en UTC), puis arrête le conteneur. Les deux scripts sont idempotents.

## 5. Premier démarrage

Une fois `backend` déployé, ouvrez un terminal dans son conteneur, avec la CLI Railway (`railway ssh`, service `backend`) ou depuis l'interface. Puis lancez :

```bash
python scripts/ressources_depart.py          # contenus de départ (idempotent)
python scripts/offres_depart.py              # offres, prix provisoires (idempotent)
python scripts/creer_admin.py adresse@domaine.fr Nom Prénom
```

Le mot de passe de l'administrateur est demandé au clavier : il n'est ni affiché ni enregistré. Les adresses en `.invalid` ou `.test` sont refusées en production.

Les CGV ne sont pas chargées automatiquement. L'administrateur les publie depuis *Administration → Finances*, une fois le texte validé par un juriste.

## 6. Vérifications

Remplacez `SITE` par le domaine du front.

- [ ] `https://SITE/api/sante` répond `{"statut":"ok",…}`
- [ ] `https://SITE/connexion` affiche la page de connexion (rechargement compris)
- [ ] La connexion de l'administrateur fonctionne. Dans l'onglet réseau du navigateur, le cookie `autoped_session` porte les attributs `HttpOnly`, `Secure` et `SameSite=Lax`.
- [ ] `https://SITE/api/docs` renvoie 404 (documentation fermée en production)
- [ ] Limitation des requêtes par client : depuis votre poste, une 11ᵉ tentative de connexion ratée en moins d'une minute renvoie 429. Depuis un autre réseau (téléphone en 4G), la connexion reste possible. Si ce second réseau est aussi bloqué, le backend voit l'adresse interne de Railway au lieu de celle du client : ajoutez la plage concernée à `trusted_proxies` dans `frontend_mathevia/Caddyfile`.
- [ ] Les services `cron-*` affichent une exécution réussie le lendemain.

## Mises à jour

Chaque fusion dans `main` redéploie les services concernés :
- les services du backend surveillent `backend_mathevia/**` ;
- le front surveille `frontend_mathevia/**`.

Une migration qui échoue bloque le déploiement : la version précédente reste en ligne.

## Domaine personnalisé

Ajoutez le domaine sur le service `frontend` (*Networking → Custom Domain*), puis mettez à jour `URL_FRONTEND` sur `backend`.

## Essai en local

La même chaîne (PostgreSQL, image du backend, image Caddy du front) a été validée avec Docker. Le test de bout en bout `frontend_mathevia/src/e2e/backend.e2e.test.ts` est passé à travers Caddy, 11 tests sur 11 (voir `frontend_mathevia/docs/E2E.md`).
