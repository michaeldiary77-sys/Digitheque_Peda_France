"""Tuteur : suivi minimal et orientation (Sprint 12, T-S12-07, H12, ADR-21).

`/tuteur` (enseignant actif, 0019 : il peut être le tuteur d'un élève, même hors de ses
classes) : un apprenant n'est visible qu'une fois le rattachement accepté
(par lui à 15 ans ou plus, par son parent avant), et seulement tant que son compte est
actif et son consentement en vigueur. Strict nécessaire : pourcentage par notion.
`/orientations` (APPRENANT actif) : les conseils reçus, marqués lus.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependances import SessionBD, exiger_roles
from app.models import (
    Orientation,
    RattachementTuteurApprenant,
    Ressource,
    RoleUtilisateur,
    StatutRessource,
    Utilisateur,
)
from app.routers.famille import appliquer
from app.routers.groupes import http
from app.schemas.encadrement import (
    ApprenantSuivi,
    NotionMinimale,
    NouvelApprenantSuivi,
    NouvelleOrientation,
    OrientationVue,
    SuiviMinimal,
)
from app.services import groupes as groupes_service
from app.services import liens as service
from app.services.authentification import maintenant
from app.services.comptes import trouver_par_email
from app.services.conception import ErreurConception

routeur_tuteur = APIRouter(prefix="/tuteur", tags=["tuteur"])
routeur_orientations = APIRouter(prefix="/orientations", tags=["orientations"])

Tuteur = Annotated[
    Utilisateur, Depends(exiger_roles(RoleUtilisateur.ENSEIGNANT_FORMATEUR, actif=True))
]
Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT, actif=True))]


def apprenant_suivi(session: Session, tuteur: Utilisateur, id_apprenant: UUID) -> Utilisateur:
    """403 sans rattachement accepté, ou si l'apprenant ne partage plus ses données."""
    appliquer(session, service.rattachement_verifie, tuteur, id_apprenant)
    apprenant = session.get(Utilisateur, id_apprenant)
    if not groupes_service.donnees_visibles(session, apprenant):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Les données de cet apprenant ne sont pas disponibles.",
        )
    return apprenant


def vue_orientation(session: Session, orientation: Orientation) -> OrientationVue:
    tuteur = session.get(Utilisateur, orientation.id_tuteur)
    ressource = (
        session.get(Ressource, orientation.id_ressource) if orientation.id_ressource else None
    )
    return OrientationVue(
        id_orientation=orientation.id_orientation,
        tuteur=f"{tuteur.prenom} {tuteur.nom}",
        message=orientation.message,
        id_ressource=orientation.id_ressource,
        titre_ressource=ressource.titre if ressource else None,
        date_orientation=orientation.date_orientation,
        date_lecture=orientation.date_lecture,
    )


@routeur_tuteur.get(
    "/apprenants", response_model=list[ApprenantSuivi], summary="Mes apprenants et leur accord"
)
def mes_apprenants(moi: Tuteur, session: SessionBD) -> list[ApprenantSuivi]:
    lignes = session.execute(
        select(RattachementTuteurApprenant, Utilisateur)
        .join(Utilisateur, Utilisateur.id_utilisateur == RattachementTuteurApprenant.id_apprenant)
        .where(RattachementTuteurApprenant.id_tuteur == moi.id_utilisateur)
        .order_by(Utilisateur.nom, Utilisateur.prenom)
    ).all()
    return [
        ApprenantSuivi(
            id_rattachement=r.id_rattachement,
            id_apprenant=a.id_utilisateur,
            prenom=a.prenom,
            nom=a.nom,
            statut=r.statut,
        )
        for r, a in lignes
    ]


@routeur_tuteur.post(
    "/apprenants",
    response_model=list[ApprenantSuivi],
    status_code=status.HTTP_201_CREATED,
    summary="Demander à suivre un élève (EN_ATTENTE jusqu'à son accord)",
)
def demander(donnees: NouvelApprenantSuivi, moi: Tuteur, session: SessionBD):
    """L'accord est donné par l'élève à 15 ans ou plus, par son parent vérifié avant."""
    apprenant = trouver_par_email(session, donnees.email)
    if apprenant is None or apprenant.role is not RoleUtilisateur.APPRENANT:
        raise http(ErreurConception("Aucun apprenant inscrit avec cette adresse.", 404))
    appliquer(session, service.demander_rattachement, moi, apprenant)
    return mes_apprenants(moi, session)


