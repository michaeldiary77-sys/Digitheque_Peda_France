"""Parcours ordonnés (Sprint 12, C27, C28, ADR-21).

- C27 : un parcours est une suite ordonnée de ressources publiées (chaque ressource une
  fois, ordre 1, 2, … unique), construite par un enseignant.
- C28 : affecté à un groupe, il indique à l'apprenant où il en est. Un quiz est fait
  lorsqu'il est terminé depuis l'affectation. Une autre ressource n'est pas suivie et ne
  bloque pas. L'étape courante est le premier quiz non fait ; le parcours ne verrouille
  pas les étapes suivantes (proposition).
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    Affectation,
    AppartenanceGroupe,
    ElementParcours,
    Parcours,
    Ressource,
    StatutRessource,
    TypeRessource,
    Utilisateur,
)
from app.services.conception import ErreurConception
from app.services.groupes import StatutAffectation, quiz_termines_depuis

MAX_ELEMENTS = 50


@dataclass(frozen=True)
class Etape:
    ordre: int
    ressource: Ressource
    statut: StatutAffectation


def verifier_liste(ids: list[UUID]) -> None:
    if len(set(ids)) != len(ids):
        raise ErreurConception("Une ressource apparaît deux fois dans le parcours.", 422)
    if len(ids) > MAX_ELEMENTS:
        raise ErreurConception(f"Un parcours compte au plus {MAX_ELEMENTS} ressources.", 422)


def etats(
    types: list[TypeRessource], quiz_faits: list[bool]
) -> tuple[list[StatutAffectation], int | None]:
    """Fonction pure : statut de chaque étape et ordre de l'étape courante (None : tout fait).

    `quiz_faits[i]` n'a de sens que pour un quiz."""
    statuts = []
    courante = None
    for ordre, (type_ressource, fait) in enumerate(zip(types, quiz_faits, strict=True), 1):
        if type_ressource is not TypeRessource.QUIZ:
            statuts.append(StatutAffectation.NON_SUIVI)
        elif fait:
            statuts.append(StatutAffectation.FAIT)
        else:
            statuts.append(StatutAffectation.A_FAIRE)
            courante = courante or ordre
    return statuts, courante


def mon_parcours(session: Session, id_parcours: UUID, auteur: Utilisateur) -> Parcours:
    parcours = session.get(Parcours, id_parcours)
    if parcours is None:
        raise ErreurConception("Parcours introuvable.", 404)
    if parcours.id_auteur != auteur.id_utilisateur:
        raise ErreurConception("Ce parcours n'est pas le vôtre.", 403)
    return parcours


def titre_libre(
    session: Session, auteur: Utilisateur, titre: str, sauf: UUID | None = None
) -> None:
    requete = select(Parcours.id_parcours).where(
        Parcours.id_auteur == auteur.id_utilisateur, Parcours.titre == titre
    )
    if sauf is not None:
        requete = requete.where(Parcours.id_parcours != sauf)
    if session.scalar(requete):
        raise ErreurConception("Vous avez déjà un parcours de ce titre.", 409)


def elements(session: Session, parcours: Parcours) -> list[tuple[ElementParcours, Ressource]]:
    return list(
        session.execute(
            select(ElementParcours, Ressource)
            .join(Ressource, Ressource.id_ressource == ElementParcours.id_ressource)
            .where(ElementParcours.id_parcours == parcours.id_parcours)
            .order_by(ElementParcours.ordre)
        ).all()
    )


def remplacer_elements(session: Session, parcours: Parcours, ids: list[UUID]) -> None:
    """Remplace la suite entière : l'ordre de la liste devient l'ordre du parcours."""
    verifier_liste(ids)
    publiees = set(
        session.scalars(
            select(Ressource.id_ressource).where(
                Ressource.id_ressource.in_(ids), Ressource.statut == StatutRessource.PUBLIE
            )
        )
    )
    if len(publiees) != len(ids):
        raise ErreurConception("Le parcours ne contient que des ressources publiées.", 422)
    session.execute(
        delete(ElementParcours).where(ElementParcours.id_parcours == parcours.id_parcours)
    )
    session.add_all(
        ElementParcours(id_parcours=parcours.id_parcours, id_ressource=uid, ordre=ordre)
        for ordre, uid in enumerate(ids, start=1)
    )
    session.flush()


def affectation_pour(session: Session, parcours: Parcours, apprenant: Utilisateur) -> Affectation:
    """La première affectation de ce parcours à un groupe de l'apprenant ; 403 sinon."""
    affectation = session.scalar(
        select(Affectation)
        .join(AppartenanceGroupe, AppartenanceGroupe.id_groupe == Affectation.id_groupe)
        .where(
            Affectation.id_parcours == parcours.id_parcours,
            AppartenanceGroupe.id_apprenant == apprenant.id_utilisateur,
        )
        .order_by(Affectation.date_affectation)
        .limit(1)
    )
    if affectation is None:
        raise ErreurConception("Ce parcours ne vous a pas été affecté.", 403)
    return affectation


def avancement(
    session: Session, parcours: Parcours, apprenant: Utilisateur
) -> tuple[list[Etape], int | None]:
    affectation = affectation_pour(session, parcours, apprenant)
    liste = elements(session, parcours)
    quiz = tuple(r.id_ressource for _, r in liste if r.type_ressource is TypeRessource.QUIZ)
    faits = quiz_termines_depuis(
        session, quiz, affectation.date_affectation, [apprenant.id_utilisateur]
    ).get(apprenant.id_utilisateur, set())
    statuts, courante = etats(
        [r.type_ressource for _, r in liste], [r.id_ressource in faits for _, r in liste]
    )
    etapes = [
        Etape(element.ordre, ressource, statut)
        for (element, ressource), statut in zip(liste, statuts, strict=True)
    ]
    return etapes, courante


def nombre_elements(session: Session, parcours: Parcours) -> int:
    return session.scalar(
        select(func.count())
        .select_from(ElementParcours)
        .where(ElementParcours.id_parcours == parcours.id_parcours)
    )
