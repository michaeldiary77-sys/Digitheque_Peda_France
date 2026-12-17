"""Vérification de l'adresse e-mail par code avant l'inscription."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import parametres
from app.services.courriel import (
    Courriel,
    CourrielBrevo,
    CourrielConsole,
    CourrielEchec,
    CourrielNonConfigure,
    envoi_courriel,
)
from scripts.purge import purger

MOT_DE_PASSE = "Motdepasse!42"


@pytest.fixture(autouse=True)
def verification_obligatoire(monkeypatch):
    monkeypatch.setattr(
        "app.routers.auth.parametres", replace(parametres, verification_email_obligatoire=True)
    )


def nouvel_email() -> str:
    return f"verif-{uuid4().hex[:10]}@exemple.invalid"


def inscription(email: str, jeton: str | None = None) -> dict:
    donnees = {
        "email": email,
        "mot_de_passe": MOT_DE_PASSE,
        "nom": "Rakoto",
        "prenom": "Aina",
        "role": "APPRENANT",
        "consentement_rgpd": True,
    }
    if jeton is not None:
        donnees["jeton_verification_email"] = jeton
    return donnees


def code_recu(boite) -> str:
    return re.search(r"\b([0-9]{6})\b", boite.envoyes[-1].corps).group(1)


def jeton_pour(client, boite, email: str) -> str:
    assert client.post("/auth/verification-email", json={"email": email}).status_code == 202
    reponse = client.post(
        "/auth/verification-email/confirmer", json={"email": email, "code": code_recu(boite)}
    )
    assert reponse.status_code == 200
    return reponse.json()["jeton_verification_email"]


def test_parcours_complet_code_puis_inscription(client, boite_courriel):
    email = nouvel_email()
    reponse = client.post("/auth/verification-email", json={"email": email.upper()})
    assert reponse.status_code == 202
    assert reponse.json()["validite_minutes"] == 15
    message = boite_courriel.envoyes[-1]
    assert message.destinataire == email  # adresse normalisée en minuscules
    code = code_recu(boite_courriel)
    assert code in message.sujet and code not in reponse.text

    confirme = client.post(
        "/auth/verification-email/confirmer", json={"email": email, "code": code}
    )
    assert confirme.status_code == 200
    jeton = confirme.json()["jeton_verification_email"]

    assert client.post("/auth/inscription", json=inscription(email, jeton)).status_code == 201
    # Le jeton ne sert qu'une fois.
    autre = nouvel_email()
    assert client.post("/auth/inscription", json=inscription(autre, jeton)).status_code == 400


def test_inscription_refusee_sans_adresse_verifiee(client, boite_courriel):
    email = nouvel_email()
    sans = client.post("/auth/inscription", json=inscription(email))
    assert sans.status_code == 400 and "non vérifiée" in sans.json()["detail"]
    faux = client.post("/auth/inscription", json=inscription(email, "x" * 43))
    assert faux.status_code == 400


def test_jeton_d_une_autre_adresse_refuse(client, boite_courriel):
    jeton = jeton_pour(client, boite_courriel, nouvel_email())
    assert (
        client.post("/auth/inscription", json=inscription(nouvel_email(), jeton)).status_code == 400
    )


def test_cinq_essais_au_plus(client, boite_courriel):
    email = nouvel_email()
    client.post("/auth/verification-email", json={"email": email})
    code = code_recu(boite_courriel)
    faux = "000000" if code != "000000" else "111111"
    for _ in range(5):
        reponse = client.post(
            "/auth/verification-email/confirmer", json={"email": email, "code": faux}
        )
        assert reponse.status_code == 400
    juste = client.post("/auth/verification-email/confirmer", json={"email": email, "code": code})
    assert juste.status_code == 400  # bloqué, même avec le bon code
    assert "Renvoyer le code" in juste.json()["detail"]


def test_code_expire(client, boite_courriel, moteur):
    email = nouvel_email()
    client.post("/auth/verification-email", json={"email": email})
    with moteur.begin() as connexion:
        connexion.execute(
            text(
                "UPDATE verification_email SET date_expiration = now() - interval '1 minute'"
                " WHERE email = :e"
            ),
            {"e": email},
        )
    reponse = client.post(
        "/auth/verification-email/confirmer",
        json={"email": email, "code": code_recu(boite_courriel)},
    )
    assert reponse.status_code == 400


def test_renvoi_limite_et_codes_encore_valables_acceptes(client, boite_courriel, moteur):
    email = nouvel_email()
    client.post("/auth/verification-email", json={"email": email})
    premier = code_recu(boite_courriel)
    trop_tot = client.post("/auth/verification-email", json={"email": email})
    assert trop_tot.status_code == 429 and int(trop_tot.headers["Retry-After"]) >= 1
    assert trop_tot.headers["X-Code-Refus"] == "CODE_RECENT"
    assert "utilisez-le" in trop_tot.json()["detail"]

    with moteur.begin() as connexion:  # une minute plus tard
        connexion.execute(
            text(
                "UPDATE verification_email SET date_creation = date_creation - interval '2 minutes'"
                " WHERE email = :e"
            ),
            {"e": email},
        )
    assert client.post("/auth/verification-email", json={"email": email}).status_code == 202
    second = code_recu(boite_courriel)
    for code in (premier, second):  # les deux e-mails sont dans la boîte : chacun marche
        reponse = client.post(
            "/auth/verification-email/confirmer", json={"email": email, "code": code}
        )
        assert reponse.status_code == 200
    jeton = reponse.json()["jeton_verification_email"]
    assert client.post("/auth/inscription", json=inscription(email, jeton)).status_code == 201
    # Compte créé : plus aucun code de cette adresse ne sert.
    for code in (premier, second):
        reponse = client.post(
            "/auth/verification-email/confirmer", json={"email": email, "code": code}
        )
        assert reponse.status_code == 400 and "plus valable" in reponse.json()["detail"]


def test_code_juste_reste_utilisable_si_la_creation_a_echoue(client, boite_courriel):
    email = nouvel_email()
    premier_jeton = jeton_pour(client, boite_courriel, email)
    refuse = inscription(email, premier_jeton) | {"mot_de_passe": "court"}
    assert client.post("/auth/inscription", json=refuse).status_code == 422

    reponse = client.post(
        "/auth/verification-email/confirmer",
        json={"email": email, "code": code_recu(boite_courriel)},
    )
    assert reponse.status_code == 200
    jeton = reponse.json()["jeton_verification_email"]
    assert (
        client.post("/auth/inscription", json=inscription(email, premier_jeton)).status_code == 400
    )
    assert client.post("/auth/inscription", json=inscription(email, jeton)).status_code == 201


def test_code_bloque_ou_confirme_n_empeche_pas_d_en_demander_un_autre(client, boite_courriel):
    email = nouvel_email()
    jeton_pour(client, boite_courriel, email)
    assert client.post("/auth/verification-email", json={"email": email}).status_code == 202
    code = code_recu(boite_courriel)
    faux = "000000" if code != "000000" else "111111"
    for _ in range(5):
        client.post("/auth/verification-email/confirmer", json={"email": email, "code": faux})
    jeton_pour(client, boite_courriel, email)  # nouveau code aussitôt, et il marche


def test_code_mal_forme_refuse(client):
    reponse = client.post(
        "/auth/verification-email/confirmer", json={"email": nouvel_email(), "code": "12ab56"}
    )
    assert reponse.status_code == 422


def test_sans_prestataire_en_production_l_inscription_est_fermee(client):
    from app.main import app

    app.dependency_overrides[envoi_courriel] = CourrielNonConfigure
    try:
        reponse = client.post("/auth/verification-email", json={"email": nouvel_email()})
    finally:
        app.dependency_overrides.pop(envoi_courriel, None)
    assert reponse.status_code == 503


def test_echec_du_prestataire_donne_503_sans_code_enregistre(client, moteur):
    from app.main import app

    class EnPanne:
        def envoyer(self, courriel):
            raise CourrielEchec

    email = nouvel_email()
    app.dependency_overrides[envoi_courriel] = EnPanne
    try:
        reponse = client.post("/auth/verification-email", json={"email": email})
    finally:
        app.dependency_overrides.pop(envoi_courriel, None)
    assert reponse.status_code == 503
    with moteur.connect() as connexion:
        nombre = connexion.execute(
            text("SELECT count(*) FROM verification_email WHERE email = :e"), {"e": email}
        ).scalar_one()
    assert nombre == 0


def test_purge_des_verifications_anciennes(client, boite_courriel, moteur):
    email = nouvel_email()
    client.post("/auth/verification-email", json={"email": email})
    with Session(moteur) as session:
        bilan = purger(session, datetime.now(UTC) + timedelta(days=2))
    assert bilan.verifications >= 1
    with moteur.connect() as connexion:
        reste = connexion.execute(
            text("SELECT count(*) FROM verification_email WHERE email = :e"), {"e": email}
        ).scalar_one()
    assert reste == 0


# ---- prestataire Brevo et choix du prestataire


def test_brevo_envoie_par_son_api():
    recues = []

    def repondre(requete: httpx.Request) -> httpx.Response:
        recues.append(requete)
        return httpx.Response(201, json={"messageId": "x"})

    brevo = CourrielBrevo(
        "cle-de-test", "noreply@exemple.fr", "AutoPed", httpx.MockTransport(repondre)
    )
    brevo.envoyer(Courriel("eleve@exemple.fr", "Sujet", "Corps"))
    requete = recues[0]
    assert str(requete.url) == CourrielBrevo.URL
    assert requete.headers["api-key"] == "cle-de-test"
    corps = json.loads(requete.content)
    assert corps["sender"] == {"name": "AutoPed", "email": "noreply@exemple.fr"}
    assert corps["to"] == [{"email": "eleve@exemple.fr"}]
    assert corps["subject"] == "Sujet" and corps["textContent"] == "Corps"


def test_brevo_refus_ou_panne_leve_courriel_echec():
    refus = CourrielBrevo(
        "cle", "noreply@exemple.fr", "AutoPed", httpx.MockTransport(lambda r: httpx.Response(401))
    )
    with pytest.raises(CourrielEchec):
        refus.envoyer(Courriel("a@exemple.fr", "s", "c"))

    def panne(requete):
        raise httpx.ConnectError("injoignable")

    with pytest.raises(CourrielEchec):
        CourrielBrevo("cle", "n@exemple.fr", "A", httpx.MockTransport(panne)).envoyer(
            Courriel("a@exemple.fr", "s", "c")
        )


def test_choix_du_prestataire(monkeypatch):
    def avec(**reglages):
        monkeypatch.setattr("app.services.courriel.parametres", replace(parametres, **reglages))
        return envoi_courriel()

    assert isinstance(
        avec(courriel_prestataire="brevo", brevo_cle_api="k", courriel_expediteur="n@exemple.fr"),
        CourrielBrevo,
    )
    incomplet = avec(courriel_prestataire="brevo", brevo_cle_api="", courriel_expediteur="")
    assert isinstance(incomplet, CourrielNonConfigure)
    assert isinstance(
        avec(courriel_prestataire="aucun", environnement="production"), CourrielNonConfigure
    )
    assert isinstance(
        avec(courriel_prestataire="aucun", environnement="developpement"), CourrielConsole
    )


def test_raison_du_refus_brevo_journalisee_sans_adresse(caplog, monkeypatch):
    # Les migrations des tests (fileConfig d'Alembic) désactivent les journaux existants.
    monkeypatch.setattr(logging.getLogger("autoped.courriel"), "disabled", False)
    reponse = {"code": "invalid_parameter", "message": "sender a.b@gmail.com is not valid"}
    refus = CourrielBrevo(
        "cle-secrete",
        "a.b@gmail.com",
        "AutoPed",
        httpx.MockTransport(lambda r: httpx.Response(400, json=reponse)),
    )
    with caplog.at_level("ERROR", logger="autoped.courriel"), pytest.raises(CourrielEchec):
        refus.envoyer(Courriel("eleve@exemple.fr", "Code 123456", "Votre code : 123456"))
    journal = caplog.text
    assert "statut 400" in journal and "invalid_parameter" in journal
    assert "is not valid" in journal and "<adresse>" in journal
    for secret in ("a.b@gmail.com", "eleve@exemple.fr", "123456", "cle-secrete"):
        assert secret not in journal


def test_cinq_codes_par_heure_au_plus(client, boite_courriel, moteur):
    email = nouvel_email()
    for _ in range(5):
        assert client.post("/auth/verification-email", json={"email": email}).status_code == 202
        with moteur.begin() as connexion:  # chaque envoi « vieillit » de 2 minutes
            connexion.execute(
                text(
                    "UPDATE verification_email"
                    " SET date_creation = date_creation - interval '2 minutes'"
                    " WHERE email = :e"
                ),
                {"e": email},
            )
    refus = client.post("/auth/verification-email", json={"email": email})
    assert refus.status_code == 429
    assert refus.headers["X-Code-Refus"] == "TROP_DE_CODES"
    assert "5 par heure" in refus.json()["detail"] and "min" in refus.json()["detail"]
