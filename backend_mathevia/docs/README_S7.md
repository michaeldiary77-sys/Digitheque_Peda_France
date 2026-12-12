# Sprint 7 — Brouillons LaTeX, versions, alignement et compilation

Objectif (backlog S7, US-S7-01 à US-S7-04) : le concepteur rédige un livre ou une fiche
méthode en LaTeX ; chaque enregistrement crée une version ; la ressource est alignée sur le
référentiel ; le source est compilé en PDF dans un bac à sable.

## Ce qui est livré

| Tâche | Élément | Fichier |
|---|---|---|
| T-S7-01, T-S7-02 | Décisions provisoires, contrat d'API | `docs/adr/ADR-16-latex-versions-compilation-isolee.md`, ce fichier |
| T-S7-03 | Tables `version_document`, `compilation`, colonne `ressource.id_auteur` | `migrations/versions/0009_versions_compilation.py`, `app/models/document.py` |
| T-S7-04 | Modèles livre et fiche méthode | `app/latex/livre.tex`, `app/latex/fiche_methode.tex` |
| T-S7-05 | Brouillons et versions (rôle CONCEPTEUR), profil concepteur | `app/routers/conception.py`, `app/services/conception.py`, `PUT /profil/concepteur` |
| T-S7-06 | Alignement : 1 niveau, au moins 1 notion | `PUT /conception/ressources/{id}/alignement` |
| T-S7-07 | Compilation isolée (analyse du source, `-no-shell-escape`, bubblewrap, limites) | `app/services/latex.py` |
| T-S7-08 | Statut `COMPILE` / `ERREUR`, PDF ou erreurs, téléchargement | `app/routers/conception.py` |
| T-S7-09 | Tests unitaires | `tests/test_latex.py`, `tests/test_conception.py` |
| T-S7-10 | Tests d'intégration : succès, erreur LaTeX, 403 | `tests/test_conception.py` |
| T-S7-11 | Tests de sécurité | `tests/test_latex.py` |
| T-S7-12 | CI : TeX Live et bubblewrap installés, tests de sécurité obligatoires | `.github/workflows/ci.yml` |

L'alignement réutilise `ressource.id_niveau` et `ressource_notion` (Sprint 6) au lieu d'une
table `alignement_referentiel` : voir ADR-16.

## Contrat d'API

Toutes les routes `/conception` exigent le rôle CONCEPTEUR et un compte actif (401 sans
session, 403 sinon). Un concepteur ne voit que ses ressources : 403 pour celle d'un autre.

| Route | Effet | Erreurs |
|---|---|---|
| `PUT /profil/concepteur` | Profil : `qualification`, `notions_maitrisees`, `niveaux_vises`, `maitrise_latex`, `organisation_origine`, `presentation`, `engagement_droits_auteur` (obligatoire) ; le compte devient ACTIF | 403, 422 |
| `POST /conception/ressources` | Brouillon `LIVRE` ou `FICHE_METHODE` + version 1 | 413 (source > 200 Ko), 422 |
| `GET /conception/ressources` | Mes ressources, avec le nombre de versions | |
| `GET /conception/ressources/{id}` | Détail et liste des versions (dernière compilation de chacune) | 403, 404 |
| `POST /conception/ressources/{id}/versions` | Enregistrer : version n+1 (`contenu_latex`, `commentaire`) | 409 hors BROUILLON / REFUSE, 413 |
| `GET /conception/ressources/{id}/versions/{numero}` | Une version, avec son source | 404 |
| `PUT /conception/ressources/{id}/alignement` | `niveau` + `notions` (≥ 1, codes du référentiel) | 409, 422 |
| `POST /conception/ressources/{id}/versions/{numero}/compilation` | Compile : `statut`, `erreurs`, `duree_ms`, `url_pdf` | 503 si désactivée |
| `GET /conception/compilations/{id}/pdf` | Le PDF (`application/pdf`, pièce jointe) | 403, 404 |

Création : `type_ressource`, `titre`, `resume`, `niveau`, `notions`, `contenu_latex`,
`commentaire`, `acces` (défaut `CONNECTE`), `licence` (défaut « CC BY-SA 4.0 — contenu
original »), `source` ; pour une fiche méthode, `objectif` et `etapes` (au moins une).

Le concepteur écrit le **corps** du document. Erreurs renvoyées, par exemple :
`Ligne 3 : commande interdite \input.` ou `Ligne 2 : Undefined control sequence.` (lignes
du corps). Le journal brut de TeX n'est pas renvoyé.

## Configuration

| Variable | Défaut | Rôle |
|---|---|---|
| `LATEX_COMPILATEUR` | `aucun` | `local` pour compiler avec le TeX Live du serveur |
| `LATEX_COMMANDE` | `pdflatex` | Chemin ou nom de pdfLaTeX |
| `LATEX_BAC_A_SABLE` | `bwrap` | `aucun` seulement hors production (refusé en production) |
| `LATEX_DELAI_SECONDES` | `20` | Délai total de la compilation |
| `LATEX_MEMOIRE_MO` | `1024` | Mémoire de pdfTeX |
| `LATEX_SOURCE_MAX_KO` | `200` | Taille maximale du source |

Installation sur Debian / Ubuntu :

```bash
sudo apt-get install --no-install-recommends texlive-latex-base texlive-latex-recommended \
  texlive-lang-french texlive-fonts-recommended lmodern bubblewrap
# Ubuntu 24.04 : autoriser les espaces de noms utilisateur pour bwrap
sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0
```

## Démonstration

```bash
alembic upgrade head
LATEX_COMPILATEUR=local uvicorn app.main:app --reload
```

1. Un administrateur attribue le rôle CONCEPTEUR à un compte
   (`PUT /admin/comptes/{id}/role`). Le concepteur se reconnecte et remplit
   `PUT /profil/concepteur` : le compte devient ACTIF.
2. `POST /conception/ressources` : fiche méthode, niveau `6E`, notion `C3_FRACTIONS` ;
   la réponse montre la version 1.
3. `POST …/versions` deux fois : versions 2 et 3 ; `GET …/versions/1` rend le premier source.
4. `PUT …/alignement` avec `"notions": []` : 422 ; avec deux notions : 200.
5. `POST …/versions/3/compilation` : `COMPILE` et `url_pdf` ; le PDF s'ouvre.
6. Une version avec `\commandeinconnue` à la ligne 2 : `ERREUR`, « Ligne 2 : Undefined
   control sequence. »
7. Une version avec `\immediate\write18{…}` : refusée avant compilation.
8. Un autre concepteur : 403 sur la ressource et sur le PDF.

## Hypothèses à valider (atelier T-S7-01)

- TeX Live plutôt que MiKTeX ; bubblewrap plutôt qu'un conteneur par compilation.
- Liste des commandes interdites : prudente ; à élargir si un concepteur a besoin d'une
  commande refusée (images : à prévoir avec un dépôt de fichiers contrôlé).
- Pas de table `alignement_referentiel` : l'alignement reste sur la ressource.
- Compilation synchrone, PDF en base (`BYTEA`).

## Tests

```bash
LATEX_COMMANDE=pdflatex LATEX_TESTS_OBLIGATOIRES=1 python -m pytest tests/test_latex.py
```

`tests/test_latex.py` (analyse, assemblage, erreurs ; compilation réelle ; sécurité :
aucun programme lancé, aucune écriture ni lecture hors du dossier, réseau coupé, boucle
interrompue), `tests/test_conception.py` (profil, droits, versions, alignement, compilation
simulée et de bout en bout) ; `tests/test_schema.py` (32 tables, 192 colonnes, tête
`0009_versions_compilation`).
