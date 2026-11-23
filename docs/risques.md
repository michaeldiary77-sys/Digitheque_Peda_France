# Registre des risques du Sprint 1

P = probabilité, I = impact (F faible, M moyen, E élevé).

| # | Risque | P | I | Mesure | Responsable | Statut |
|---|--------|---|---|--------|-------------|--------|
| R1 | Vraies données d'élèves sur un poste (RGPD, mineurs) | F | E | ADR-10, jeu d'essai fictif | PO | ouvert |
| R2 | Mot de passe ou jeton en clair | F | E | Colonnes _hash, test T-S1-17, .env hors Git | P2 | ouvert |
| R5 | Conflit de têtes Alembic | E | M | ADR-08, alembic heads en CI | P1 | ouvert |
| R9 | Les tests effacent la base de travail | M | M | Garde-fou *_test dans conftest.py | P1 | ouvert |
| R11 | Refus de consentement RGPD non rattachable (C1, H27) | M | M | Décision du PO avant le 26/11 | PO | ouvert |
