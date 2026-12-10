# Schéma SQL généré — zone 1 (Sprint 1)

> Fichier généré par `python scripts/export_schema.py`. Ne pas éditer à la main.
> Source : base PostgreSQL après `alembic upgrade head`.

## Tables

### `consentement_parental`

| Colonne | Type | NULL | Défaut |
| --- | --- | --- | --- |
| `id_consentement_parental` | `uuid` | non | gen_random_uuid() |
| `id_utilisateur` | `uuid` | non |  |
| `id_parent` | `uuid` | oui |  |
| `email_parent` | `text` | non |  |
| `statut` | `statut_consentement_parental` | non | 'EN_ATTENTE'::statut_consentement_parental |
| `date_decision` | `timestamp with time zone` | oui |  |
| `moyen_verification` | `text` | non | 'EMAIL_LIEN'::text |

**Clé primaire :** `id_consentement_parental`
**Clé étrangère :** `id_parent` → `utilisateur.id_utilisateur` (ON DELETE RESTRICT)
**Clé étrangère :** `id_utilisateur` → `utilisateur.id_utilisateur` (ON DELETE RESTRICT)
**CHECK :** `ck_consentement_parental_date_si_decision` — `statut = 'EN_ATTENTE'::statut_consentement_parental OR date_decision IS NOT NULL`
**CHECK :** `ck_consentement_parental_email_minuscule` — `email_parent = lower(email_parent)`
**CHECK :** `ck_consentement_parental_parent_different` — `id_parent IS NULL OR id_parent <> id_utilisateur`
**Index :** `ix_consentement_parental_id_parent` sur `id_parent`
**Index :** `ix_consentement_parental_id_utilisateur` sur `id_utilisateur`

### `consentement_rgpd`

| Colonne | Type | NULL | Défaut |
| --- | --- | --- | --- |
| `id_consentement_rgpd` | `uuid` | non | gen_random_uuid() |
| `id_utilisateur` | `uuid` | non |  |
| `decision` | `boolean` | non |  |
| `date_heure` | `timestamp with time zone` | non | now() |

**Clé primaire :** `id_consentement_rgpd`
**Clé étrangère :** `id_utilisateur` → `utilisateur.id_utilisateur` (ON DELETE RESTRICT)
**CHECK :** `ck_consentement_rgpd_decision_vraie` — `decision`
**Index :** `ix_consentement_rgpd_id_utilisateur` sur `id_utilisateur`

### `demande_droit_rgpd`

| Colonne | Type | NULL | Défaut |
| --- | --- | --- | --- |
| `id_demande_droit_rgpd` | `uuid` | non | gen_random_uuid() |
| `id_utilisateur` | `uuid` | non |  |
| `type_droit` | `type_droit` | non |  |
| `date_demande` | `timestamp with time zone` | non | now() |
| `statut` | `statut_demande_rgpd` | non | 'ENREGISTREE'::statut_demande_rgpd |
| `date_traitement` | `timestamp with time zone` | oui |  |

**Clé primaire :** `id_demande_droit_rgpd`
**Clé étrangère :** `id_utilisateur` → `utilisateur.id_utilisateur` (ON DELETE RESTRICT)
**CHECK :** `ck_demande_droit_rgpd_traitement` — `(statut <> 'TRAITEE'::statut_demande_rgpd OR date_traitement IS NOT NULL) AND (date_traitement IS NULL OR date_traitement >= date_demande)`
**Index :** `ix_demande_droit_rgpd_id_utilisateur` sur `id_utilisateur`

### `evenement_audit`

| Colonne | Type | NULL | Défaut |
| --- | --- | --- | --- |
| `id_evenement_audit` | `uuid` | non | gen_random_uuid() |
| `id_utilisateur` | `uuid` | oui |  |
| `id_utilisateur_auteur` | `uuid` | oui |  |
| `date_heure` | `timestamp with time zone` | non | now() |
| `type_evenement` | `type_evenement_audit` | non |  |
| `action` | `text` | non |  |
| `details` | `text` | oui |  |

**Clé primaire :** `id_evenement_audit`
**Clé étrangère :** `id_utilisateur_auteur` → `utilisateur.id_utilisateur` (ON DELETE RESTRICT)
**Clé étrangère :** `id_utilisateur` → `utilisateur.id_utilisateur` (ON DELETE RESTRICT)
**Index :** `ix_evenement_audit_action` sur `action`
**Index :** `ix_evenement_audit_date_heure` sur `date_heure`
**Index :** `ix_evenement_audit_id_utilisateur` sur `id_utilisateur`
**Index :** `ix_evenement_audit_id_utilisateur_auteur` sur `id_utilisateur_auteur`

