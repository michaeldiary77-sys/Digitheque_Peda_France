# Matrice exigences → tests (Sprint 16, T-S16-03)

> **Découpage provisoire.** Le dépôt et le backlog ne définissent pas F1 à F6. Les six
> familles ci-dessous regroupent les Sprints 1 à 15 par fonction. Elles sont à valider en
> atelier T-S16-01, puis à reporter dans le PV de recette.

Tous les fichiers sont dans `tests/`. Le test de bout en bout `test_systeme.py::test_parcours_complet`
traverse F1 à F6 avec un seul jeu de comptes. Couverture :
- 40 exigences exprimées ;
- 40 couvertes par au moins un test ;
- 0 sans test (les contrôles non automatisés sont listés à la fin).

## F1 — Comptes, inscription, connexion, consentements, profils (S1–S4)

| Exigence | Tests |
|---|---|
| Table utilisateur, rôles, statuts, e-mail unique en minuscules | `test_utilisateur.py`, `test_schema.py`, `test_comptes_unitaires.py` |
| Inscription, validation des champs, mineurs | `test_inscription.py` |
| Connexion, session par cookie HttpOnly, déconnexion | `test_connexion.py`, `test_session.py`, `test_securite.py::test_cookie_de_session_protege` |
| Hachage Argon2id, jetons en empreinte SHA-256 | `test_authentification_unitaires.py` |
| Mot de passe oublié et réinitialisation | `test_mot_de_passe.py` |
| Échecs de connexion tracés ; verrou après 10 échecs, identique pour une adresse inconnue | `test_connexion.py`, `test_securite.py::test_verrou_*` |
| Consentements RGPD, refus, consentement parental | `test_consentements.py`, `test_parcours_consentements.py` |
| Profils par rôle et activation du compte | `test_profils.py` |
| Migrations chaînées, montée et descente | `test_migrations.py`, `test_schema.py`, `test_seed.py` |

## F2 — Droits RGPD et administration (S5)

| Exigence | Tests |
|---|---|
| Demandes d'accès, d'export, de rectification, d'effacement ; délai de 30 jours | `test_droits_administration.py` |
| Effacement par anonymisation, journal immuable | `test_rgpd_audit.py`, `test_sauvegarde.py` (déclencheur restauré) |
| Administration des comptes (suspension, rôles) | `test_droits_administration.py` |
| Purge des sessions et jetons échus | `test_purge.py` |
| Export complet des données (y compris abonnements et factures) | `test_gestion.py`, `test_systeme.py` |

## F3 — Catalogue, ressources, LaTeX, relecture (S6–S8)

| Exigence | Tests |
|---|---|
| Référentiel pédagogique, catalogue, recherche plein texte, filtres | `test_catalogue.py` |
| Droits d'accès PUBLIC, INSCRIT, ABONNE | `test_acces_unitaires.py`, `test_gestion_unitaires.py` |
| Conception, versions LaTeX | `test_conception.py`, `test_cycle_ressource.py` |
| Compilation isolée (bubblewrap, délai, commandes interdites) | `test_latex.py` (obligatoire en CI) |
| Relecture, droits d'auteur, publication | `test_relecture.py`, `test_cycle_ressource.py` |
| Assistant IA désactivé | `test_assistant.py` |

## F4 — Quiz et corrections (S9–S10)

| Exigence | Tests |
|---|---|
| Conception de quiz (QCM, numérique) | `test_quiz.py`, `test_conception.py` |
| Correction automatique, score | `test_quiz.py`, `test_correction.py` |
| Corrections détaillées, reprise sous 7 jours, modes | `test_correction.py`, `test_quiz_reprise.py`, `test_quiz_modes_unitaires.py` |

## F5 — Groupes, progression, parcours, famille et tuteur (S11–S12)

| Exigence | Tests |
|---|---|
| Groupes, appartenance, affectations | `test_groupes.py` |
| Progression et suivi de groupe | `test_groupes.py`, `test_progression_unitaires.py` |
| Parcours | `test_parcours.py`, `test_parcours_unitaires.py` |
| Liens parent-enfant vérifiés, tuteurs, orientations | `test_famille_tuteur.py` |

## F6 — Abonnements, paiement, gestion (S13–S15, conditionnel)

| Exigence | Tests |
|---|---|
| Offres, CGV versionnées, souscription | `test_abonnements.py`, `test_abonnements_unitaires.py` |
| Paiement sans double débit, levée du doute, échéances | `test_paiements.py`, `test_paiements_unitaires.py` |
| Factures numérotées, immuables, PDF | `test_paiements.py`, `test_paiements_unitaires.py` |
| Résiliation, changement d'offre, places, groupes | `test_gestion.py`, `test_gestion_unitaires.py` |
| Remboursements, avoirs, rétractation, litiges | `test_gestion.py`, `test_gestion_unitaires.py` |
| Tableau de bord administrateur | `test_gestion.py` |
| Limitation des requêtes de paiement | `test_securite.py::test_familles_par_route` |

## Exigences transverses (S16)

