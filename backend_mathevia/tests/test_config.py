"""Parametres lus depuis l'environnement (deploiement sur un hebergeur)."""

import pytest

from app.config import _forcer_pilote_psycopg, nettoyer_reglage, normaliser_url_bd


@pytest.mark.parametrize(
    ("fournie", "attendue"),
    [
        ("postgresql://u:p@hote:5432/b", "postgresql+psycopg://u:p@hote:5432/b"),
        ("postgres://u:p@hote:5432/b", "postgresql+psycopg://u:p@hote:5432/b"),
        ("postgresql+psycopg://u:p@hote/b", "postgresql+psycopg://u:p@hote/b"),
        ("sqlite:///x.db", "sqlite:///x.db"),
    ],
)
def test_url_de_l_hebergeur_utilise_psycopg3(fournie: str, attendue: str) -> None:
    assert normaliser_url_bd(fournie) == attendue
    # alias conserve
    assert _forcer_pilote_psycopg(fournie) == attendue


def test_reglages_courriel_sans_espaces_ni_guillemets():
    assert nettoyer_reglage('  "xkeysib-abc" \n') == "xkeysib-abc"
    assert nettoyer_reglage(" <NoReply@Exemple.fr> ", "\"'<>") == "NoReply@Exemple.fr"
    assert nettoyer_reglage("  'AutoPed'  ") == "AutoPed"
    assert nettoyer_reglage("   ") == ""
