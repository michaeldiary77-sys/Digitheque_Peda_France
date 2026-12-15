"""Tests de l'envoi d'e-mails (SMTP / Scaleway TEM)."""

from __future__ import annotations

from email.message import EmailMessage
from types import SimpleNamespace

from app.services import courriel
from app.services.courriel import (
    Courriel,
    CourrielConsole,
    CourrielNonConfigure,
    CourrielSMTP,
    envoi_courriel,
)


def test_console_par_defaut_en_developpement(monkeypatch):
    monkeypatch.setattr(
        courriel,
        "parametres",
        SimpleNamespace(environnement="developpement", smtp_hote="", email_expediteur=""),
    )
    assert isinstance(envoi_courriel(), CourrielConsole)


def test_non_configure_en_production_sans_smtp(monkeypatch):
    monkeypatch.setattr(
        courriel,
        "parametres",
        SimpleNamespace(environnement="production", smtp_hote="", email_expediteur=""),
    )
    assert isinstance(envoi_courriel(), CourrielNonConfigure)


def test_smtp_selectionne_quand_configure(monkeypatch):
    monkeypatch.setattr(
        courriel,
        "parametres",
        SimpleNamespace(
            environnement="production",
            smtp_hote="smtp.tem.scw.cloud",
            smtp_port=587,
            smtp_utilisateur="projet-id",
            smtp_mot_de_passe="secret",
            email_expediteur="no-reply@exemple.fr",
            email_nom_expediteur="AutoPed",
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
