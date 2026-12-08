"""Endpoint de santé : première vérification de bout en bout du Sprint 0."""

from fastapi import APIRouter

from app.schemas.sante import SanteReponse

routeur = APIRouter(tags=["sante"])


@routeur.get(
    "/sante",
    response_model=SanteReponse,
    summary="L'API repond",
    description="Renvoie « ok » quand le service FastAPI est démarré. Ne teste pas PostgreSQL.",
)
def lire_sante() -> SanteReponse:
    """Test minimal : prouve que l'API, le routeur et Pydantic fonctionnent."""
    return SanteReponse(statut="ok", service="autoped-api")
