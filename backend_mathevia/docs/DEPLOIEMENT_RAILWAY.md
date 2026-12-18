# Déploiement sur Railway

Ce guide met AutoPed en ligne sur [Railway](https://railway.com) à partir du dépôt GitHub. Toute la configuration technique est versionnée dans le dépôt ; il ne reste à faire dans l'interface de Railway que la création des services et la saisie des variables.

## À savoir avant d'ouvrir aux utilisateurs

| Fonction | État en production | Conséquence |
|---|---|---|
| Envoi d'e-mails | par **Gmail** (section « E-mails avec Gmail ») ou **Brevo** (domaine authentifié requis) une fois configuré ; sans prestataire, rien ne part | sans prestataire : **inscription fermée** (le code de vérification ne peut pas être envoyé), pas de réinitialisation de mot de passe ni de consentement parental |
| Paiement | seul le simulateur existe, et il est **désactivé en production** | laisser `ABONNEMENTS_OUVERTS=non` tant qu'un vrai prestataire n'est pas intégré |
| Compilation LaTeX | le bac à sable `bwrap` n'est pas disponible sur Railway | `LATEX_COMPILATEUR=aucun` : les fiches s'enregistrent, sans PDF |
| Sauvegardes | `scripts.sauvegarde` demande `pg_dump`, absent de l'image | utiliser les sauvegardes de la base proposées par Railway (offres payantes) |
| Assistant IA | `IA_FOURNISSEUR=aucun` | l'assistant répond qu'il est indisponible |

Sans prestataire d'e-mails, le déploiement ne sert qu'à une recette : comptes créés par l'administrateur, catalogue, quiz, espaces par rôle. Avec Gmail ou Brevo, l'inscription publique fonctionne : l'adresse est prouvée par un code à 6 chiffres avant l'affichage du formulaire.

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

À chaque déploiement, Railway construit l'image (`Dockerfile`) puis lance `alembic upgrade head`. Il démarre l'API seulement si les migrations réussissent, et ne bascule le trafic qu'une fois que `/sante` répond. L'API s'ouvre tout de suite et, en arrière-plan, charge les cours, exercices et quiz de `contenus/` si `ENVIRONNEMENT=production` : le journal du service affiche « Contenus : … » avec la durée, ou « Contenus non chargés » suivi de l'erreur.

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

## E-mails avec Gmail (sans nom de domaine)

Le backend envoie les e-mails (code de vérification, mot de passe oublié, accord parental) avec **votre compte Gmail**, par l'API de Gmail. Les messages partent vraiment de Gmail : ils ne sont pas refusés comme un expéditeur `@gmail.com` envoyé par un autre service. Limite : environ 500 e-mails par jour. AutoPed ne reçoit que le droit **d'envoyer** (`gmail.send`) : ni lecture, ni suppression de vos e-mails.

Conseil : créez un compte Gmail dédié (par exemple `autoped.noreply@gmail.com`) plutôt que d'utiliser votre adresse personnelle.

### 1. Projet Google Cloud et API Gmail
1. Connecté avec ce compte Gmail, ouvrez https://console.cloud.google.com et créez un projet (*Sélectionner un projet → Nouveau projet*, nom : `AutoPed`).
2. Menu **API et services → Bibliothèque**, cherchez **Gmail API**, puis **Activer**.

### 2. Écran de consentement (*Google Auth Platform*)
Menu **API et services → Écran de consentement OAuth** (ou **Google Auth Platform**) :
1. **Branding / Informations sur l'application** : nom `AutoPed`, adresse d'assistance = votre Gmail.
2. **Audience / Type d'utilisateur** : **Externe**. Dans **Utilisateurs test**, ajoutez votre adresse Gmail.
3. **Accès aux données / Champs d'application** : *Ajouter des champs d'application*, cochez `https://www.googleapis.com/auth/gmail.send` (*Envoyer des e-mails en votre nom*), enregistrez.
4. **Audience → Publier l'application** (statut **En production**). **Important** : tant que l'application reste « En test », Google invalide l'autorisation au bout de **7 jours** et les e-mails cesseraient de partir. Google n'a pas besoin de valider l'application tant que vous êtes seul à l'autoriser : il affichera seulement un avertissement à l'étape 4.

### 3. Identifiants OAuth
**API et services → Identifiants → Créer des identifiants → ID client OAuth** (ou *Clients → Créer un client*) :
- **Type d'application** : **Application de bureau** ; nom : `AutoPed Railway`.
- Notez l'**ID client** (se termine par `.apps.googleusercontent.com`) et le **Code secret du client**. Ne les mettez pas dans le dépôt.

### 4. Autoriser l'envoi (une seule fois, sur votre ordinateur)
Depuis le dossier `backend_mathevia` (Python 3 suffit, rien à installer) :
```bash
python scripts/gmail_autoriser.py
```
Collez l'ID client puis le secret (la saisie du secret reste cachée). Le navigateur s'ouvre : choisissez le compte Gmail, puis, sur « Google n'a pas validé cette application », **Paramètres avancés → Accéder à AutoPed (non sécurisé)** : c'est votre propre application. Autorisez l'envoi d'e-mails. Le terminal affiche alors le **jeton de rafraîchissement** : c'est un secret, à copier seulement dans Railway.

### 5. Variables Railway (service `backend`, et services `cron-*`)

| Variable | Valeur |
|---|---|
| `COURRIEL_PRESTATAIRE` | `gmail` |
| `GMAIL_CLIENT_ID` | l'ID client (étape 3) |
| `GMAIL_CLIENT_SECRET` | le code secret du client (étape 3) |
| `GMAIL_REFRESH_TOKEN` | le jeton affiché par le script (étape 4) |
| `COURRIEL_EXPEDITEUR` | l'adresse Gmail autorisée (exactement celle-ci) |
| `COURRIEL_EXPEDITEUR_NOM` | `AutoPed` |

Les variables `BREVO_*` ne servent plus et peuvent être supprimées. Cliquez sur **Deploy**, puis faites un essai d'inscription.

En cas d'échec, le journal du backend indique `Google a refusé le jeton de rafraîchissement (statut …) : invalid_grant — …` (autorisation expirée ou retirée : vérifiez que l'application est **En production**, puis relancez le script) ou `Gmail a refusé le message (statut …) : …`.

