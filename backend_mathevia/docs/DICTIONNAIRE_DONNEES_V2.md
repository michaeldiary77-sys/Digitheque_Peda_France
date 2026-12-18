# Dictionnaire de données v2 — zone 1 (Sprint 1)

Version alignée sur `Sprint1_Zone1_Livrables_1_a_4_v2.pdf` (24/11/2026). **8 tables, 46 colonnes.** Sources : diagrammes v5 (1/10, 1b/10, 1c/10, 6/10, 10/10), C1–C8, C63–C73, H1–H4, H26–H29, décisions PO du 24/11/2026, backlog CSV, ADR-01 à ADR-10.

Conventions : `snake_case` sans accent ; préfixes `pk_`, `fk_`, `uq_`, `ck_`, `ix_` (ADR-07) ; ENUM natifs et CHECK entre colonnes (ADR-03), avec trois exceptions documentées (e-mail minuscule Q-01/ADR-09, nom et prénom non vides Q-13, `decision` vrai Q-08) ; empreintes SHA-256 seules (ADR-05/C68). `déduite` = colonne techniquement nécessaire mais absente des diagrammes.

> Périmètre Sprint 1 : base et tests uniquement. Les 11 tables de profil de l'annexe A sont prévues au Sprint 2 (migration `0005`, Q-25).

---

## Types ENUM (PostgreSQL natifs)

| Type | Valeurs | Source |
|---|---|---|
| `role_utilisateur` | `APPRENANT`, `PARENT`, `ENSEIGNANT_FORMATEUR`, `TUTEUR`, `CONCEPTEUR`, `RELECTEUR`, `ADMINISTRATEUR`, `ADMINISTRATEUR_ETABLISSEMENT` | Diagr. 1/10, C65 |
| `statut_compte` | `EN_ATTENTE_ACTIVATION`, `ACTIF`, `SUSPENDU`, `ABONNEMENT_SUSPENDU` | Diagr. 1/10, C7 |
| `statut_consentement_parental` | `EN_ATTENTE`, `CONFIRME`, `REFUSE` | Diagr. 1/10 v5, C8, Q-17 |
| `type_droit` | `ACCES`, `RECTIFICATION`, `EFFACEMENT`, `AUTRE_DROIT_RGPD` | Diagr. 1/10, C4 |
| `statut_demande_rgpd` | `ENREGISTREE`, `TRAITEE` | Diagr. 1/10 |
| `type_evenement_audit` | `MODIFICATION_COMPTE`, `DROIT_RGPD`, `OFFRE`, `SOUSCRIPTION`, `PAIEMENT`, `ECHEC_PAIEMENT`, `RESILIATION`, `REMBOURSEMENT`, `CONNEXION_ECHOUEE` | Diagr. 6/10 v5, C35, H28 |

`CONNEXION_ECHOUEE` est la 9ᵉ valeur confirmée (H28 ; la variante à 8 valeurs T-S1-30 est supprimée).

---

## 1. `utilisateur` — 9 colonnes

| Colonne | Type | Null | Défaut | Contrainte | Source |
|---|---|---|---|---|---|
| `id_utilisateur` | `UUID` | Non | `gen_random_uuid()` | `pk_utilisateur` | Diagr. 1/10, Q-03/Q-04 |
| `email` | `TEXT` | Non | — | `uq_utilisateur_email` ; `ck_utilisateur_email_minuscule` : `email = lower(email)` | C63, H3, C69, Q-01, ADR-09 |
| `mot_de_passe_hash` | `TEXT` | Non | — | — | C63, Q-02, ADR-06 |
| `nom` | `TEXT` | Non | — | `ck_utilisateur_nom_non_vide` : `length(btrim(nom)) > 0` | C63, H3, C69, Q-13 |
| `prenom` | `TEXT` | Non | — | `ck_utilisateur_prenom_non_vide` : `length(btrim(prenom)) > 0` | C63, H3, C69, Q-13 |
| `role` | `role_utilisateur` | Non | — | — | C63, C6, C65 |
| `date_naissance` | `DATE` | Oui | `NULL` | `ck_utilisateur_naissance_apprenant` : `date_naissance IS NULL OR role = 'APPRENANT'` | C64, C69, Q-09 |
| `statut_compte` | `statut_compte` | Non | `'EN_ATTENTE_ACTIVATION'` | — | C7, DS_01 v4 |
| `date_creation` | `TIMESTAMPTZ` | Non | `now()` | — | Diagr. 1/10, Q-03 |

**Les 4 CHECK** : `ck_utilisateur_email_minuscule`, `ck_utilisateur_nom_non_vide`, `ck_utilisateur_prenom_non_vide`, `ck_utilisateur_naissance_apprenant`.
Les indicateurs « profil complet » et « consentement parental requis » ne sont **pas** stockés (C66).

## 2. `consentement_rgpd` — 4 colonnes

Décision horodatée rattachée au compte (C1, H27). **Historique** : plusieurs lignes par utilisateur, aucune unicité (Q-08). Depuis la migration `0006` (Sprint 4, ADR-13), un **retrait** s'écrit `decision = faux` ; la décision en vigueur est la plus récente. Un refus avant inscription n'est jamais écrit ici (table anonyme ci-dessous).

