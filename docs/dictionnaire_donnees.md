# Dictionnaire de données v1 (à compléter, T-S1-03)

Pour chaque colonne : table, colonne, type, contraintes, **source** (Cn, Hn, diagramme).
Référence : diagrammes de classes v4, diagramme 1/10 et chapitre 4 du dossier Sprint 1.

| Table | Colonne | Type | Contraintes | Source |
|-------|---------|------|-------------|--------|
| utilisateur | id_utilisateur | UUID | PK, défaut gen_random_uuid() | Diag. 1/10 |
| utilisateur | email | VARCHAR(255) | NOT NULL, UNIQUE, CHECK email = lower(email) | H3, C63, ADR-09 |