## E-mails avec Brevo (code de vérification, mot de passe oublié, accord parental)

L'inscription commence par un code à 6 chiffres envoyé à l'adresse saisie : le formulaire du compte ne s'affiche qu'après ce code. Railway bloque l'envoi SMTP sur ses offres d'entrée de gamme ; le backend passe donc par l'**API web** de Brevo.

1. Créez un compte sur [brevo.com](https://www.brevo.com) (offre gratuite : environ 300 e-mails par jour).
2. **Expéditeur** : dans *Senders, Domains & Dedicated IPs → Senders*, ajoutez l'adresse d'envoi (par exemple `noreply@votre-domaine.fr`) et validez-la avec le lien reçu. Pour une meilleure délivrabilité, authentifiez aussi votre domaine (enregistrements DNS proposés par Brevo).
3. **Clé d'API** : *SMTP & API → API Keys → Generate a new API key*. Copiez-la : elle ne s'affiche qu'une fois. Ne la mettez jamais dans le dépôt ni dans un message.
4. Dans Railway, **backend → Variables**, ajoutez :

   | Variable | Valeur |
   |---|---|
   | `COURRIEL_PRESTATAIRE` | `brevo` |
   | `BREVO_CLE_API` | la clé copiée à l'étape 3 |
   | `COURRIEL_EXPEDITEUR` | l'adresse validée à l'étape 2 |
   | `COURRIEL_EXPEDITEUR_NOM` | `AutoPed` (nom affiché) |

5. Ajoutez les mêmes variables aux services `cron-*`, puis cliquez sur **Deploy**.

Vérification : sur le site, *Créer un compte*, saisissez votre adresse et cliquez sur *Recevoir un code* ; l'e-mail arrive en moins d'une minute (regardez aussi les courriers indésirables).

Règles : code valable 15 minutes, 5 essais au plus, un renvoi par minute et 5 envois par heure au maximum. Si Brevo refuse le message ou ne répond pas, le site affiche « L'e-mail n'a pas pu être envoyé » (erreur 503) et le journal du backend indique le statut renvoyé par Brevo, sans le contenu.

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
