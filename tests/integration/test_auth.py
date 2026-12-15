"""Tests d'intégration de l'authentification (connexion admin et sessions)."""

import hashlib

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.dependencies import get_cnx
from app.main import app
from app.services.auth import authentifier, fermer_session, hasher_mot_de_passe, session_active


def creer_utilisateur(
    cnx,
    email: str,
    mot_de_passe: str = "Secret123!",
    role: str = "ADMINISTRATEUR",
    statut: str = "ACTIF",
):
    return cnx.execute(
        text(
            """
            INSERT INTO utilisateur (email, mot_de_passe_hash, nom, prenom, role, statut_compte)
            VALUES (:email, :hash, 'Admin', 'Test', CAST(:role AS role_utilisateur),
                    CAST(:statut AS statut_compte))
            RETURNING id_utilisateur
            """
        ),
        {
            "email": email,
            "hash": hasher_mot_de_passe(mot_de_passe),
            "role": role,
            "statut": statut,
        },
    ).scalar_one()


def nb_sessions(cnx) -> int:
    return cnx.execute(text("SELECT count(*) FROM session")).scalar_one()


def test_connexion_admin_cree_une_session(cnx):
    id_utilisateur = creer_utilisateur(cnx, "admin-auth@exemple.invalid")
    resultat = authentifier(cnx, "admin-auth@exemple.invalid", "Secret123!")
    assert resultat is not None
    assert resultat["role"] == "ADMINISTRATEUR"
    assert resultat["token_type"] == "bearer"
    assert len(resultat["access_token"]) > 20
    assert resultat["id_utilisateur"] == str(id_utilisateur)

    jeton_hash = hashlib.sha256(resultat["access_token"].encode()).hexdigest()
    session = cnx.execute(
        text("SELECT id_utilisateur, date_fermeture FROM session WHERE jeton_hash = :hash"),
        {"hash": jeton_hash},
    ).one()
    assert session.id_utilisateur == id_utilisateur
    assert session.date_fermeture is None


def test_connexion_mauvais_mot_de_passe_refusee(cnx):
    creer_utilisateur(cnx, "admin-bad@exemple.invalid")
    assert authentifier(cnx, "admin-bad@exemple.invalid", "incorrect") is None
    assert nb_sessions(cnx) == 0


def test_connexion_email_inconnu_refusee(cnx):
    assert authentifier(cnx, "inconnu@exemple.invalid", "Secret123!") is None
    assert nb_sessions(cnx) == 0


def test_connexion_compte_inactif_refusee(cnx):
    creer_utilisateur(cnx, "admin-inactif@exemple.invalid", statut="EN_ATTENTE_ACTIVATION")
    assert authentifier(cnx, "admin-inactif@exemple.invalid", "Secret123!") is None
    assert nb_sessions(cnx) == 0


def test_session_active_retourne_l_identite(cnx):
    creer_utilisateur(cnx, "admin-moi@exemple.invalid")
    resultat = authentifier(cnx, "admin-moi@exemple.invalid", "Secret123!")
    identite = session_active(cnx, resultat["access_token"])
    assert identite["email"] == "admin-moi@exemple.invalid"
    assert identite["role"] == "ADMINISTRATEUR"
    assert identite["statut"] == "ACTIF"


def test_session_fermee_n_est_plus_active(cnx):
    creer_utilisateur(cnx, "admin-logout@exemple.invalid")
    resultat = authentifier(cnx, "admin-logout@exemple.invalid", "Secret123!")
    assert fermer_session(cnx, resultat["access_token"]) is True
    assert session_active(cnx, resultat["access_token"]) is None
    assert fermer_session(cnx, resultat["access_token"]) is False


def test_session_expiree_n_est_plus_active(cnx):
    id_utilisateur = creer_utilisateur(cnx, "admin-expire@exemple.invalid")
    jeton = "jeton-expire"
    cnx.execute(
        text(
            """
            INSERT INTO session (id_utilisateur, jeton_hash, date_ouverture, date_expiration)
            VALUES (:id, :hash, now() - interval '2 hours', now() - interval '1 hour')
            """
        ),
        {"id": id_utilisateur, "hash": hashlib.sha256(jeton.encode()).hexdigest()},
    )
    assert session_active(cnx, jeton) is None


def test_api_connexion_moi_et_deconnexion(cnx):
    creer_utilisateur(cnx, "admin-api@exemple.invalid")

    def override_cnx():
        yield cnx

    app.dependency_overrides[get_cnx] = override_cnx
    try:
        client = TestClient(app)
        reponse = client.post(
            "/auth/connexion",
            json={"email": "admin-api@exemple.invalid", "mot_de_passe": "Secret123!"},
        )
        assert reponse.status_code == 200, reponse.text
        jeton = reponse.json()["access_token"]
        assert reponse.json()["role"] == "ADMINISTRATEUR"

        en_tete = {"Authorization": f"Bearer {jeton}"}
        identite = client.get("/auth/moi", headers=en_tete)
        assert identite.status_code == 200, identite.text
        assert identite.json()["email"] == "admin-api@exemple.invalid"
        assert identite.json()["role"] == "ADMINISTRATEUR"

        assert client.get("/auth/moi").status_code == 401
        assert client.get("/auth/moi", headers={"Authorization": "Basic x"}).status_code == 401

        deconnexion = client.post("/auth/deconnexion", headers=en_tete)
        assert deconnexion.status_code == 200, deconnexion.text
        assert client.get("/auth/moi", headers=en_tete).status_code == 401
    finally:
        app.dependency_overrides.pop(get_cnx, None)


def test_api_connexion_refuse_mauvais_identifiants(cnx):
    creer_utilisateur(cnx, "admin-refus@exemple.invalid")

    def override_cnx():
        yield cnx

    app.dependency_overrides[get_cnx] = override_cnx
    try:
        reponse = TestClient(app).post(
            "/auth/connexion",
            json={"email": "admin-refus@exemple.invalid", "mot_de_passe": "incorrect"},
        )
        assert reponse.status_code == 401
        assert nb_sessions(cnx) == 0
    finally:
        app.dependency_overrides.pop(get_cnx, None)
