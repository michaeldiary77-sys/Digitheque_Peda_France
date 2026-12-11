# ADR-09 — E-mail stocké en minuscules

- **Statut** : Décidé le 24/11/2026 (Q-01)
- **Source** : Q-01, livrable 1 v2, US-INS-01

## Contexte
Un e-mail saisi avec des majuscules doit désigner le même compte.

## Décision
`utilisateur.email` et `consentement_parental.email_parent` sont contraints en minuscules :
`email = lower(email)` (`ck_utilisateur_email_minuscule`) et `email_parent = lower(email_parent)` (`ck_consentement_parental_email_minuscule`). La normalisation applicative reste la règle principale ; le CHECK est une exception documentée à ADR-03.

## Conséquences
- Un e-mail en majuscules est refusé par la base ; l'API normalisera avant insertion en Sprint 2.
- Test « e-mail en minuscules » dans `test_utilisateur.py`.
