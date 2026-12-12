# Sprint 15 — Gestion des abonnements, places, remboursements, droits complets (conditionnel)

Objectif (backlog S15) :
- gérer un abonnement payé : résiliation, changement d'offre, carte ;
- attribuer les places d'un établissement, une à une ou par groupe (C24) ;
- rembourser par un avoir, sans toucher la facture, et suivre les litiges ;
- ouvrir les ressources « abonnés » à qui tient une place ;
- donner un tableau de bord à l'administrateur.

Ce sprint est **conditionnel**, comme les Sprints 13 et 14 : il dépend des drapeaux
`ABONNEMENTS_OUVERTS` et `PAIEMENT_PRESTATAIRE`.

## Ce qui est livré

| Tâche | Élément | Fichier |
|---|---|---|
| T-S15-01, T-S15-02 | Décisions provisoires (H24), dictionnaire, contrat d'API | `docs/adr/ADR-24-gestion-abonnements-acces.md`, annexe K du dictionnaire, ce fichier |
| T-S15-03 | Résiliation (accès maintenu jusqu'à l'échéance), changement d'offre à l'échéance, carte des renouvellements | `app/services/gestion_abonnements.py`, `app/routers/gestion.py` |
| T-S15-04 | Places par apprenant ou par groupe, dépassement refusé | `app/services/places.py`, `/etablissement`, `app/routers/groupes.py` |
| T-S15-05 | Remboursement, avoir (facture d'origine inchangée), rétractation, litige | `app/services/remboursements.py`, `migrations/versions/0017_remboursements_places.py`, `app/models/remboursement.py` |
| T-S15-06 | Vérification des droits complétée par l'abonnement (SUSPENDU : accès payant refusé) | `app/services/acces.py`, `app/routers/ressources.py`, `app/routers/quiz.py` |
| T-S15-07 | Tableau de bord administrateur avec audit | `GET /admin/tableau-de-bord` |
| T-S15-08 | Tests unitaires : toutes les combinaisons d'accès | `tests/test_gestion_unitaires.py` |
| T-S15-09 | Tests : souscription, accès, résiliation, remboursement | `tests/test_gestion.py` |

## Contrat d'API

**Souscripteur** (compte actif, seulement pour ses abonnements)

| Route | Effet | Erreurs |
|---|---|---|
| `POST /souscriptions/{id}/resiliation` | Actif : plus de renouvellement, accès jusqu'à `fin_periode`. Suspendu : `RESILIE` tout de suite | 409 (déjà demandée, non payé, terminé) |
| `POST /souscriptions/{id}/resiliation/annulation` | Avant l'échéance | 409 |
| `POST /souscriptions/{id}/changement-offre` | `{"id_offre"}` → `id_offre_suivante`, appliquée à l'échéance au nouveau prix | 404, 409 (résilié, même offre, places attribuées en trop), 422 (autre titulaire) |
| `POST /souscriptions/{id}/changement-offre/annulation` | Renoncer au changement | 409 |
| `PUT /souscriptions/{id}/moyen-paiement` | `{"id_moyen_paiement"}` : carte des renouvellements | 404, 409, 422 (désactivée ou expirée) |
| `POST /souscriptions/{id}/retractation` | Remboursement intégral, avoir, `RESILIE` (201) | 409 (délai de 14 jours dépassé, déjà renouvelé, établissement), 402, 503 |
| `GET /avoirs`, `GET /avoirs/{id}`, `GET /avoirs/{id}/pdf` | Avoirs visibles comme les factures | 404 |

**Administrateur d'établissement** (`/etablissement`, rôle ADMINISTRATEUR_ETABLISSEMENT)

| Route | Effet | Erreurs |
|---|---|---|
| `GET /etablissement/places` | Places : numéro, titulaire (nom, prénom), groupe, date | 404 (aucun abonnement) |
| `POST /etablissement/places` | `{"email"}` d'un apprenant actif (201) | 404, **409 dépassement refusé**, 409 (déjà une place) |
| `DELETE /etablissement/places/{numero}` | Libérer (204) | 404 |
| `POST /etablissement/groupes` | `{"id_groupe"}` : une place par membre, puis pour les nouveaux membres | 404, **409 dépassement (rien d'attribué)**, 409 (déjà rattaché) |
| `DELETE /etablissement/groupes/{id}` | Détacher : places du groupe libérées | 404 |

**Administration** (périmètre `OFFRES_ABONNEMENTS`)

| Route | Effet |
|---|---|
| `POST /admin/paiements/{id}/remboursement` | `{"montant_centimes"?, "motif", "commentaire"?}` : sans montant, tout le reste ; 201, 402, 422 (au-delà du remboursable), 503 |
| `GET /admin/remboursements`, `GET /admin/avoirs` | Listes |
| `POST /admin/litiges`, `POST /admin/litiges/{id}/cloture`, `GET /admin/litiges` | Litige `{"id_paiement", "reference_prestataire", "motif", "montant_centimes"}` ; clôture `{"issue": "GAGNE" \| "PERDU"}` |
| `GET /admin/tableau-de-bord` | Statuts, encaissements, remboursements, refus, suspens, échéances, litiges, places, derniers événements d'audit |

**Accès** : `GET /ressources/{id}` et les quiz répondent 403 avec l'en-tête
`X-Code-Acces` :
- `ABONNEMENT_REQUIS` : pas de place ;
- `ABONNEMENT_SUSPENDU` : place sur un abonnement suspendu.

Le catalogue calcule `accessible` avec l'abonnement.

## Démonstration

```bash
alembic upgrade head
python scripts/offres_depart.py && python scripts/ressources_depart.py
ABONNEMENTS_OUVERTS=oui PAIEMENT_PRESTATAIRE=simulateur uvicorn app.main:app --reload
```

1. **Apprenant majeur** :
   - avant le paiement, le livre « abonnés » répond `ABONNEMENT_REQUIS` ;
   - après le paiement avec `sim_ok_4242`, il s'ouvre ;
   - après la résiliation, il reste ouvert jusqu'à l'échéance.
2. **Rétractation** : remboursement de 7,99 €, avoir `A-2027-000001`. La facture d'origine
   est inchangée et l'abonnement passe en `RESILIE`.
3. **Établissement** (2 places) :
   - le directeur attribue une place par adresse ;
   - il rattache un groupe de 2 élèves : 409, car il ne reste qu'une place ;
   - il rattache un groupe d'un élève : la place est attribuée et l'accès ouvert.
4. **Impayé** après le délai de grâce : `ABONNEMENT_SUSPENDU`.
5. **Administration** :
   - remboursement partiel de 3,00 €, puis refus au-delà du reste ;
   - litige perdu : l'abonnement est suspendu ;
   - `GET /admin/tableau-de-bord`.

## Hypothèses à valider (atelier T-S15-01, H24)

- Changement d'offre à l'échéance, sans prorata.
- Rétractation dans les 14 jours, remboursement intégral, seulement avant tout
  renouvellement. Le juriste doit dire si une renonciation est possible pour un contenu
  numérique.
- Rattachement d'un groupe par l'identifiant que l'enseignant communique.
- Accès réservé aux titulaires d'une place (pas au souscripteur seul).

## Tests

- `tests/test_gestion_unitaires.py` (48) :
  - 27 combinaisons de décision d'accès ;
  - état d'un abonnement (résilié échu, grâce écoulée…) ;
  - transitions du Sprint 15 ;
  - prorata HT, délai de rétractation ;
  - remboursement du simulateur ;
  - PDF d'avoir.
- `tests/test_gestion.py` (13) :
  - accès payé, puis résilié jusqu'à l'échéance ;
  - suspendu, avec refus de l'accès payant ;
  - changement d'offre ; carte des renouvellements ;
  - rétractation et rétractation hors délai ;
  - remboursement partiel plafonné ; prestataire injoignable ;
  - litige perdu ;
  - places par apprenant et par groupe, avec dépassement refusé ;
  - tableau de bord réservé ; export RGPD.
- `tests/test_schema.py` : 55 tables, 410 colonnes, tête `0017_remboursements_places`.
