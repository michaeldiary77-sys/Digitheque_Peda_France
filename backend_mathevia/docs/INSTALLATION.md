# Sprint 0 — guide d'installation pas à pas (Windows 11)

Objectif : obtenir `GET /sante` → `{"statut":"ok"}`, `/docs` ouvert, `pytest` vert,
une base PostgreSQL vide joignable et un dépôt Git créé.

> Règle du plan de sprints : **un outil nouveau à la fois**. On installe d'abord le backend.
> React, Vite et Docker sont reportés.

---

## Étape 1 — Python 3.14.10

1. Télécharger le programme d'installation 64 bits :
   <https://www.python.org/ftp/python/3.14.10/python-3.14.10-amd64.exe>
   (ou le gestionnaire Python 3.14 récent : <https://www.python.org/downloads/release/python-31410/>).
2. Lancer l'installateur ; **coiser « Add Python to PATH »**, puis « Install Now ».
3. Vérifier dans un nouveau PowerShell :

```powershell
py -0p
py -3.14 --version
```

La version attendue est `Python 3.14.10`. Si `py -3.14` n'est pas reconnu, utiliser le chemin complet
`C:\Users\etudiant\AppData\Local\Programs\Python\Python314\python.exe`.

## Étape 2 — Mises à jour de sécurité : Git et VS Code

Git 2.54.0 présent est affecté par 6 CVE corrigées en **2.56.1** (dont une exécution de code
lors d'un clone récursif). Mettre à jour en priorité :

```powershell
winget upgrade --id Git.Git -e
winget upgrade --id Microsoft.VisualStudioCode -e
```

Versions cibles : **Git 2.56.1.windows.1**, **VS Code 1.146.0**.
Vérifier avec `git --version` et `code --version`.

## Étape 3 — PostgreSQL 18.7 + pgAdmin 4 v9.19

1. PostgreSQL 18.7 (stable ; la 19 est encore en RC) : <https://www.postgresql.org/download/windows/>
2. pgAdmin 4 v9.19 : <https://www.pgadmin.org/download/pgadmin-4-windows/>
   *(DBeaver Community 26.2.5 est une alternative, mais n'installer qu'un seul des deux.)*
3. Pendant l'installation PostgreSQL, choisir un mot de passe pour l'utilisateur `postgres` et le noter.
4. Dans pgAdmin, créer une base vide nommée **`autoped_dev`**.
5. Vérifier : dans pgAdmin, `autoped_dev` → « Query Tool » → `SELECT 1;` doit renvoyer 1.

> Si tu préfères respecter à la lettre le PDF (PostgreSQL 16), prends 16.16 — mais 18.7 est la
> dernière version stable gratuite et fonctionne de la même façon pour ce projet.

## Étape 4 — Environnement virtuel et dépendances Python

Depuis PowerShell, dans le dossier du backend :

```powershell
cd "C:\Users\etudiant\Desktop\Projet IA Math\Code Projet Mathevia\backend_mathevia"
py -3.14 -m venv .venv
.\.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Vérifier les versions installées :

```powershell
python -m pip list
```

## Étape 5 — Configuration de la base

```powershell
copy .env.example .env
notepad .env
```

Remplacer `postgres:postgres` par ton vrai mot de passe dans `DATABASE_URL`.
Si le mot de passe contient des caractères spéciaux (`@`, `#`, `/`), les encoder en URL
(`@` → `%40`, `#` → `%23`). Le fichier `.env` est ignoré par Git : ne jamais le committer.

Tester la connexion à la base vide :

```powershell
python scripts/verifier_base.py
```

Résultat attendu : `Connexion PostgreSQL OK : PostgreSQL 18.7 ...`.

## Étape 6 — Lancer l'API et ouvrir la documentation

```powershell
uvicorn app.main:app --reload
```

Ouvrir <http://127.0.0.1:8000/docs> puis essayer `GET /sante` dans le navigateur
(`http://127.0.0.1:8000/sante`). Résultat attendu : `{"statut":"ok","service":"autoped-api"}`.

Laisser Uvicorn tourner dans un terminal et ouvrir un **second** terminal pour l'étape 7.

## Étape 7 — Lancer le premier test pytest

```powershell
cd "C:\Users\etudiant\Desktop\Projet IA Math\Code Projet Mathevia\backend_mathevia"
.\.venv\Scripts\activate
python -m pytest
```

Résultat attendu : **3 tests passés** (`/sante` → 200, `/sante` dans OpenAPI, `/docs` disponible).

## Étape 8 — Créer le dépôt Git

À la racine du dépôt (le dossier `Code Projet Mathevia` contient backend et frontend) :

```powershell
cd "C:\Users\etudiant\Desktop\Projet IA Math\Code Projet Mathevia"
git init
git add .
git status
git commit -m "Sprint 0 : socle backend AutoPed (GET /sante, tests, documentation)"
git branch -M main
```

Ensuite créer un dépôt privé sur GitHub, puis :

```powershell
git remote add origin https://github.com/<ton-compte>/<nom-du-depot>.git
git push -u origin main
```

Ton identité Git est déjà configurée : `Fanomezantsoa-Dévellopeur <fanomezanaoriginal@gmail.com>`.

## Étape 9 — Tableaux et atelier

- Tableau de sprint : LibreOffice Calc (déjà installé) ou papier ; GitHub Projects en ligne si tu veux.
- Atelier de 2 h : voir [`ATELIER_S0.md`](ATELIER_S0.md).
- Backlog S1–S5 à estimer : voir [`BACKLOG_S1_S5.md`](BACKLOG_S1_S5.md).
- DoD à signer : voir [`DEFINITION_OF_DONE.md`](DEFINITION_OF_DONE.md).

---

## Checklist de fin de Sprint 0

- [ ] Python 3.14.10 installé et `py -3.14 --version` OK
- [ ] Git 2.56.1 et VS Code 1.146.0 mis à jour
- [ ] PostgreSQL 18.7 installé, base `autoped_dev` vide créée
- [ ] pgAdmin 9.19 (ou DBeaver 26.2.5) connecté à la base
- [ ] Environnement virtuel `.venv` créé, `requirements.txt` installé
- [ ] `python scripts/verifier_base.py` affiche « Connexion PostgreSQL OK »
- [ ] `GET /sante` répond `{"statut":"ok",...}` et `/docs` s'ouvre
- [ ] `python -m pytest` : 3 tests passés
- [ ] Dépôt Git créé, premier commit effectué, distant GitHub configuré
- [ ] Backlog S1–S5 estimé au planning poker
- [ ] Definition of Done signée par le chef de projet / Product Owner

## Reporté (pas maintenant)

Node 26.13.1 LTS (le Node 25.9.0 installé est EOL), React 19.3, Vite 8.3.8,
Tailwind 4.3.5, Docker Desktop 4.99.0. Le PDF demande de n'introduire qu'un outil nouveau à la fois.

---

# Compilation LaTeX en local (tests et atelier)

Sans TeX Live, `pytest` **ignore** les tests LaTeX (« TeX introuvable (pdflatex) ») et le bouton
« Compiler » de l'atelier répond 503 (« La compilation LaTeX n'est pas activée »). La CI, elle,
installe TeX Live et rend ces tests obligatoires (`LATEX_TESTS_OBLIGATOIRES=1`).

**Linux, avec les droits administrateur** (mêmes paquets que la CI) :

```bash
sudo apt-get install -y --no-install-recommends texlive-latex-base texlive-latex-recommended \
  texlive-lang-french texlive-fonts-recommended lmodern bubblewrap
```

**Linux, sans droits administrateur**, avec Docker : copier TeX Live dans le dossier personnel.

```bash
mkdir -p ~/.local/texlive
C=$(docker create texlive/texlive:latest-small)
docker cp $C:/usr/local/texlive/. ~/.local/texlive/ && docker rm $C
```

Puis, dans `backend_mathevia/.env` (jamais committé) :

```ini
LATEX_COMMANDE=/home/<vous>/.local/texlive/2026/bin/x86_64-linux/pdflatex
LATEX_COMPILATEUR=local     # active la compilation dans l'atelier
LATEX_BAC_A_SABLE=bwrap
```

**Windows** : bubblewrap n'existe pas sous Windows. Lancer le backend et les tests dans WSL 2
(Ubuntu), puis suivre la procédure Linux ci-dessus.

Vérification : `python -m pytest tests/test_latex.py -rs` ne doit plus afficher de `SKIPPED`.
Avec `LATEX_TESTS_OBLIGATOIRES=1`, un test ignoré devient un échec.

---

# Mise en production (Sprint 16, ADR-25)

Les étapes ci-dessus installent un poste de développement. Ci-dessous, la liste de contrôle
d'un serveur de recette ou de production (Linux, hébergement dans l'UE : voir
[`VERIFICATION_RGPD_S16.md`](VERIFICATION_RGPD_S16.md)).

