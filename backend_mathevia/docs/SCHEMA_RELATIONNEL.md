# Schéma relationnel — zone 1 (Sprint 1)

8 tables, 46 colonnes. `utilisateur` est la table centrale ; `refus_consentement_rgpd` est volontairement isolée (aucune clé étrangère, aucune donnée personnelle — H27). Les 11 tables de profil de l'annexe A sont prévues au Sprint 2 (migration `0005`).

```mermaid
erDiagram
    UTILISATEUR {
        uuid id_utilisateur PK
        text email UK "minuscules"
        text mot_de_passe_hash "Argon2id, jamais en clair"
        text nom
        text prenom
        role_utilisateur role
        date date_naissance "NULL sauf APPRENANT"
        statut_compte statut_compte "défaut EN_ATTENTE_ACTIVATION"
        timestamptz date_creation
    }

    CONSENTEMENT_RGPD {
        uuid id_consentement_rgpd PK
        uuid id_utilisateur FK "RESTRICT"
        boolean decision "toujours vrai"
        timestamptz date_heure
    }

    REFUS_CONSENTEMENT_RGPD {
        uuid id_refus_consentement_rgpd PK
        timestamptz date_heure
    }

    CONSENTEMENT_PARENTAL {
        uuid id_consentement_parental PK
        uuid id_utilisateur FK "RESTRICT"
        uuid id_parent FK "RESTRICT, nullable, différent de id_utilisateur"
        text email_parent "minuscules"
        statut_consentement_parental statut "défaut EN_ATTENTE"
        timestamptz date_decision "obligatoire si statut <> EN_ATTENTE"
        text moyen_verification "défaut EMAIL_LIEN"
    }

    SESSION {
        uuid id_session PK
        uuid id_utilisateur FK "CASCADE"
        varchar64 jeton_hash UK "SHA-256"
        timestamptz date_ouverture
        timestamptz date_expiration "> date_ouverture"
        timestamptz date_fermeture "nullable, >= date_ouverture"
    }

    JETON_REINITIALISATION {
        uuid id_jeton_reinitialisation PK
        uuid id_utilisateur FK "CASCADE"
        varchar64 valeur_hash UK "SHA-256"
        timestamptz date_expiration
        boolean utilise "défaut false"
    }

    DEMANDE_DROIT_RGPD {
        uuid id_demande_droit_rgpd PK
        uuid id_utilisateur FK "RESTRICT"
        type_droit type_droit
        timestamptz date_demande
        statut_demande_rgpd statut "défaut ENREGISTREE"
        timestamptz date_traitement "obligatoire si TRAITEE, >= date_demande"
    }

    EVENEMENT_AUDIT {
        uuid id_evenement_audit PK
        uuid id_utilisateur FK "RESTRICT, nullable"
        uuid id_utilisateur_auteur FK "RESTRICT, nullable"
        timestamptz date_heure
        type_evenement_audit type_evenement "9 valeurs"
        text action
        text details "aucun secret"
    }

    UTILISATEUR ||--o{ CONSENTEMENT_RGPD : "fk_consentement_rgpd_utilisateur"
    UTILISATEUR ||--o{ CONSENTEMENT_PARENTAL : "fk_consentement_parental_utilisateur"
    UTILISATEUR ||--o{ CONSENTEMENT_PARENTAL : "fk_consentement_parental_parent"
    UTILISATEUR ||--o{ SESSION : "fk_session_utilisateur"
    UTILISATEUR ||--o{ JETON_REINITIALISATION : "fk_jeton_reinitialisation_utilisateur"
    UTILISATEUR ||--o{ DEMANDE_DROIT_RGPD : "fk_demande_droit_rgpd_utilisateur"
    UTILISATEUR ||--o{ EVENEMENT_AUDIT : "fk_evenement_audit_utilisateur"
    UTILISATEUR ||--o{ EVENEMENT_AUDIT : "fk_evenement_audit_auteur"
```

## Domaines fermés (ENUM natifs)

| Type | Valeurs |
|---|---|
| `role_utilisateur` | APPRENANT, PARENT, ENSEIGNANT_FORMATEUR, TUTEUR, CONCEPTEUR, RELECTEUR, ADMINISTRATEUR, ADMINISTRATEUR_ETABLISSEMENT |
| `statut_compte` | EN_ATTENTE_ACTIVATION, ACTIF, SUSPENDU, ABONNEMENT_SUSPENDU |
| `statut_consentement_parental` | EN_ATTENTE, CONFIRME, REFUSE |
| `type_droit` | ACCES, RECTIFICATION, EFFACEMENT, AUTRE_DROIT_RGPD |
| `statut_demande_rgpd` | ENREGISTREE, TRAITEE |
| `type_evenement_audit` | MODIFICATION_COMPTE, DROIT_RGPD, OFFRE, SOUSCRIPTION, PAIEMENT, ECHEC_PAIEMENT, RESILIATION, REMBOURSEMENT, CONNEXION_ECHOUEE |

## Règles de suppression

| Relation | ON DELETE | Raison |
|---|---|---|
| consentements et preuves RGPD | `RESTRICT` | Conservation de la preuve de conformité (Q-06, hypothèse à valider) |
| consentement parental (apprenant et parent) | `RESTRICT` | La décision reste attribuée à son auteur |
| session et jeton de réinitialisation | `CASCADE` | Données techniques temporaires |

L'effacement RGPD se fait donc par **anonymisation partielle** (C4), pas par suppression physique. `RESTRICT` est une hypothèse Q-06 à confirmer avec le PO et le juriste.
