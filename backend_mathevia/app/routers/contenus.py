"""Administration des contenus : droits d'auteur et publication (Sprint 8, T-S8-07, T-S8-08).

Réservé aux administrateurs du périmètre `CONTENUS_INDEXATION` (ADR-14). Chaque action est
tracée au journal d'audit (type CONTENU).
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependances import Courrier, SessionBD, exiger_perimetre
from app.models import (
    DroitsAuteur,
    PerimetreAdministration,
    Ressource,
    StatutRessource,
    Utilisateur,
)
from app.routers.conception import http
from app.schemas.relecture import DroitsVue, RessourceAdmin, SaisieDroits
from app.services import relecture as service
from app.services.conception import ErreurConception

routeur = APIRouter(prefix="/admin/ressources", tags=["administration des contenus"])

AdminContenus = Annotated[
    Utilisateur, Depends(exiger_perimetre(PerimetreAdministration.CONTENUS_INDEXATION))
]


def vue(session: Session, ressource: Ressource) -> RessourceAdmin:
    droits = session.get(DroitsAuteur, ressource.id_ressource)
    return RessourceAdmin(
        id_ressource=ressource.id_ressource,
        type_ressource=ressource.type_ressource,
        titre=ressource.titre,
        statut=ressource.statut,
        acces=ressource.acces,
        licence=ressource.licence,
        indexable=ressource.indexable,
        date_publication=ressource.date_publication,
        droits=droits and DroitsVue.model_validate(droits),
    )


def trouver(session: Session, id_ressource: UUID) -> Ressource:
    ressource = session.get(Ressource, id_ressource)
    if ressource is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ressource introuvable.")
    return ressource


@routeur.get("", response_model=list[RessourceAdmin], summary="Ressources par statut")
def lister(
    _admin: AdminContenus,
    session: SessionBD,
    statut: Annotated[StatutRessource, Query()] = StatutRessource.VALIDE,
) -> list[RessourceAdmin]:
    ressources = session.scalars(
        select(Ressource).where(Ressource.statut == statut).order_by(Ressource.date_creation)
    )
    return [vue(session, r) for r in ressources]


@routeur.put(
    "/{id_ressource}/droits-auteur",
    response_model=RessourceAdmin,
    summary="Renseigner les droits d'auteur (tracé)",
)
def renseigner_droits(
    id_ressource: UUID, donnees: SaisieDroits, admin: AdminContenus, session: SessionBD
) -> RessourceAdmin:
    ressource = trouver(session, id_ressource)
    service.enregistrer_droits(
        session,
        ressource,
        admin,
        donnees.nature,
        donnees.titulaire.strip(),
        donnees.licence.strip(),
        donnees.justificatif,
    )
    session.commit()
    return vue(session, ressource)


@routeur.post(
    "/{id_ressource}/publication",
    response_model=RessourceAdmin,
    summary="Publier : ressource VALIDE et droits renseignés",
)
def publier(
    id_ressource: UUID, admin: AdminContenus, session: SessionBD, courrier: Courrier
) -> RessourceAdmin:
    ressource = trouver(session, id_ressource)
    try:
        service.publier(session, ressource, admin)
    except ErreurConception as erreur:
        raise http(erreur) from None
    concepteur = service.auteur_de(session, ressource)
    session.commit()
    if concepteur is not None:
        courrier.envoyer(service.courriel_publication(concepteur, ressource))
    return vue(session, ressource)
