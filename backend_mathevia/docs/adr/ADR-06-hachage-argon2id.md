# ADR-06 — Mot de passe haché Argon2id

- **Statut** : Recommandation retenue le 24/11/2026 (Q-02)
- **Source** : C63, Q-02, dossier v2 des livrables

## Contexte
Le formulaire d'inscription demande un mot de passe. Aucun secret ne doit apparaître en base ni dans les journaux.

## Décision
`utilisateur.mot_de_passe_hash` est `TEXT NOT NULL` et contient une chaîne **Argon2id au format PHC** (algorithme, paramètres, sel, empreinte). Paramètres recommandés : `m = 19 Mo`, `t = 2`, `p = 1` ; repli bcrypt coût 12. L'implémentation du hachage aura lieu en Sprint 2 avec la route d'inscription.

## Conséquences
- Aucun mot de passe en clair dans la base, les tests ou les journaux.
- Le format PHC est portable entre postes et environnements.
