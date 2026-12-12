"""Profil par rôle (Sprint 2, C64, H26 v2) : une route par rôle à choix libre.

Sprint 7 : profil Concepteur ; Sprint 8 : profil Relecteur (rôles attribués par un
administrateur). Les profils des administrateurs se créent par script.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.dependances import Courrier, SessionBD, UtilisateurConnecte, exiger_roles
from app.models import (
    Etablissement,
    ProfilAdministrateurEtablissement,
    ProfilApprenant,
    ProfilConcepteur,
    ProfilEnseignantFormateur,
    ProfilParent,
    ProfilRelecteur,
    ProfilTuteur,
    RoleUtilisateur,
    StatutConsentementParental,
    Utilisateur,
)
from app.routers.consentements import preparer_demande_parentale
from app.schemas.comptes import (
    EtatCompte,
    ProfilAdministrateurEtablissementFormulaire,
    ProfilApprenantFormulaire,
    ProfilConcepteurFormulaire,
    ProfilEnseignantFormulaire,
    ProfilParentFormulaire,
    ProfilRelecteurFormulaire,
    ProfilTuteurFormulaire,
)
from app.services import liens
from app.services.comptes import (
    AGE_MAXIMUM,
    AGE_MINIMUM,
    calculer_age,
    consentement_parental_requis,
    etat_du_compte,
    statut_apres_profil,
    trouver_par_email,
)
from app.services.consentements import (
    courriel_au_parent,
    demande_parentale_courante,
    lien_en_cours,
)

routeur = APIRouter(prefix="/profil", tags=["profil"])

Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT))]
Parent = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.PARENT))]
Enseignant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.ENSEIGNANT_FORMATEUR))]
Tuteur = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.TUTEUR))]
Concepteur = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.CONCEPTEUR))]
Relecteur = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.RELECTEUR))]
AdminEtablissement = Annotated[
    Utilisateur, Depends(exiger_roles(RoleUtilisateur.ADMINISTRATEUR_ETABLISSEMENT))
]


def erreur_champ(message: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=message)


def apprenants_existants(
    session: Session, emails: list[str], moi: Utilisateur
) -> list[Utilisateur]:
    """Chaque adresse doit désigner un compte Apprenant existant, une seule fois (H26)."""
    if len(set(emails)) != len(emails):
        raise erreur_champ("Une même adresse est indiquée deux fois.")
    comptes = []
    for email in emails:
        compte = trouver_par_email(session, email)
        if compte is None or compte.role is not RoleUtilisateur.APPRENANT:
            raise erreur_champ(f"Aucun compte apprenant ne correspond à {email}.")
        if compte.id_utilisateur == moi.id_utilisateur:
            raise erreur_champ("Vous ne pouvez pas vous rattacher à vous-même.")
        comptes.append(compte)
    return comptes


def enregistrer(session: Session, utilisateur: Utilisateur, profil: object) -> EtatCompte:
    session.merge(profil)  # première saisie ou mise à jour du profil
    session.flush()
    utilisateur.statut_compte = statut_apres_profil(session, utilisateur)
    session.commit()
    session.refresh(utilisateur)
    return etat_du_compte(session, utilisateur)


@routeur.get("", response_model=EtatCompte, summary="État du compte et du profil (C66)")
def lire_etat(utilisateur: UtilisateurConnecte, session: SessionBD) -> EtatCompte:
    """Accessible même après un retrait du consentement RGPD, pour connaître l'étape."""
    return etat_du_compte(session, utilisateur)


