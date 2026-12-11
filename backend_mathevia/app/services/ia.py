"""Assistant IA : interface du fournisseur, en attendant l'intégration réelle (ADR-11, B8).

Le reste du backend ne dépend que de `FournisseurIA`. Le jour où le modèle est choisi
(service externe via API ou modèle hébergé, décision B8), on ajoute une classe qui
implémente `repondre` et on l'enregistre dans `FOURNISSEURS` : routes, schémas et tests
ne changent pas.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol


class StatutQuestionIA(StrEnum):
    """Diagramme de classes 2 : une réponse sans source est interdite (C15, C16)."""

    REPONDUE = "REPONDUE"
    INFORMATION_ABSENTE = "INFORMATION_ABSENTE"


class MotifSignalement(StrEnum):
    """Motifs d'un signalement de réponse IA (C13). Liste provisoire (H7)."""

    ERREUR_MATHEMATIQUE = "ERREUR_MATHEMATIQUE"
    SOURCE_ABSENTE_OU_ERRONEE = "SOURCE_ABSENTE_OU_ERRONEE"
    REPONSE_INCOMPLETE = "REPONSE_INCOMPLETE"
    AUTRE = "AUTRE"


@dataclass(frozen=True)
class CitationSource:
    titre: str
    extrait: str


@dataclass(frozen=True)
class ReponseFournisseur:
    statut: StatutQuestionIA
    texte: str
    sources: list[CitationSource] = field(default_factory=list)

    def __post_init__(self) -> None:
        # C15/C16 : une réponse REPONDUE cite au moins une source ; sinon INFORMATION_ABSENTE.
        if self.statut is StatutQuestionIA.REPONDUE and not self.sources:
            raise ValueError("Une réponse de l'assistant doit citer au moins une source.")


class IADesactivee(Exception):
    """L'assistant n'est pas encore intégré, ou il est désactivé par la configuration."""


class FournisseurIA(Protocol):
    nom: str
    actif: bool

    def repondre(self, question: str, niveau: str | None = None) -> ReponseFournisseur: ...


class FournisseurDesactive:
    """Défaut : aucune IA. Toute question est refusée avec un message clair."""

    nom = "aucun"
    actif = False

    def repondre(self, question: str, niveau: str | None = None) -> ReponseFournisseur:
        raise IADesactivee("L'assistant IA n'est pas encore disponible sur la plateforme.")


class FournisseurSimule:
    """Réponses fictives pour le développement et les démonstrations. Jamais en production."""

    nom = "simule"
    actif = True

    _FICHES: tuple[tuple[tuple[str, ...], str, CitationSource], ...] = (
        (
            ("pythagore", "hypoténuse", "hypotenuse", "triangle rectangle"),
            "Dans un triangle rectangle, le carré de l'hypoténuse est égal à la somme "
            "des carrés des deux autres côtés : a² + b² = c².",
            CitationSource("Théorème de Pythagore (fiche fictive)", "a² + b² = c²"),
        ),
        (
            ("équation", "equation", "isoler", "inconnue"),
            "Pour isoler l'inconnue, on applique la même opération des deux côtés de "
            "l'égalité : 2x + 3 = 11 donne 2x = 8, puis x = 4.",
            CitationSource("Équations du premier degré (fiche fictive)", "2x + 3 = 11"),
        ),
    )

    def repondre(self, question: str, niveau: str | None = None) -> ReponseFournisseur:
        texte = question.lower()
        for mots_cles, reponse, source in self._FICHES:
            if any(mot in texte for mot in mots_cles):
                return ReponseFournisseur(StatutQuestionIA.REPONDUE, reponse, [source])
        return ReponseFournisseur(
            StatutQuestionIA.INFORMATION_ABSENTE,
            "Je n'ai pas trouvé cette information dans les ressources disponibles.",
        )


FOURNISSEURS: dict[str, type[FournisseurDesactive] | type[FournisseurSimule]] = {
    FournisseurDesactive.nom: FournisseurDesactive,
    FournisseurSimule.nom: FournisseurSimule,
}


def creer_fournisseur(nom: str, environnement: str) -> FournisseurIA:
    """Choisit le fournisseur ; un nom inconnu, ou « simule » en production, désactive l'IA."""
    if nom == FournisseurSimule.nom and environnement == "production":
        return FournisseurDesactive()
    return FOURNISSEURS.get(nom, FournisseurDesactive)()
