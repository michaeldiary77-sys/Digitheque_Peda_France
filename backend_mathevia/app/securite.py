"""Durcissement HTTP (Sprint 16, T-S16-05, ADR-25).

- **Limitation des requêtes** par adresse IP, en fenêtre glissante, avec trois familles :
  - authentification : connexion, inscription, mot de passe (10 par minute) ;
  - paiement : cartes, paiements, rétractation (20 par minute) ;
  - général : toute requête (300 par minute).
  Au-delà : 429 avec `Retry-After`. Le compteur est en mémoire, par processus : derrière
  plusieurs processus, il faut le reporter sur le proxy (nginx `limit_req`) ou un cache
  partagé. `LIMITATION_REQUETES=non` le désactive (tests).
- **Taille des requêtes** : au-delà de `TAILLE_MAX_REQUETE_KO` (1 024 Ko), 413.
- **En-têtes de sécurité** sur chaque réponse : pas de devinette de type, pas d'affichage
  en cadre, pas de référent, pas de cache des données personnelles ; HSTS en production.
  La politique de contenu stricte n'est pas appliquée à la documentation `/docs`.
"""

from __future__ import annotations

import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config import parametres


@dataclass(frozen=True)
class Famille:
    nom: str
    limite: int
    fenetre_secondes: int
    motif: re.Pattern | None = None  # None : toute requête
    methodes: frozenset[str] = frozenset({"POST", "PUT", "DELETE", "PATCH"})


FAMILLES = (
    Famille(
        "authentification",
        parametres.limite_authentification_par_minute,
        60,
        re.compile(r"^/auth/(connexion|inscription|verification-email|mot-de-passe/)"),
    ),
    Famille(
        "paiement",
        parametres.limite_paiement_par_minute,
        60,
        re.compile(r"^/(moyens-paiement|souscriptions/[^/]+/(paiement|retractation))"),
    ),
    Famille(
        "general",
        parametres.limite_generale_par_minute,
        60,
        None,
        frozenset({"GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"}),
    ),
)


@dataclass
class Limiteur:
    """Fenêtre glissante en mémoire : (famille, adresse) → instants des requêtes."""

    actif: bool = True
    passages: dict[tuple[str, str], deque] = field(default_factory=dict)
    verrou: threading.Lock = field(default_factory=threading.Lock)

    def attente(self, famille: Famille, adresse: str, instant: float | None = None) -> int:
        """0 : requête admise (et comptée) ; sinon secondes à attendre."""
        instant = time.monotonic() if instant is None else instant
        cle = (famille.nom, adresse)
        with self.verrou:
            file = self.passages.setdefault(cle, deque())
            while file and file[0] <= instant - famille.fenetre_secondes:
                file.popleft()
            if len(file) >= famille.limite:
                return max(1, int(file[0] + famille.fenetre_secondes - instant) + 1)
            file.append(instant)
            if len(self.passages) > 50_000:  # garde-fou mémoire : on repart de zéro
                self.passages = {cle: file}
            return 0

    def vider(self) -> None:
        with self.verrou:
            self.passages.clear()


limiteur = Limiteur(actif=parametres.limitation_requetes)


def adresse_client(requete: Request) -> str:
    if parametres.proxy_de_confiance:
        transmise = requete.headers.get("x-forwarded-for")
        if transmise:
            return transmise.split(",")[0].strip()
    return requete.client.host if requete.client else "inconnue"


def familles_de(requete: Request) -> list[Famille]:
    chemin, methode = requete.url.path, requete.method
    return [
        f for f in FAMILLES if methode in f.methodes and (f.motif is None or f.motif.match(chemin))
    ]


class LimitationRequetes(BaseHTTPMiddleware):
    async def dispatch(self, requete: Request, suite) -> Response:
        longueur = requete.headers.get("content-length")
        if (
            longueur
            and longueur.isdigit()
            and int(longueur) > parametres.taille_max_requete_ko * 1024
        ):
            return JSONResponse({"detail": "Requête trop volumineuse."}, status_code=413)
        if limiteur.actif:
            adresse = adresse_client(requete)
            for famille in familles_de(requete):
                attente = limiteur.attente(famille, adresse)
                if attente:
                    return JSONResponse(
                        {"detail": "Trop de requêtes : réessayez dans quelques instants."},
                        status_code=429,
                        headers={"Retry-After": str(attente), "X-Limite": famille.nom},
                    )
        return await suite(requete)


DOCUMENTATION = ("/docs", "/redoc", "/openapi.json")
ENTETES = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


class EntetesSecurite(BaseHTTPMiddleware):
    async def dispatch(self, requete: Request, suite) -> Response:
        reponse = await suite(requete)
        for nom, valeur in ENTETES.items():
            reponse.headers.setdefault(nom, valeur)
        if not requete.url.path.startswith(DOCUMENTATION):
            reponse.headers.setdefault(
                "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
            )
            reponse.headers.setdefault("Cache-Control", "no-store")
        if parametres.environnement == "production":
            reponse.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return reponse