| Exigence | Tests |
|---|---|
| Parcours de bout en bout F1 → F6 | `test_systeme.py` |
| Limitation des requêtes, taille maximale, en-têtes de sécurité | `test_securite.py` |
| Sauvegarde et restauration identique | `test_sauvegarde.py` (obligatoire en CI) |
| Mesure des temps de réponse | `test_performances.py`, `scripts/mesure_temps.py` |
| Contrat d'API publié et à jour | `test_contrat_api.py` |
| Disponibilité (`/sante`), documentation | `test_sante.py` |

## Vision « École Virtuelle » v0.1 (17/12/2026, à valider)

| Réf. | Exigence | Tests |
|---|---|---|
| EV-01 | Exercice adapté au niveau, issu de la bibliothèque | `test_suivi_eleve.py::test_suggestions_adaptees_au_niveau_et_aux_resultats` |
| EV-03, IA-07, EN-05 (réception) | Copie manuscrite en photo, original conservé | `test_copies_photo.py` |
| EV-04, EV-05 | QCM expliqués, erreur signalée aussitôt en entraînement | `test_quiz_reprise.py`, `test_correction.py` |
| EN-01 | Classes et niveaux, modifiables | `test_groupes.py`, `test_suivi_eleve.py::test_modifier_une_classe` |
| EN-02 | Inviter des élèves | `test_espace_enseignant.py` |
| EN-03 | Donner un travail, changer échéance et consigne | `test_groupes.py`, `test_suivi_eleve.py::test_modifier_echeance_et_consigne` |
| EN-06, NF-01 | Note et commentaire décidés par l'enseignant | `test_espace_enseignant.py::test_copie_rendue_puis_corrigee` |
| EN-07 | Résultats individuels | `test_suivi_eleve.py::test_suivi_individuel_limite_a_sa_classe` |
| EN-08 | Difficultés communes, évolution | `test_suivi_eleve.py::test_difficultes_communes_et_evolution_de_la_classe` |
| DG-01 | Niveau de maîtrise de chaque notion | `test_diagnostic.py::test_niveau_de_maitrise`, `::test_maitrise_vue_par_l_eleve_et_la_classe` |
| DG-02 (par l'enseignant) | Raisonnement, rédaction et calculs appréciés à la correction | `test_diagnostic.py::test_apprecier_une_copie`, `::test_evolution_vue_par_l_eleve_le_parent_et_l_enseignant` |
| DG-03 | Erreurs qui reviennent : élève, parent, classe | `test_erreurs.py` |
| ET-01, ET-03 | Équipe, classes, résultats moyens | `test_equipe.py`, `test_gestion.py::test_depart_d_un_enseignant_libere_les_places` |
| ET-02 | Donner une activité | `test_equipe.py::test_activite_donnee_par_l_etablissement` |
| ET-04 | Rapport d'activité sur une période, à l'écran et en PDF | `test_rapport_etablissement.py` |
| ET-05 | Abonnement et places | `test_gestion.py`, `test_paiements.py` |
| BT-01 | Duel, Battle de classe et équipes, au niveau de l'élève | `test_battles.py::test_duel_public_du_debut_a_la_fin`, `::test_battle_de_classe_en_equipes` |
| BT-03 | Classement par niveau, défis individuels et collectifs, lancés aussi par l'enseignant | `test_battles.py::test_battle_de_classe_en_equipes` |
| BT-02 (sauf rédaction et rigueur), BT-04 | Justesse d'abord, bonus de rapidité ; badges et bilan | `test_battles.py::test_points_et_rangs`, `::test_vainqueurs` |
| BT-05 | Participation volontaire, pseudonyme, pas d'aide de l'IA, temps du serveur | `test_battles.py::test_participation_volontaire_et_pseudonyme`, `::test_assistant_coupe_pendant_une_battle`, `::test_temps_ecoule_mesure_par_le_serveur` |
| NF-05 | Copie visible du seul élève et des personnes autorisées | `test_copies_photo.py::test_photos_visibles_des_seules_personnes_autorisees`, `test_espace_enseignant.py`, `test_suivi_eleve.py::test_suivi_refuse_sans_lien_verifie` |

Sans test, car non réalisés : EV-02, EN-04, EN-05 (transcription), IA-01 à IA-06, IA-08, DG-02 (analyse automatique), ET-06, NF-06,
NF-07. BT-02 : la rédaction et la rigueur ne sont pas notées sans IA ni relecteur (ADR-32).

## Ce qui n'est pas couvert par un test automatique

| Point | Raison | Contrôle prévu |
|---|---|---|
| Seuils de performance en CI | Machines partagées, temps instables | `scripts/mesure_temps.py` sur l'environnement de recette, voir `MESURES_PERFORMANCES.md` |
| Hébergement UE, sauvegardes hors site | Hébergeur non choisi | Atelier T-S16-01, `VERIFICATION_RGPD_S16.md` |
| Prestataire de paiement réel | Seul le simulateur existe (ADR-23) | Recette avec le prestataire retenu |
