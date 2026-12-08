import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


def creer_utilisateur(cnx, email="session@exemple.invalid"):
    return cnx.execute(
        text(
            """
            INSERT INTO utilisateur (email, mot_de_passe_hash, nom, prenom, role)
            VALUES (:email, 'hash_fictif', 'Rakoto', 'Aina', CAST('APPRENANT' AS role_utilisateur))
            RETURNING id_utilisateur
            """
        ),
        {"email": email},
    ).scalar_one()


def inserer_session(
    cnx,
    *,
    id_utilisateur,
    jeton_hash="a" * 64,
    date_ouverture="2026-12-01T10:00:00+00:00",
    date_expiration="2026-12-01T22:00:00+00:00",
    date_fermeture=None,
):
    cnx.execute(
        text(
            """
            INSERT INTO session (id_utilisateur, jeton_hash, date_ouverture, date_expiration, date_fermeture)
            VALUES (:id_utilisateur, :jeton_hash, CAST(:date_ouverture AS timestamptz),
                    CAST(:date_expiration AS timestamptz), CAST(:date_fermeture AS timestamptz))
            """
        ),
        {
            "id_utilisateur": id_utilisateur,
            "jeton_hash": jeton_hash,
            "date_ouverture": date_ouverture,
            "date_expiration": date_expiration,
            "date_fermeture": date_fermeture,
        },
    )


def inserer_jeton(
    cnx,
    *,
    id_utilisateur,
    valeur_hash="b" * 64,
    date_expiration="2026-12-01T10:30:00+00:00",
    utilise=None,
):
    if utilise is None:
        cnx.execute(
            text(
                """
                INSERT INTO jeton_reinitialisation (id_utilisateur, valeur_hash, date_expiration)
                VALUES (:id_utilisateur, :valeur_hash, CAST(:date_expiration AS timestamptz))
                """
            ),
            {
                "id_utilisateur": id_utilisateur,
                "valeur_hash": valeur_hash,
                "date_expiration": date_expiration,
            },
        )
    else:
        cnx.execute(
            text(
                """
                INSERT INTO jeton_reinitialisation (id_utilisateur, valeur_hash, date_expiration, utilise)
                VALUES (:id_utilisateur, :valeur_hash, CAST(:date_expiration AS timestamptz), :utilise)
                """
            ),
            {
                "id_utilisateur": id_utilisateur,
                "valeur_hash": valeur_hash,
                "date_expiration": date_expiration,
                "utilise": utilise,
            },
        )


def test_session_insertion_minimale(cnx):
    user_id = creer_utilisateur(cnx)
    inserer_session(cnx, id_utilisateur=user_id)
    row = cnx.execute(
        text("SELECT jeton_hash, date_fermeture FROM session WHERE id_utilisateur = :id"),
        {"id": user_id},
    ).one()
    assert row[0] == "a" * 64
    assert row[1] is None


def test_session_jeton_hash_unique(cnx):
    user_id = creer_utilisateur(cnx, email="session-unique@exemple.invalid")
    inserer_session(cnx, id_utilisateur=user_id, jeton_hash="c" * 64)
    with pytest.raises(IntegrityError), cnx.begin_nested():
        inserer_session(
            cnx,
            id_utilisateur=user_id,
            jeton_hash="c" * 64,
            date_ouverture="2026-12-01T11:00:00+00:00",
            date_expiration="2026-12-01T23:00:00+00:00",
        )


def test_session_expiration_apres_ouverture(cnx):
    user_id = creer_utilisateur(cnx, email="session-exp@exemple.invalid")
    with pytest.raises(IntegrityError), cnx.begin_nested():
        inserer_session(
            cnx,
            id_utilisateur=user_id,
            jeton_hash="d" * 64,
            date_ouverture="2026-12-01T10:00:00+00:00",
            date_expiration="2026-12-01T09:00:00+00:00",
        )


def test_session_fermeture_apres_ouverture(cnx):
    user_id = creer_utilisateur(cnx, email="session-fermeture@exemple.invalid")
    with pytest.raises(IntegrityError), cnx.begin_nested():
        inserer_session(
            cnx,
            id_utilisateur=user_id,
            jeton_hash="e" * 64,
            date_ouverture="2026-12-01T10:00:00+00:00",
            date_expiration="2026-12-01T22:00:00+00:00",
            date_fermeture="2026-12-01T09:59:59+00:00",
        )


def test_jeton_reinitialisation_insertion_minimale_et_utilise_defaut_false(cnx):
    user_id = creer_utilisateur(cnx, email="jeton@exemple.invalid")
    inserer_jeton(cnx, id_utilisateur=user_id, valeur_hash="f" * 64)
    row = cnx.execute(
        text("SELECT valeur_hash, utilise FROM jeton_reinitialisation WHERE id_utilisateur = :id"),
        {"id": user_id},
    ).one()
    assert row[0] == "f" * 64
    assert row[1] is False


def test_jeton_reinitialisation_valeur_hash_unique(cnx):
    user_id = creer_utilisateur(cnx, email="jeton-unique@exemple.invalid")
    inserer_jeton(cnx, id_utilisateur=user_id, valeur_hash="1" * 64)
    with pytest.raises(IntegrityError), cnx.begin_nested():
        inserer_jeton(
            cnx,
            id_utilisateur=user_id,
            valeur_hash="1" * 64,
            date_expiration="2026-12-01T11:00:00+00:00",
        )


def test_jeton_reinitialisation_utilise_peut_etre_vrai(cnx):
    user_id = creer_utilisateur(cnx, email="jeton-utilise@exemple.invalid")
    inserer_jeton(cnx, id_utilisateur=user_id, valeur_hash="2" * 64, utilise=True)
    utilise = cnx.execute(
        text("SELECT utilise FROM jeton_reinitialisation WHERE id_utilisateur = :id"),
        {"id": user_id},
    ).scalar_one()
    assert utilise is True
