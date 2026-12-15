"""Routes d'authentification : connexion, identité et déconnexion."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.engine import Connection

from app.dependencies import get_cnx
from app.schemas.auth import ConnexionRequest, ConnexionResponse, UtilisateurConnecte
from app.services.auth import authentifier, fermer_session, session_active

router = APIRouter(prefix="/auth", tags=["authentification"])


def _jeton_bearer(authorization: str | None) -> str:
    """Extrait le jeton d'un en-tête ``Authorization: Bearer <jeton>``."""
    erreur = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Jeton d'accès manquant ou mal formé",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not authorization:
        raise erreur
    schema, _, valeur = authorization.partition(" ")
    if schema.lower() != "bearer" or not valeur.strip():
        raise erreur
    return valeur.strip()


@router.post("/connexion", response_model=ConnexionResponse)
def connexion(donnees: ConnexionRequest, cnx: Connection = Depends(get_cnx)):
    resultat = authentifier(cnx, str(donnees.email), donnees.mot_de_passe)
    if resultat is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants invalides ou compte inactif",
        )
    return resultat


@router.get("/moi", response_model=UtilisateurConnecte)
def moi(
    authorization: Annotated[str | None, Header()] = None,
    cnx: Connection = Depends(get_cnx),
):
    utilisateur = session_active(cnx, _jeton_bearer(authorization))
    if utilisateur is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalide ou expirée",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return utilisateur


@router.post("/deconnexion")
def deconnexion(
    authorization: Annotated[str | None, Header()] = None,
    cnx: Connection = Depends(get_cnx),
):
    if not fermer_session(cnx, _jeton_bearer(authorization)):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalide ou expirée",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"statut": "deconnecte"}
