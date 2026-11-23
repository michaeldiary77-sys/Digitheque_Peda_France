import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

load_dotenv()
BACKEND = Path(__file__).resolve().parents[1]


def _url_test() -> str:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.exit("TEST_DATABASE_URL absent du fichier .env", returncode=2)
    # Garde-fou : on ne vide jamais autre chose qu'une base dont le nom finit par _test.
    if not (make_url(url).database or "").endswith("_test"):
        pytest.exit("Refus : TEST_DATABASE_URL doit viser une base dont le nom finit par _test", returncode=2)
    return url


@pytest.fixture(scope="session")
def engine_test():
    url = _url_test()
    engine = create_engine(url)
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    # env.py lit DATABASE_URL : on la remplace par la base de test, le temps de la migration.
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATABASE_URL", url)
        command.upgrade(cfg, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def cnx(engine_test):
    """Connexion dont la transaction est annulée à la fin de chaque test."""
    with engine_test.connect() as connexion:
        transaction = connexion.begin()
        yield connexion
        transaction.rollback()
