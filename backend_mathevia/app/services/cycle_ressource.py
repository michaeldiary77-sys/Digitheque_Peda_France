"""Machine à états de la ressource (Sprint 8, T-S8-04, C31, ADR-17).

    BROUILLON ──compilation réussie──▶ COMPILE ──soumission──▶ EN_ATTENTE_RELECTURE
        ▲                                 │                      │            │
        └──── nouvelle version, ──────────┘               validation       refus (motif)
              alignement                                         ▼            ▼
                                                              VALIDE       REFUSE
                                                                 │            │
                                                            publication   nouvelle version
                                                                 ▼        ou compilation
                                                              PUBLIE

- « Compilation réussie » ne compte que pour la **dernière** version : `COMPILE` garantit
  que le contenu soumis compile sans erreur (C33).
- Une nouvelle version ou un nouvel alignement (le niveau figure dans le PDF) ramènent
  `COMPILE` à `BROUILLON` : il faut recompiler avant de soumettre.
- Après un refus, le concepteur corrige (nouvelle version) ou recompile après un nouvel
  alignement, puis soumet à nouveau.
- `PUBLIE` est final au Sprint 8 (le retrait d'une publication viendra plus tard).

- `CLASSE` (contenu d'un enseignant pour ses classes) est hors du cycle : il se modifie mais
  ne se soumet pas et n'est jamais publié au catalogue.

Toute transition absente de `TRANSITIONS` est refusée (`TransitionInterdite`, 409).
"""

from __future__ import annotations

from enum import StrEnum

from app.models import StatutRessource

B, C, A, V, R, P, K = (
    StatutRessource.BROUILLON,
    StatutRessource.COMPILE,
    StatutRessource.EN_ATTENTE_RELECTURE,
    StatutRessource.VALIDE,
    StatutRessource.REFUSE,
    StatutRessource.PUBLIE,
    StatutRessource.CLASSE,
)


class Evenement(StrEnum):
    NOUVELLE_VERSION = "NOUVELLE_VERSION"
    ALIGNEMENT = "ALIGNEMENT"
    COMPILATION_REUSSIE = "COMPILATION_REUSSIE"
    SOUMISSION = "SOUMISSION"
    VALIDATION = "VALIDATION"
    REFUS = "REFUS"
    PUBLICATION = "PUBLICATION"


E = Evenement
TRANSITIONS: dict[tuple[StatutRessource, Evenement], StatutRessource] = {
    (B, E.NOUVELLE_VERSION): B,
    (B, E.ALIGNEMENT): B,
    (B, E.COMPILATION_REUSSIE): C,
    (C, E.NOUVELLE_VERSION): B,
    (C, E.ALIGNEMENT): B,
    (C, E.COMPILATION_REUSSIE): C,
    (C, E.SOUMISSION): A,
    (A, E.VALIDATION): V,
    (A, E.REFUS): R,
    (R, E.NOUVELLE_VERSION): B,
    (R, E.ALIGNEMENT): R,
    (R, E.COMPILATION_REUSSIE): C,
    (V, E.PUBLICATION): P,
    (K, E.NOUVELLE_VERSION): K,
    (K, E.ALIGNEMENT): K,
}

MESSAGES = {
    E.SOUMISSION: "Compilez la dernière version sans erreur avant de la soumettre.",
    E.VALIDATION: "Seule une ressource en attente de relecture peut être validée.",
    E.REFUS: "Seule une ressource en attente de relecture peut être refusée.",
    E.PUBLICATION: "Seule une ressource validée par un relecteur peut être publiée.",
}


class TransitionInterdite(Exception):
    def __init__(self, statut: StatutRessource, evenement: Evenement) -> None:
        self.statut = statut
        self.evenement = evenement
        self.message = MESSAGES.get(
            evenement,
            f"La ressource est au statut {statut.value} : elle ne peut plus être modifiée.",
        )
        super().__init__(self.message)


def possible(statut: StatutRessource, evenement: Evenement) -> bool:
    return (statut, evenement) in TRANSITIONS


def suivant(statut: StatutRessource, evenement: Evenement) -> StatutRessource:
    try:
        return TRANSITIONS[(statut, evenement)]
    except KeyError:
        raise TransitionInterdite(statut, evenement) from None
