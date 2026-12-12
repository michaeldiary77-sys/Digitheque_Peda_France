# Sprint 13 — Offres, CGV, souscription (conditionnel)

Objectif (backlog S13) :
- publier des offres aux prix TTC et des CGV versionnées, validées par un juriste ;
- laisser un titulaire éligible souscrire. L'abonnement reste `EN_ATTENTE_PAIEMENT`
  jusqu'au paiement (Sprint 14).

Ce sprint est **conditionnel** : la souscription est fermée tant que
`ABONNEMENTS_OUVERTS` n'est pas vrai (`.env`).

## Ce qui est livré

| Tâche | Élément | Fichier |
|---|---|---|
| T-S13-01, T-S13-02 | Décisions provisoires (conditionnel, prix, éligibilité), dictionnaire, contrat d'API | `docs/adr/ADR-22-offres-cgv-souscription.md`, annexe I du dictionnaire, ce fichier |
| T-S13-03 | Tables `offre`, `cgv`, `acceptation_cgv`, `abonnement` (titulaire unique), `place` ; profil de l'administrateur d'établissement | `migrations/versions/0015_offres_abonnements.py`, `app/models/abonnement.py`, `PUT /profil/etablissement` |
| T-S13-04 | Offres publiques (prix TTC) et administration auditée | `app/routers/abonnements.py`, `scripts/offres_depart.py` |
| T-S13-05 | Acceptation des CGV horodatée et versionnée ; refus : rien n'est créé | `app/services/abonnements.py` |
| T-S13-06 | Souscription avec éligibilité, statut EN_ATTENTE_PAIEMENT ; mineur seul refusé | idem |
| T-S13-07 | Tests unitaires d'éligibilité et de CGV | `tests/test_abonnements_unitaires.py` |
| T-S13-08 | Tests d'intégration de la souscription | `tests/test_abonnements.py` |

## Contrat d'API

**Public**

| Route | Effet |
|---|---|
| `GET /offres` | `souscription_ouverte`, `cgv_version`, offres actives : `prix_ht_centimes`, `taux_tva`, `prix_ttc_centimes`, `prix_affiche` (« 7,99 € TTC / mois »), `nombre_places` |
| `GET /cgv` | Version en vigueur : `version`, `contenu`, dates (404 si aucune) |

**Souscription** (compte actif)

| Route | Effet | Erreurs |
|---|---|---|
| `POST /souscriptions` | `{"id_offre", "id_beneficiaire"?, "cgv_acceptees", "version_cgv"}` crée un abonnement **EN_ATTENTE_PAIEMENT**, l'acceptation des CGV et les places | 503 (fermé, CGV non publiées), 404 (offre), **422 (CGV refusées : rien n'est créé)**, 409 (CGV périmées, déjà abonné), 403 + `X-Code-Eligibilite` (`MINEUR_SEUL`, `LIEN_NON_VERIFIE`, `ROLE_NON_ELIGIBLE`, `BENEFICIAIRE_INVALIDE`, `COMPTE_INACTIF`) |
| `GET /souscriptions` | Mes abonnements : souscrits, reçus, ou de mon établissement | |
| `POST /souscriptions/{id}/annulation` | EN_ATTENTE_PAIEMENT → ANNULE (souscripteur seulement) | 403, 404, 409 |

**Administration** (ADMINISTRATEUR, périmètre `OFFRES_ABONNEMENTS` ; tout est journalisé)

| Route | Effet | Erreurs |
|---|---|---|
| `GET /admin/offres` | Toutes les offres, actives ou non | |
| `POST /admin/offres` | Créer : `code`, `libelle`, `type_titulaire`, `periodicite`, `prix_ht_centimes`, `taux_tva`, `nombre_places` | 409 (code), 422 |
| `PUT /admin/offres/{id}` | Modifier (les abonnements gardent leur prix) | 404, 422 |
| `POST /admin/offres/{id}/activation`, `/desactivation` | Activer ou désactiver | 404 |
| `GET /admin/cgv`, `POST /admin/cgv` | Versions ; publier `{"version", "contenu", "juriste", "date_validation_juridique"}` | 409 (version), 422 |
| `GET /admin/abonnements` | Tous les abonnements | |

**Profil** : `PUT /profil/etablissement` (rôle ADMINISTRATEUR_ETABLISSEMENT, attribué par
un administrateur) prend `fonction`, `etablissement` (nom, type, adresse, ville, pays…)
et `attestation_habilitation`.

## Démonstration

```bash
alembic upgrade head
python scripts/offres_depart.py          # 3 offres aux prix provisoires
ABONNEMENTS_OUVERTS=oui uvicorn app.main:app --reload
```

1. `GET /offres` affiche les prix TTC (7,99 € / mois, 79,90 € / an, 1 500,00 € / an).
2. Un administrateur publie les CGV validées par le juriste (`POST /admin/cgv`).
3. Un apprenant de 16 ans tente de souscrire : **403 `MINEUR_SEUL`**. Son parent, une
   fois le lien vérifié, souscrit pour lui : abonnement **EN_ATTENTE_PAIEMENT**.
4. Un apprenant majeur décoche les CGV : **422**, et rien n'est créé en base.
5. Un administrateur d'établissement complète son profil et souscrit l'offre de
   30 places.
6. Le journal (`GET /admin/journal?type_evenement=OFFRE`) trace les offres et les CGV.

## Hypothèses à valider (atelier T-S13-01)

- Paiement en version 1 ou 2 : drapeau `ABONNEMENTS_OUVERTS`, fermé par défaut.
- Prix et TVA de départ provisoires (H19) ; CGV à rédiger et à faire valider par un
  juriste.
- Majorité à 18 ans pour souscrire seul ; parent au lien vérifié pour un mineur.
- Conservation des abonnements à l'effacement (preuves du contrat), durée à fixer.

## Tests

- `tests/test_abonnements_unitaires.py` : prix TTC et arrondis, écriture en euros,
  éligibilité, saisies.
- `tests/test_abonnements.py` :
  - offres publiques et administration auditée, CGV versionnées ;
  - souscription fermée par défaut ;
  - apprenant majeur, mineur seul refusé, parent au lien vérifié ;
  - refus des CGV sans rien créer ;
  - établissement à titulaire unique, export RGPD.
- `tests/test_schema.py` : 49 tables, 326 colonnes, tête `0015_offres_abonnements`.
