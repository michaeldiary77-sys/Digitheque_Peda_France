"""Envoi d'e-mails derrière une interface simple (H1 : e-mail pour le moment).

Prestataire : Brevo, par son API web (COURRIEL_PRESTATAIRE=brevo). Sans prestataire, le
message s'affiche dans la console en développement (plan de sprints, S3) ; en production,
rien n'est envoyé. Le contenu n'est jamais écrit dans les journaux de production : un lien
de réinitialisation ou un code de vérification est un secret.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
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


class CourrielNonConfigure:
    """Production sans prestataire : rien n'est envoyé ni journalisé (aucun secret en clair)."""

    actif = False

    def envoyer(self, courriel: Courriel) -> None:
        journal.warning("Aucun prestataire d'e-mail configuré : message non envoyé.")


def envoi_courriel() -> EnvoiCourriel:
    """Dépendance FastAPI, remplacée dans les tests pour lire les messages envoyés."""
    if parametres.courriel_prestataire == "brevo":
        if parametres.brevo_cle_api and parametres.courriel_expediteur:
            return CourrielBrevo(
                parametres.brevo_cle_api,
                parametres.courriel_expediteur,
                parametres.courriel_expediteur_nom,
            )
        journal.error("Brevo choisi, mais BREVO_CLE_API ou COURRIEL_EXPEDITEUR est vide.")
        return CourrielNonConfigure()
    if parametres.environnement == "production":
        return CourrielNonConfigure()
    return CourrielConsole()