| Colonne | Type | Null | Défaut | Contrainte | Source |
|---|---|---|---|---|---|
| `id_consentement_rgpd` | `UUID` | Non | `gen_random_uuid()` | `pk_consentement_rgpd` | déduite |
| `id_utilisateur` | `UUID` | Non | — | `fk_consentement_rgpd_utilisateur` → `utilisateur` **RESTRICT** | déduite, C1, H27 |
| `decision` | `BOOLEAN` | Non | — | vrai = acceptation, faux = retrait (CHECK `ck_consentement_rgpd_decision_vraie` supprimé en `0006`, ADR-13) | C1, Q-08 |
| `date_heure` | `TIMESTAMPTZ` | Non | `now()` | — | C1, diagr. 1/10 |

## 3. `refus_consentement_rgpd` — 2 colonnes

Refus anonyme (H27). **Aucune autre colonne** : ni e-mail, ni IP, ni identifiant de navigateur, ni clé étrangère.

| Colonne | Type | Null | Défaut | Contrainte | Source |
|---|---|---|---|---|---|
| `id_refus_consentement_rgpd` | `UUID` | Non | `gen_random_uuid()` | `pk_refus_consentement_rgpd` | déduite, H27 |
| `date_heure` | `TIMESTAMPTZ` | Non | `now()` | — | H27, C1 |

## 4. `consentement_parental` — 9 colonnes

Décision d'un parent pour un apprenant de moins de 15 ans (C8, H4). Sans réponse ou refus → compte `EN_ATTENTE_ACTIVATION`.

