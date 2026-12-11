"""Profil par rôle (Sprint 2, C64, H26 v2) : une route par rôle à choix libre.

Les profils des 4 rôles attribués (concepteur, relecteur, administrateurs) seront
complétés avec la gestion des comptes (Sprint 5) ; leurs tables existent déjà.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.dependances import SessionBD, UtilisateurCourant, exiger_roles
from app.models import (
    LienParentEnfant,
    ProfilApprenant,
    ProfilEnseignantFormateur,
    ProfilParent,
    ProfilTuteur,
    RattachementTuteurApprenant,
    RoleUtilisateur,
    Utilisateur,
)
from app.schemas.comptes import (
    EtatCompte,
    ProfilApprenantFormulaire,
    ProfilEnseignantFormulaire,
    ProfilParentFormulaire,
    ProfilTuteurFormulaire,
)
from app.services.comptes import (
    AGE_MAXIMUM,
    AGE_MINIMUM,
    calculer_age,
    etat_du_compte,
    statut_apres_profil,
    trouver_par_email,
)

routeur = APIRouter(prefix="/profil", tags=["profil"])

Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT))]
Parent = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.PARENT))]
Enseignant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.ENSEIGNANT_FORMATEUR))]
Tuteur = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.TUTEUR))]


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
    utilisateur.statut_compte = statut_apres_profil(utilisateur)
    session.commit()
    session.refresh(utilisateur)
    return etat_du_compte(session, utilisateur)


@routeur.get("", response_model=EtatCompte, summary="État du compte et du profil (C66)")
def lire_etat(utilisateur: UtilisateurCourant, session: SessionBD) -> EtatCompte:
    return etat_du_compte(session, utilisateur)


@routeur.put("/apprenant", response_model=EtatCompte, summary="Profil Apprenant")
def completer_apprenant(
    donnees: ProfilApprenantFormulaire, utilisateur: Apprenant, session: SessionBD
) -> EtatCompte:
    if donnees.date_naissance > date.today():
        raise erreur_champ("La date de naissance ne peut pas être dans le futur.")
    if not AGE_MINIMUM <= calculer_age(donnees.date_naissance) <= AGE_MAXIMUM:
        raise erreur_champ(f"L'âge doit être compris entre {AGE_MINIMUM} et {AGE_MAXIMUM} ans.")

    utilisateur.date_naissance = donnees.date_naissance  # C64 : colonne réservée à l'apprenant
    return enregistrer(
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


@routeur.put("/parent", response_model=EtatCompte, summary="Profil Parent et enfants rattachés")
def completer_parent(
    donnees: ProfilParentFormulaire, utilisateur: Parent, session: SessionBD
) -> EtatCompte:
    enfants = apprenants_existants(session, [e.email for e in donnees.enfants], utilisateur)
    maintenant = datetime.now(UTC)

    session.execute(
        delete(LienParentEnfant).where(LienParentEnfant.id_parent == utilisateur.id_utilisateur)
    )
    session.add_all(
        LienParentEnfant(
            id_parent=utilisateur.id_utilisateur,
            id_enfant=enfant.id_utilisateur,
            lien_parente=saisie.lien_parente,
            date_attestation_autorite=maintenant,
        )
        for enfant, saisie in zip(enfants, donnees.enfants, strict=True)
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
    apprenants = apprenants_existants(session, donnees.apprenants, utilisateur)

    session.execute(
        delete(RattachementTuteurApprenant).where(
            RattachementTuteurApprenant.id_tuteur == utilisateur.id_utilisateur
        )
    )
    session.add_all(
        RattachementTuteurApprenant(
            id_tuteur=utilisateur.id_utilisateur, id_apprenant=apprenant.id_utilisateur
        )
        for apprenant in apprenants
    )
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
