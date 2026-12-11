# ADR-03 — ENUM PostgreSQL natifs et CHECK entre colonnes

- **Statut** : Décidé (24/11/2026)
- **Source** : dossier v2 des livrables, Q-01, Q-08, Q-13

## Contexte
Six domaines fermés sont identifiés. Les CHECK doivent rester lisibles et cohérents.

## Décision
Les domaines fermés utilisent des types `ENUM` PostgreSQL natifs (`role_utilisateur`, `statut_compte`, `statut_consentement_parental`, `type_droit`, `statut_demande_rgpd`, `type_evenement_audit`). Les CHECK sont réservés aux règles **entre colonnes**. Trois exceptions sur une seule colonne sont documentées : e-mail en minuscules (ADR-09), nom et prénom non vides (Q-13), `decision = vrai` (Q-08, proposé).

## Conséquences
- `Enum(..., create_type=False)` côté SQLAlchemy réutilise le type créé par la migration.
- Ajouter une valeur = `ALTER TYPE ... ADD VALUE` dans une nouvelle migration ; retirer une valeur est évité.
