# Index des routes de l'API AutoPed

Fichier généré par `python -m scripts.export_openapi` : ne pas le modifier à la main.
Contrat complet : [`openapi.json`](openapi.json). 204 opérations.

## abonnements

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/cgv` | Conditions générales de vente en vigueur |
| `GET` | `/offres` | Offres actives (prix TTC) |
| `GET` | `/souscriptions` | Mes abonnements |
| `POST` | `/souscriptions` | Souscrire (EN_ATTENTE_PAIEMENT) |
| `POST` | `/souscriptions/{id_abonnement}/annulation` | Annuler une souscription en attente de paiement |

## administration

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/admin/comptes` | Rechercher des comptes |
| `GET` | `/admin/comptes/{id_utilisateur}` | Lire un compte |
| `PUT` | `/admin/comptes/{id_utilisateur}/role` | Modifier le rôle d'un compte (C36) |
| `POST` | `/admin/comptes/{id_utilisateur}/statut` | Suspendre ou réactiver un compte (C70) |
| `GET` | `/admin/droits-rgpd` | Demandes de droits RGPD (les plus anciennes d'abord) |
| `POST` | `/admin/droits-rgpd/{id_demande}/traiter` | Traiter une demande (l'effacement anonymise le compte) |
| `GET` | `/admin/journal` | Consulter le journal d'audit |

## administration des contenus

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/admin/ressources` | Ressources par statut |
| `PUT` | `/admin/ressources/{id_ressource}/droits-auteur` | Renseigner les droits d'auteur (tracé) |
| `POST` | `/admin/ressources/{id_ressource}/publication` | Publier : ressource VALIDE et droits renseignés |

## administration des offres

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/admin/abonnements` | Tous les abonnements |
| `GET` | `/admin/avoirs` | Tous les avoirs |
| `GET` | `/admin/cgv` | Versions des CGV |
| `POST` | `/admin/cgv` | Publier une version des CGV validée par un juriste |
| `POST` | `/admin/echeances` | Traiter les échéances (renouvellements, fins de grâce, fins d'abonnement) |
| `GET` | `/admin/factures` | Toutes les factures |
| `GET` | `/admin/litiges` | Tous les litiges |
| `POST` | `/admin/litiges` | Enregistrer un litige signalé par le prestataire |
| `POST` | `/admin/litiges/{id_litige}/cloture` | Clore un litige (PERDU : remboursement, avoir, abonnement suspendu) |
| `GET` | `/admin/offres` | Toutes les offres |
| `POST` | `/admin/offres` | Créer une offre |
| `PUT` | `/admin/offres/{id_offre}` | Modifier (les abonnements existants gardent leur prix) |
| `POST` | `/admin/offres/{id_offre}/{action}` | Activer ou désactiver une offre (`activation`, `desactivation`) |
| `GET` | `/admin/paiements` | Tous les paiements |
| `POST` | `/admin/paiements/{id_paiement}/remboursement` | Rembourser tout ou partie d'un paiement (avoir émis, facture inchangée) |
| `GET` | `/admin/remboursements` | Tous les remboursements |
| `GET` | `/admin/tableau-de-bord` | Abonnements, encaissements, audit |

## assistant IA

| Méthode | Route | Résumé |
|---|---|---|
| `POST` | `/assistant/questions` | Poser une question à l'assistant IA |
| `GET` | `/assistant/statut` | État de l'assistant IA |

## authentification

| Méthode | Route | Résumé |
|---|---|---|
| `POST` | `/auth/connexion` | Se connecter (DS_04) |
| `POST` | `/auth/deconnexion` | Se déconnecter (US-INS-11) |
| `POST` | `/auth/inscription` | Créer un compte (5 champs, C63) |
| `POST` | `/auth/mot-de-passe/demande` | Recevoir un code à 6 chiffres pour changer un mot de passe oublié |
| `POST` | `/auth/mot-de-passe/reinitialiser` | Choisir un nouveau mot de passe avec le code reçu |
| `POST` | `/auth/verification-email` | Recevoir un code à 6 chiffres pour prouver son adresse e-mail |
| `POST` | `/auth/verification-email/confirmer` | Confirmer le code reçu : donne le jeton qui autorise l'inscription |

## battles

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/battles` | Mes Battles, mon bilan et mes badges |
| `GET` | `/battles/classement` | Classement du mois de mon niveau |
| `POST` | `/battles/code` | Rejoindre le duel d'un camarade |
| `POST` | `/battles/duels` | Lancer un duel : adversaire de mon niveau, ou code pour un camarade |
| `POST` | `/battles/joueur` | Participer aux Battles, ou changer de pseudonyme (tiré au hasard) |
| `DELETE` | `/battles/joueur` | Ne plus participer : pseudonyme, participations et points effacés |
| `GET` | `/battles/{id_battle}` | Une de mes Battles |
| `POST` | `/battles/{id_battle}/participation` | Rejoindre une Battle de ma classe |
| `POST` | `/battles/{id_battle}/question` | Afficher la question en cours (le temps part au premier affichage) |
| `POST` | `/battles/{id_battle}/reponses` | Répondre, ou passer la question |
| `GET` | `/groupes/{id_groupe}/battles` | Battles de ma classe |
| `POST` | `/groupes/{id_groupe}/battles` | Lancer une Battle dans ma classe, sur un quiz |
| `POST` | `/groupes/{id_groupe}/battles/{id_battle}/cloture` | Terminer la Battle maintenant |

## conception

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/conception/compilations/{id_compilation}/pdf` | Télécharger le PDF compilé |
| `GET` | `/conception/ressources` | Mes ressources |
| `POST` | `/conception/ressources` | Créer un brouillon LaTeX (version 1) |
| `GET` | `/conception/ressources/{id_ressource}` | Brouillon et versions |
| `PUT` | `/conception/ressources/{id_ressource}/alignement` | Aligner sur le référentiel (1 niveau, au moins 1 notion) |
| `POST` | `/conception/ressources/{id_ressource}/soumission` | Soumettre à la relecture (dernière version compilée sans erreur) |
| `POST` | `/conception/ressources/{id_ressource}/versions` | Enregistrer : nouvelle version |
| `GET` | `/conception/ressources/{id_ressource}/versions/{numero}` | Lire une version |
| `POST` | `/conception/ressources/{id_ressource}/versions/{numero}/compilation` | Compiler une version (PDF ou erreurs) |

## conception des quiz

| Méthode | Route | Résumé |
|---|---|---|
| `POST` | `/conception/quiz` | Créer un quiz |
| `GET` | `/conception/quiz/{id_ressource}` | Quiz et questions |
| `PUT` | `/conception/quiz/{id_ressource}/ordre` | Réordonner |
| `POST` | `/conception/quiz/{id_ressource}/questions` | Ajouter une question (à la fin) |
| `PUT` | `/conception/quiz/{id_ressource}/questions/{id_question}` | Modifier une question |
| `DELETE` | `/conception/quiz/{id_ressource}/questions/{id_question}` | Supprimer une question (les suivantes remontent) |
| `POST` | `/conception/quiz/{id_ressource}/soumission` | Soumettre à la relecture |
| `POST` | `/conception/quiz/{id_ressource}/verification` | Vérifier le quiz (tient lieu de compilation : passe en COMPILE) |

## consentements

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/consentements` | Mes consentements et leur historique |
| `POST` | `/consentements/parental/consulter` | Parent : voir la demande reçue par e-mail |
| `POST` | `/consentements/parental/decision` | Parent : accepter ou refuser |
| `POST` | `/consentements/parental/demande` | Envoyer ou renvoyer la demande d'accord à un parent |
| `POST` | `/consentements/rgpd` | Donner (ou redonner) mon consentement RGPD |
| `POST` | `/consentements/rgpd/retrait` | Retirer mon consentement RGPD |

## droits RGPD

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/droits-rgpd` | Mes demandes et leur échéance |
| `POST` | `/droits-rgpd` | Demander l'effacement, une rectification ou un autre droit |
| `POST` | `/droits-rgpd/acces` | Droit d'accès : télécharger toutes mes données |

## enseignant

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/enseignant/classes/{id_groupe}/eleves/{id_apprenant}` | Suivi d'un élève de ma classe |
| `GET` | `/enseignant/contenus` | Mes contenus de classe |
| `POST` | `/enseignant/contenus` | Créer un cours, un exercice ou un quiz pour mes classes |
| `GET` | `/enseignant/contenus/{id_ressource}` | Lire un contenu |
| `PUT` | `/enseignant/contenus/{id_ressource}` | Modifier |
| `DELETE` | `/enseignant/contenus/{id_ressource}` | Supprimer un contenu qui n'est donné à aucune classe |
| `PUT` | `/enseignant/contenus/{id_ressource}/ordre` | Réordonner le quiz |
| `POST` | `/enseignant/contenus/{id_ressource}/questions` | Ajouter une question (QCM ou numérique) au quiz |
| `PUT` | `/enseignant/contenus/{id_ressource}/questions/{id_question}` | Modifier une question |
| `DELETE` | `/enseignant/contenus/{id_ressource}/questions/{id_question}` | Supprimer une question |
| `GET` | `/enseignant/copies` | Copies reçues, à corriger d'abord |
| `GET` | `/enseignant/copies/{id_copie}` | Lire une copie |
| `PUT` | `/enseignant/copies/{id_copie}/correction` | Corriger une copie (note sur 20, commentaire, appréciation par critère) |
| `GET` | `/enseignant/copies/{id_copie}/pages/{id_page}` | Voir une page photographiée d'une copie reçue |

## entraînement

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/entrainement/suggestions` | Exercices et quiz adaptés à mon niveau et à mes résultats |

## gestion des abonnements

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/avoirs` | Mes avoirs |
| `GET` | `/avoirs/{id_avoir}` | Un avoir |
| `GET` | `/avoirs/{id_avoir}/pdf` | Avoir au format PDF |
| `POST` | `/souscriptions/{id_abonnement}/changement-offre` | Changer d'offre à la prochaine échéance |
| `POST` | `/souscriptions/{id_abonnement}/changement-offre/annulation` | Renoncer au changement d'offre |
| `PUT` | `/souscriptions/{id_abonnement}/moyen-paiement` | Carte utilisée pour les renouvellements |
| `POST` | `/souscriptions/{id_abonnement}/resiliation` | Résilier (accès maintenu jusqu'à l'échéance ; immédiat si suspendu) |
| `POST` | `/souscriptions/{id_abonnement}/resiliation/annulation` | Annuler la résiliation avant l'échéance |
| `POST` | `/souscriptions/{id_abonnement}/retractation` | Se rétracter : remboursement intégral et résiliation immédiate |

## groupes

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/groupes` | Mes groupes |
| `POST` | `/groupes` | Créer |
| `GET` | `/groupes/{id_groupe}` | Apprenants et affectations |
| `PUT` | `/groupes/{id_groupe}` | Renommer, changer de niveau |
| `DELETE` | `/groupes/{id_groupe}` | Supprimer |
| `POST` | `/groupes/{id_groupe}/affectations` | Affecter un quiz, un exercice publié ou un parcours (échéance facultative) |
| `PUT` | `/groupes/{id_groupe}/affectations/{id_affectation}` | Changer l'échéance et la consigne d'un travail |
| `DELETE` | `/groupes/{id_groupe}/affectations/{id_affectation}` | Retirer une affectation |
| `DELETE` | `/groupes/{id_groupe}/apprenants/{id_apprenant}` | Retirer un apprenant |
| `POST` | `/groupes/{id_groupe}/invitations` | Inviter des élèves par leur adresse (avec ou sans compte) |
| `DELETE` | `/groupes/{id_groupe}/invitations/{id_invitation}` | Annuler une invitation |
| `GET` | `/groupes/{id_groupe}/suivi` | Suivi de la classe par apprenant et par notion (C22) |

## invitations

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/invitations` | Classes qui m'invitent |
| `POST` | `/invitations/{id_invitation}/acceptation` | Rejoindre la classe |
| `POST` | `/invitations/{id_invitation}/refus` | Refuser |

## liens

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/liens` | Parents et tuteurs qui me suivent |
| `POST` | `/liens/parents/{id_lien}/confirmation` | Confirmer mon parent (15 ans ou plus) |
| `POST` | `/liens/parents/{id_lien}/refus` | Refuser |
| `POST` | `/liens/tuteurs/{id_rattachement}/acceptation` | Accepter un tuteur (15 ans ou plus) |
| `POST` | `/liens/tuteurs/{id_rattachement}/refus` | Refuser |

## orientations

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/orientations` | Conseils reçus |
| `POST` | `/orientations/{id_orientation}/lecture` | Marquer comme lu |

## paiements et factures

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/factures` | Historique des factures |
| `GET` | `/factures/{id_facture}` | Une facture |
| `GET` | `/factures/{id_facture}/pdf` | Facture au format PDF |
| `GET` | `/moyens-paiement` | Mes cartes |
| `POST` | `/moyens-paiement` | Enregistrer une carte par le jeton du prestataire |
| `POST` | `/moyens-paiement/{id_moyen_paiement}/desactivation` | Désactiver une carte (les renouvellements ne l'utilisent plus) |
| `POST` | `/souscriptions/{id_abonnement}/paiement` | Payer la période due (première période, régularisation ou reprise) |
| `GET` | `/souscriptions/{id_abonnement}/paiements` | Paiements d'un abonnement |

## parcours

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/parcours` | Mes parcours |
| `POST` | `/parcours` | Créer |
| `GET` | `/parcours/{id_parcours}` | Étapes (et, pour l'apprenant, l'état de chacune) |
| `PUT` | `/parcours/{id_parcours}` | Titre et description |
| `DELETE` | `/parcours/{id_parcours}` | Supprimer |
| `PUT` | `/parcours/{id_parcours}/etapes` | Remplacer les étapes, dans l'ordre (ressources publiées, une fois chacune) |

## parent

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/parent/enfants` | Mes enfants déclarés |
| `POST` | `/parent/enfants` | Déclarer un enfant (lien EN_ATTENTE jusqu'à sa vérification) |
| `DELETE` | `/parent/enfants/{id_enfant}` | Retirer un enfant de mon espace |
| `GET` | `/parent/enfants/{id_enfant}/progression` | Progression d'un enfant (lien vérifié, C19) |
| `GET` | `/parent/enfants/{id_enfant}/suivi` | Suivi complet d'un enfant (lien vérifié) : travail, notes, notions, conseils |
| `GET` | `/parent/enfants/{id_enfant}/tuteurs` | Tuteurs qui demandent à suivre l'enfant |
| `GET` | `/parent/tableau-de-bord` | Accueil du parent : l'essentiel de chaque enfant en un appel |
| `POST` | `/parent/tuteurs/{id_rattachement}/acceptation` | Accepter le tuteur d'un enfant de moins de 15 ans |
| `POST` | `/parent/tuteurs/{id_rattachement}/refus` | Refuser le tuteur d'un enfant |

## places de l'établissement

| Méthode | Route | Résumé |
|---|---|---|
| `POST` | `/etablissement/groupes` | Rattacher un groupe : une place pour chaque membre (refus entier si dépassement) |
| `DELETE` | `/etablissement/groupes/{id_groupe}` | Détacher un groupe : ses places sont libérées |
| `GET` | `/etablissement/places` | Places de l'abonnement |
| `POST` | `/etablissement/places` | Attribuer une place à un apprenant (409 : dépassement refusé) |
| `DELETE` | `/etablissement/places/{numero}` | Libérer une place |

## profil

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/profil` | État du compte et du profil (C66) |
| `PUT` | `/profil/apprenant` | Profil Apprenant |
| `PUT` | `/profil/concepteur` | Profil Concepteur (Sprint 7) |
| `PUT` | `/profil/enseignant` | Profil Enseignant |
| `PUT` | `/profil/etablissement` | Profil Administrateur d'établissement et établissement (Sprint 13) |
| `PUT` | `/profil/parent` | Profil Parent et enfants rattachés |
| `PUT` | `/profil/relecteur` | Profil Relecteur (Sprint 8) |

## progression

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/affectations` | Travail donné par mes groupes |
| `GET` | `/affectations/{id_affectation}` | Ouvrir un travail donné : cours, énoncé, ma copie et sa correction |
| `PUT` | `/affectations/{id_affectation}/copie` | Rendre ma copie, ou la modifier tant qu'elle n'est pas corrigée |
| `POST` | `/affectations/{id_affectation}/copie/pages` | Ajouter la photo d'une page à ma copie (JPEG, 900 Ko au plus) |
| `GET` | `/affectations/{id_affectation}/copie/pages/{id_page}` | Voir une page de ma copie |
| `DELETE` | `/affectations/{id_affectation}/copie/pages/{id_page}` | Retirer une page de ma copie |
| `GET` | `/progression` | Ma progression par notion |
| `GET` | `/progression/criteres` | Raisonnement, rédaction et calculs dans mes copies corrigées (DG-02) |
| `GET` | `/progression/erreurs` | Mes erreurs qui reviennent dans les quiz (DG-03) |

## quiz

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/quiz` | Quiz publiés |
| `GET` | `/quiz/tentatives` | Mes tentatives |
| `GET` | `/quiz/tentatives/{id_tentative}` | Question courante |
| `POST` | `/quiz/tentatives/{id_tentative}/auto-evaluation` | Auto-évaluer une réponse à texte libre (C61) |
| `GET` | `/quiz/tentatives/{id_tentative}/correction` | Correction détaillée (une fois la tentative terminée) |
| `POST` | `/quiz/tentatives/{id_tentative}/reponses` | Répondre à la question courante (question suivante en retour) |
| `GET` | `/quiz/tentatives/{id_tentative}/resultat` | Score de la tentative |
| `POST` | `/quiz/tentatives/{id_tentative}/terminer` | Terminer (questions sans réponse : 0 point) |
| `GET` | `/quiz/{id_ressource}/tentative-en-cours` | Reprendre la tentative en cours (réponses conservées) |
| `POST` | `/quiz/{id_ressource}/tentatives` | Démarrer une tentative (première question) |

## relecture

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/relecture/ressources` | Ressources à relire |
| `GET` | `/relecture/ressources/{id_ressource}` | Ressource à relire : source, PDF, relectures précédentes |
| `POST` | `/relecture/ressources/{id_ressource}/decision` | Valider, ou refuser avec un motif |
| `GET` | `/relecture/ressources/{id_ressource}/pdf` | PDF de la version soumise |

## référentiel et catalogue

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/referentiel` | Référentiel pédagogique |
| `GET` | `/ressources` | Catalogue : filtres et recherche plein texte |
| `GET` | `/ressources/{id_ressource}` | Consulter une ressource |

## sante

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/sante` | L'API repond |

## tuteur

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/tuteur/apprenants` | Mes apprenants et leur accord |
| `POST` | `/tuteur/apprenants` | Demander à suivre un élève (EN_ATTENTE jusqu'à son accord) |
| `DELETE` | `/tuteur/apprenants/{id_apprenant}` | Arrêter le suivi d'un élève |
| `GET` | `/tuteur/apprenants/{id_apprenant}/orientations` | Mes orientations pour cet apprenant |
| `POST` | `/tuteur/apprenants/{id_apprenant}/orientations` | Orienter l'apprenant (message, ressource publiée facultative) |
| `GET` | `/tuteur/apprenants/{id_apprenant}/suivi` | Suivi minimal : pourcentage par notion |

## équipe de l'établissement

| Méthode | Route | Résumé |
|---|---|---|
| `GET` | `/enseignant/etablissements` | Mes établissements et invitations |
| `DELETE` | `/enseignant/etablissements/{id_membre}` | Quitter l'équipe |
| `POST` | `/enseignant/etablissements/{id_membre}/acceptation` | Rejoindre l'équipe |
| `POST` | `/enseignant/etablissements/{id_membre}/refus` | Refuser |
| `POST` | `/etablissement/classes/{id_groupe}/affectations` | Donner un quiz ou un exercice du catalogue à une classe de l'équipe |
| `GET` | `/etablissement/equipe` | Enseignants, classes et indicateurs |
| `POST` | `/etablissement/equipe` | Inviter des enseignants par leur adresse (avec ou sans compte) |
| `DELETE` | `/etablissement/equipe/{id_membre}` | Retirer un enseignant ou annuler son invitation ; ses classes sont détachées |
| `GET` | `/etablissement/rapport` | Rapport d'activité sur une période |
| `GET` | `/etablissement/rapport/pdf` | Rapport d'activité au format PDF |
