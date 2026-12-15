"""Envoi d'e-mails derrière une interface simple (H1 : e-mail pour le moment).

Prestataires supportés (COURRIEL_PRESTATAIRE) :
- « resend » : API web de Resend (recommandé, simple)
- « brevo »  : API web de Brevo
- « gmail »  : API web de Gmail (OAuth2, gmail.send)
- « smtp »   : SMTP standard (ex. Scaleway Transactional Email)
- « aucun »  : console en développement, rien en production

Sans prestataire configuré, le message s'affiche dans la console en développement
(plan de sprints, S3) ; en production, rien n'est envoyé. Le contenu n'est jamais écrit
dans les journaux : un lien de réinitialisation ou un code de vérification est un secret.
"""

from __future__ import annotations

import base64
import hashlib
import logging
import re
import smtplib
import threading
import time
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr
from typing import Protocol

import httpx

from app.config import parametres

journal = logging.getLogger("autoped.courriel")


@dataclass(frozen=True)
class Courriel:
    destinataire: str
    sujet: str
    corps: str


class EnvoiCourriel(Protocol):
    def envoyer(self, courriel: Courriel) -> None: ...


class CourrielConsole:
    """Développement : le message complet s'affiche dans la console d'Uvicorn."""

    def envoyer(self, courriel: Courriel) -> None:
        print(
            f"\n--- E-mail (développement) ---\nÀ : {courriel.destinataire}\n"
            f"Objet : {courriel.sujet}\n\n{courriel.corps}\n------------------------------\n",
            flush=True,
        )


class CourrielEchec(Exception):
    """Le prestataire a refusé le message ou ne répond pas (le contenu n'est pas journalisé)."""


