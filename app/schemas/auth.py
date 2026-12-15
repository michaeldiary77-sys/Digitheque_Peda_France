"""Schémas de l'API d'authentification."""

import uuid

from pydantic import BaseModel, Field


class ConnexionRequest(BaseModel):
    email: str = Field(min_length=1, max_length=255)
    mot_de_passe: str = Field(min_length=1)


class ConnexionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    id_utilisateur: uuid.UUID
    role: str


class UtilisateurConnecte(BaseModel):
    id_utilisateur: uuid.UUID
    email: str
    nom: str
    prenom: str
    role: str
    statut: str