@routeur_tuteur.delete(
    "/apprenants/{id_apprenant}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Arrêter le suivi d'un élève",
)
def arreter(id_apprenant: UUID, moi: Tuteur, session: SessionBD) -> Response:
    appliquer(session, service.arreter_rattachement, moi, id_apprenant)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routeur_tuteur.get(
    "/apprenants/{id_apprenant}/suivi",
    response_model=SuiviMinimal,
    summary="Suivi minimal : pourcentage par notion",
)
def suivi(id_apprenant: UUID, moi: Tuteur, session: SessionBD) -> SuiviMinimal:
    apprenant = apprenant_suivi(session, moi, id_apprenant)
    lignes = groupes_service.progression_par_notion(session, [id_apprenant])[id_apprenant]
    return SuiviMinimal(
        id_apprenant=id_apprenant,
        prenom=apprenant.prenom,
        notions=[
            NotionMinimale(code=n.code, notion=n.libelle, pourcentage=n.pourcentage) for n in lignes
        ],
    )


@routeur_tuteur.post(
    "/apprenants/{id_apprenant}/orientations",
    response_model=OrientationVue,
    status_code=status.HTTP_201_CREATED,
    summary="Orienter l'apprenant (message, ressource publiée facultative)",
)
def orienter(
    id_apprenant: UUID, donnees: NouvelleOrientation, moi: Tuteur, session: SessionBD
) -> OrientationVue:
    apprenant_suivi(session, moi, id_apprenant)
    if donnees.id_ressource is not None:
        ressource = session.get(Ressource, donnees.id_ressource)
        if ressource is None or ressource.statut is not StatutRessource.PUBLIE:
            raise http(ErreurConception("Ressource publiée introuvable.", 404))
    orientation = Orientation(
        id_tuteur=moi.id_utilisateur,
        id_apprenant=id_apprenant,
        message=donnees.message,
        id_ressource=donnees.id_ressource,
    )
    session.add(orientation)
    session.commit()
    session.refresh(orientation)
    return vue_orientation(session, orientation)


@routeur_tuteur.get(
    "/apprenants/{id_apprenant}/orientations",
    response_model=list[OrientationVue],
    summary="Mes orientations pour cet apprenant",
)
def mes_orientations(id_apprenant: UUID, moi: Tuteur, session: SessionBD) -> list[OrientationVue]:
    appliquer(session, service.rattachement_verifie, moi, id_apprenant)
    orientations = session.scalars(
        select(Orientation)
        .where(
            Orientation.id_tuteur == moi.id_utilisateur, Orientation.id_apprenant == id_apprenant
        )
        .order_by(Orientation.date_orientation.desc())
    )
    return [vue_orientation(session, o) for o in orientations]


# ---- apprenant


@routeur_orientations.get("", response_model=list[OrientationVue], summary="Conseils reçus")
def recues(moi: Apprenant, session: SessionBD) -> list[OrientationVue]:
    orientations = session.scalars(
        select(Orientation)
        .where(Orientation.id_apprenant == moi.id_utilisateur)
        .order_by(Orientation.date_orientation.desc())
    )
    return [vue_orientation(session, o) for o in orientations]


@routeur_orientations.post(
    "/{id_orientation}/lecture", response_model=OrientationVue, summary="Marquer comme lu"
)
def lire(id_orientation: UUID, moi: Apprenant, session: SessionBD) -> OrientationVue:
    orientation = session.get(Orientation, id_orientation)
    if orientation is None or orientation.id_apprenant != moi.id_utilisateur:
        raise http(ErreurConception("Orientation introuvable.", 404))
    if orientation.date_lecture is None:
        orientation.date_lecture = maintenant()
        session.commit()
    return vue_orientation(session, orientation)
