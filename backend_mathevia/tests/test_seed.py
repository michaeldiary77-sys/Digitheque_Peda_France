"""T-S1-20 — jeu d'essai : 8 tables remplies, e-mails .invalid, aucun secret clair."""

from __future__ import annotations

from alembic import command
from sqlalchemy import create_engine, text

from scripts.seed_dev import seeder
from tests.conftest import TEST_URL, _url_avec_base, config_alembic, creer_base, supprimer_base

NOM_BASE = "plateforme_test_seed"


def test_seed_fictif_sur_base_vierge():
    url = _url_avec_base(TEST_URL, NOM_BASE)
    cfg = config_alembic(url)
    creer_base(NOM_BASE)
    try:
        command.upgrade(cfg, "head")
        comptes = seeder(url)
        assert len(comptes) == 8
        assert all(total > 0 for total in comptes.values())

        moteur = create_engine(url)
        try:
            with moteur.connect() as connexion:
                emails = connexion.execute(text("SELECT email FROM utilisateur")).scalars().all()
                emails += (
                    connexion.execute(text("SELECT email_parent FROM consentement_parental"))
                    .scalars()
                    .all()
                )
                assert emails
                assert all(email.endswith(".invalid") for email in emails)
                assert all("@" in email for email in emails)

                secrets = (
                    connexion.execute(
                        text(
                            "SELECT mot_de_passe_hash FROM utilisateur "
                            "UNION ALL SELECT jeton_hash FROM session "
                            "UNION ALL SELECT valeur_hash FROM jeton_reinitialisation"
                        )
                    )
                    .scalars()
                    .all()
                )
                assert all("$argon2id$" in secret or len(secret) == 64 for secret in secrets)
        finally:
            moteur.dispose()
    finally:
        supprimer_base(NOM_BASE)
