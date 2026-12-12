"""Sprint 2 — scénario DS_01 : inscription minimale (C63, C65, H3, ADR-06, ADR-09)."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import text

MOT_DE_PASSE = "Motdepasse!42"


def nouvel_email(prefixe: str = "visiteur") -> str:
    return f"{prefixe}-{uuid4().hex[:10]}@exemple.invalid"


def inscription(email: str | None = None, **champs) -> dict:
    return {
        "email": email or nouvel_email(),
        "mot_de_passe": MOT_DE_PASSE,
        "nom": "Rakoto",
        "prenom": "Aina",
        "role": "APPRENANT",
        "consentement_rgpd": True,
        **champs,
    }


def test_inscription_reussie(client):
    reponse = client.post("/auth/inscription", json=inscription())
    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["statut_compte"] == "EN_ATTENTE_ACTIVATION"
    assert corps["profil_complet"] is False
    assert corps["role"] == "APPRENANT"
    assert "mot_de_passe" not in corps and "mot_de_passe_hash" not in corps


def test_mot_de_passe_stocke_en_argon2id(client, moteur):
    email = nouvel_email()
    client.post("/auth/inscription", json=inscription(email))
    with moteur.connect() as connexion:
        empreinte = connexion.scalar(
            text("SELECT mot_de_passe_hash FROM utilisateur WHERE email = :e"), {"e": email}
        )
    assert empreinte.startswith("$argon2id$")
    assert "Motdepasse!42" not in empreinte


def test_email_stocke_en_minuscules(client):
    email = nouvel_email().upper().replace(".INVALID", ".invalid")
    corps = client.post("/auth/inscription", json=inscription(email)).json()
    assert corps["email"] == email.lower()


def test_email_deja_utilise_409(client):
    email = nouvel_email()
    assert client.post("/auth/inscription", json=inscription(email)).status_code == 201
    doublon = client.post("/auth/inscription", json=inscription(email.upper()))
    assert doublon.status_code == 409


def test_role_non_libre_refuse_422(client):
    reponse = client.post("/auth/inscription", json=inscription(role="CONCEPTEUR"))
    assert reponse.status_code == 422


def test_champ_manquant_refuse_422(client):
    donnees = inscription()
    del donnees["nom"]
    assert client.post("/auth/inscription", json=donnees).status_code == 422


def test_nom_vide_refuse_422(client):
    assert client.post("/auth/inscription", json=inscription(nom="   ")).status_code == 422


def test_mot_de_passe_trop_court_422(client):
    assert (
        client.post("/auth/inscription", json=inscription(mot_de_passe="court")).status_code == 422
    )


def test_email_mal_forme_422(client):
    assert client.post("/auth/inscription", json=inscription("pas-un-email")).status_code == 422


def test_champ_supplementaire_refuse_422(client):
    # C63 : seules les 5 informations d'inscription sont acceptées.
    reponse = client.post("/auth/inscription", json=inscription(date_naissance="2012-01-01"))
    assert reponse.status_code == 422
