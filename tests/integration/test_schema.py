"""Tests T-S1-17 : 8 tables existent et aucune colonne de secret en clair."""

from sqlalchemy import text

TABLES_ATTENDUES = {
    "utilisateur",
    "consentement_rgpd",
    "refus_consentement_rgpd",
    "consentement_parental",
    "session",
    "jeton_reinitialisation",
    "demande_droit_rgpd",
    "evenement_audit",
}

COLONNES_SENSIBLES_INTERDITES = {
    "mot_de_passe",
    "password",
    "jeton",
    "token",
    "valeur",
    "secret",
}


def test_huit_tables_existent(cnx):
    tables = set(
        cnx.execute(
            text(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                """
            )
        )
        .scalars()
        .all()
    )
    tables.discard("alembic_version")
    assert tables == TABLES_ATTENDUES


def test_aucune_colonne_de_secret_en_clair(cnx):
    colonnes = cnx.execute(
        text(
            """
            SELECT table_name, column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
            ORDER BY table_name, ordinal_position
            """
        )
    ).all()

    interdites = []
    for table_name, column_name in colonnes:
        nom = column_name.lower()
        if nom in COLONNES_SENSIBLES_INTERDITES:
            interdites.append(f"{table_name}.{column_name}")

    assert interdites == []
