"""Invitations reçues par l'élève (0019). Réservé au rôle APPRENANT, compte ACTIF."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status

from app.dependances import SessionBD, exiger_roles
from app.models import RoleUtilisateur, Utilisateur
from app.routers.famille import appliquer
from app.schemas.classe import InvitationRecue
from app.services import invitations as service

routeur = APIRouter(prefix="/invitations", tags=["invitations"])

Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT, actif=True))]


@routeur.get("", response_model=list[InvitationRecue], summary="Classes qui m'invitent")
def lister(moi: Apprenant, session: SessionBD) -> list[InvitationRecue]:
    vues = []
    for invitation, groupe in service.recues(session, moi):
        enseignant = session.get(Utilisateur, groupe.id_enseignant)
        vues.append(
            InvitationRecue(
                id_invitation=invitation.id_invitation,
                classe=groupe.nom,
                enseignant=f"{enseignant.prenom} {enseignant.nom}",
                date_envoi=invitation.date_envoi,
            )
        )
    return vues


@routeur.post(
    "/{id_invitation}/acceptation",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Rejoindre la classe",
)
def accepter(id_invitation: UUID, moi: Apprenant, session: SessionBD) -> Response:
    appliquer(session, service.accepter, moi, id_invitation)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routeur.post("/{id_invitation}/refus", status_code=status.HTTP_204_NO_CONTENT, summary="Refuser")
def refuser(id_invitation: UUID, moi: Apprenant, session: SessionBD) -> Response:
    appliquer(session, service.refuser, moi, id_invitation)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
