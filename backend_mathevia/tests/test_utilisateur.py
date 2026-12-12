"""T-S1-10 — 9 tests de départ + cas d'erreur sur `utilisateur`."""

from __future__ import annotations

from datetime import date
from uuid import UUID

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import DataError, IntegrityError

from app.models import RoleUtilisateur, StatutCompte, Utilisateur

HASH_FICTIF = "$argon2id$v=19$m=19456,t=2,p=1$c2FsdA$ZmFrZUVtcHJlaW50ZQ"


def nouvel_utilisateur(**surcharges):
    valeurs = {
        "email": "rakoto@exemple.invalid",
        "mot_de_passe_hash": HASH_FICTIF,
        "nom": "Rakoto",
        "prenom": "Aina",
        "role": RoleUtilisateur.APPRENANT,
    }
    valeurs.update(surcharges)
    return Utilisateur(**valeurs)


def test_1_table_utilisateur_a_9_colonnes():
    assert len(inspect(Utilisateur).columns) == 9


def test_2_insertion_valide_et_valeurs_par_defaut(session):
    utilisateur = nouvel_utilisateur()
    session.add(utilisateur)
    session.flush()

    assert isinstance(utilisateur.id_utilisateur, UUID)
    assert utilisateur.statut_compte == StatutCompte.EN_ATTENTE_ACTIVATION
    assert utilisateur.date_creation is not None
    assert utilisateur.date_naissance is None


def test_3_email_unique_refuse_le_doublon(session):
    session.add(nouvel_utilisateur())
    session.flush()
    session.add(nouvel_utilisateur())
    with pytest.raises(IntegrityError):
        session.flush()


def test_4_nom_vide_refuse(session):
    session.add(nouvel_utilisateur(nom="   "))
    with pytest.raises(IntegrityError):
        session.flush()


def test_5_prenom_vide_refuse(session):
    session.add(nouvel_utilisateur(prenom=""))
    with pytest.raises(IntegrityError):
        session.flush()


def test_6_email_en_majuscules_refuse(session):
    session.add(nouvel_utilisateur(email="RAKOTO@EXEMPLE.INVALID"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_7_date_naissance_reservee_a_apprenant(session):
    session.add(nouvel_utilisateur(role=RoleUtilisateur.PARENT, date_naissance=date(1990, 1, 1)))
    with pytest.raises(IntegrityError):
        session.flush()


def test_8_date_naissance_autorisee_pour_apprenant(session):
    utilisateur = nouvel_utilisateur(date_naissance=date(2012, 5, 20))
    session.add(utilisateur)
    session.flush()
    assert utilisateur.date_naissance == date(2012, 5, 20)


def test_9_role_hors_enum_refuse_par_la_base(session):
    with pytest.raises(DataError):
        session.execute(
            text(
                "INSERT INTO utilisateur "
                "(email, mot_de_passe_hash, nom, prenom, role) "
                "VALUES ('hors@exemple.invalid', :h, 'Nom', 'Prenom', 'ROLE_INCONNU')"
            ),
            {"h": HASH_FICTIF},
        )


def test_10_champs_not_null(session):
    with pytest.raises(IntegrityError):
        session.execute(
            text("INSERT INTO utilisateur (email, nom, prenom, role) VALUES (:e, :n, :p, :r)"),
            {"e": "sanshash@exemple.invalid", "n": "Nom", "p": "Prenom", "r": "APPRENANT"},
        )


def test_11_statut_par_defaut_est_en_attente(session):
    utilisateur = nouvel_utilisateur()
    session.add(utilisateur)
    session.flush()
    statut = session.scalar(
        text("SELECT statut_compte::text FROM utilisateur WHERE id_utilisateur = :id"),
        {"id": utilisateur.id_utilisateur},
    )
    assert statut == "EN_ATTENTE_ACTIVATION"
