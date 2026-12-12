"""Vérification des droits d'accès aux ressources (Sprint 6, T-S6-07, ADR-15).

Décision pure, sans base de données (testée par `tests/test_acces_unitaires.py`) :

| Niveau d'accès | Visiteur | Connecté, compte non actif | Connecté, compte actif |
|---|---|---|---|
| `PUBLIC` | oui | oui | oui |
| `CONNECTE` | 401 | 403 | oui |
| `ABONNE` | 401 | 403 | selon l'abonnement (ci-dessous) |

« Compte non actif » : profil incomplet ou accord parental attendu (C7, C8).

Sprint 15 (T-S15-06, ADR-24) : une ressource `ABONNE` est ouverte au titulaire d'une
**place** sur un abonnement en vigueur (`EtatAbonnement`, calculé par `etat_abonnement`) :

| État de l'abonnement | Décision |
|---|---|
| `ACTIF` (délai de grâce et résiliation en attente d'échéance compris) | oui |
| `SUSPENDU` (impayé après le délai de grâce, litige perdu) | 403 `ABONNEMENT_SUSPENDU` |
| `AUCUN` (pas de place, en attente de paiement, résilié, annulé) | 403 `ABONNEMENT_REQUIS` |
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Abonnement, NiveauAcces, Place, StatutAbonnement, StatutCompte, Utilisateur
from app.services.authentification import maintenant


class CodeAcces(StrEnum):
    AUTORISE = "AUTORISE"
    CONNEXION_REQUISE = "CONNEXION_REQUISE"
    COMPTE_NON_ACTIF = "COMPTE_NON_ACTIF"
    ABONNEMENT_REQUIS = "ABONNEMENT_REQUIS"
    ABONNEMENT_SUSPENDU = "ABONNEMENT_SUSPENDU"


class EtatAbonnement(StrEnum):
    AUCUN = "AUCUN"
    ACTIF = "ACTIF"
    SUSPENDU = "SUSPENDU"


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
    "Cette ressource est réservée aux abonnés.",
)
ABONNEMENT_SUSPENDU = DecisionAcces(
    CodeAcces.ABONNEMENT_SUSPENDU,
    403,
    "Votre abonnement est suspendu : réglez le paiement en attente pour retrouver l'accès.",
)


def mention(acces: NiveauAcces) -> Mention:
    return Mention.ABONNES if acces is NiveauAcces.ABONNE else Mention.GRATUIT


def verifier_droits_acces(
    acces: NiveauAcces,
    utilisateur: Utilisateur | None,
    abonnement: EtatAbonnement = EtatAbonnement.AUCUN,
) -> DecisionAcces:
    """`utilisateur` : None pour un visiteur (aucune session valide). `abonnement` : état
    de l'abonnement dont l'utilisateur tient une place (`etat_abonnement`)."""
    if acces is NiveauAcces.PUBLIC:
        return AUTORISE
    if utilisateur is None:
        return CONNEXION_REQUISE
    if utilisateur.statut_compte is not StatutCompte.ACTIF:
        return COMPTE_NON_ACTIF
    if acces is NiveauAcces.ABONNE:
        if abonnement is EtatAbonnement.ACTIF:
            return AUTORISE
        if abonnement is EtatAbonnement.SUSPENDU:
            return ABONNEMENT_SUSPENDU
        return ABONNEMENT_REQUIS
    return AUTORISE


def etat_pur(abonnement: Abonnement, instant: datetime) -> EtatAbonnement:
    """Lit l'abonnement sans attendre le traitement quotidien des échéances : une
    résiliation échue ou un délai de grâce écoulé comptent tout de suite."""
    if abonnement.statut is StatutAbonnement.SUSPENDU:
        return EtatAbonnement.SUSPENDU
    if abonnement.statut is not StatutAbonnement.ACTIF:
        return EtatAbonnement.AUCUN
    echu = abonnement.fin_periode is not None and abonnement.fin_periode <= instant
    if echu and not abonnement.renouvellement_auto:
        return EtatAbonnement.AUCUN  # résilié : l'accès s'arrête à l'échéance
    if abonnement.date_fin_grace is not None and abonnement.date_fin_grace <= instant:
        return EtatAbonnement.SUSPENDU
    return EtatAbonnement.ACTIF


def etat_abonnement(
    session: Session, utilisateur: Utilisateur | None, instant: datetime | None = None
) -> EtatAbonnement:
    """Le meilleur état parmi les abonnements dont l'utilisateur tient une place."""
    if utilisateur is None:
        return EtatAbonnement.AUCUN
    instant = instant or maintenant()
    abonnements = session.scalars(
        select(Abonnement)
        .join(Place, Place.id_abonnement == Abonnement.id_abonnement)
        .where(
            Place.id_utilisateur == utilisateur.id_utilisateur,
            Abonnement.statut.in_((StatutAbonnement.ACTIF, StatutAbonnement.SUSPENDU)),
        )
    )
    etats = {etat_pur(a, instant) for a in abonnements}
    for etat in (EtatAbonnement.ACTIF, EtatAbonnement.SUSPENDU):
        if etat in etats:
            return etat
    return EtatAbonnement.AUCUN
