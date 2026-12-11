"""Sprint 3 — scénario DS_06 : mot de passe oublié (C3, C72, US-INS-12)."""

from __future__ import annotations

import re

from sqlalchemy import text

from tests.test_connexion import COOKIE, connecter, evenements, sessions
from tests.test_inscription import MOT_DE_PASSE, nouvel_email
from tests.test_profils import creer_compte

NOUVEAU = "Nouveau!motdepasse7"


def demander(http, email: str):
    return http.post("/auth/mot-de-passe/demande", json={"email": email})


def jeton_du_lien(courriel) -> str:
    return re.search(r"/reinitialiser/(\S+)", courriel.corps).group(1)


def reinitialiser(http, jeton: str, mot_de_passe: str = NOUVEAU):
    return http.post(
        "/auth/mot-de-passe/reinitialiser",
        json={"jeton": jeton, "nouveau_mot_de_passe": mot_de_passe},
    )


def test_message_identique_compte_existant_ou_non(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    connu = demander(compte["http"], compte["email"])
    inconnu = demander(compte["http"], nouvel_email("fantome"))
    assert connu.status_code == inconnu.status_code == 202
    assert connu.json() == inconnu.json()
    assert [c.destinataire for c in boite_courriel.envoyes] == [compte["email"]]


def test_jeton_stocke_sous_forme_d_empreinte(nouveau_client, boite_courriel, moteur):
    compte = creer_compte(nouveau_client)
    demander(compte["http"], compte["email"])
    jeton = jeton_du_lien(boite_courriel.envoyes[-1])
    with moteur.connect() as connexion:
        valeurs = connexion.scalars(text("SELECT valeur_hash FROM jeton_reinitialisation")).all()
    assert jeton not in valeurs
    assert all(len(valeur) == 64 for valeur in valeurs)


def test_reinitialisation_complete(nouveau_client, boite_courriel, moteur):
    compte = creer_compte(nouveau_client)
    connecte = compte["http"]
    demander(nouveau_client(), compte["email"])
    jeton = jeton_du_lien(boite_courriel.envoyes[-1])

    assert reinitialiser(nouveau_client(), jeton).status_code == 204

    # toutes les sessions sont fermées : il faut se reconnecter
    assert connecte.get("/profil").status_code == 401
    assert all(fermeture is not None for _, fermeture in sessions(moteur, compte["email"]))
    # notification et audit
    assert boite_courriel.envoyes[-1].sujet.endswith("votre mot de passe a été modifié")
    assert ("REINITIALISATION_MOT_DE_PASSE", None) in evenements(moteur, compte["email"])
    # l'ancien mot de passe ne marche plus, le nouveau oui
    assert connecter(nouveau_client(), compte["email"], MOT_DE_PASSE).status_code == 401
    assert connecter(nouveau_client(), compte["email"], NOUVEAU).status_code == 200


def test_lien_a_usage_unique(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    demander(compte["http"], compte["email"])
    jeton = jeton_du_lien(boite_courriel.envoyes[-1])
    assert reinitialiser(compte["http"], jeton).status_code == 204
    reponse = reinitialiser(compte["http"], jeton, "Troisieme!essai9")
    assert reponse.status_code == 400


def test_nouvelle_demande_invalide_l_ancien_lien(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    demander(compte["http"], compte["email"])
    ancien = jeton_du_lien(boite_courriel.envoyes[-1])
    demander(compte["http"], compte["email"])
    recent = jeton_du_lien(boite_courriel.envoyes[-1])
    assert reinitialiser(compte["http"], ancien).status_code == 400
    assert reinitialiser(compte["http"], recent).status_code == 204


def test_lien_expire(nouveau_client, boite_courriel, moteur):
    compte = creer_compte(nouveau_client)
    demander(compte["http"], compte["email"])
    jeton = jeton_du_lien(boite_courriel.envoyes[-1])
    with moteur.begin() as connexion:
        connexion.execute(
            text(
                "UPDATE jeton_reinitialisation SET date_expiration = now() - interval '1 minute' "
                "WHERE id_utilisateur = (SELECT id_utilisateur FROM utilisateur "
                "WHERE email = :email)"
            ),
            {"email": compte["email"]},
        )
    assert reinitialiser(compte["http"], jeton).status_code == 400


def test_lien_inconnu_400(client):
    reponse = reinitialiser(client, "x" * 43)
    assert reponse.status_code == 400
    assert "nouvelle demande" in reponse.json()["detail"]


def test_mot_de_passe_trop_court_422(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    demander(compte["http"], compte["email"])
    jeton = jeton_du_lien(boite_courriel.envoyes[-1])
    assert reinitialiser(compte["http"], jeton, "court").status_code == 422


def test_limite_de_demandes_par_heure(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    for _ in range(7):
        assert demander(compte["http"], compte["email"]).status_code == 202
    assert len(boite_courriel.envoyes) == 5


def test_compte_suspendu_ne_recoit_rien(nouveau_client, boite_courriel, moteur):
    compte = creer_compte(nouveau_client)
    with moteur.begin() as connexion:
        connexion.execute(
            text("UPDATE utilisateur SET statut_compte = 'SUSPENDU' WHERE email = :email"),
            {"email": compte["email"]},
        )
    assert demander(compte["http"], compte["email"]).status_code == 202
    assert boite_courriel.envoyes == []


def test_cookie_absent_apres_reinitialisation(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    demander(compte["http"], compte["email"])
    jeton = jeton_du_lien(boite_courriel.envoyes[-1])
    anonyme = nouveau_client()
    reinitialiser(anonyme, jeton)
    assert COOKIE not in anonyme.cookies  # la réinitialisation n'ouvre pas de session
