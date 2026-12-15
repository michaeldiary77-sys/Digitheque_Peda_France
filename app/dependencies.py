"""Dépendances FastAPI partagées."""

from collections.abc import Iterator

from sqlalchemy.engine import Connection

from app.database import engine


def get_cnx() -> Iterator[Connection]:
    """Fournit une connexion SQL dont la transaction est commitée après la requête."""
    with engine.connect() as connexion:
        with connexion.begin():
            yield connexion
