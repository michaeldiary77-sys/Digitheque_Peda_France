"""Tests de l'envoi d'e-mails (SMTP / Resend)."""

from __future__ import annotations

from email.message import EmailMessage
from types import SimpleNamespace

import httpx
import pytest

from app.services import courriel
from app.services.courriel import (
    Courriel,
    CourrielConsole,
    CourrielEchec,
    CourrielNonConfigure,
    CourrielResend,
    CourrielSMTP,
    envoi_courriel,
)


def test_console_par_defaut_en_developpement(monkeypatch):
    monkeypatch.setattr(
        courriel,
        "parametres",
        SimpleNamespace(
            environnement="developpement",
            smtp_hote="",
            email_expediteur="",
            courriel_prestataire="aucun",
        ),
    )
    assert isinstance(envoi_courriel(), CourrielConsole)


def test_non_configure_en_production_sans_prestataire(monkeypatch):
    monkeypatch.setattr(
        courriel,
        "parametres",
        SimpleNamespace(
            environnement="production",
            smtp_hote="",
            email_expediteur="",
            courriel_prestataire="aucun",
        ),
    )
    assert isinstance(envoi_courriel(), CourrielNonConfigure)


def test_smtp_selectionne_quand_configure(monkeypatch):
    monkeypatch.setattr(
        courriel,
        "parametres",
        SimpleNamespace(
            environnement="production",
            courriel_prestataire="smtp",
            smtp_hote="smtp.tem.scw.cloud",
            smtp_port=587,
            smtp_utilisateur="projet-id",
            smtp_mot_de_passe="secret",
            courriel_expediteur="no-reply@exemple.fr",
            courriel_expediteur_nom="AutoPed",
            smtp_tls=True,
        ),
    )
    envoi = envoi_courriel()
    assert isinstance(envoi, CourrielSMTP)
    assert envoi.hote == "smtp.tem.scw.cloud"


def test_courriel_smtp_construit_et_envoie_le_message(monkeypatch):
    envoye: dict[str, object] = {}

    class FauxSMTP:
        def __init__(self, hote, port, timeout=None):
            envoye["hote"] = hote
            envoye["port"] = port
            envoye["timeout"] = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def ehlo(self):
            envoye.setdefault("ehlo", 0)
            envoye["ehlo"] = int(envoye["ehlo"]) + 1

        def starttls(self):
            envoye["starttls"] = True

        def login(self, utilisateur, mot_de_passe):
            envoye["login"] = (utilisateur, mot_de_passe)

        def send_message(self, message: EmailMessage):
            envoye["message"] = message

    monkeypatch.setattr("smtplib.SMTP", FauxSMTP)

    expediteur = CourrielSMTP(
        hote="smtp.tem.scw.cloud",
        port=587,
        utilisateur="projet-id",
        mot_de_passe="secret",
        expediteur="no-reply@exemple.fr",
        nom_expediteur="AutoPed",
        tls=True,
    )
    expediteur.envoyer(Courriel("eleve@exemple.fr", "Sujet", "Corps secret"))

    assert envoye["hote"] == "smtp.tem.scw.cloud"
    assert envoye["port"] == 587
    assert envoye["starttls"] is True
    assert envoye["login"] == ("projet-id", "secret")
    message = envoye["message"]
    assert isinstance(message, EmailMessage)
    assert message["To"] == "eleve@exemple.fr"
    assert message["Subject"] == "Sujet"
    assert "no-reply@exemple.fr" in message["From"]
    assert "Corps secret" in message.get_content()


def test_resend_selectionne_quand_configure(monkeypatch):
    monkeypatch.setattr(
        courriel,
        "parametres",
        SimpleNamespace(
            environnement="production",
            courriel_prestataire="resend",
            resend_cle_api="re_test_123",
            courriel_expediteur="no-reply@exemple.fr",
            courriel_expediteur_nom="AutoPed",
            smtp_hote="",
        ),
    )
    envoi = envoi_courriel()
    assert isinstance(envoi, CourrielResend)
    assert envoi.cle_api == "re_test_123"


def test_courriel_resend_envoie_la_requete_api():
    capture: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        capture["url"] = str(request.url)
        capture["auth"] = request.headers.get("authorization")
        capture["json"] = __import__("json").loads(request.content.decode())
        return httpx.Response(200, json={"id": "abc123"})

    transport = httpx.MockTransport(handler)
    expediteur = CourrielResend(
        cle_api="re_test_123",
        expediteur="no-reply@exemple.fr",
        nom_expediteur="AutoPed",
        transport=transport,
    )
    expediteur.envoyer(Courriel("eleve@exemple.fr", "Sujet", "Corps secret"))

    assert capture["url"] == "https://api.resend.com/emails"
    assert capture["auth"] == "Bearer re_test_123"
    corps = capture["json"]
    assert corps["to"] == ["eleve@exemple.fr"]
    assert corps["subject"] == "Sujet"
    assert corps["text"] == "Corps secret"
    assert "no-reply@exemple.fr" in corps["from"]


def test_echec_smtp_ne_journalise_ni_adresse_ni_code(monkeypatch):
    def refuser(*args, **kwargs):
        raise OSError("connexion refusée")

    lignes: list[str] = []
    monkeypatch.setattr("smtplib.SMTP", refuser)
    monkeypatch.setattr(
        courriel.journal, "error", lambda message, *args: lignes.append(message % args)
    )
    expediteur = CourrielSMTP("smtp.exemple.fr", 587, "", "", "a@exemple.fr", "AutoPed", True)
    with pytest.raises(CourrielEchec):
        expediteur.envoyer(Courriel("eleve@exemple.fr", "123456 : votre code", "Corps"))
    assert lignes == ["SMTP : message non envoyé (OSError)."]
