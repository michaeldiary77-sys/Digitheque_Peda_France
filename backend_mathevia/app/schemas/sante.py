"""Format de la reponse du endpoint /sante."""

from typing import Literal

from pydantic import BaseModel, Field


class SanteReponse(BaseModel):
    """Reponse simple, documentee automatiquement dans /docs."""

    statut: Literal["ok"] = Field(description="État du service : 'ok' si l'API répond.")
    service: str = Field(default="autoped-api", description="Nom du service interrogé.")
