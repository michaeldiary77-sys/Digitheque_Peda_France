"""Parcours ordonnés (Sprint 12, C27, C28, ADR-21).

L'enseignant (compte actif) construit ses parcours et les affecte à un groupe
(`POST /groupes/{id}/affectations` avec `id_parcours`). L'apprenant voit un parcours qui
lui est affecté, avec l'état de chaque étape.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependances import SessionBD, exiger_roles
from app.models import Parcours, RoleUtilisateur, Utilisateur
from app.routers.groupes import http
from app.schemas.encadrement import (
    Elements,
    EtapeVue,
    NouveauParcours,
    ParcoursDetail,
    ParcoursResume,
    SaisieParcours,
)
from app.services import parcours as service
from app.services.conception import ErreurConception

routeur = APIRouter(prefix="/parcours", tags=["parcours"])

Enseignant = Annotated[
    Utilisateur, Depends(exiger_roles(RoleUtilisateur.ENSEIGNANT_FORMATEUR, actif=True))
]
Lecteur = Annotated[
    Utilisateur,
    Depends(
        exiger_roles(RoleUtilisateur.ENSEIGNANT_FORMATEUR, RoleUtilisateur.APPRENANT, actif=True)
    ),
]


def resume(session: Session, parcours: Parcours) -> ParcoursResume:
    return ParcoursResume(
        id_parcours=parcours.id_parcours,
        titre=parcours.titre,
        description=parcours.description,
        date_creation=parcours.date_creation,
        nombre_etapes=service.nombre_elements(session, parcours),
    )


def detail(session: Session, parcours: Parcours) -> ParcoursDetail:
    return ParcoursDetail(
        **resume(session, parcours).model_dump(),
        etapes=[
            EtapeVue(
                ordre=element.ordre,
                id_ressource=ressource.id_ressource,
                titre=ressource.titre,
                type_ressource=ressource.type_ressource,
            )
            for element, ressource in service.elements(session, parcours)
        ],
    )


def mon_parcours(session: Session, id_parcours: UUID, moi: Utilisateur) -> Parcours:
    try:
        return service.mon_parcours(session, id_parcours, moi)
    except ErreurConception as erreur:
        raise http(erreur) from None


@routeur.post(
    "", response_model=ParcoursDetail, status_code=status.HTTP_201_CREATED, summary="Créer"
)
def creer(donnees: NouveauParcours, moi: Enseignant, session: SessionBD) -> ParcoursDetail:
    try:
        service.titre_libre(session, moi, donnees.titre)
        parcours = Parcours(
            id_auteur=moi.id_utilisateur, titre=donnees.titre, description=donnees.description
        )
        session.add(parcours)
        session.flush()
        service.remplacer_elements(session, parcours, donnees.ressources)
    except ErreurConception as erreur:
        session.rollback()
        raise http(erreur) from None
    session.commit()
    session.refresh(parcours)
    return detail(session, parcours)


@routeur.get("", response_model=list[ParcoursResume], summary="Mes parcours")
def lister(moi: Enseignant, session: SessionBD) -> list[ParcoursResume]:
    parcours = session.scalars(
        select(Parcours).where(Parcours.id_auteur == moi.id_utilisateur).order_by(Parcours.titre)
    )
    return [resume(session, p) for p in parcours]


@routeur.get(
    "/{id_parcours}",
    response_model=ParcoursDetail,
    summary="Étapes (et, pour l'apprenant, l'état de chacune)",
)
def lire(id_parcours: UUID, moi: Lecteur, session: SessionBD) -> ParcoursDetail:
    """Enseignant : ses parcours seulement. Apprenant : un parcours affecté à l'un de ses
    groupes (403 sinon)."""
    if moi.role is RoleUtilisateur.ENSEIGNANT_FORMATEUR:
        return detail(session, mon_parcours(session, id_parcours, moi))
    parcours = session.get(Parcours, id_parcours)
    if parcours is None:
        raise http(ErreurConception("Parcours introuvable.", 404))
    try:
        etapes, courante = service.avancement(session, parcours, moi)
    except ErreurConception as erreur:
        raise http(erreur) from None
    return ParcoursDetail(
        **resume(session, parcours).model_dump(),
        etapes=[
            EtapeVue(
                ordre=e.ordre,
                id_ressource=e.ressource.id_ressource,
                titre=e.ressource.titre,
                type_ressource=e.ressource.type_ressource,
                statut=e.statut,
            )
            for e in etapes
        ],
        etape_courante=courante,
    )


@routeur.put("/{id_parcours}", response_model=ParcoursDetail, summary="Titre et description")
def modifier(
    id_parcours: UUID, donnees: SaisieParcours, moi: Enseignant, session: SessionBD
) -> ParcoursDetail:
    parcours = mon_parcours(session, id_parcours, moi)
    try:
        service.titre_libre(session, moi, donnees.titre, sauf=parcours.id_parcours)
    except ErreurConception as erreur:
        raise http(erreur) from None
    parcours.titre = donnees.titre
    parcours.description = donnees.description
    session.commit()
    return detail(session, parcours)


@routeur.put(
    "/{id_parcours}/etapes",
    response_model=ParcoursDetail,
    summary="Remplacer les étapes, dans l'ordre (ressources publiées, une fois chacune)",
)
def ordonner(
    id_parcours: UUID, donnees: Elements, moi: Enseignant, session: SessionBD
) -> ParcoursDetail:
    parcours = mon_parcours(session, id_parcours, moi)
    try:
        service.remplacer_elements(session, parcours, donnees.ressources)
    except ErreurConception as erreur:
        session.rollback()
        raise http(erreur) from None
    session.commit()
    return detail(session, parcours)


@routeur.delete("/{id_parcours}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer")
def supprimer(id_parcours: UUID, moi: Enseignant, session: SessionBD) -> Response:
    """Supprime aussi ses affectations aux groupes."""
    session.delete(mon_parcours(session, id_parcours, moi))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
