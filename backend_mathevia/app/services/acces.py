"""Vérification des droits d'accès aux ressources (Sprint 6, T-S6-07, ADR-15).

Décision pure, sans base de données (testée par `tests/test_acces_unitaires.py`) :

| Niveau d'accès | Visiteur | Connecté, compte non actif | Connecté, compte actif |
|---|---|---|---|
| `PUBLIC` | oui | oui | oui |
| `CONNECTE` | 401 | 403 | oui |
| `ABONNE` | 401 | 403 | 403 (souscription au Sprint 13 ; accès avec un abonnement payé, Sprints 14-15) |

« Compte non actif » : profil incomplet ou accord parental attendu (C7, C8).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from app.models import NiveauAcces, StatutCompte, Utilisateur


class CodeAcces(StrEnum):
    AUTORISE = "AUTORISE"
    CONNEXION_REQUISE = "CONNEXION_REQUISE"
    COMPTE_NON_ACTIF = "COMPTE_NON_ACTIF"
    ABONNEMENT_REQUIS = "ABONNEMENT_REQUIS"


class Mention(StrEnum):
    """Affichée au catalogue : gratuit (public ou avec un compte) ou réservé aux abonnés."""

    GRATUIT = "GRATUIT"
    ABONNES = "ABONNES"


@dataclass(frozen=True)
class DecisionAcces:
    code: CodeAcces
    statut_http: int
    message: str

    @property
    def autorise(self) -> bool:
        return self.code is CodeAcces.AUTORISE


AUTORISE = DecisionAcces(CodeAcces.AUTORISE, 200, "Accès autorisé.")
CONNEXION_REQUISE = DecisionAcces(
    CodeAcces.CONNEXION_REQUISE, 401, "Connectez-vous pour consulter cette ressource."
)
COMPTE_NON_ACTIF = DecisionAcces(
    CodeAcces.COMPTE_NON_ACTIF,
    403,
    "Votre compte n'est pas encore activé : complétez votre profil "
    "(ou attendez l'accord de votre parent) pour consulter cette ressource.",
)
ABONNEMENT_REQUIS = DecisionAcces(
    CodeAcces.ABONNEMENT_REQUIS,
    403,
    "Cette ressource est réservée aux abonnés. Les abonnements ne sont pas encore ouverts.",
)


def mention(acces: NiveauAcces) -> Mention:
    return Mention.ABONNES if acces is NiveauAcces.ABONNE else Mention.GRATUIT


def verifier_droits_acces(acces: NiveauAcces, utilisateur: Utilisateur | None) -> DecisionAcces:
    """`utilisateur` : None pour un visiteur (aucune session valide)."""
    if acces is NiveauAcces.PUBLIC:
        return AUTORISE
    if utilisateur is None:
        return CONNEXION_REQUISE
    if utilisateur.statut_compte is not StatutCompte.ACTIF:
        return COMPTE_NON_ACTIF
    if acces is NiveauAcces.ABONNE:
        return ABONNEMENT_REQUIS  # aucun abonnement n'existe avant le Sprint 13
    return AUTORISE
