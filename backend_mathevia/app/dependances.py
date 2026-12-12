"""Dépendances FastAPI partagées : base de données, session de connexion, rôles.

Sprint 3 (ADR-12) : l'utilisateur courant est lu dans le cookie de session HttpOnly posé
par `POST /auth/connexion`. Absent, inconnu, fermé ou expiré => 401 ; compte suspendu ou
rôle non autorisé => 403 (C2).

Sprint 4 (ADR-13) : `UtilisateurConnecte` suffit pour lire son état et gérer ses
consentements ; `UtilisateurCourant` exige en plus un consentement RGPD en vigueur (403 si
retiré). `exiger_roles(..., actif=True)` réserve une route aux comptes ACTIF (accord
parental obtenu pour les moins de 15 ans).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import parametres
from app.db import obtenir_session
from app.models import (
    PerimetreAdministration,
    ProfilAdministrateur,
    RoleUtilisateur,
    SessionUtilisateur,
    StatutCompte,
    Utilisateur,
)
from app.services.authentification import session_valide
from app.services.consentements import consentement_rgpd_en_vigueur
from app.services.courriel import EnvoiCourriel, envoi_courriel

SessionBD = Annotated[Session, Depends(obtenir_session)]
Courrier = Annotated[EnvoiCourriel, Depends(envoi_courriel)]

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


def utilisateur_facultatif(
    session: SessionBD,
    jeton: Annotated[
        str | None, Cookie(alias=parametres.cookie_session, include_in_schema=False)
    ] = None,
) -> Utilisateur | None:
    """Sprint 6 (catalogue public) : l'utilisateur si la session est valide, que le compte
    n'est pas suspendu et que le consentement RGPD est en vigueur ; sinon None (visiteur).
    Ne répond jamais 401 : une route publique reste accessible."""
    ouverte = session_valide(session, jeton) if jeton else None
    if ouverte is None:
        return None
    utilisateur = session.get(Utilisateur, ouverte.id_utilisateur)
    if (
        utilisateur is None
        or utilisateur.statut_compte is StatutCompte.SUSPENDU
        or not consentement_rgpd_en_vigueur(session, utilisateur)
    ):
        return None
    return utilisateur


UtilisateurFacultatif = Annotated[Utilisateur | None, Depends(utilisateur_facultatif)]


def utilisateur_connecte(session: SessionBD, ouverte: SessionCourante) -> Utilisateur:
    utilisateur = session.get(Utilisateur, ouverte.id_utilisateur)
    if utilisateur is None:
        raise NON_CONNECTE
    if utilisateur.statut_compte is StatutCompte.SUSPENDU:  # C70 : suspendu après connexion
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Compte suspendu.")
    return utilisateur


UtilisateurConnecte = Annotated[Utilisateur, Depends(utilisateur_connecte)]


def utilisateur_courant(session: SessionBD, utilisateur: UtilisateurConnecte) -> Utilisateur:
    if not consentement_rgpd_en_vigueur(session, utilisateur):  # C1 : retrait => plus d'accès
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Consentement RGPD retiré : redonnez votre accord pour continuer.",
        )
    return utilisateur


UtilisateurCourant = Annotated[Utilisateur, Depends(utilisateur_courant)]


def exiger_roles(
    *roles: RoleUtilisateur, actif: bool = False
) -> Callable[[Utilisateur], Utilisateur]:
    """Réserve une route à certains rôles : `Depends(exiger_roles(RoleUtilisateur.X))`.

    `actif=True` exige en plus un compte ACTIF (profil complet, accord parental obtenu).
    """

    def verifier(utilisateur: UtilisateurCourant) -> Utilisateur:
        if utilisateur.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cette fonction n'est pas accessible avec votre rôle.",
            )
        if actif and utilisateur.statut_compte is not StatutCompte.ACTIF:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Votre compte n'est pas encore activé.",
            )
        return utilisateur

    return verifier


def exiger_perimetre(perimetre: PerimetreAdministration) -> Callable[..., Utilisateur]:
    """Sprint 5 : réserve une route aux administrateurs dont le profil couvre ce périmètre
    (`profil_administrateur.perimetre`, annexe A). Compte ACTIF exigé."""
    administrateur = exiger_roles(RoleUtilisateur.ADMINISTRATEUR, actif=True)

    def verifier(
        session: SessionBD,
        utilisateur: Utilisateur = Depends(administrateur),  # noqa: B008 (closure)
    ) -> Utilisateur:
        profil = session.get(ProfilAdministrateur, utilisateur.id_utilisateur)
        if profil is None or perimetre not in profil.perimetre:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cette fonction n'est pas dans votre périmètre d'administration.",
            )
        return utilisateur

    return verifier
