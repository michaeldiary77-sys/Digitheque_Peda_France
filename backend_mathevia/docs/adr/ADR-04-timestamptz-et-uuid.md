# ADR-04 — TIMESTAMPTZ et UUID générés par la base

- **Statut** : Décidé (24/11/2026)
- **Source** : Q-03, Q-04, diagrammes v5

## Contexte
Les horodatages et les identifiants doivent être cohérents entre postes de développement.

## Décision
Toutes les dates sont `TIMESTAMPTZ`, avec `now()` comme défaut côté base quand la date est système. Toutes les clés primaires sont `UUID` avec `DEFAULT gen_random_uuid()` côté base.

## Conséquences
- Aucun fuseau horaire local stocké.
- Les identifiants ne révèlent ni le nombre de comptes ni l'ordre d'insertion.
