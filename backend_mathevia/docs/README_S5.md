# Sprint 5 — Droits RGPD, audit et gestion des comptes

Objectif (plan de sprints, S5, 18 points) : exercer ses droits d'accès et d'effacement,
consulter le journal d'audit, modifier le rôle d'un compte et le retrouver dans le journal.
Démonstration : modification de rôle visible au journal.

## Ce qui est livré

| Story | Élément | Fichier | Règles |
|---|---|---|---|
| S5-1 | Export des données, demandes de droits | `app/routers/droits.py`, `app/services/droits.py` | C4, H2 |
| S5-1 | Traitement des demandes, effacement par anonymisation | `app/routers/administration.py` | C4, Q-06, ADR-14 |
| S5-2 | Journal d'audit filtrable, non modifiable | `app/routers/administration.py`, migration `0007` | C35, H16 |
| S5-3 | Changement de rôle tracé, suspension, réactivation | `app/services/administration.py` | C36, C70, C71 |
| — | Périmètres d'administration | `app/dependances.py` (`exiger_perimetre`) | annexe A |
| — | Création d'un administrateur | `scripts/creer_admin.py` | ADR-06 |

## Routes

| Route | Accès | Effet |
|---|---|---|
| `POST /droits-rgpd/acces` | connecté | export JSON immédiat ; demande `ACCES` tracée comme traitée |
| `POST /droits-rgpd` | connecté | `EFFACEMENT`, `RECTIFICATION` ou `AUTRE_DROIT_RGPD` (409 si déjà en cours) |
| `GET /droits-rgpd` | connecté | mes demandes et leur échéance (30 jours) |
| `GET /admin/comptes` | `COMPTES_ROLES` | recherche par e-mail, rôle, statut ; pagination |
| `GET /admin/comptes/{id}` | `COMPTES_ROLES` | un compte |
| `PUT /admin/comptes/{id}/role` | `COMPTES_ROLES` | nouveau rôle + motif facultatif |
| `POST /admin/comptes/{id}/statut` | `COMPTES_ROLES` | `SUSPENDRE` ou `REACTIVER` |
| `GET /admin/journal` | `JOURNAL_AUDIT` | filtres : type, action, compte, auteur, période ; pagination |
| `GET /admin/droits-rgpd` | `DROITS_RGPD` | demandes en attente, les plus anciennes d'abord, `en_retard` |
| `POST /admin/droits-rgpd/{id}/traiter` | `DROITS_RGPD` | clôt la demande ; l'effacement anonymise le compte |

« Connecté » inclut un compte qui a retiré son consentement RGPD : il peut toujours exercer
ses droits.

## Premier administrateur

```bash
python scripts/creer_admin.py admin@exemple.fr Nom Prenom            # tous les périmètres
python scripts/creer_admin.py audit@exemple.fr Nom Prenom --perimetre JOURNAL_AUDIT
```

Le mot de passe (12 caractères au moins) est demandé au clavier ou lu dans
`ADMIN_MOT_DE_PASSE`. Le rôle `ADMINISTRATEUR` ne s'attribue jamais par l'API.

## Démonstration dans `/docs`

1. Créer un administrateur avec le script, puis `POST /auth/connexion` avec ce compte.
2. Avec un autre navigateur : inscription et connexion d'un apprenant.
3. `GET /admin/comptes?email=...` pour trouver le compte, puis
   `PUT /admin/comptes/{id}/role` avec `{"role": "TUTEUR", "motif": "..."}`.
4. `GET /admin/journal?action=CHANGEMENT_ROLE` : `APPRENANT -> TUTEUR`, auteur =
   l'administrateur.

## Hypothèses à valider

- Délai de traitement de 30 jours (H2).
- Journal non modifiable ; durée de conservation à décider (H16).
- Effacement par anonymisation partielle plutôt que suppression (Q-06).
- Données conservées après effacement : consentements, demandes, journal (preuves).

## Tests

`tests/test_droits_administration.py` (dont `test_changement_de_role_visible_au_journal`).
`tests/test_schema.py` : tête Alembic `0007_audit_immuable`.
