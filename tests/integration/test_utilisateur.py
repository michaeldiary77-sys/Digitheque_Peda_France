import pytest
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError

INSERT = text(
    """INSERT INTO utilisateur (email, mot_de_passe_hash, nom, prenom, role)
    VALUES (:email, 'hash_fictif', :nom, 'Aina', CAST(:role AS role_utilisateur))"""
)


def inserer(cnx, email="a@exemple.invalid", nom="Rakoto", role="APPRENANT"):
    cnx.execute(INSERT, {"email": email, "nom": nom, "role": role})


def test_email_en_double_refuse(cnx):  # H3
    inserer(cnx)
    with pytest.raises(IntegrityError), cnx.begin_nested():
        inserer(cnx)


def test_email_en_majuscules_refuse(cnx):  # ADR-09
    with pytest.raises(IntegrityError), cnx.begin_nested():
        inserer(cnx, email="A@exemple.invalid")


def test_nom_vide_refuse(cnx):  # C63
    with pytest.raises(IntegrityError), cnx.begin_nested():
        inserer(cnx, nom="")


def test_role_invalide_refuse(cnx):
    with pytest.raises(DataError), cnx.begin_nested():
        inserer(cnx, role="PIRATE")


def test_insertion_minimale(cnx):  # C63 et C64
    inserer(cnx)
    statut, naissance = cnx.execute(text("SELECT statut_compte::text, date_naissance FROM utilisateur")).one()
    assert statut == "EN_ATTENTE_ACTIVATION"
    assert naissance is None
