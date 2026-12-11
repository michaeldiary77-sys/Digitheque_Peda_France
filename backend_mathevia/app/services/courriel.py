"""Envoi d'e-mails derrière une interface simple (H1 : e-mail pour le moment).

Le prestataire d'envoi n'est pas choisi. En développement, le message s'affiche dans la
console (plan de sprints, S3). En production, aucun contenu n'est écrit dans les journaux :
un lien de réinitialisation est un secret.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol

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


class CourrielNonConfigure:
    """Production sans prestataire : rien n'est envoyé ni journalisé (aucun secret en clair)."""

    def envoyer(self, courriel: Courriel) -> None:
        journal.warning("Aucun prestataire d'e-mail configuré : message non envoyé.")


def envoi_courriel() -> EnvoiCourriel:
    """Dépendance FastAPI, remplacée dans les tests pour lire les messages envoyés."""
    if parametres.environnement == "production":
        return CourrielNonConfigure()
    return CourrielConsole()
