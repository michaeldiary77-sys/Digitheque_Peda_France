"""T-S1-18 — downgrade base puis upgrade head sur une base dédiée."""

from __future__ import annotations

from alembic import command
from sqlalchemy import create_engine, inspect, text

from tests.conftest import TEST_URL, _url_avec_base, config_alembic, creer_base, supprimer_base

NOM_BASE = "plateforme_test_mig"


def test_downgrade_puis_upgrade_reconstruit_le_schema():
    url = _url_avec_base(TEST_URL, NOM_BASE)
    cfg = config_alembic(url)
    creer_base(NOM_BASE)
    moteur = create_engine(url)
    try:
        command.upgrade(cfg, "head")
        assert "utilisateur" in inspect(moteur).get_table_names()

        command.downgrade(cfg, "base")
        tables = set(inspect(moteur).get_table_names()) - {"alembic_version"}
        assert tables == set()

        command.upgrade(cfg, "head")
        tables = set(inspect(moteur).get_table_names()) - {"alembic_version"}
        assert len(tables) == 66
        assert "evenement_audit" in tables
    finally:
        moteur.dispose()
        supprimer_base(NOM_BASE)


def test_0019_les_tuteurs_deviennent_enseignants():
    url = _url_avec_base(TEST_URL, NOM_BASE)
    cfg = config_alembic(url)
    creer_base(NOM_BASE)
    moteur = create_engine(url)
    try:
        command.upgrade(cfg, "0018_verification_email")
        with moteur.begin() as cnx:
            for prenom in ("Complet", "Sansprofil"):
                cnx.execute(
                    text(
                        "INSERT INTO utilisateur (email, mot_de_passe_hash, nom, prenom, role) "
                        "VALUES (lower(:p) || '@exemple.invalid', 'x', 'Nom', :p, 'TUTEUR')"
                    ),
                    {"p": prenom},
                )
            cnx.execute(
                text(
                    "INSERT INTO profil_tuteur (id_utilisateur, type_accompagnement, "
                    "niveaux_accompagnes, date_attestation_legitimite) "
                    "SELECT id_utilisateur, 'ASSOCIATION', ARRAY['4E', '3E']::niveau_scolaire[], "
                    "now() FROM utilisateur WHERE prenom = 'Complet'"
                )
            )
        command.upgrade(cfg, "head")
        with moteur.connect() as cnx:
            roles = cnx.scalars(text("SELECT DISTINCT role::text FROM utilisateur")).all()
            profils = cnx.execute(
                text(
                    "SELECT prenom, niveaux_enseignes::text, etablissement_nom "
                    "FROM profil_enseignant_formateur JOIN utilisateur USING (id_utilisateur)"
                )
            ).all()
        assert roles == ["ENSEIGNANT_FORMATEUR"]
        assert [tuple(p) for p in profils] == [("Complet", "{4E,3E}", "Accompagnement individuel")]
        command.downgrade(cfg, "0018_verification_email")
        command.upgrade(cfg, "head")
    finally:
        moteur.dispose()
        supprimer_base(NOM_BASE)
