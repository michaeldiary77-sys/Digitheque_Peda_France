import pytest
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError

INSERT = text(
    """INSERT INTO utilisateur (email, mot_de_passe_hash, nom, prenom, role)
    VALUES (:email, 'hash_fictif', :nom, :prenom, CAST(:role AS role_utilisateur))"""
)


def inserer(cnx, *, email="a@exemple.invalid", nom="Rakoto", prenom="Aina", role="APPRENANT"):
    cnx.execute(INSERT, {"email": email, "nom": nom, "prenom": prenom, "role": role})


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


def test_prenom_vide_refuse(cnx):  # C63
    with pytest.raises(IntegrityError), cnx.begin_nested():
        inserer(cnx, prenom="   ")


def test_role_invalide_refuse(cnx):
    with pytest.raises(DataError), cnx.begin_nested():
        inserer(cnx, role="PIRATE")


def test_champs_obligatoires_refuses(cnx):  # C63
    requetes = [
        """INSERT INTO utilisateur (email, mot_de_passe_hash, nom, prenom, role)
           VALUES (NULL, 'hash_fictif', 'Rakoto', 'Aina', CAST('APPRENANT' AS role_utilisateur))""",
        """INSERT INTO utilisateur (email, mot_de_passe_hash, nom, prenom, role)
           VALUES ('a@exemple.invalid', NULL, 'Rakoto', 'Aina', CAST('APPRENANT' AS role_utilisateur))""",
        """INSERT INTO utilisateur (email, mot_de_passe_hash, nom, prenom, role)
           VALUES ('a@exemple.invalid', 'hash_fictif', NULL, 'Aina',
                   CAST('APPRENANT' AS role_utilisateur))""",
        """INSERT INTO utilisateur (email, mot_de_passe_hash, nom, prenom, role)
           VALUES ('a@exemple.invalid', 'hash_fictif', 'Rakoto', NULL,
                   CAST('APPRENANT' AS role_utilisateur))""",
        """INSERT INTO utilisateur (email, mot_de_passe_hash, nom, prenom, role)
           VALUES ('a@exemple.invalid', 'hash_fictif', 'Rakoto', 'Aina', NULL)""",
    ]
    for requete in requetes:
        with pytest.raises(IntegrityError), cnx.begin_nested():
            cnx.execute(text(requete))


def test_identifiants_generes_a_l_insertion(cnx):
    inserer(cnx)
    ligne = cnx.execute(
        text(
            """
            SELECT id_utilisateur, date_creation
            FROM utilisateur
            WHERE email = 'a@exemple.invalid'
            """
        )
    ).one()
    assert ligne.id_utilisateur is not None
    assert ligne.date_creation is not None


def test_statut_par_defaut_en_attente_activation(cnx):  # C64 / valeur par dǸfaut
    inserer(cnx)
    statut, naissance = cnx.execute(text("SELECT statut_compte::text, date_naissance FROM utilisateur")).one()
    assert statut == "EN_ATTENTE_ACTIVATION"
    assert naissance is None


def test_insertion_minimale(cnx):  # C63 et C64
    inserer(cnx)
    statut, naissance = cnx.execute(text("SELECT statut_compte::text, date_naissance FROM utilisateur")).one()
    assert statut == "EN_ATTENTE_ACTIVATION"
    assert naissance is None