@routeur.put("/apprenant", response_model=EtatCompte, summary="Profil Apprenant")
def completer_apprenant(
    donnees: ProfilApprenantFormulaire,
    utilisateur: Apprenant,
    session: SessionBD,
    courrier: Courrier,
) -> EtatCompte:
    """S4-4 : avant 15 ans, l'adresse d'un parent est demandée et le lien d'accord lui est
    envoyé ; le compte reste EN_ATTENTE_ACTIVATION jusqu'à sa réponse (C8, DS_03)."""
    if donnees.date_naissance > date.today():
        raise erreur_champ("La date de naissance ne peut pas être dans le futur.")
    if not AGE_MINIMUM <= calculer_age(donnees.date_naissance) <= AGE_MAXIMUM:
        raise erreur_champ(f"L'âge doit être compris entre {AGE_MINIMUM} et {AGE_MAXIMUM} ans.")

    jeton = None
    actuelle = demande_parentale_courante(session, utilisateur)
    deja_accorde = actuelle is not None and actuelle.statut is StatutConsentementParental.CONFIRME
    if consentement_parental_requis(donnees.date_naissance) and not deja_accorde:
        if donnees.email_parent is not None:
            if not lien_en_cours(actuelle, donnees.email_parent):  # pas de renvoi inutile
                jeton = preparer_demande_parentale(session, utilisateur, donnees.email_parent)
        elif not lien_en_cours(actuelle):
            raise erreur_champ(
                "Vous avez moins de 15 ans : indiquez l'adresse e-mail d'un parent ou "
                "responsable légal pour qu'il donne son accord."
            )

    utilisateur.date_naissance = donnees.date_naissance  # C64 : colonne réservée à l'apprenant
    etat = enregistrer(
        session,
        utilisateur,
        ProfilApprenant(
            id_utilisateur=utilisateur.id_utilisateur,
            niveau=donnees.niveau,
            etablissement_frequente=donnees.etablissement_frequente,
            objectif=donnees.objectif,
            notions_a_renforcer=donnees.notions_a_renforcer or None,
        ),
    )
    if jeton is not None:
        courrier.envoyer(courriel_au_parent(utilisateur, donnees.email_parent, jeton))
    return etat


@routeur.put("/parent", response_model=EtatCompte, summary="Profil Parent et enfants rattachés")
def completer_parent(
    donnees: ProfilParentFormulaire, utilisateur: Parent, session: SessionBD
) -> EtatCompte:
    """Sprint 12 (ADR-21) : chaque lien déclaré reste EN_ATTENTE jusqu'à sa vérification
    (accord parental donné depuis votre adresse, ou confirmation par l'enfant de 15 ans ou
    plus) ; les liens déjà vérifiés sont conservés."""
    enfants = apprenants_existants(session, [e.email for e in donnees.enfants], utilisateur)
    liens.declarer_enfants(
        session,
        utilisateur,
        [(e, saisie.lien_parente) for e, saisie in zip(enfants, donnees.enfants, strict=True)],
    )
    return enregistrer(
        session,
        utilisateur,
        ProfilParent(id_utilisateur=utilisateur.id_utilisateur, telephone=donnees.telephone),
    )


@routeur.put("/enseignant", response_model=EtatCompte, summary="Profil Enseignant / Formateur")
def completer_enseignant(
    donnees: ProfilEnseignantFormulaire, utilisateur: Enseignant, session: SessionBD
) -> EtatCompte:
    return enregistrer(
        session,
        utilisateur,
        ProfilEnseignantFormateur(
            id_utilisateur=utilisateur.id_utilisateur,
            statut_enseignant=donnees.statut_enseignant,
            niveaux_enseignes=list(dict.fromkeys(donnees.niveaux_enseignes)),
            etablissement_nom=donnees.etablissement_nom,
            type_etablissement=donnees.type_etablissement,
            ville=donnees.ville,
            pays=donnees.pays,
            annees_experience=donnees.annees_experience,
            usage_prevu=[u.value for u in donnees.usage_prevu] or None,
        ),
    )


