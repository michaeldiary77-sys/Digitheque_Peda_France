// Fichier généré par `npm run api:contrat` : ne pas le modifier à la main.
//
// Les types de types.ts sont écrits à la main ; ce fichier vérifie, à la compilation, qu'ils
// suivent le contrat du backend (schema.d.ts, généré depuis docs/openapi.json) :
// - réponses et énumérations : ce que renvoie l'API doit entrer dans le type du front ;
// - formulaires envoyés (`*Formulaire`, `EnfantRattache`) : ce qu'envoie le front doit être
//   accepté par l'API.
// Un écart (champ renommé, supprimé, valeur d'énumération nouvelle) fait échouer `npm run typecheck`.
import type { components } from './schema'
import type * as T from './types'

type S = components['schemas']
type Conforme<A, B> = [A] extends [B] ? true : false
/**
 * FastAPI renvoie tous les champs d'une réponse, même ceux qui valent `null` par défaut ;
 * le schéma généré les marque pourtant facultatifs. On les rend donc présents.
 */
type Complet<T> = T extends (infer U)[] ? Complet<U>[] : T extends object ? { [K in keyof T]-?: Complet<T[K]> } : T
type Verifier<V extends true> = V

export type Verifie_EtapeSuivante = Verifier<Conforme<Complet<S['EtapeSuivante']>, T.EtapeSuivante>>
export type Verifie_StatutConsentementParental = Verifier<Conforme<Complet<S['StatutConsentementParental']>, T.StatutConsentementParental>>
export type Verifie_CodeEmailEnvoye = Verifier<Conforme<Complet<S['CodeEmailEnvoye']>, T.CodeEmailEnvoye>>
export type Verifie_EmailVerifie = Verifier<Conforme<Complet<S['EmailVerifie']>, T.EmailVerifie>>
export type Verifie_EtatCompte = Verifier<Conforme<Complet<S['EtatCompte']>, T.EtatCompte>>
export type Verifie_CodeLibelle = Verifier<Conforme<Complet<S['CodeLibelle']>, T.CodeLibelle>>
export type Verifie_NiveauVue = Verifier<Conforme<Complet<S['NiveauVue']>, T.NiveauVue>>
export type Verifie_CycleVue = Verifier<Conforme<Complet<S['CycleVue']>, T.CycleVue>>
export type Verifie_NotionVue = Verifier<Conforme<Complet<S['NotionVue']>, T.NotionVue>>
export type Verifie_TypeRaisonnementVue = Verifier<Conforme<Complet<S['TypeRaisonnementVue']>, T.TypeRaisonnementVue>>
export type Verifie_Referentiel = Verifier<Conforme<Complet<S['Referentiel']>, T.Referentiel>>
export type Verifie_TypeRessource = Verifier<Conforme<Complet<S['TypeRessource']>, T.TypeRessource>>
export type Verifie_NiveauAcces = Verifier<Conforme<Complet<S['NiveauAcces']>, T.NiveauAcces>>
export type Verifie_Mention = Verifier<Conforme<Complet<S['Mention']>, T.Mention>>
export type Verifie_RessourceResume = Verifier<Conforme<Complet<S['RessourceResume']>, T.RessourceResume>>
export type Verifie_PageRessources = Verifier<Conforme<Complet<S['PageRessources']>, T.PageRessources>>
export type Verifie_DetailLivre = Verifier<Conforme<Complet<S['DetailLivre']>, T.DetailLivre>>
export type Verifie_DetailFicheMethode = Verifier<Conforme<Complet<S['DetailFicheMethode']>, T.DetailFicheMethode>>
export type Verifie_DetailQuiz = Verifier<Conforme<Complet<S['DetailQuiz']>, T.DetailQuiz>>
export type Verifie_DetailExercice = Verifier<Conforme<Complet<S['DetailExercice']>, T.DetailExercice>>
export type Verifie_RessourceDetail = Verifier<Conforme<Complet<S['RessourceDetail']>, T.RessourceDetail>>
export type Verifie_ModeQuiz = Verifier<Conforme<Complet<S['ModeQuiz']>, T.ModeQuiz>>
export type Verifie_StatutTentative = Verifier<Conforme<Complet<S['StatutTentative']>, T.StatutTentative>>
export type Verifie_TypeQuestion = Verifier<Conforme<Complet<S['TypeQuestion']>, T.TypeQuestion>>
export type Verifie_QuizDisponible = Verifier<Conforme<Complet<S['QuizDisponible']>, T.QuizDisponible>>
export type Verifie_QuestionPosee = Verifier<Conforme<Complet<S['QuestionPosee']>, T.QuestionPosee>>
export type Verifie_Retour = Verifier<Conforme<Complet<S['Retour']>, T.Retour>>
export type Verifie_TentativeEtat = Verifier<Conforme<Complet<S['TentativeEtat']>, T.TentativeEtat>>
export type Verifie_ResultatQuestion = Verifier<Conforme<Complet<S['ResultatQuestion']>, T.ResultatQuestion>>
export type Verifie_Resultat = Verifier<Conforme<Complet<S['Resultat']>, T.Resultat>>
export type Verifie_CorrectionQuestion = Verifier<Conforme<Complet<S['CorrectionQuestion']>, T.CorrectionQuestion>>
export type Verifie_CorrectionDetaillee = Verifier<Conforme<Complet<S['CorrectionDetaillee']>, T.CorrectionDetaillee>>
export type Verifie_TentativeResume = Verifier<Conforme<Complet<S['TentativeResume']>, T.TentativeResume>>
export type Verifie_MotifSignalement = Verifier<Conforme<Complet<S['MotifSignalement']>, T.MotifSignalement>>
export type Verifie_StatutAssistant = Verifier<Conforme<Complet<S['StatutAssistant']>, T.StatutAssistant>>
export type Verifie_ReponseAssistant = Verifier<Conforme<Complet<S['ReponseAssistant']>, T.ReponseAssistant>>
export type Verifie_NotionProgression = Verifier<Conforme<Complet<S['NotionProgression']>, T.NotionProgression>>
export type Verifie_StatutAffectation = Verifier<Conforme<Complet<S['StatutAffectation']>, T.StatutAffectation>>
export type Verifie_EtatAffectation = Verifier<Conforme<Complet<S['EtatAffectation']>, T.EtatAffectation>>
export type Verifie_MonAffectation = Verifier<Conforme<Complet<S['MonAffectation']>, T.MonAffectation>>
export type Verifie_GroupeResume = Verifier<Conforme<Complet<S['GroupeResume']>, T.GroupeResume>>
export type Verifie_MembreVue = Verifier<Conforme<Complet<S['MembreVue']>, T.MembreVue>>
export type Verifie_AffectationVue = Verifier<Conforme<Complet<S['AffectationVue']>, T.AffectationVue>>
export type Verifie_InvitationVue = Verifier<Conforme<Complet<S['InvitationVue']>, T.InvitationVue>>
export type Verifie_GroupeDetail = Verifier<Conforme<Complet<S['GroupeDetail']>, T.GroupeDetail>>
export type Verifie_NotionGroupe = Verifier<Conforme<Complet<S['NotionGroupe']>, T.NotionGroupe>>
export type Verifie_SuiviApprenant = Verifier<Conforme<Complet<S['SuiviApprenant']>, T.SuiviApprenant>>
export type Verifie_SemaineSuivi = Verifier<Conforme<Complet<S['SemaineSuivi']>, T.SemaineSuivi>>
export type Verifie_SuiviGroupe = Verifier<Conforme<Complet<S['SuiviGroupe']>, T.SuiviGroupe>>
export type Verifie_TravailSuivi = Verifier<Conforme<Complet<S['TravailSuivi']>, T.TravailSuivi>>
export type Verifie_ResultatQuiz = Verifier<Conforme<Complet<S['ResultatQuiz']>, T.ResultatQuiz>>
export type Verifie_SuiviEleve = Verifier<Conforme<Complet<S['SuiviEleve']>, T.SuiviEleve>>
export type Verifie_Raison = Verifier<Conforme<Complet<S['Raison']>, T.Raison>>
export type Verifie_SuggestionVue = Verifier<Conforme<Complet<S['SuggestionVue']>, T.SuggestionVue>>
export type Verifie_SuiviEnfant = Verifier<Conforme<Complet<S['SuiviEnfant']>, T.SuiviEnfant>>
export type Verifie_EnfantTableau = Verifier<Conforme<Complet<S['EnfantTableau']>, T.EnfantTableau>>
export type Verifie_ResultatInvitation = Verifier<Conforme<Complet<S['ResultatInvitation']>, T.ResultatInvitation>>
export type Verifie_InvitationResultat = Verifier<Conforme<Complet<S['InvitationResultat']>, T.InvitationResultat>>
export type Verifie_InvitationsEnvoyees = Verifier<Conforme<Complet<S['InvitationsEnvoyees']>, T.InvitationsEnvoyees>>
export type Verifie_InvitationRecue = Verifier<Conforme<Complet<S['InvitationRecue']>, T.InvitationRecue>>
export type Verifie_TypeContenu = Verifier<Conforme<Complet<S['TypeContenu']>, T.TypeContenu>>
export type Verifie_ContenuResume = Verifier<Conforme<Complet<S['ContenuResume']>, T.ContenuResume>>
export type Verifie_ContenuDetail = Verifier<Conforme<Complet<S['ContenuDetail']>, T.ContenuDetail>>
export type Verifie_CopieVue = Verifier<Conforme<Complet<S['CopieVue']>, T.CopieVue>>
export type Verifie_TravailVue = Verifier<Conforme<Complet<S['TravailVue']>, T.TravailVue>>
export type Verifie_CopieRecue = Verifier<Conforme<Complet<S['CopieRecue']>, T.CopieRecue>>
export type Verifie_CopieDetail = Verifier<Conforme<Complet<S['CopieDetail']>, T.CopieDetail>>
export type Verifie_EtapeVue = Verifier<Conforme<Complet<S['EtapeVue']>, T.EtapeVue>>
export type Verifie_ParcoursResume = Verifier<Conforme<Complet<S['ParcoursResume']>, T.ParcoursResume>>
export type Verifie_ParcoursDetail = Verifier<Conforme<Complet<S['ParcoursDetail']>, T.ParcoursDetail>>
export type Verifie_StatutLien = Verifier<Conforme<Complet<S['StatutLien']>, T.StatutLien>>
export type Verifie_MoyenVerificationLien = Verifier<Conforme<Complet<S['MoyenVerificationLien']>, T.MoyenVerificationLien>>
export type Verifie_LienParente = Verifier<Conforme<Complet<S['LienParente']>, T.LienParente>>
export type Verifie_EnfantVue = Verifier<Conforme<Complet<S['EnfantVue']>, T.EnfantVue>>
export type Verifie_ProgressionEnfant = Verifier<Conforme<Complet<S['ProgressionEnfant']>, T.ProgressionEnfant>>
export type Verifie_LienVue = Verifier<Conforme<Complet<S['LienVue']>, T.LienVue>>
export type Verifie_MesLiens = Verifier<Conforme<Complet<S['MesLiens']>, T.MesLiens>>
export type Verifie_ApprenantSuivi = Verifier<Conforme<Complet<S['ApprenantSuivi']>, T.ApprenantSuivi>>
export type Verifie_NotionMinimale = Verifier<Conforme<Complet<S['NotionMinimale']>, T.NotionMinimale>>
export type Verifie_SuiviMinimal = Verifier<Conforme<Complet<S['SuiviMinimal']>, T.SuiviMinimal>>
export type Verifie_OrientationVue = Verifier<Conforme<Complet<S['OrientationVue']>, T.OrientationVue>>
export type Verifie_StatutRessource = Verifier<Conforme<Complet<S['StatutRessource']>, T.StatutRessource>>
export type Verifie_StatutCompilation = Verifier<Conforme<Complet<S['StatutCompilation']>, T.StatutCompilation>>
export type Verifie_DecisionRelecture = Verifier<Conforme<Complet<S['DecisionRelecture']>, T.DecisionRelecture>>
export type Verifie_NatureDroits = Verifier<Conforme<Complet<S['NatureDroits']>, T.NatureDroits>>
export type Verifie_TypeConception = Verifier<Conforme<Complet<S['TypeConception']>, T.TypeConception>>
export type Verifie_MaitriseLatex = Verifier<Conforme<Complet<S['MaitriseLatex']>, T.MaitriseLatex>>
export type Verifie_RelectureVue = Verifier<Conforme<Complet<S['RelectureVue']>, T.RelectureVue>>
export type Verifie_CompilationVue = Verifier<Conforme<Complet<S['CompilationVue']>, T.CompilationVue>>
export type Verifie_VersionResume = Verifier<Conforme<Complet<S['VersionResume']>, T.VersionResume>>
export type Verifie_VersionDetail = Verifier<Conforme<Complet<S['VersionDetail']>, T.VersionDetail>>
export type Verifie_BrouillonResume = Verifier<Conforme<Complet<S['BrouillonResume']>, T.BrouillonResume>>
export type Verifie_BrouillonDetail = Verifier<Conforme<Complet<S['BrouillonDetail']>, T.BrouillonDetail>>
export type Verifie_QuestionConception = Verifier<Conforme<Complet<S['QuestionConception']>, T.QuestionConception>>
export type Verifie_QuizConception = Verifier<Conforme<Complet<S['QuizConception']>, T.QuizConception>>
export type Verifie_RessourceARelire = Verifier<Conforme<Complet<S['RessourceARelire']>, T.RessourceARelire>>
export type Verifie_RessourceARelireDetail = Verifier<Conforme<Complet<S['RessourceARelireDetail']>, T.RessourceARelireDetail>>
export type Verifie_DecisionVue = Verifier<Conforme<Complet<S['DecisionVue']>, T.DecisionVue>>
export type Verifie_DroitsVue = Verifier<Conforme<Complet<S['DroitsVue']>, T.DroitsVue>>
export type Verifie_RessourceAdmin = Verifier<Conforme<Complet<S['RessourceAdmin']>, T.RessourceAdmin>>
export type Verifie_CompteVue = Verifier<Conforme<Complet<S['CompteVue']>, T.CompteVue>>
export type Verifie_PageComptes = Verifier<Conforme<Complet<S['PageComptes']>, T.PageComptes>>
export type Verifie_PageJournal = Verifier<Conforme<Complet<S['PageJournal']>, T.PageJournal>>
export type Verifie_StatutDemandeRGPD = Verifier<Conforme<Complet<S['StatutDemandeRGPD']>, T.StatutDemandeRGPD>>
export type Verifie_TypeDroit = Verifier<Conforme<Complet<S['TypeDroit']>, T.TypeDroit>>
export type Verifie_DemandeDroitVue = Verifier<Conforme<Complet<S['DemandeDroitVue']>, T.DemandeDroitVue>>
export type Verifie_DemandeDroitAdmin = Verifier<Conforme<Complet<S['DemandeDroitAdmin']>, T.DemandeDroitAdmin>>
export type Verifie_DecisionRGPD = Verifier<Conforme<Complet<S['DecisionRGPD']>, T.DecisionRGPD>>
export type Verifie_DemandeParentaleEtat = Verifier<Conforme<Complet<S['DemandeParentaleEtat']>, T.DemandeParentaleEtat>>
export type Verifie_EtatConsentements = Verifier<Conforme<Complet<S['EtatConsentements']>, T.EtatConsentements>>
export type Verifie_DemandeVueParParent = Verifier<Conforme<Complet<S['DemandeVueParParent']>, T.DemandeVueParParent>>
export type Verifie_Periodicite = Verifier<Conforme<Complet<S['Periodicite']>, T.Periodicite>>
export type Verifie_TypeTitulaire = Verifier<Conforme<Complet<S['TypeTitulaire']>, T.TypeTitulaire>>
export type Verifie_StatutAbonnement = Verifier<Conforme<Complet<S['StatutAbonnement']>, T.StatutAbonnement>>
export type Verifie_StatutPaiement = Verifier<Conforme<Complet<S['StatutPaiement']>, T.StatutPaiement>>
export type Verifie_StatutRemboursement = Verifier<Conforme<Complet<S['StatutRemboursement']>, T.StatutRemboursement>>
export type Verifie_MotifRemboursement = Verifier<Conforme<Complet<S['MotifRemboursement']>, T.MotifRemboursement>>
export type Verifie_StatutLitige = Verifier<Conforme<Complet<S['StatutLitige']>, T.StatutLitige>>
export type Verifie_TypeMoyenPaiement = Verifier<Conforme<Complet<S['TypeMoyenPaiement']>, T.TypeMoyenPaiement>>
export type Verifie_OffrePublique = Verifier<Conforme<Complet<S['OffrePublique']>, T.OffrePublique>>
export type Verifie_OffreAdministration = Verifier<Conforme<Complet<S['OffreAdministration']>, T.OffreAdministration>>
export type Verifie_AbonnementVue = Verifier<Conforme<Complet<S['AbonnementVue']>, T.AbonnementVue>>
export type Verifie_PlaceVue = Verifier<Conforme<Complet<S['PlaceVue']>, T.PlaceVue>>
export type Verifie_PlacesVue = Verifier<Conforme<Complet<S['PlacesVue']>, T.PlacesVue>>
export type Verifie_BilanPlaces = Verifier<Conforme<Complet<S['BilanPlaces']>, T.BilanPlaces>>
export type Verifie_TableauDeBord = Verifier<Conforme<Complet<S['TableauDeBord']>, T.TableauDeBord>>
export type Verifie_CGVVue = Verifier<Conforme<Complet<S['CGVVue']>, T.CGVVue>>
export type Verifie_CGVResume = Verifier<Conforme<Complet<S['CGVResume']>, T.CGVResume>>
export type Verifie_MoyenPaiementVue = Verifier<Conforme<Complet<S['MoyenPaiementVue']>, T.MoyenPaiementVue>>
export type Verifie_PaiementVue = Verifier<Conforme<Complet<S['PaiementVue']>, T.PaiementVue>>
export type Verifie_FactureVue = Verifier<Conforme<Complet<S['FactureVue']>, T.FactureVue>>
export type Verifie_AvoirVue = Verifier<Conforme<Complet<S['AvoirVue']>, T.AvoirVue>>
export type Verifie_RemboursementVue = Verifier<Conforme<Complet<S['RemboursementVue']>, T.RemboursementVue>>
export type Verifie_LitigeVue = Verifier<Conforme<Complet<S['LitigeVue']>, T.LitigeVue>>
export type Verifie_ObjectifApprentissage = Verifier<Conforme<Complet<S['ObjectifApprentissage']>, T.ObjectifApprentissage>>
export type Verifie_StatutEnseignant = Verifier<Conforme<Complet<S['StatutEnseignant']>, T.StatutEnseignant>>
export type Verifie_UsagePrevu = Verifier<Conforme<Complet<S['UsagePrevu']>, T.UsagePrevu>>
export type Verifie_TypeEtablissement = Verifier<Conforme<Complet<S['TypeEtablissement']>, T.TypeEtablissement>>
export type Verifie_QualificationRelecteur = Verifier<Conforme<Complet<S['QualificationRelecteur']>, T.QualificationRelecteur>>
export type Verifie_FonctionEtablissement = Verifier<Conforme<Complet<S['FonctionEtablissement']>, T.FonctionEtablissement>>
export type Verifie_ProfilApprenantFormulaire = Verifier<Conforme<T.ProfilApprenantFormulaire, S['ProfilApprenantFormulaire']>>
export type Verifie_EnfantRattache = Verifier<Conforme<T.EnfantRattache, S['EnfantRattache']>>
export type Verifie_ProfilParentFormulaire = Verifier<Conforme<T.ProfilParentFormulaire, S['ProfilParentFormulaire']>>
export type Verifie_ProfilEnseignantFormulaire = Verifier<Conforme<T.ProfilEnseignantFormulaire, S['ProfilEnseignantFormulaire']>>
export type Verifie_ProfilConcepteurFormulaire = Verifier<Conforme<T.ProfilConcepteurFormulaire, S['ProfilConcepteurFormulaire']>>
export type Verifie_ProfilRelecteurFormulaire = Verifier<Conforme<T.ProfilRelecteurFormulaire, S['ProfilRelecteurFormulaire']>>
export type Verifie_EtablissementFormulaire = Verifier<Conforme<T.EtablissementFormulaire, S['EtablissementFormulaire']>>
export type Verifie_ProfilAdministrateurEtablissementFormulaire = Verifier<Conforme<T.ProfilAdministrateurEtablissementFormulaire, S['ProfilAdministrateurEtablissementFormulaire']>>
