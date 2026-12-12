# Sprint 14 — Paiement, échec, renouvellement, factures (conditionnel)

Objectif (backlog S14) : payer un abonnement `EN_ATTENTE_PAIEMENT` par un prestataire
remplaçable, sans jamais recevoir de numéro de carte et sans double débit. Le sprint
couvre aussi l'échec de paiement avec délai de grâce puis suspension, une facture PDF
jamais modifiée pour chaque paiement et le renouvellement automatique des abonnements
non résiliés.

Ce sprint est **conditionnel** :
- le paiement répond 503 tant que `PAIEMENT_PRESTATAIRE` vaut `aucun` (défaut) ;
- la souscription reste fermée tant que `ABONNEMENTS_OUVERTS` n'est pas vrai (Sprint 13).

## Ce qui est livré

| Tâche | Élément | Fichier |
|---|---|---|
| T-S14-01, T-S14-02 | Décisions provisoires (prestataire, grâce, mentions, TVA), dictionnaire, contrat d'API | `docs/adr/ADR-23-paiement-facturation.md`, annexe J du dictionnaire, ce fichier |
| T-S14-03 | Tables `moyen_paiement` (aucun numéro de carte), `paiement`, `facture` ; période et grâce dans `abonnement` | `migrations/versions/0016_paiements_factures.py`, `app/models/paiement.py` |
| T-S14-04 | Interface du prestataire, simulateur hors ligne, emplacement du bac à sable | `app/services/prestataire.py` |
| T-S14-05 | Paiement à référence unique, prestataire injoignable, sans double débit | `app/services/paiements.py`, `app/routers/paiements.py` |
| T-S14-06 | Échec, délai de grâce, suspension (transitions de l'ADR-23) | `app/services/paiements.py` |
| T-S14-07 | Facture figée (déclencheur `facture_immuable`), PDF et historique | `app/services/facture_pdf.py`, `/factures` |
| T-S14-08 | Renouvellement automatique, seulement si non résilié | `traiter_echeances`, `scripts/echeances.py`, `POST /admin/echeances` |
| T-S14-09 | Tests unitaires des statuts | `tests/test_paiements_unitaires.py` |
| T-S14-10 | Tests : réussite, refus, injoignable, renouvellement, facture | `tests/test_paiements.py` |

## Contrat d'API

**Moyens de paiement** (compte actif)

| Route | Effet | Erreurs |
|---|---|---|
| `POST /moyens-paiement` | `{"jeton"}` : jeton rendu au frontend par le prestataire, **jamais un numéro de carte**. Rend `marque`, `derniers_chiffres`, échéance | 422 (numéro de carte, jeton refusé), 503 (pas de prestataire, injoignable) |
| `GET /moyens-paiement` | Mes cartes (sans le jeton) | |
| `POST /moyens-paiement/{id}/desactivation` | Les renouvellements ne l'utilisent plus | 404 |

**Paiement** (souscripteur)

| Route | Effet | Erreurs |
|---|---|---|
| `POST /souscriptions/{id}/paiement` | `{"id_moyen_paiement"}` paie la période due. Le motif est `PREMIERE_PERIODE`, `RENOUVELLEMENT` (régularisation pendant la grâce) ou `REPRISE` (suspendu). **201** : `REUSSI`, abonnement `ACTIF`, `id_facture` | **402** refusé (`X-Code-Refus`) ; **503** injoignable (`Retry-After: 60`, rien n'est débité deux fois : renvoyer la même demande) ; 409 (rien à payer, paiement déjà en cours) ; 403 (pas le souscripteur) ; 404 ; 422 (carte désactivée ou expirée) |
| `GET /souscriptions/{id}/paiements` | Historique des paiements | 404 |
| `GET /souscriptions` | Inclut désormais `date_debut`, `fin_periode`, `date_fin_grace`, `date_fin`, `renouvellement_auto` | |

**Factures** (souscripteur, bénéficiaire ou administrateur de l'établissement titulaire)

| Route | Effet |
|---|---|
| `GET /factures` | Historique : numéro, dates, client, désignation, montants HT, TVA, TTC, mentions |
| `GET /factures/{id}` | Une facture (404 si elle n'est pas visible) |
| `GET /factures/{id}/pdf` | `application/pdf`, `F-AAAA-NNNNNN.pdf`, identique à chaque téléchargement |

**Administration** (périmètre `OFFRES_ABONNEMENTS`)

| Route | Effet |
|---|---|
| `POST /admin/echeances` | Traite les échéances et rend le bilan : `renouveles`, `echecs`, `suspendus`, `resilies`, `injoignables` |
| `GET /admin/paiements`, `GET /admin/factures` | Tous les paiements, toutes les factures |

## Démonstration

```bash
alembic upgrade head
python scripts/offres_depart.py
ABONNEMENTS_OUVERTS=oui PAIEMENT_PRESTATAIRE=simulateur uvicorn app.main:app --reload
```

1. Un apprenant majeur souscrit (Sprint 13). Il enregistre la carte `sim_ok_4242` :
   l'API ne garde que « VISA •••• 4242 ».
2. Il essaie d'enregistrer `4242424242424242` : **422**, aucun numéro de carte n'est
   accepté.
3. Avec `sim_fonds_0002` : **402** `FONDS_INSUFFISANTS`, l'abonnement reste en attente.
4. Avec `sim_perdu_4242` :
   - premier essai : **503**, débit fait mais réponse perdue ;
   - second essai : **201**. Le débit est retrouvé chez le prestataire et **un seul
     débit** a lieu.
5. `GET /factures` affiche la facture `F-2027-000001`. `GET /factures/{id}/pdf` la
   télécharge.
6. Pour faire passer l'échéance en démonstration, on recule `fin_periode` en base, puis
   on lance `python -m scripts.echeances` :
   - avec la carte acceptée : renouvellement et deuxième facture ;
   - avec une carte refusée : délai de grâce de 7 jours, puis `SUSPENDU`.
7. Le journal (`GET /admin/journal?type_evenement=ECHEC_PAIEMENT`) trace refus,
   injoignabilité et suspension.

## Hypothèses à valider (atelier T-S14-01)

- Prestataire et bac à sable (H22) : seul le simulateur existe. La classe du prestataire
  réel et son webhook s'ajoutent sans toucher aux routes.
- Délai de grâce : 7 jours (`DELAI_GRACE_JOURS`). Le prestataire injoignable ne fait pas
  partir le délai.
- Mentions de facture et coordonnées de l'émetteur (`FACTURE_*`), TVA à 20 % sur les
  offres de départ.
- Conservation des paiements et factures à l'effacement (10 ans) ; plus aucun débit après.

## Tests

- `tests/test_paiements_unitaires.py` (32) :
  - toutes les transitions, permises et interdites ;
  - périodes (fins de mois, années bissextiles), période due, carte expirée ;
  - simulateur : idempotence, réponse perdue, panne ;
  - refus des numéros de carte ;
  - PDF déterministe.
- `tests/test_paiements.py` (13) :
  - carte par jeton, paiement indisponible par défaut ;
  - réussite avec facture immuable et PDF ;
  - refus ; réponse perdue sans double débit ; panne puis rétablissement ; carte
    injoignable ;
  - renouvellement ; pas de renouvellement si résilié ;
  - grâce puis suspension et reprise ; régularisation ;
  - export RGPD.
- `tests/test_schema.py` : 52 tables, 371 colonnes, tête `0016_paiements_factures`.
