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


def code_recu(courriel) -> str:
    return re.search(r"est : ([0-9]{6})", courriel.corps).group(1)


def reinitialiser(http, email: str, code: str, mot_de_passe: str = NOUVEAU):
    return http.post(
        "/auth/mot-de-passe/reinitialiser",
        json={"email": email, "code": code, "nouveau_mot_de_passe": mot_de_passe},
    )


def autre_code(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"


def vieillir(moteur, email: str, duree: str) -> None:
    """Recule les codes de l'adresse dans le temps (délai d'une minute entre deux envois)."""
    with moteur.begin() as connexion:
        connexion.execute(
            text(
                "UPDATE verification_email SET date_creation = date_creation - "
                "CAST(:duree AS interval), date_expiration = date_expiration - "
                "CAST(:duree AS interval) WHERE email = :email"
            ),
            {"email": email, "duree": duree},
        )


def test_message_identique_compte_existant_ou_non(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    connu = demander(compte["http"], compte["email"])
    inconnu = demander(compte["http"], nouvel_email("fantome"))
    assert connu.status_code == inconnu.status_code == 202
    assert connu.json() == inconnu.json()
    assert [c.destinataire for c in boite_courriel.envoyes] == [compte["email"]]


def test_code_stocke_sous_forme_d_empreinte(nouveau_client, boite_courriel, moteur):
    compte = creer_compte(nouveau_client)
    demander(compte["http"], compte["email"])
    code = code_recu(boite_courriel.envoyes[-1])
    with moteur.connect() as connexion:
        valeurs = connexion.scalars(
            text("SELECT code_hash FROM verification_email WHERE email = :email"),
            {"email": compte["email"]},
        ).all()
    assert valeurs and all(len(valeur) == 64 and code != valeur for valeur in valeurs)


def test_reinitialisation_complete(nouveau_client, boite_courriel, moteur):
    compte = creer_compte(nouveau_client)
    connecte = compte["http"]
    demander(nouveau_client(), compte["email"])
    code = code_recu(boite_courriel.envoyes[-1])

    assert reinitialiser(nouveau_client(), compte["email"], code).status_code == 204

    # toutes les sessions sont fermées : il faut se reconnecter
    assert connecte.get("/profil").status_code == 401
    assert all(fermeture is not None for _, fermeture in sessions(moteur, compte["email"]))
    # notification et audit
    assert boite_courriel.envoyes[-1].sujet.endswith("votre mot de passe a été modifié")
    assert ("REINITIALISATION_MOT_DE_PASSE", None) in evenements(moteur, compte["email"])
    # l'ancien mot de passe ne marche plus, le nouveau oui
    assert connecter(nouveau_client(), compte["email"], MOT_DE_PASSE).status_code == 401
    assert connecter(nouveau_client(), compte["email"], NOUVEAU).status_code == 200


def test_code_a_usage_unique(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    demander(compte["http"], compte["email"])
    code = code_recu(boite_courriel.envoyes[-1])
    assert reinitialiser(compte["http"], compte["email"], code).status_code == 204
    reponse = reinitialiser(compte["http"], compte["email"], code, "Troisieme!essai9")
    assert reponse.status_code == 400


def test_seul_le_dernier_code_est_accepte(nouveau_client, boite_courriel, moteur):
    compte = creer_compte(nouveau_client)
    demander(compte["http"], compte["email"])
    ancien = code_recu(boite_courriel.envoyes[-1])
    vieillir(moteur, compte["email"], "2 minutes")
    demander(compte["http"], compte["email"])
    recent = code_recu(boite_courriel.envoyes[-1])
    if ancien != recent:  # une chance sur un million d'être égaux
        assert reinitialiser(compte["http"], compte["email"], ancien).status_code == 400
    assert reinitialiser(compte["http"], compte["email"], recent).status_code == 204


def test_code_expire(nouveau_client, boite_courriel, moteur):
    compte = creer_compte(nouveau_client)
    demander(compte["http"], compte["email"])
    code = code_recu(boite_courriel.envoyes[-1])
    vieillir(moteur, compte["email"], "16 minutes")
    assert reinitialiser(compte["http"], compte["email"], code).status_code == 400


def test_cinq_essais_au_plus(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    demander(compte["http"], compte["email"])
    code = code_recu(boite_courriel.envoyes[-1])
    for _ in range(5):
        refus = reinitialiser(compte["http"], compte["email"], autre_code(code))
        assert refus.status_code == 400
        assert "nouveau code" in refus.json()["detail"]
    assert reinitialiser(compte["http"], compte["email"], code).status_code == 400


def test_code_lie_a_l_adresse_et_a_l_usage(nouveau_client, boite_courriel):
    """Un code d'inscription ne change pas un mot de passe, et inversement."""
    compte, autre = creer_compte(nouveau_client), creer_compte(nouveau_client)
    http = compte["http"]
    demander(http, compte["email"])
    code = code_recu(boite_courriel.envoyes[-1])
    assert reinitialiser(http, autre["email"], code).status_code == 400
    confirmation = {"email": compte["email"], "code": code}
    assert http.post("/auth/verification-email/confirmer", json=confirmation).status_code == 400

    http.post("/auth/verification-email", json={"email": autre["email"]})
    code = code_recu(boite_courriel.envoyes[-1])
    assert reinitialiser(http, autre["email"], code).status_code == 400


def test_mot_de_passe_trop_court_422(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    demander(compte["http"], compte["email"])
    code = code_recu(boite_courriel.envoyes[-1])
    assert reinitialiser(compte["http"], compte["email"], code, "court").status_code == 422


def test_limites_identiques_compte_existant_ou_non(nouveau_client, boite_courriel, moteur):
    compte = creer_compte(nouveau_client)
    for email in (compte["email"], nouvel_email("fantome")):
        assert demander(compte["http"], email).status_code == 202
        refus = demander(compte["http"], email)
        assert refus.status_code == 429
        assert refus.headers["X-Code-Refus"] == "CODE_RECENT"
        for _ in range(4):
            vieillir(moteur, email, "2 minutes")
            assert demander(compte["http"], email).status_code == 202
        vieillir(moteur, email, "2 minutes")
        refus = demander(compte["http"], email)
        assert refus.status_code == 429
        assert refus.headers["X-Code-Refus"] == "TROP_DE_CODES"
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
    code = code_recu(boite_courriel.envoyes[-1])
    anonyme = nouveau_client()
    reinitialiser(anonyme, compte["email"], code)
    assert COOKIE not in anonyme.cookies  # la réinitialisation n'ouvre pas de session