### `jeton_reinitialisation`

| Colonne | Type | NULL | Défaut |
| --- | --- | --- | --- |
| `id_jeton_reinitialisation` | `uuid` | non | gen_random_uuid() |
| `id_utilisateur` | `uuid` | non |  |
| `valeur_hash` | `character varying` | non |  |
| `date_expiration` | `timestamp with time zone` | non |  |
| `utilise` | `boolean` | non | false |

**Clé primaire :** `id_jeton_reinitialisation`
**Clé étrangère :** `id_utilisateur` → `utilisateur.id_utilisateur` (ON DELETE CASCADE)
**Unique :** `valeur_hash` (uq_jeton_reinitialisation_valeur_hash)
**Index :** `ix_jeton_reinitialisation_id_utilisateur` sur `id_utilisateur`
**Index :** `uq_jeton_reinitialisation_valeur_hash` sur `valeur_hash`

### `refus_consentement_rgpd`

| Colonne | Type | NULL | Défaut |
| --- | --- | --- | --- |
| `id_refus_consentement_rgpd` | `uuid` | non | gen_random_uuid() |
| `date_heure` | `timestamp with time zone` | non | now() |

**Clé primaire :** `id_refus_consentement_rgpd`

### `session`

| Colonne | Type | NULL | Défaut |
| --- | --- | --- | --- |
| `id_session` | `uuid` | non | gen_random_uuid() |
| `id_utilisateur` | `uuid` | non |  |
| `jeton_hash` | `character varying` | non |  |
| `date_ouverture` | `timestamp with time zone` | non | now() |
| `date_expiration` | `timestamp with time zone` | non |  |
| `date_fermeture` | `timestamp with time zone` | oui |  |

**Clé primaire :** `id_session`
**Clé étrangère :** `id_utilisateur` → `utilisateur.id_utilisateur` (ON DELETE CASCADE)
**Unique :** `jeton_hash` (uq_session_jeton_hash)
**CHECK :** `ck_session_expiration_apres_ouverture` — `date_expiration > date_ouverture`
**CHECK :** `ck_session_fermeture_apres_ouverture` — `date_fermeture IS NULL OR date_fermeture >= date_ouverture`
**Index :** `ix_session_id_utilisateur` sur `id_utilisateur`
**Index :** `uq_session_jeton_hash` sur `jeton_hash`

### `utilisateur`

| Colonne | Type | NULL | Défaut |
| --- | --- | --- | --- |
| `id_utilisateur` | `uuid` | non | gen_random_uuid() |
| `email` | `text` | non |  |
| `mot_de_passe_hash` | `text` | non |  |
| `nom` | `text` | non |  |
| `prenom` | `text` | non |  |
| `role` | `role_utilisateur` | non |  |
| `date_naissance` | `date` | oui |  |
| `statut_compte` | `statut_compte` | non | 'EN_ATTENTE_ACTIVATION'::statut_compte |
| `date_creation` | `timestamp with time zone` | non | now() |

**Clé primaire :** `id_utilisateur`
**Unique :** `email` (uq_utilisateur_email)
**CHECK :** `ck_utilisateur_email_minuscule` — `email = lower(email)`
**CHECK :** `ck_utilisateur_naissance_apprenant` — `date_naissance IS NULL OR role = 'APPRENANT'::role_utilisateur`
**CHECK :** `ck_utilisateur_nom_non_vide` — `length(btrim(nom)) > 0`
**CHECK :** `ck_utilisateur_prenom_non_vide` — `length(btrim(prenom)) > 0`
**Index :** `uq_utilisateur_email` sur `email`

## Types ENUM

- `role_utilisateur` : `APPRENANT`, `PARENT`, `ENSEIGNANT_FORMATEUR`, `TUTEUR`, `CONCEPTEUR`, `RELECTEUR`, `ADMINISTRATEUR`, `ADMINISTRATEUR_ETABLISSEMENT`
- `statut_compte` : `EN_ATTENTE_ACTIVATION`, `ACTIF`, `SUSPENDU`, `ABONNEMENT_SUSPENDU`
- `statut_consentement_parental` : `EN_ATTENTE`, `CONFIRME`, `REFUSE`
- `statut_demande_rgpd` : `ENREGISTREE`, `TRAITEE`
- `type_droit` : `ACCES`, `RECTIFICATION`, `EFFACEMENT`, `AUTRE_DROIT_RGPD`
- `type_evenement_audit` : `MODIFICATION_COMPTE`, `DROIT_RGPD`, `OFFRE`, `SOUSCRIPTION`, `PAIEMENT`, `ECHEC_PAIEMENT`, `RESILIATION`, `REMBOURSEMENT`, `CONNEXION_ECHOUEE`