@routeur.put("/tuteur", response_model=EtatCompte, summary="Profil Tuteur et apprenants rattachés")
def completer_tuteur(
    donnees: ProfilTuteurFormulaire, utilisateur: Tuteur, session: SessionBD
) -> EtatCompte:
    """Sprint 12 : chaque rattachement attend l'accord de l'apprenant (de son parent avant
    15 ans) avant de donner accès à son suivi."""
    apprenants = apprenants_existants(session, donnees.apprenants, utilisateur)
    liens.declarer_apprenants(session, utilisateur, apprenants)
    return enregistrer(
        session,
        utilisateur,
        ProfilTuteur(
            id_utilisateur=utilisateur.id_utilisateur,
            type_accompagnement=donnees.type_accompagnement,
            structure=donnees.structure,
            niveaux_accompagnes=list(dict.fromkeys(donnees.niveaux_accompagnes)),
            date_attestation_legitimite=datetime.now(UTC),
        ),
    )


@routeur.put("/concepteur", response_model=EtatCompte, summary="Profil Concepteur (Sprint 7)")
def completer_concepteur(
    donnees: ProfilConcepteurFormulaire, utilisateur: Concepteur, session: SessionBD
) -> EtatCompte:
    actuel = session.get(ProfilConcepteur, utilisateur.id_utilisateur)
    engagement = actuel.date_engagement_droits_auteur if actuel else datetime.now(UTC)
    return enregistrer(
        session,
        utilisateur,
        ProfilConcepteur(
            id_utilisateur=utilisateur.id_utilisateur,
            qualification=donnees.qualification,
            notions_maitrisees=list(dict.fromkeys(donnees.notions_maitrisees)),
            niveaux_vises=list(dict.fromkeys(donnees.niveaux_vises)),
            maitrise_latex=donnees.maitrise_latex,
            organisation_origine=donnees.organisation_origine,
            presentation=donnees.presentation,
            date_engagement_droits_auteur=engagement,
        ),
    )


@routeur.put("/relecteur", response_model=EtatCompte, summary="Profil Relecteur (Sprint 8)")
def completer_relecteur(
    donnees: ProfilRelecteurFormulaire, utilisateur: Relecteur, session: SessionBD
) -> EtatCompte:
    actuel = session.get(ProfilRelecteur, utilisateur.id_utilisateur)
    maintenant = datetime.now(UTC)
    return enregistrer(
        session,
        utilisateur,
        ProfilRelecteur(
            id_utilisateur=utilisateur.id_utilisateur,
            qualification=donnees.qualification,
            domaines_relecture=list(dict.fromkeys(donnees.domaines_relecture)),
            niveaux_relus=list(dict.fromkeys(donnees.niveaux_relus)),
            annees_experience=donnees.annees_experience,
            disponibilite_heures_semaine=donnees.disponibilite_heures_semaine,
            date_declaration_conflit_interets=maintenant,
            date_engagement_charte=actuel.date_engagement_charte if actuel else maintenant,
        ),
    )


@routeur.put(
    "/etablissement",
    response_model=EtatCompte,
    summary="Profil Administrateur d'établissement et établissement (Sprint 13)",
)
def completer_administrateur_etablissement(
    donnees: ProfilAdministrateurEtablissementFormulaire,
    utilisateur: AdminEtablissement,
    session: SessionBD,
) -> EtatCompte:
    """Crée l'établissement à la première saisie, puis le met à jour (titulaire possible
    d'un abonnement, ADR-22)."""
    actuel = session.get(ProfilAdministrateurEtablissement, utilisateur.id_utilisateur)
    etablissement = (
        session.get(Etablissement, actuel.id_etablissement) if actuel else Etablissement()
    )
    for champ, valeur in donnees.etablissement.model_dump().items():
        setattr(etablissement, champ, valeur)
    session.add(etablissement)
    session.flush()
    return enregistrer(
        session,
        utilisateur,
        ProfilAdministrateurEtablissement(
            id_utilisateur=utilisateur.id_utilisateur,
            id_etablissement=etablissement.id_etablissement,
            fonction=donnees.fonction,
            email_professionnel=donnees.email_professionnel,
            telephone=donnees.telephone,
            date_habilitation=actuel.date_habilitation if actuel else datetime.now(UTC),
        ),
    )
