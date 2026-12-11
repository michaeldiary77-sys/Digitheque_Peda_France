"""Connexion à PostgreSQL : un moteur pour l'application, une session par requête."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.config import parametres


@lru_cache
def moteur() -> Engine:
    return create_engine(parametres.url_base_donnees, pool_pre_ping=True)


def obtenir_session() -> Iterator[Session]:
    """Dépendance FastAPI ; les tests la remplacent pour viser `plateforme_test`."""
    with Session(moteur()) as session:
        yield session