## Configuration (`.env`, jamais committé)

| Variable | Valeur en production |
|---|---|
| `ENVIRONNEMENT` | `production` : cookie `Secure`, HSTS, simulateur de paiement refusé, docs fermées |
| `DATABASE_URL` | Compte PostgreSQL dédié, sans droit superutilisateur |
| `LIMITATION_REQUETES` | `oui` |
| `PROXY_DE_CONFIANCE` | `oui` **seulement** si nginx est devant et écrase `X-Forwarded-For` |
| `DOCS_EN_PRODUCTION` | `non` (le contrat est dans `docs/openapi.json`) |
| `ABONNEMENTS_OUVERTS`, `PAIEMENT_PRESTATAIRE` | Selon la décision d'ouverture (S13 à S15) |
| `SAUVEGARDE_DOSSIER`, `SAUVEGARDE_CONSERVATION` | Dossier hors de l'application ; 14 |

## Démarrage

```bash
python -m pip install -r requirements.txt
alembic upgrade head
python scripts/creer_admin.py EMAIL NOM PRENOM   # premier administrateur (mot de passe saisi, jamais affiché)
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 2 --proxy-headers
```

Derrière nginx (TLS, limites doublées : compteurs de l'API par processus, voir
[`REVUE_SECURITE_S16.md`](REVUE_SECURITE_S16.md), R1 et R2) :

