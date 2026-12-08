"""T-S1-14 — sessions et jetons : unicité des empreintes et CHECK de dates."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.models import JetonReinitialisation, RoleUtilisateur, SessionUtilisateur, Utilisateur

HASH_FICTIF = "$argon2id$v=19$m=19456,t=2,p=1$c2FsdA$ZmFrZUVtcHJlaW50ZQ"
EMPREINTE_A = "a" * 64
EMPREINTE_B = "b" * 64


def creer_utilisateur(session, email: str) -> Utilisateur:
    utilisateur = Utilisateur(
        email=email,
        mot_de_passe_hash=HASH_FICTIF,
        nom="Nom",
        prenom="Prenom",
        role=RoleUtilisateur.APPRENANT,
    )
    session.add(utilisateur)
    session.flush()
    return utilisateur


def test_session_colonnes_et_types():
    colonnes = {c.name: str(c.type) for c in inspect(SessionUtilisateur).columns}
    assert set(colonnes) == {
        "id_session",
        "id_utilisateur",
        "jeton_hash",
        "date_ouverture",
        "date_expiration",
        "date_fermeture",
    }
    assert "VARCHAR(64)" in colonnes["jeton_hash"]


def test_jeton_hash_unique(session):
    utilisateur = creer_utilisateur(session, "session1@exemple.invalid")
    session.add(
        SessionUtilisateur(
            id_utilisateur=utilisateur.id_utilisateur,
            jeton_hash=EMPREINTE_A,
            date_expiration=datetime.now(UTC) + timedelta(hours=12),
        )
    )
    session.flush()
    session.add(
        SessionUtilisateur(
            id_utilisateur=utilisateur.id_utilisateur,
            jeton_hash=EMPREINTE_A,
            date_expiration=datetime.now(UTC) + timedelta(hours=12),
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_session_expiration_apres_ouverture(session):
    utilisateur = creer_utilisateur(session, "session2@exemple.invalid")
    session.add(
        SessionUtilisateur(
            id_utilisateur=utilisateur.id_utilisateur,
            jeton_hash=EMPREINTE_B,
            date_expiration=datetime.now(UTC) - timedelta(hours=1),
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_session_fermeture_apres_ouverture(session):
    utilisateur = creer_utilisateur(session, "session3@exemple.invalid")
    session.add(
        SessionUtilisateur(
            id_utilisateur=utilisateur.id_utilisateur,
            jeton_hash="c" * 64,
            date_expiration=datetime.now(UTC) + timedelta(hours=12),
            date_fermeture=datetime.now(UTC) - timedelta(hours=1),
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_session_fermeture_nulle_autorisee(session):
    utilisateur = creer_utilisateur(session, "session4@exemple.invalid")
    session_instance = SessionUtilisateur(
        id_utilisateur=utilisateur.id_utilisateur,
        jeton_hash="d" * 64,
        date_expiration=datetime.now(UTC) + timedelta(hours=12),
    )
    session.add(session_instance)
    session.flush()
    assert session_instance.date_fermeture is None


def test_jeton_valeur_hash_unique_et_utilise_faux(session):
    utilisateur = creer_utilisateur(session, "jeton1@exemple.invalid")
    jeton = JetonReinitialisation(
        id_utilisateur=utilisateur.id_utilisateur,
        valeur_hash="e" * 64,
        date_expiration=datetime.now(UTC) + timedelta(minutes=30),
    )
    session.add(jeton)
    session.flush()
    assert jeton.utilise is False

    session.add(
        JetonReinitialisation(
            id_utilisateur=utilisateur.id_utilisateur,
            valeur_hash="e" * 64,
            date_expiration=datetime.now(UTC) + timedelta(minutes=30),
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_jeton_hash_trop_long_refuse(session):
    utilisateur = creer_utilisateur(session, "jeton2@exemple.invalid")
    session.add(
        JetonReinitialisation(
            id_utilisateur=utilisateur.id_utilisateur,
            valeur_hash="f" * 65,
            date_expiration=datetime.now(UTC) + timedelta(minutes=30),
        )
    )
    with pytest.raises(SQLAlchemyError):
        session.flush()