| Colonne | Type | Null | Défaut | Contrainte | Source |
|---|---|---|---|---|---|
| `id_consentement_parental` | `UUID` | Non | `gen_random_uuid()` | `pk_consentement_parental` | déduite |
| `id_utilisateur` | `UUID` | Non | — | `fk_consentement_parental_utilisateur` → `utilisateur` **RESTRICT** | déduite, C8 |
| `id_parent` | `UUID` | Oui | `NULL` | `fk_consentement_parental_parent` → `utilisateur` **RESTRICT** ; `ck_consentement_parental_parent_different` : `id_parent IS NULL OR id_parent <> id_utilisateur` | Q-12 |
| `email_parent` | `TEXT` | Non | — | `ck_consentement_parental_email_minuscule` : `email_parent = lower(email_parent)` | Q-12, H4, ADR-09 |
| `statut` | `statut_consentement_parental` | Non | `'EN_ATTENTE'` | — | C8, DS_03, Q-17 |
| `date_decision` | `TIMESTAMPTZ` | Oui | `NULL` | `ck_consentement_parental_date_si_decision` : `statut = 'EN_ATTENTE' OR date_decision IS NOT NULL` | Diagr. 1/10 renommée, Q-17 |
| `moyen_verification` | `TEXT` | Non | `'EMAIL_LIEN'` | — | C8, H4, DS_03 |
| `jeton_hash` | `VARCHAR(64)` | Oui | `NULL` | `uq_consentement_parental_jeton_hash` ; effacé après la décision ou un nouvel envoi | Migration `0006`, C68, ADR-05, ADR-13 |
| `date_demande` | `TIMESTAMPTZ` | Non | `now()` | — ; le lien expire 7 jours après (Q-26, calculé par l'application) | Migration `0006`, ADR-13 |

`date_autorisation` est renommée `date_decision` car elle couvre aussi le refus. `moyen_verification` est du texte libre volontairement non contraint (H4 provisoire).

## 5. `session` — 6 colonnes

Session ouverte après validation de l'identité (C2). Seule l'empreinte SHA-256 est conservée (C68, ADR-05). Durée de vie 12 h, calculée par l'application (Q-10).

| Colonne | Type | Null | Défaut | Contrainte | Source |
|---|---|---|---|---|---|
| `id_session` | `UUID` | Non | `gen_random_uuid()` | `pk_session` | Diagr. 1/10 |
| `id_utilisateur` | `UUID` | Non | — | `fk_session_utilisateur` → `utilisateur` **CASCADE** | déduite, C2 |
| `jeton_hash` | `VARCHAR(64)` | Non | — | `uq_session_jeton_hash` | C68, ADR-05 |
| `date_ouverture` | `TIMESTAMPTZ` | Non | `now()` | — | Diagr. 1/10 |
| `date_expiration` | `TIMESTAMPTZ` | Non | — | `ck_session_expiration_apres_ouverture` : `date_expiration > date_ouverture` | C68, Q-10 |
| `date_fermeture` | `TIMESTAMPTZ` | Oui | `NULL` | `ck_session_fermeture_apres_ouverture` : `date_fermeture IS NULL OR date_fermeture >= date_ouverture` | Diagr. 1/10, C72 |

## 6. `jeton_reinitialisation` — 5 colonnes

Lien temporaire (C3). Empreinte SHA-256 seule (C68). Validité 30 min calculée par l'application (Q-11).

| Colonne | Type | Null | Défaut | Contrainte | Source |
|---|---|---|---|---|---|
| `id_jeton_reinitialisation` | `UUID` | Non | `gen_random_uuid()` | `pk_jeton_reinitialisation` | déduite |
| `id_utilisateur` | `UUID` | Non | — | `fk_jeton_reinitialisation_utilisateur` → `utilisateur` **CASCADE** | déduite, C3 |
| `valeur_hash` | `VARCHAR(64)` | Non | — | `uq_jeton_reinitialisation_valeur_hash` | C68, ADR-05 |
| `date_expiration` | `TIMESTAMPTZ` | Non | — | — | C3, Q-11 |
| `utilise` | `BOOLEAN` | Non | `false` | — | Diagr. 1/10, C72 |

Une nouvelle demande invalide les jetons précédents du même compte (`utilise = vrai`, C72). `estValide()` est calculée côté application.

## 7. `demande_droit_rgpd` — 6 colonnes

| Colonne | Type | Null | Défaut | Contrainte | Source |
|---|---|---|---|---|---|
| `id_demande_droit_rgpd` | `UUID` | Non | `gen_random_uuid()` | `pk_demande_droit_rgpd` | déduite |
| `id_utilisateur` | `UUID` | Non | — | `fk_demande_droit_rgpd_utilisateur` → `utilisateur` **RESTRICT** | déduite, C4 |
| `type_droit` | `type_droit` | Non | — | — | C4 |
| `date_demande` | `TIMESTAMPTZ` | Non | `now()` | — | Diagr. 1/10 |
| `statut` | `statut_demande_rgpd` | Non | `'ENREGISTREE'` | — | Diagr. 1/10 |
| `date_traitement` | `TIMESTAMPTZ` | Oui | `NULL` | `ck_demande_droit_rgpd_traitement` : `(statut <> 'TRAITEE' OR date_traitement IS NOT NULL) AND (date_traitement IS NULL OR date_traitement >= date_demande)` | Diagr. 1/10, H2 |

Le délai de 30 jours est une règle applicative (H2), pas une colonne d'échéance. Sprint 5 : l'effacement (`EFFACEMENT`) est une anonymisation partielle du compte (C4, Q-06, ADR-14) ; la demande, les consentements et le journal sont conservés.

## 8. `evenement_audit` — 7 colonnes

| Colonne | Type | Null | Défaut | Contrainte | Source |
|---|---|---|---|---|---|
| `id_evenement_audit` | `UUID` | Non | `gen_random_uuid()` | `pk_evenement_audit` | déduite |
| `id_utilisateur` | `UUID` | Oui | `NULL` | `fk_evenement_audit_utilisateur` → `utilisateur` **RESTRICT** | déduite, diagr. 1/10 et 6/10 |
| `id_utilisateur_auteur` | `UUID` | Oui | `NULL` | `fk_evenement_audit_auteur` → `utilisateur` **RESTRICT** | Q-07, C73 |
| `date_heure` | `TIMESTAMPTZ` | Non | `now()` | — | Diagr. 6/10 |
| `type_evenement` | `type_evenement_audit` | Non | — | — | C35, H28 |
| `action` | `TEXT` | Non | — | — | Diagr. 6/10, C36 |
| `details` | `TEXT` | Oui | `NULL` | — | Diagr. 6/10 |

**Non modifiable** depuis la migration `0007` (Sprint 5, H16, ADR-14) : le déclencheur `tr_evenement_audit_immuable` refuse tout `UPDATE` et tout `DELETE`.

Les deux FK sont nullable : un événement `CONNEXION_ECHOUEE` peut ne correspondre à aucun compte et un événement système n'a pas d'auteur. `details` ne contient jamais de mot de passe ni de jeton (ancien/nouveau rôle pour C71).

---

## Clés étrangères et ON DELETE

| Contrainte | Table → table | ON DELETE | Justification |
|---|---|---|---|
| `fk_consentement_rgpd_utilisateur` | `consentement_rgpd` → `utilisateur` | RESTRICT | Preuve de conformité (Q-06, hypothèse) |
| `fk_consentement_parental_utilisateur` | `consentement_parental` → `utilisateur` | RESTRICT | Preuve de la décision parentale (Q-06) |
| `fk_consentement_parental_parent` | `consentement_parental` → `utilisateur` | RESTRICT | Le compte parent reste cité dans la décision |
| `fk_session_utilisateur` | `session` → `utilisateur` | CASCADE | Donnée technique |
| `fk_jeton_reinitialisation_utilisateur` | `jeton_reinitialisation` → `utilisateur` | CASCADE | Donnée temporaire |
| `fk_demande_droit_rgpd_utilisateur` | `demande_droit_rgpd` → `utilisateur` | RESTRICT | La demande reste consultable (C4) |
| `fk_evenement_audit_utilisateur` | `evenement_audit` → `utilisateur` | RESTRICT | Le journal ne perd pas d'entrées (H16) |
| `fk_evenement_audit_auteur` | `evenement_audit` → `utilisateur` | RESTRICT | Même raison |

Aucun ADR n'a été fourni sur `ON DELETE` : `RESTRICT` par défaut reste une **hypothèse Q-06** à valider.

## Index

`uq_utilisateur_email`, `uq_session_jeton_hash`, `uq_jeton_reinitialisation_valeur_hash` (créés par les UNIQUE) ; `ix_consentement_rgpd_id_utilisateur`, `ix_consentement_parental_id_utilisateur`, `ix_consentement_parental_id_parent`, `ix_session_id_utilisateur`, `ix_jeton_reinitialisation_id_utilisateur`, `ix_demande_droit_rgpd_id_utilisateur`, `ix_evenement_audit_date_heure`, `ix_evenement_audit_id_utilisateur`, `ix_evenement_audit_id_utilisateur_auteur`, `ix_evenement_audit_action` (C36, Q-08, C72).

---

## Annexe A — 11 tables de profil prévues au Sprint 2 (non créées maintenant)

`etablissement`, `profil_apprenant`, `profil_parent`, `lien_parent_enfant`, `profil_enseignant_formateur`, `profil_tuteur`, `rattachement_tuteur_apprenant`, `profil_concepteur`, `profil_relecteur`, `profil_administrateur`, `profil_administrateur_etablissement`.

Chaque table de profil a `id_utilisateur` pour PK et FK vers `utilisateur` (CASCADE, hypothèse). ENUMs prévus : `niveau_scolaire`, `objectif_apprentissage`, `statut_enseignant`, `type_etablissement`, `type_accompagnement`, `maitrise_latex`, `qualification_relecteur`, `perimetre_administration`, `fonction_etablissement`, `lien_parente`. Le cycle est dérivé du niveau et n'est pas stocké. Conformité rôle ↔ profil contrôlée par l'application (Q-16). Migration `0005` au Sprint 2 (Q-25).

## Questions ouvertes (non bloquantes pour le Sprint 1)

| Réf. | Point à valider | Décideur | Impact S1 |
|---|---|---|---|
| Q-06 | Suppression physique interdite (RESTRICT) et anonymisation partielle | PO + juriste | Règles ON DELETE (RESTRICT par défaut) |
| Q-08 | CHECK `decision = vrai` (proposé) | Atelier de conception | 1 contrainte déjà écrite |
| Q-18 | Capacité réelle 5 h/personne/jour | Chef de projet | Planning uniquement |
| Q-19 | Modèles SQLAlchemy pour les 7 autres tables | Chef de projet + P2 | Modèles déjà fournis au S1 |
| Q-20 | Interprétation des jours du CSV | Chef de projet | Planning uniquement |
| Q-22 | Listes de valeurs des profils (H14) | PO | Sprint 2 uniquement |
| Q-24 | Table `etablissement` au S1 ou S2 ? | PO + chef de projet | Reportée au S2 (recommandation) |
| Q-25 | 11 tables de profil = migration `0005` au S2 ? | PO + chef de projet | Aucun impact S1 |
| Q-26 | Durée du lien parental (7 jours) + version du texte d'information | PO | Aucune colonne ajoutée |
| H16 | Immutabilité et durée du journal d'audit | PO | RESTRICT par défaut |
| H2 / H4 / H29 | Durées provisoires 30 j / 7 j / 30 j, validation juriste | PO + juriste | Règles applicatives, pas de colonne |

---

## Annexe B — Sprint 6 : référentiel et ressources (migration `0008`, ADR-15)

ENUM : `type_ressource` (`LIVRE`, `FICHE_METHODE`, `QUIZ`, `EXERCICE`), `niveau_acces` (`PUBLIC`, `CONNECTE`, `ABONNE`), `statut_ressource` (`BROUILLON`, `EN_RELECTURE`, `VALIDE`, `REFUSE`, `PUBLIE`, proposition confirmée au S8).

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `cycle` (4) | `id_cycle`, `code`, `libelle`, `ordre` | `uq_cycle_code`, `uq_cycle_ordre` |
| `niveau` (5) | `id_niveau`, `code` (`niveau_scolaire`), `libelle`, `ordre`, `id_cycle` | `uq_niveau_code`, `uq_niveau_ordre`, `fk_niveau_cycle` RESTRICT |
| `discipline` (3) | `id_discipline`, `code`, `libelle` | `uq_discipline_code` |
| `notion` (6) | `id_notion`, `id_discipline`, `id_cycle`, `code`, `libelle`, `theme` | `uq_notion_code`, FK RESTRICT |
| `type_raisonnement` (4) | `id_type_raisonnement`, `code`, `libelle`, `description` | `uq_type_raisonnement_code` |
| `ressource` (13) | `id_ressource`, `type_ressource`, `titre`, `resume`, `id_discipline`, `id_niveau`, `acces` (défaut `CONNECTE`), `statut` (défaut `BROUILLON`), `licence`, `source`, `date_creation`, `date_publication`, `recherche` (TSVECTOR généré) | `ck_ressource_titre_non_vide`, `ck_ressource_licence_non_vide`, `ck_ressource_publication_datee`, `ix_ressource_recherche` (GIN) |
| `ressource_notion` (2) | `id_ressource`, `id_notion` | PK composite ; ressource CASCADE, notion RESTRICT |
| `livre` (3) | `id_ressource`, `nombre_chapitres`, `isbn` | `ck_livre_nombre_chapitres` |
| `fiche_methode` (3) | `id_ressource`, `objectif`, `etapes` (TEXT[]) | `ck_fiche_methode_etapes_non_vide` |
| `quiz` (3) | `id_ressource`, `duree_minutes`, `nombre_questions` | `ck_quiz_duree_minutes` (1–240), `ck_quiz_nombre_questions` |
| `exercice` (5) | `id_ressource`, `enonce`, `difficulte`, `indication`, `id_type_raisonnement` | `ck_exercice_difficulte` (1–5), FK RESTRICT |

Les tables de détail ont `id_ressource` pour clé primaire et clé étrangère (CASCADE). `profil_apprenant.niveau` → `niveau.code` (`fk_profil_apprenant_niveau`, RESTRICT) : le cycle de l'apprenant est dérivé de son niveau.

## Annexe C — Sprint 7 : versions LaTeX et compilations (migration `0009`, ADR-16)

ENUM : `statut_compilation` (`COMPILE`, `ERREUR`).

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `ressource` (+1) | `id_auteur` (UUID, nullable) : concepteur propriétaire | `fk_ressource_auteur` → `utilisateur` SET NULL, `ix_ressource_id_auteur` |
| `version_document` (7) | `id_version_document`, `id_ressource`, `numero`, `contenu_latex`, `commentaire`, `id_auteur`, `date_creation` | `uq_version_document_ressource_numero`, `ck_version_document_numero_positif` (≥ 1), `ck_version_document_contenu_taille` (≤ 1 000 000 caractères), ressource CASCADE, auteur RESTRICT |
| `compilation` (8) | `id_compilation`, `id_version_document`, `statut` (`statut_compilation`), `date_compilation`, `duree_ms`, `pdf` (BYTEA), `erreurs` (TEXT[], défaut `{}`), `journal` | `ck_compilation_pdf_si_compile`, `ck_compilation_erreurs_si_erreur`, `ck_compilation_pdf_taille` (≤ 20 Mo), `ck_compilation_duree_positive`, version CASCADE |

`contenu_latex` est le **corps** du document ; le préambule vient du modèle (`app/latex/`). Aucune version n'est modifiée après création. L'alignement au référentiel reste `ressource.id_niveau` + `ressource_notion` (annexe B) : pas de table `alignement_referentiel`.

## Annexe D — Sprint 8 : relecture, droits d'auteur, publication (migration `0010`, ADR-17)

ENUM : `statut_ressource` suit C31 (`BROUILLON`, `COMPILE`, `EN_ATTENTE_RELECTURE`, `VALIDE`, `REFUSE`, `PUBLIE` ; `EN_RELECTURE` du S6 renommé). `type_evenement_audit` reçoit `CONTENU`. Nouveaux : `decision_relecture` (`VALIDE`, `REFUSE`), `nature_droits` (`CREATION_ORIGINALE`, `CESSION_DROITS`, `LICENCE_LIBRE`).

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `ressource` (+1) | `indexable` (BOOLEAN, défaut faux) : posé à la publication si `acces = PUBLIC` | — |
| `relecture` (8) | `id_relecture`, `id_ressource`, `id_version_document`, `date_soumission`, `id_relecteur`, `decision`, `motif`, `date_decision` | `ck_relecture_decision_complete` (relecteur, décision et date ensemble), `ck_relecture_motif_si_refus` (≥ 10 caractères), `ck_relecture_motif_taille` (≤ 2000), `uq_relecture_en_attente` (unique partiel, `decision IS NULL`) ; ressource et version CASCADE, relecteur SET NULL |
| `droits_auteur` (7) | `id_ressource` (PK), `nature`, `titulaire`, `licence`, `justificatif`, `id_administrateur`, `date_verification` | `ck_droits_auteur_titulaire_non_vide`, `ck_droits_auteur_licence_non_vide` ; ressource CASCADE, administrateur SET NULL |

La transition des statuts est contrôlée par l'application (`app/services/cycle_ressource.py`). La publication exige `statut = VALIDE` et une ligne `droits_auteur`.

## Annexe E — Sprint 9 : quiz (migration `0011`, ADR-18)

ENUM : `type_question` (`QCM`, `NUMERIQUE`, `TEXTE_LIBRE`), `statut_tentative` (`EN_COURS`, `TERMINEE`). Points : NUMERIC(5,2) ; valeurs numériques : NUMERIC(18,6).

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `question` (12) | `id_question`, `id_ressource` (quiz), `ordre`, `type_question`, `enonce`, `options` (TEXT[]), `bonnes_reponses` (SMALLINT[], à partir de 1), `valeur_attendue`, `tolerance`, `reponse_modele`, `explication`, `points` (défaut 1) | `uq_question_ressource_ordre` (DEFERRABLE INITIALLY DEFERRED), `ck_question_ordre_positif`, `ck_question_enonce_non_vide`, `ck_question_points_positifs`, `ck_question_qcm_complet`, `ck_question_numerique_complet` ; ressource CASCADE |
| `tentative_quiz` (8) | `id_tentative`, `id_ressource`, `id_apprenant`, `statut` (défaut `EN_COURS`), `date_debut`, `date_fin`, `score`, `score_max` | `ck_tentative_quiz_fin_complete`, `ck_tentative_quiz_score` (0 ≤ score ≤ score_max), `uq_tentative_quiz_en_cours` (unique partiel) ; ressource et apprenant CASCADE |
| `reponse_apprenant` (9) | `id_reponse`, `id_tentative`, `id_question`, `choix` (SMALLINT[]), `valeur_numerique`, `texte`, `est_correcte` (NULL : texte libre), `points_obtenus`, `date_reponse` | `uq_reponse_apprenant_tentative_question`, `ck_reponse_apprenant_une_seule_forme` (`num_nonnulls(…) = 1`), `ck_reponse_apprenant_points_positifs` ; tentative et question CASCADE |

`relecture.id_version_document` devient facultatif (NULL pour un quiz). `quiz.nombre_questions` est mis à jour à la vérification du quiz.

## Annexe F — Sprint 10 : corrections, reprise, modes (migration `0012`, ADR-19)

ENUM : `mode_quiz` (`ENTRAINEMENT`, `EVALUATION`).

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `correction` (7) | `id_correction`, `id_question`, `contenu_latex` (texte et formules `$…$`), `id_auteur`, `date_redaction`, `id_validateur`, `date_validation` | `uq_correction_id_question` (une par question), `ck_correction_contenu_non_vide`, `ck_correction_contenu_taille` (≤ 10 000), `ck_correction_validation_datee` (un validateur implique une date de validation) ; question CASCADE, auteur et validateur SET NULL |
| `tentative_quiz` (+1) | `mode` (`mode_quiz`, défaut `ENTRAINEMENT`) | |
| `reponse_apprenant` (+1) | `auto_evaluation` (booléen, NULL tant que l'apprenant ne s'est pas jugé) | `ck_reponse_apprenant_auto_evaluation_texte_libre` (réponse rédigée seulement) |

Délai de reprise d'une tentative `EN_COURS` : `QUIZ_REPRISE_JOURS` (7 par défaut).

## Annexe G — Sprint 11 : groupes et affectations (migration `0013`, ADR-20)

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `groupe` (5) | `id_groupe`, `id_enseignant`, `nom`, `niveau` (facultatif, `niveau_scolaire`), `date_creation` | `uq_groupe_enseignant_nom`, `ck_groupe_nom_non_vide`, `ck_groupe_nom_taille` (≤ 120) ; enseignant CASCADE, `fk_groupe_niveau` RESTRICT |
| `appartenance_groupe` (3) | `id_groupe`, `id_apprenant`, `date_ajout` | `pk_appartenance_groupe` (groupe, apprenant) ; groupe et apprenant CASCADE. Mineur sans accord parental refusé par le service (C23) |
| `affectation` (6) | `id_affectation`, `id_groupe`, `id_ressource` (quiz ou exercice publié), `consigne`, `date_affectation`, `date_echeance` (facultative) | `uq_affectation_groupe_ressource`, `ck_affectation_echeance_future` (échéance après l'affectation), `ck_affectation_consigne_taille` (≤ 2 000) ; groupe et ressource CASCADE |

La progression n'est pas stockée : elle est calculée à partir de `tentative_quiz` (dernière tentative terminée par quiz) et de `ressource_notion`.

## Annexe H — Sprint 12 : parcours, liens vérifiés, orientations (migration `0014`, ADR-21)

ENUM : `statut_lien` (`EN_ATTENTE`, `VERIFIE`), `moyen_verification_lien` (`ACCORD_PARENTAL`, `CONFIRMATION_APPRENANT`, `CONFIRMATION_PARENT`).

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `lien_parent_enfant` (+3) | `statut` (défaut `EN_ATTENTE`), `moyen_verification`, `date_verification` | `ck_lien_parent_enfant_verification_complete` (VERIFIE ⇔ moyen et date renseignés) |
| `rattachement_tuteur_apprenant` (+3) | idem | `ck_rattachement_tuteur_apprenant_verification_complete` |
| `parcours` (5) | `id_parcours`, `id_auteur` (enseignant), `titre`, `description`, `date_creation` | `uq_parcours_auteur_titre`, `ck_parcours_titre_non_vide`, `ck_parcours_titre_taille` (≤ 200), `ck_parcours_description_taille` (≤ 2 000) ; auteur CASCADE |
| `element_parcours` (4) | `id_element`, `id_parcours`, `id_ressource`, `ordre` | `uq_element_parcours_parcours_ordre` (DEFERRABLE INITIALLY DEFERRED), `uq_element_parcours_parcours_ressource`, `ck_element_parcours_ordre_positif` ; parcours et ressource CASCADE |
| `affectation` (+1) | `id_parcours` ; `id_ressource` devient facultatif | `ck_affectation_une_cible` (`num_nonnulls(id_ressource, id_parcours) = 1`), `uq_affectation_groupe_parcours` ; parcours CASCADE |
| `orientation` (7) | `id_orientation`, `id_tuteur`, `id_apprenant`, `message`, `id_ressource` (facultative), `date_orientation`, `date_lecture` | `ck_orientation_message_non_vide`, `ck_orientation_message_taille` (≤ 1 000), `ck_orientation_tuteur_different` ; tuteur et apprenant CASCADE, ressource SET NULL |

## Annexe I — Sprint 13 : offres, CGV, abonnements (migration `0015`, ADR-22, conditionnel)

ENUM : `type_titulaire` (`PARTICULIER`, `ETABLISSEMENT`), `periodicite` (`MENSUELLE`, `ANNUELLE`), `statut_abonnement` (`EN_ATTENTE_PAIEMENT`, `ACTIF`, `SUSPENDU`, `RESILIE`, `ANNULE`). Montants en centimes (INTEGER) ; taux de TVA NUMERIC(5,2).

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `offre` (12) | `id_offre`, `code`, `libelle`, `description`, `type_titulaire`, `periodicite`, `prix_ht_centimes`, `taux_tva`, `nombre_places` (défaut 1), `active`, `date_creation`, `date_modification` | `uq_offre_code`, `ck_offre_code_format`, `ck_offre_libelle_non_vide`, `ck_offre_prix_positif`, `ck_offre_taux_tva` (0 à 100), `ck_offre_nombre_places`, `ck_offre_particulier_une_place` |
| `cgv` (7) | `id_cgv`, `version`, `contenu`, `juriste`, `date_validation_juridique`, `date_publication`, `id_publicateur` | `uq_cgv_version`, `ck_cgv_contenu_minimal` (≥ 100 caractères), `ck_cgv_juriste_non_vide`, `ck_cgv_publiee_apres` ; publicateur SET NULL |
| `abonnement` (14) | `id_abonnement`, `id_offre`, `id_souscripteur`, `id_beneficiaire`, `id_etablissement`, `statut` (défaut `EN_ATTENTE_PAIEMENT`), `periodicite`, `prix_ht_centimes`, `taux_tva`, `prix_ttc_centimes` (figés), `nombre_places`, `date_souscription`, `date_debut`, `date_fin` | `ck_abonnement_titulaire_unique` (`num_nonnulls(id_beneficiaire, id_etablissement) = 1`), `ck_abonnement_prix`, `uq_abonnement_beneficiaire_en_cours` et `uq_abonnement_etablissement_en_cours` (uniques partiels : en attente, actif, suspendu) ; tout en RESTRICT |
| `acceptation_cgv` (5) | `id_acceptation`, `id_abonnement`, `id_cgv`, `id_utilisateur`, `date_acceptation` | `uq_acceptation_cgv_id_abonnement` ; RESTRICT (preuve) |
| `place` (5) | `id_place`, `id_abonnement`, `numero`, `id_utilisateur`, `date_attribution` | `uq_place_abonnement_numero`, `uq_place_abonnement_utilisateur`, `ck_place_attribution_datee` ; abonnement CASCADE, utilisateur RESTRICT |

La table `etablissement` (annexe A, Sprint 2) est désormais remplie par `PUT /profil/etablissement`.

## Annexe J — Sprint 14 : paiements, moyens de paiement, factures (migration `0016`, ADR-23, conditionnel)

ENUM : `type_moyen_paiement` (`CARTE`), `motif_paiement` (`PREMIERE_PERIODE`, `RENOUVELLEMENT`, `REPRISE`), `statut_paiement` (`EN_COURS`, `REUSSI`, `REFUSE`, `NON_ABOUTI`). Montants en centimes (INTEGER).

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `moyen_paiement` (12) | `id_moyen_paiement`, `id_utilisateur`, `prestataire`, `jeton_prestataire`, `type_moyen`, `marque`, `derniers_chiffres` (CHAR(4)), `mois_expiration`, `annee_expiration`, `actif`, `date_creation`, `date_desactivation` | **aucun numéro de carte** : `ck_moyen_paiement_jeton_pas_un_numero`, `ck_moyen_paiement_derniers_chiffres` ; `uq_moyen_paiement_jeton`, `ck_moyen_paiement_desactivation_datee` ; utilisateur RESTRICT |
| `paiement` (13) | `id_paiement`, `id_abonnement`, `id_moyen_paiement`, `reference`, `reference_prestataire`, `motif`, `statut` (défaut `EN_COURS`), `montant_ttc_centimes`, `periode_debut`, `periode_fin`, `code_refus`, `date_creation`, `date_reglement` | `uq_paiement_reference`, `uq_paiement_reference_prestataire`, `uq_paiement_un_en_cours` et `uq_paiement_periode_reussie` (uniques partiels : pas de double débit), `ck_paiement_reglement`, `ck_paiement_refus_motive`, `ck_paiement_periode` ; RESTRICT |
| `facture` (16) | `id_facture`, `numero` (`F-AAAA-NNNNNN`), `annee`, `rang`, `id_paiement`, `id_abonnement`, `date_emission`, `emetteur`, `client`, `designation`, `quantite`, `montant_ht_centimes`, `taux_tva`, `montant_tva_centimes`, `montant_ttc_centimes`, `mentions` | `uq_facture_numero`, `uq_facture_annee_rang` (sans trou), `uq_facture_id_paiement`, `ck_facture_montants` (HT + TVA = TTC) ; **déclencheur `facture_immuable`** (ni UPDATE ni DELETE) ; RESTRICT |

Colonnes ajoutées à `abonnement` (18 au total) : `fin_periode`, `date_fin_grace`, `renouvellement_auto` (défaut vrai), `id_moyen_paiement` (RESTRICT) ; contraintes `ck_abonnement_actif_avec_periode` et `ck_abonnement_grace_si_actif`.

## Annexe K — Sprint 15 : remboursements, avoirs, litiges, places par groupe (migration `0017`, ADR-24, conditionnel)

ENUM : `motif_remboursement` (`RETRACTATION`, `GESTE_COMMERCIAL`, `ERREUR`, `LITIGE`), `statut_remboursement` (`EN_COURS`, `REUSSI`, `REFUSE`, `NON_ABOUTI`), `statut_litige` (`OUVERT`, `GAGNE`, `PERDU`).

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `remboursement` (12) | `id_remboursement`, `id_paiement`, `reference`, `reference_prestataire`, `motif`, `statut` (défaut `EN_COURS`), `montant_centimes`, `code_refus`, `commentaire`, `id_auteur`, `date_creation`, `date_reglement` | `uq_remboursement_reference`, `uq_remboursement_reference_prestataire`, `uq_remboursement_un_en_cours` (unique partiel), `ck_remboursement_reglement`, `ck_remboursement_refus_motive` ; paiement RESTRICT, auteur SET NULL. Total ≤ montant payé (vérifié sous verrou) |
| `avoir` (15) | `id_avoir`, `numero` (`A-AAAA-NNNNNN`), `annee`, `rang`, `id_facture`, `id_remboursement`, `date_emission`, `emetteur`, `client`, `designation`, `montant_ht_centimes`, `taux_tva`, `montant_tva_centimes`, `montant_ttc_centimes`, `mentions` | `uq_avoir_numero`, `uq_avoir_annee_rang`, `uq_avoir_id_remboursement`, `ck_avoir_montants` ; **déclencheur `avoir_immuable`** ; la facture d'origine n'est jamais modifiée |
| `litige` (9) | `id_litige`, `id_paiement`, `reference_prestataire`, `motif`, `montant_centimes`, `statut` (défaut `OUVERT`), `id_auteur`, `date_ouverture`, `date_cloture` | `uq_litige_reference_prestataire`, `ck_litige_cloture_datee` ; paiement RESTRICT |

Colonnes ajoutées :
- `abonnement.id_offre_suivante` (changement d'offre à l'échéance, RESTRICT) ;
- `place.id_groupe` (SET NULL, avec `ck_place_groupe_attribuee`) ;
- `groupe.id_abonnement` (SET NULL : groupe rattaché à l'abonnement d'un établissement, C24).

## Annexe L — Sprint 16 : durcissement et recette (aucune migration, ADR-25)

Aucune table, colonne ni ENUM nouvelle : la révision de tête reste `0017_remboursements_places`
(55 tables).

Valeur nouvelle du champ `evenement_audit.action` (type `CONNEXION_ECHOUEE`) :
- `CONNEXION_BLOQUEE` : tentative refusée par le verrou de compte. Elle ne compte pas dans
  les 10 échecs qui déclenchent le verrou.

Données tenues hors base, en mémoire et par processus :

| Donnée | Clé | Durée |
|---|---|---|
| Passages par famille de limitation | (famille, adresse IP) | 1 minute (fenêtre glissante) |
| Échecs de connexion d'une adresse inconnue | empreinte SHA-256 de l'e-mail | 15 minutes |

Paramètres (`.env`) :
- `LIMITATION_REQUETES` ;
- `LIMITE_AUTHENTIFICATION_PAR_MINUTE`, `LIMITE_PAIEMENT_PAR_MINUTE`,
  `LIMITE_GENERALE_PAR_MINUTE` ;
- `PROXY_DE_CONFIANCE` ;
- `CONNEXION_MAX_ECHECS` ;
- `TAILLE_MAX_REQUETE_KO` ;
- `DOCS_EN_PRODUCTION` ;
- scripts : `SAUVEGARDE_DOSSIER`, `SAUVEGARDE_CONSERVATION`, `PG_BIN`,
  `PURGE_SESSIONS_JOURS`.

Durées de conservation appliquées et écarts : `VERIFICATION_RGPD_S16.md`.

## Annexe M — Espace de l'enseignant (migration `0019_espace_enseignant`, ADR-26)

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `cours` (2) | `id_ressource`, `contenu` | `ck_cours_contenu_non_vide` ; ressource CASCADE |
| `invitation_classe` (6) | `id_invitation`, `id_enseignant`, `id_groupe` (NULL : annulée), `email`, `date_envoi`, `date_refus` | `uq_invitation_classe_groupe_email` ; enseignant CASCADE, groupe SET NULL |
| `copie` (8) | `id_copie`, `id_affectation`, `id_apprenant`, `texte`, `date_rendu`, `note` (0 à 20), `commentaire`, `date_correction` | `uq_copie_affectation_apprenant`, `ck_copie_note_sur_20`, `ck_copie_correction_complete` ; affectation et apprenant CASCADE |

Colonne ajoutée : `exercice.corrige`. Valeurs ajoutées : `type_ressource.COURS`,
`statut_ressource.CLASSE`. `role_utilisateur.TUTEUR` et `profil_tuteur` ne sont plus utilisés.
Paramètre : `INVITATIONS_MAX_PAR_JOUR`. Conservation : invitations effacées après 30 jours
(`scripts/purge.py`).

## Annexe N — Copies en photo (migration `0020_copies_photo`, ADR-28)

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `page_copie` (5) | `id_page`, `id_affectation`, `id_apprenant`, `image` (JPEG, 900 Ko au plus), `date_ajout` | `ck_page_copie_image_non_vide` ; affectation et apprenant CASCADE |

`copie.texte` peut être vide si la copie a au moins une photo (`ck_copie_texte_non_vide` est
supprimée, la règle est dans l'application). Conservation : avec le compte ; une photo jamais
rendue est effacée après 30 jours (`scripts/purge.py`).

## Annexe O — Équipe d'un établissement (migration `0021_equipe_etablissement`, ADR-29)

| Table | Colonnes | Contraintes principales |
|---|---|---|
| `membre_etablissement` (8) | `id_membre`, `id_etablissement`, `email`, `id_enseignant` (NULL : pas encore accepté), `date_envoi`, `date_acceptation`, `date_refus`, `date_retrait` | `uq_membre_etablissement_etablissement_email`, `ck_membre_etablissement_acceptation_signee` ; établissement et enseignant CASCADE |

Conservation : une invitation sans suite ou un membre parti est effacé 30 jours après l'envoi
(`scripts/purge.py`).

## Annexe P — Programmes de Madagascar (migration `0022_notions_madagascar`, ADR-30)

Aucune table ni colonne nouvelle : 17 lignes ajoutées à `notion` (9 en cycle 4, 8 au lycée). Les
chapitres de `contenus/` remplissent `ressource`, `ressource_notion`, `cours`, `exercice`, `quiz`,
`question`, `correction` et `droits_auteur` par `scripts/charger_contenus.py`.

## Annexe Q — Battles (migration `0023_battles`, ADR-32)

Cinq tables, 32 colonnes, aucune clé vers la progression scolaire.

| Table | Contenu | Effacement |
| --- | --- | --- |
| `joueur_battle` | Élève volontaire et son pseudonyme | Quand l'élève quitte les Battles ou efface son compte |
| `battle` | Format, titre, niveau, classe, code d'un duel privé, dates | Un an après la date limite |
| `question_battle` | Questions jouées, dans l'ordre | Avec la Battle |
| `participation_battle` | Équipe, dates, points, réponses justes, temps, victoire | Avec le joueur ou la Battle |
| `reponse_battle` | Juste ou faux, points et temps par question ; la réponse elle-même n'est pas gardée | Avec la participation |

## Annexe R — Appréciations d'une copie (migration `0024_criteres_copie`, ADR-34)

Trois colonnes facultatives dans `copie` : `raisonnement`, `redaction` et `calculs`, de type
`appreciation_copie` (`A_REVOIR`, `ASSEZ_BIEN`, `BIEN`). Une copie corrigée porte au moins une note, un
commentaire ou une appréciation (`ck_copie_correction_complete`).