```nginx
limit_req_zone $binary_remote_addr zone=auth:10m rate=10r/m;
server {
    listen 443 ssl;
    client_max_body_size 1m;
    location /auth/ { limit_req zone=auth burst=5; proxy_pass http://127.0.0.1:8000; proxy_set_header X-Forwarded-For $remote_addr; }
    location /      { proxy_pass http://127.0.0.1:8000; proxy_set_header X-Forwarded-For $remote_addr; }
}
```

## Tâches planifiées (cron de l'utilisateur de service)

```cron
# Échéances des abonnements (S14), purge (S16), sauvegarde (S16)
15 2 * * *  cd /srv/autoped/backend_mathevia && .venv/bin/python -m scripts.echeances
30 2 * * *  cd /srv/autoped/backend_mathevia && .venv/bin/python -m scripts.purge
45 2 * * *  cd /srv/autoped/backend_mathevia && .venv/bin/python -m scripts.sauvegarde sauvegarder
```

## Sauvegarde et restauration

```bash
python -m scripts.sauvegarde sauvegarder                         # → sauvegardes/autoped-AAAAMMJJ-….dump
python -m scripts.sauvegarde restaurer FICHIER.dump URL_CIBLE    # base cible vide ou à écraser
python -m scripts.sauvegarde verifier URL_CIBLE                  # compare DATABASE_URL et la cible
```

- Le client PostgreSQL doit être de la même version majeure que le serveur, ou plus
  récent (18). Si besoin, `PG_BIN=/usr/lib/postgresql/18/bin`.
- **Essayer une restauration au moins une fois par mois** dans une base jetable, puis
  lancer `verifier`.
- Copier les sauvegardes chiffrées hors du serveur, dans l'UE (écart E5).

## Vérifications après déploiement

- [ ] `GET /sante` → `{"statut":"ok"}` ; `/docs` → 404
- [ ] En-têtes présents : `curl -sI https://…/sante` montre `strict-transport-security`, `x-content-type-options`
- [ ] 11 connexions erronées en une minute → 429
- [ ] `python -m scripts.mesure_temps --url https://…` (limitation relâchée le temps de la mesure) : seuils respectés ([`MESURES_PERFORMANCES.md`](MESURES_PERFORMANCES.md))
- [ ] Une sauvegarde produite par le cron, puis restaurée et vérifiée