class CourrielBrevo:
    """Envoi par l'API transactionnelle de Brevo (prestataire européen, RGPD)."""

    URL = "https://api.brevo.com/v3/smtp/email"

    def __init__(
        self,
        cle_api: str,
        expediteur: str,
        nom_expediteur: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.cle_api = cle_api
        self.expediteur = expediteur
        self.nom_expediteur = nom_expediteur
        self.transport = transport  # remplacé dans les tests

    def envoyer(self, courriel: Courriel) -> None:
        corps = {
            "sender": {"name": self.nom_expediteur, "email": self.expediteur},
            "to": [{"email": courriel.destinataire}],
            "subject": courriel.sujet,
            "textContent": courriel.corps,
        }
        entetes = {"api-key": self.cle_api, "accept": "application/json"}
        try:
            with httpx.Client(transport=self.transport, timeout=10) as client:
                reponse = client.post(self.URL, json=corps, headers=entetes)
        except httpx.HTTPError as erreur:
            journal.error("Brevo injoignable : message non envoyé.")
            raise CourrielEchec from erreur
        if reponse.status_code >= 300:
            journal.error(
                "Brevo a refusé le message (statut %s) : %s",
                reponse.status_code,
                raison_brevo(reponse),
            )
            raise CourrielEchec


ADRESSE = re.compile(r"[^\s@<>\"']+@[^\s@<>\"']+")


def raison_brevo(reponse: httpx.Response) -> str:
    """Raison donnée par Brevo (`code` et `message`), adresses e-mail masquées : le journal
    ne contient ni le contenu du message, ni de donnée personnelle, ni la clé."""
    try:
        corps = reponse.json()
    except ValueError:
        return "réponse illisible"
    if not isinstance(corps, dict):
        return "réponse inattendue"
    raison = f"{corps.get('code', '?')} — {corps.get('message', '')}"
    return ADRESSE.sub("<adresse>", raison)[:300]






class CourrielResend:
    """Envoi réel par l'API web de Resend (HTTPS, adapté aux hébergeurs qui bloquent le SMTP)."""

    URL = "https://api.resend.com/emails"

    def __init__(
        self,
        cle_api: str,
        expediteur: str,
        nom_expediteur: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.cle_api = cle_api
        self.expediteur = expediteur
        self.nom_expediteur = nom_expediteur
        self.transport = transport  # remplacé dans les tests

    def envoyer(self, courriel: Courriel) -> None:
        corps = {
            "from": formataddr((self.nom_expediteur, self.expediteur)),
            "to": [courriel.destinataire],
            "subject": courriel.sujet,
            "text": courriel.corps,
        }
        entetes = {
            "Authorization": f"Bearer {self.cle_api}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(transport=self.transport, timeout=10) as client:
                reponse = client.post(self.URL, json=corps, headers=entetes)
        except httpx.HTTPError as erreur:
            journal.error("Resend injoignable : message non envoyé.")
            raise CourrielEchec from erreur
        if reponse.status_code >= 300:
            journal.error(
                "Resend a refusé le message (statut %s) : %s",
                reponse.status_code,
                raison_resend(reponse),
            )
            raise CourrielEchec


def raison_resend(reponse: httpx.Response) -> str:
    """Raison donnée par Resend, adresses masquées ; ni corps ni clé."""
    try:
        corps = reponse.json()
    except ValueError:
        return "réponse illisible"
    if isinstance(corps, dict):
        message = corps.get("message") or corps.get("name") or str(corps)
    else:
        message = str(corps)
    return ADRESSE.sub("<adresse>", str(message))[:300]
class CourrielSMTP:
    """Envoi réel via un serveur SMTP (ex. Scaleway Transactional Email).

    TLS est activé par défaut (STARTTLS sur le port 587). Le secret (mot de passe / corps)
    n'est jamais journalisé.
    """

    def __init__(
        self,
        hote: str,
        port: int,
        utilisateur: str,
        mot_de_passe: str,
        expediteur: str,
        nom_expediteur: str,
        tls: bool,
    ) -> None:
        self.hote = hote
        self.port = port
        self.utilisateur = utilisateur
        self.mot_de_passe = mot_de_passe
        self.expediteur = expediteur
        self.nom_expediteur = nom_expediteur
        self.tls = tls

    def envoyer(self, courriel: Courriel) -> None:
        message = EmailMessage()
        message["Subject"] = courriel.sujet
        message["From"] = formataddr((self.nom_expediteur, self.expediteur))
        message["To"] = courriel.destinataire
        message.set_content(courriel.corps)

        try:
            with smtplib.SMTP(self.hote, self.port, timeout=30) as client:
                client.ehlo()
                if self.tls:
                    client.starttls()
                    client.ehlo()
                if self.utilisateur:
                    client.login(self.utilisateur, self.mot_de_passe)
                client.send_message(message)
        except Exception as erreur:
            # Pas de corps ni d'identifiants dans le journal : le message contient un secret.
            journal.error(
                "SMTP a refusé le message (destinataire=%s, sujet=%s).",
                courriel.destinataire,
                courriel.sujet,
            )
            raise CourrielEchec from erreur
class CourrielGmail:
    """Envoi par l'API de Gmail avec le compte Google de l'expéditeur (OAuth 2.0).

    Le jeton d'accès (une heure) est obtenu à partir du jeton de rafraîchissement, puis gardé
    en mémoire jusqu'à quelques minutes de son expiration. Le message part vraiment de Gmail :
    il n'est donc pas refusé comme un expéditeur @gmail.com envoyé par un autre service."""

    URL_JETON = "https://oauth2.googleapis.com/token"
    URL_ENVOI = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
    _cache: dict[str, tuple[str, float]] = {}
    _verrou = threading.Lock()

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        jeton_rafraichissement: str,
        expediteur: str,
        nom_expediteur: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.jeton_rafraichissement = jeton_rafraichissement
        self.expediteur = expediteur
        self.nom_expediteur = nom_expediteur
        self.transport = transport  # remplacé dans les tests
        self.cle_cache = hashlib.sha256(
            f"{client_id}:{jeton_rafraichissement}".encode()
        ).hexdigest()

    def _jeton_acces(self, client: httpx.Client) -> str:
        with self._verrou:
            jeton, expiration = self._cache.get(self.cle_cache, ("", 0.0))
            if jeton and expiration > time.monotonic() + 300:
                return jeton
            reponse = client.post(
                self.URL_JETON,
                data={
                    "grant_type": "refresh_token",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "refresh_token": self.jeton_rafraichissement,
                },
            )
            if reponse.status_code >= 300:
                journal.error(
                    "Google a refusé le jeton de rafraîchissement (statut %s) : %s",
                    reponse.status_code,
                    raison_google(reponse),
                )
                raise CourrielEchec
            corps = reponse.json()
            jeton = corps["access_token"]
            self._cache[self.cle_cache] = (
                jeton,
                time.monotonic() + int(corps.get("expires_in", 3600)),
            )
            return jeton

    def _brut(self, courriel: Courriel) -> str:
        message = EmailMessage()
        message["From"] = formataddr((self.nom_expediteur, self.expediteur))
        message["To"] = courriel.destinataire
        message["Subject"] = courriel.sujet
        message.set_content(courriel.corps)
        return base64.urlsafe_b64encode(message.as_bytes()).decode()

    def envoyer(self, courriel: Courriel) -> None:
        try:
            with httpx.Client(transport=self.transport, timeout=10) as client:
                jeton = self._jeton_acces(client)
                reponse = client.post(
                    self.URL_ENVOI,
                    json={"raw": self._brut(courriel)},
                    headers={"Authorization": f"Bearer {jeton}"},
                )
        except httpx.HTTPError as erreur:
            journal.error("Google injoignable : message non envoyé.")
            raise CourrielEchec from erreur
        if reponse.status_code == 401:  # jeton d'accès révoqué : on le redemandera
            with self._verrou:
                self._cache.pop(self.cle_cache, None)
        if reponse.status_code >= 300:
            journal.error(
                "Gmail a refusé le message (statut %s) : %s",
                reponse.status_code,
                raison_google(reponse),
            )
            raise CourrielEchec


def raison_google(reponse: httpx.Response) -> str:
    """Raison donnée par Google (`error`, `error_description` ou `error.message`), adresses
    masquées ; ni jeton, ni clé, ni contenu du message dans le journal."""
    try:
        corps = reponse.json()
    except ValueError:
        return "réponse illisible"
    if not isinstance(corps, dict):
        return "réponse inattendue"
    erreur = corps.get("error")
    if isinstance(erreur, dict):
        raison = f"{erreur.get('status', '?')} — {erreur.get('message', '')}"
    else:
        raison = f"{erreur or '?'} — {corps.get('error_description', '')}"
    return ADRESSE.sub("<adresse>", raison)[:300]


class CourrielNonConfigure:
    """Production sans prestataire : rien n'est envoyé ni journalisé (aucun secret en clair)."""

    actif = False

    def envoyer(self, courriel: Courriel) -> None:
        journal.warning("Aucun prestataire d'e-mail configuré : message non envoyé.")


def envoi_courriel() -> EnvoiCourriel:
    """Dépendance FastAPI, remplacée dans les tests pour lire les messages envoyés."""
    prestataire = getattr(parametres, "courriel_prestataire", "aucun")
    expediteur = getattr(parametres, "courriel_expediteur", "") or getattr(
        parametres, "email_expediteur", ""
    )
    nom_expediteur = getattr(parametres, "courriel_expediteur_nom", "AutoPed")
    smtp_hote = getattr(parametres, "smtp_hote", "")

    if prestataire == "resend":
        if not getattr(parametres, "resend_cle_api", "") or not expediteur:
            journal.warning(
                "Resend mal configuré (RESEND_API_KEY/COURRIEL_EXPEDITEUR) : message non envoyé."
            )
            return CourrielNonConfigure()
        return CourrielResend(
            cle_api=parametres.resend_cle_api,
            expediteur=expediteur,
            nom_expediteur=nom_expediteur,
        )
    if prestataire == "brevo":
        if not getattr(parametres, "brevo_cle_api", "") or not expediteur:
            journal.warning(
                "Brevo mal configuré (BREVO_CLE_API/COURRIEL_EXPEDITEUR) : message non envoyé."
            )
            return CourrielNonConfigure()
        return CourrielBrevo(
            cle_api=parametres.brevo_cle_api,
            expediteur=expediteur,
            nom_expediteur=nom_expediteur,
        )
    if prestataire == "gmail":
        manquant = [
            nom
            for nom, valeur in [
                ("GMAIL_CLIENT_ID", getattr(parametres, "gmail_client_id", "")),
                ("GMAIL_CLIENT_SECRET", getattr(parametres, "gmail_client_secret", "")),
                ("GMAIL_REFRESH_TOKEN", getattr(parametres, "gmail_jeton_rafraichissement", "")),
                ("COURRIEL_EXPEDITEUR", expediteur),
            ]
            if not valeur
        ]
        if manquant:
            journal.warning(
                "Gmail mal configuré (%s) : message non envoyé.", ", ".join(manquant)
            )
            return CourrielNonConfigure()
        return CourrielGmail(
            client_id=parametres.gmail_client_id,
            client_secret=parametres.gmail_client_secret,
            jeton_rafraichissement=parametres.gmail_jeton_rafraichissement,
            expediteur=expediteur,
            nom_expediteur=nom_expediteur,
        )
    if prestataire == "smtp":
        if not smtp_hote or not expediteur:
            journal.warning(
                "SMTP mal configuré (SMTP_HOST/COURRIEL_EXPEDITEUR) : message non envoyé."
            )
            return CourrielNonConfigure()
        return CourrielSMTP(
            hote=smtp_hote,
            port=getattr(parametres, "smtp_port", 587),
            utilisateur=getattr(parametres, "smtp_utilisateur", ""),
            mot_de_passe=getattr(parametres, "smtp_mot_de_passe", ""),
            expediteur=expediteur,
            nom_expediteur=nom_expediteur,
            tls=getattr(parametres, "smtp_tls", True),
        )
    # Auto-détection pratique : SMTP renseigné sans prestataire explicite.
    if smtp_hote and expediteur and prestataire in {"", "aucun"}:
        return CourrielSMTP(
            hote=smtp_hote,
            port=getattr(parametres, "smtp_port", 587),
            utilisateur=getattr(parametres, "smtp_utilisateur", ""),
            mot_de_passe=getattr(parametres, "smtp_mot_de_passe", ""),
            expediteur=expediteur,
            nom_expediteur=nom_expediteur,
            tls=getattr(parametres, "smtp_tls", True),
        )
    if parametres.environnement == "production":
        return CourrielNonConfigure()
    return CourrielConsole()
