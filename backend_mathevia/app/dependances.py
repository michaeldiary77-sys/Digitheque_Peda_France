"""Dépendances FastAPI partagées : session de base et utilisateur courant.

PROVISOIRE (Sprint 2) : la connexion et les jetons de session n'arrivent qu'au Sprint 3.
En attendant, l'utilisateur courant est désigné par l'en-tête `X-Utilisateur-Id`,
accepté seulement hors production. Au Sprint 3, seule `utilisateur_courant` changera
(lecture du jeton de session) : les routes qui l'utilisent resteront identiques.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.config import parametres
from app.db import obtenir_session
from app.models import Utilisateur

SessionBD = Annotated[Session, Depends(obtenir_session)]


def utilisateur_courant(
    session: SessionBD,
    x_utilisateur_id: Annotated[
        UUID | None,
        Header(description="Provisoire (S2, hors production) : remplacé par la session en S3."),
    ] = None,
) -> Utilisateur:
    if parametres.environnement == "production" or x_utilisateur_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Non connecté")
    utilisateur = session.get(Utilisateur, x_utilisateur_id)
    if utilisateur is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Non connecté")
    return utilisateur


UtilisateurCourant = Annotated[Utilisateur, Depends(utilisateur_courant)]
