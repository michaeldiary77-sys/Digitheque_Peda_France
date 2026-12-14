"""Envoi d'e-mails par l'API de Gmail (OAuth 2.0) et script d'autorisation."""

from __future__ import annotations

import base64
import email
import hashlib
import json
import logging
import urllib.parse
from dataclasses import replace
from email.header import decode_header, make_header

import httpx
import pytest

from app.config import parametres
from app.services.courriel import (
    Courriel,
    CourrielEchec,
    CourrielGmail,
    CourrielNonConfigure,
    envoi_courriel,
)
from scripts.gmail_autoriser import DROIT, adresse_autorisation, paire_pkce


@pytest.fixture(autouse=True)
def cache_vide(monkeypatch):
    CourrielGmail._cache.clear()
    monkeypatch.setattr(logging.getLogger("autoped.courriel"), "disabled", False)
    yield
    CourrielGmail._cache.clear()


class FauxGoogle:
    """Répond comme Google : jeton d'accès, puis envoi du message."""

    def __init__(self, jeton_statut=200, envoi_statut=200):
        self.jeton_statut = jeton_statut
        self.envoi_statut = envoi_statut
        self.jetons = []
        self.envois = []

    def __call__(self, requete: httpx.Request) -> httpx.Response:
        if str(requete.url) == CourrielGmail.URL_JETON:
            self.jetons.append(dict(urllib.parse.parse_qsl(requete.content.decode())))
            if self.jeton_statut != 200:
                return httpx.Response(
                    self.jeton_statut,
                    json={"error": "invalid_grant", "error_description": "Token has been expired"},
                )
            return httpx.Response(200, json={"access_token": "acces-1", "expires_in": 3599})
        self.envois.append(requete)
        if self.envoi_statut != 200:
            return httpx.Response(
                self.envoi_statut,
                json={"error": {"status": "PERMISSION_DENIED", "message": "x@gmail.com refusé"}},
            )
        return httpx.Response(200, json={"id": "m1"})


def gmail(google: FauxGoogle) -> CourrielGmail:
    return CourrielGmail(
        "client.apps.googleusercontent.com",
        "secret-client",
        "jeton-rafraichissement",
        "ecole.autoped@gmail.com",
        "AutoPed",
        httpx.MockTransport(google),
    )


def test_envoi_message_mime_et_jeton_reutilise():
    google = FauxGoogle()
    envoi = gmail(google)
    envoi.envoyer(
        Courriel("eleve@exemple.fr", "123456 : votre code AutoPed", "Votre code : 123456")
    )
    envoi.envoyer(Courriel("parent@exemple.fr", "Accord parental", "Bonjour"))

    assert len(google.jetons) == 1  # jeton d'accès gardé en mémoire
    assert google.jetons[0] == {
        "grant_type": "refresh_token",
        "client_id": "client.apps.googleusercontent.com",
        "client_secret": "secret-client",
        "refresh_token": "jeton-rafraichissement",
    }
    requete = google.envois[0]
    assert str(requete.url) == CourrielGmail.URL_ENVOI
    assert requete.headers["Authorization"] == "Bearer acces-1"
    brut = base64.urlsafe_b64decode(json.loads(requete.content)["raw"])
    message = email.message_from_bytes(brut)
    assert str(make_header(decode_header(message["From"]))) == "AutoPed <ecole.autoped@gmail.com>"
    assert message["To"] == "eleve@exemple.fr"
    assert str(make_header(decode_header(message["Subject"]))) == "123456 : votre code AutoPed"
    assert "Votre code : 123456" in message.get_payload(decode=True).decode()


def test_jeton_de_rafraichissement_refuse(caplog):
    google = FauxGoogle(jeton_statut=400)
    with caplog.at_level("ERROR", logger="autoped.courriel"), pytest.raises(CourrielEchec):
        gmail(google).envoyer(Courriel("eleve@exemple.fr", "s", "code 123456"))
    assert "invalid_grant" in caplog.text and google.envois == []
    for secret in ("secret-client", "jeton-rafraichissement", "123456", "eleve@exemple.fr"):
        assert secret not in caplog.text


def test_envoi_refuse_par_gmail_adresse_masquee(caplog):
    google = FauxGoogle(envoi_statut=403)
    with caplog.at_level("ERROR", logger="autoped.courriel"), pytest.raises(CourrielEchec):
        gmail(google).envoyer(Courriel("eleve@exemple.fr", "s", "c"))
    assert "statut 403" in caplog.text and "PERMISSION_DENIED" in caplog.text
    assert "<adresse>" in caplog.text and "x@gmail.com" not in caplog.text


def test_jeton_acces_redemande_apres_un_401():
    google = FauxGoogle(envoi_statut=401)
    envoi = gmail(google)
    with pytest.raises(CourrielEchec):
        envoi.envoyer(Courriel("a@exemple.fr", "s", "c"))
    google.envoi_statut = 200
    envoi.envoyer(Courriel("a@exemple.fr", "s", "c"))
    assert len(google.jetons) == 2


def test_google_injoignable():
    def panne(requete):
        raise httpx.ConnectError("injoignable")

    envoi = CourrielGmail("c", "s", "r", "e@gmail.com", "A", httpx.MockTransport(panne))
    with pytest.raises(CourrielEchec):
        envoi.envoyer(Courriel("a@exemple.fr", "s", "c"))


def test_choix_du_prestataire_gmail(monkeypatch):
    def avec(**reglages):
        monkeypatch.setattr("app.services.courriel.parametres", replace(parametres, **reglages))
        return envoi_courriel()

    complet = dict(
        courriel_prestataire="gmail",
        gmail_client_id="c.apps.googleusercontent.com",
        gmail_client_secret="s",
        gmail_jeton_rafraichissement="r",
        courriel_expediteur="e@gmail.com",
    )
    assert isinstance(avec(**complet), CourrielGmail)
    assert isinstance(avec(**{**complet, "gmail_jeton_rafraichissement": ""}), CourrielNonConfigure)


# ---- script d'autorisation (scripts/gmail_autoriser.py)


def test_pkce_et_adresse_d_autorisation():
    verificateur, defi = paire_pkce()
    attendu = base64.urlsafe_b64encode(hashlib.sha256(verificateur.encode()).digest())
    assert defi == attendu.decode().rstrip("=")

    adresse = adresse_autorisation(
        "c.apps.googleusercontent.com", "http://127.0.0.1:5000", "e", defi
    )
    requete = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(adresse).query))
    assert requete["scope"] == DROIT == "https://www.googleapis.com/auth/gmail.send"
    assert requete["access_type"] == "offline" and requete["prompt"] == "consent"
    assert requete["code_challenge_method"] == "S256" and requete["code_challenge"] == defi
    assert requete["redirect_uri"] == "http://127.0.0.1:5000" and requete["state"] == "e"
