"""Rigueur des copies, appréciée par l'enseignant (DG-02, ADR-34) : raisonnement, rédaction et
calculs. Aucune appréciation n'est calculée : elles viennent toutes de la correction."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Affectation, AppreciationCopie, Copie, Groupe, Ressource

RECENTES = 6


class Critere(StrEnum):  # noms des colonnes de `copie`, en majuscules
    RAISONNEMENT = "RAISONNEMENT"
    REDACTION = "REDACTION"
    CALCULS = "CALCULS"

    def de(self, copie: Copie) -> AppreciationCopie | None:
        return getattr(copie, self.value.lower())


@dataclass(frozen=True)
class Appreciation:
    titre: str
    date: datetime
    appreciation: AppreciationCopie


@dataclass(frozen=True)
class SuiviCritere:
    critere: Critere
    appreciations: list[Appreciation]  # les dernières, de la plus ancienne à la plus récente


@dataclass(frozen=True)
class RepartitionCritere:
    """Nombre d'élèves selon leur dernière appréciation."""

    critere: Critere
    a_revoir: int
    assez_bien: int
    bien: int


def _copies(
    session: Session, ids_apprenants: list[UUID], groupe: Groupe | None
) -> list[tuple[Copie, str]]:
    requete = (
        select(Copie, Ressource.titre)
        .join(Affectation, Affectation.id_affectation == Copie.id_affectation)
        .join(Ressource, Ressource.id_ressource == Affectation.id_ressource)
        .where(
            Copie.id_apprenant.in_(ids_apprenants),
            or_(*(getattr(Copie, c.value.lower()).is_not(None) for c in Critere)),
        )
        # L'ordre du travail de l'élève : revoir une ancienne correction ne le change pas.
        .order_by(Copie.date_rendu, Copie.id_copie)
    )
    if groupe is not None:
        requete = requete.where(Affectation.id_groupe == groupe.id_groupe)
    return list(session.execute(requete).tuples().all())


def d_un_eleve(
    session: Session, id_apprenant: UUID, groupe: Groupe | None = None
) -> list[SuiviCritere]:
    """Seuls les critères déjà appréciés ; `groupe` : vue de l'enseignant, sa classe seulement."""
    copies = _copies(session, [id_apprenant], groupe)
    suivis = []
    for critere in Critere:
        liste = [
            Appreciation(titre, copie.date_rendu, appreciation)
            for copie, titre in copies
            if (appreciation := critere.de(copie)) is not None
        ]
        if liste:
            suivis.append(SuiviCritere(critere, liste[-RECENTES:]))
    return suivis


def d_une_classe(
    session: Session, ids_apprenants: list[UUID], groupe: Groupe
) -> list[RepartitionCritere]:
    copies = _copies(session, ids_apprenants, groupe)
    repartitions = []
    for critere in Critere:
        derniere = {c.id_apprenant: a for c, _ in copies if (a := critere.de(c)) is not None}
        if derniere:
            n = Counter(derniere.values())
            repartitions.append(
                RepartitionCritere(
                    critere,
                    a_revoir=n[AppreciationCopie.A_REVOIR],
                    assez_bien=n[AppreciationCopie.ASSEZ_BIEN],
                    bien=n[AppreciationCopie.BIEN],
                )
            )
    return repartitions
