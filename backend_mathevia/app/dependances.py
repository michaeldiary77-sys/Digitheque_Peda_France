"""Dépendances FastAPI partagées : base de données, session de connexion, rôles.

Sprint 3 (ADR-12) : l'utilisateur courant est lu dans le cookie de session HttpOnly posé
par `POST /auth/connexion`. Absent, inconnu, fermé ou expiré => 401 ; compte suspendu ou
rôle non autorisé => 403 (C2).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import parametres
from app.db import obtenir_session
from app.models import RoleUtilisateur, SessionUtilisateur, StatutCompte, Utilisateur
from app.services.authentification import session_valide

SessionBD = Annotated[Session, Depends(obtenir_session)]

NON_CONNECTE = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Connexion requise.",
    headers={"WWW-Authenticate": "Cookie"},
)


def session_courante(
    session: SessionBD,
    jeton: Annotated[
        str | None, Cookie(alias=parametres.cookie_session, include_in_schema=False)
    ] = None,
) -> SessionUtilisateur:
    if not jeton:
        raise NON_CONNECTE
    ouverte = session_valide(session, jeton)
    if ouverte is None:
        raise NON_CONNECTE
    return ouverte


SessionCourante = Annotated[SessionUtilisateur, Depends(session_courante)]


def utilisateur_courant(session: SessionBD, ouverte: SessionCourante) -> Utilisateur:
    utilisateur = session.get(Utilisateur, ouverte.id_utilisateur)
    if utilisateur is None:
        raise NON_CONNECTE
    if utilisateur.statut_compte is StatutCompte.SUSPENDU:  # C70 : suspendu après connexion
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Compte suspendu.")
    return utilisateur


UtilisateurCourant = Annotated[Utilisateur, Depends(utilisateur_courant)]


def exiger_roles(*roles: RoleUtilisateur) -> Callable[[Utilisateur], Utilisateur]:
    """Réserve une route à certains rôles : `Depends(exiger_roles(RoleUtilisateur.X))`."""

    def verifier(utilisateur: UtilisateurCourant) -> Utilisateur:
        if utilisateur.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cette fonction n'est pas accessible avec votre rôle.",
            )
        return utilisateur

    return verifier
