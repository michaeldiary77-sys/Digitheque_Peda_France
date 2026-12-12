"""Groupes, affectations et progression (Sprint 11, ADR-20).

- C23 : un apprenant de moins de 15 ans n'entre dans un groupe qu'avec l'accord parental
  confirmé ; ses données ne sont montrées à l'enseignant que tant que son compte est actif
  et son consentement RGPD en vigueur.
- C22 : une seule progression par apprenant, calculée en SQL à partir des tentatives
  terminées ; la vue de l'apprenant et celle de l'enseignant utilisent la même requête.

Règle de calcul (proposition, atelier T-S11-01) : pour chaque quiz, seule la **dernière**
tentative terminée compte (entraînement ou évaluation). Le pourcentage d'une notion est
Σ score / Σ score maximal des quiz de cette notion, arrondi à l'unité (demi vers le haut).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from uuid import UUID

from sqlalchemy import Subquery, func, select
from sqlalchemy.orm import Session

from app.models import (
    Affectation,
    AppartenanceGroupe,
    Groupe,
    Notion,
    Ressource,
    RessourceNotion,
    RoleUtilisateur,
    StatutCompte,
    StatutConsentementParental,
    StatutRessource,
    StatutTentative,
    TentativeQuiz,
    TypeRessource,
    Utilisateur,
)
from app.services.authentification import maintenant
from app.services.comptes import accord_parental_requis, trouver_par_email
from app.services.conception import ErreurConception
from app.services.consentements import consentement_rgpd_en_vigueur, statut_parental

AFFECTABLES = (TypeRessource.QUIZ, TypeRessource.EXERCICE)


class RefusMineur(ErreurConception):
    """C23 : apprenant de moins de 15 ans sans accord parental confirmé."""

    def __init__(self) -> None:
        super().__init__(
            "Cet apprenant a moins de 15 ans et l'accord de son parent n'est pas encore "
            "confirmé : il ne peut pas rejoindre un groupe.",
            403,
        )


class StatutAffectation(StrEnum):
    FAIT = "FAIT"
    A_FAIRE = "A_FAIRE"
    EN_RETARD = "EN_RETARD"
    NON_SUIVI = "NON_SUIVI"  # exercice : aucune tentative enregistrée à ce jour


# ---- règles d'accès


def accord_parental_manquant(session: Session, apprenant: Utilisateur) -> bool:
    return (
        accord_parental_requis(apprenant)
        and statut_parental(session, apprenant) is not StatutConsentementParental.CONFIRME
    )


def donnees_visibles(session: Session, apprenant: Utilisateur) -> bool:
    """L'enseignant ne voit les résultats que d'un compte actif, consentant (et, avant
    15 ans, avec l'accord parental)."""
    return (
        apprenant.statut_compte is StatutCompte.ACTIF
        and consentement_rgpd_en_vigueur(session, apprenant)
        and not accord_parental_manquant(session, apprenant)
    )


def mon_groupe(session: Session, id_groupe: UUID, enseignant: Utilisateur) -> Groupe:
    groupe = session.get(Groupe, id_groupe)
    if groupe is None:
        raise ErreurConception("Groupe introuvable.", 404)
    if groupe.id_enseignant != enseignant.id_utilisateur:
        raise ErreurConception("Ce groupe n'est pas le vôtre.", 403)
    return groupe


# ---- groupes et apprenants


def membres(session: Session, groupe: Groupe) -> list[Utilisateur]:
    return list(
        session.scalars(
            select(Utilisateur)
            .join(AppartenanceGroupe, AppartenanceGroupe.id_apprenant == Utilisateur.id_utilisateur)
            .where(AppartenanceGroupe.id_groupe == groupe.id_groupe)
            .order_by(Utilisateur.nom, Utilisateur.prenom, Utilisateur.id_utilisateur)
        )
    )


def ajouter_apprenant(session: Session, groupe: Groupe, email: str) -> Utilisateur:
    apprenant = trouver_par_email(session, email)
    if apprenant is None or apprenant.role is not RoleUtilisateur.APPRENANT:
        raise ErreurConception("Aucun apprenant inscrit avec cette adresse.", 404)
    if accord_parental_manquant(session, apprenant):
        raise RefusMineur()
    if apprenant.statut_compte is not StatutCompte.ACTIF:
        raise ErreurConception("Le compte de cet apprenant n'est pas encore activé.", 409)
    if session.get(AppartenanceGroupe, (groupe.id_groupe, apprenant.id_utilisateur)):
        raise ErreurConception("Cet apprenant fait déjà partie du groupe.", 409)
    session.add(
        AppartenanceGroupe(id_groupe=groupe.id_groupe, id_apprenant=apprenant.id_utilisateur)
    )
    session.flush()
    return apprenant


# ---- affectations


def affecter(
    session: Session,
    groupe: Groupe,
    id_ressource: UUID,
    date_echeance: datetime | None,
    consigne: str | None,
) -> Affectation:
    ressource = session.get(Ressource, id_ressource)
    if ressource is None or ressource.statut is not StatutRessource.PUBLIE:
        raise ErreurConception("Ressource publiée introuvable.", 404)
    if ressource.type_ressource not in AFFECTABLES:
        raise ErreurConception("Seuls un quiz ou un exercice peuvent être affectés.", 422)
    if not membres(session, groupe):
        raise ErreurConception(
            "Le groupe n'a aucun apprenant : la ressource n'est pas affectée.", 409
        )
    if date_echeance is not None and date_echeance <= maintenant():
        raise ErreurConception("L'échéance doit être dans le futur.", 422)
    existe = session.scalar(
        select(Affectation.id_affectation).where(
            Affectation.id_groupe == groupe.id_groupe, Affectation.id_ressource == id_ressource
        )
    )
    if existe:
        raise ErreurConception("Cette ressource est déjà affectée à ce groupe.", 409)
    affectation = Affectation(
        id_groupe=groupe.id_groupe,
        id_ressource=id_ressource,
        date_echeance=date_echeance,
        consigne=consigne,
    )
    session.add(affectation)
    session.flush()
    session.refresh(affectation)
    return affectation


def affectations(session: Session, groupe: Groupe) -> list[tuple[Affectation, Ressource]]:
    return list(
        session.execute(
            select(Affectation, Ressource)
            .join(Ressource, Ressource.id_ressource == Affectation.id_ressource)
            .where(Affectation.id_groupe == groupe.id_groupe)
            .order_by(Affectation.date_affectation, Ressource.titre)
        ).tuples()
    )


def faits(session: Session, affectation: Affectation, ids_apprenants: list[UUID]) -> set[UUID]:
    """Apprenants ayant terminé le quiz affecté depuis son affectation."""
    if not ids_apprenants:
        return set()
    return set(
        session.scalars(
            select(TentativeQuiz.id_apprenant)
            .where(
                TentativeQuiz.id_ressource == affectation.id_ressource,
                TentativeQuiz.id_apprenant.in_(ids_apprenants),
                TentativeQuiz.statut == StatutTentative.TERMINEE,
                TentativeQuiz.date_fin >= affectation.date_affectation,
            )
            .distinct()
        )
    )


def statut_affectation(
    affectation: Affectation, ressource: Ressource, fait: bool
) -> StatutAffectation:
    if ressource.type_ressource is not TypeRessource.QUIZ:
        return StatutAffectation.NON_SUIVI
    if fait:
        return StatutAffectation.FAIT
    if affectation.date_echeance is not None and affectation.date_echeance < maintenant():
        return StatutAffectation.EN_RETARD
    return StatutAffectation.A_FAIRE


def affectations_de(
    session: Session, apprenant: Utilisateur
) -> list[tuple[Affectation, Ressource, Groupe]]:
    return list(
        session.execute(
            select(Affectation, Ressource, Groupe)
            .join(Groupe, Groupe.id_groupe == Affectation.id_groupe)
            .join(AppartenanceGroupe, AppartenanceGroupe.id_groupe == Groupe.id_groupe)
            .join(Ressource, Ressource.id_ressource == Affectation.id_ressource)
            .where(AppartenanceGroupe.id_apprenant == apprenant.id_utilisateur)
            .order_by(Affectation.date_echeance.asc().nulls_last(), Ressource.titre)
        ).tuples()
    )


# ---- progression (C22, T-S11-04)


def pourcentage(score: Decimal, score_max: Decimal) -> int:
    if not score_max:
        return 0
    return int((Decimal(100) * score / score_max).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def dernieres_tentatives(ids_apprenants: list[UUID]) -> Subquery:
    """Dernière tentative terminée de chaque apprenant pour chaque quiz."""
    rang = (
        func.row_number()
        .over(
            partition_by=(TentativeQuiz.id_apprenant, TentativeQuiz.id_ressource),
            order_by=(TentativeQuiz.date_fin.desc(), TentativeQuiz.id_tentative.desc()),
        )
        .label("rang")
    )
    classees = (
        select(
            TentativeQuiz.id_apprenant,
            TentativeQuiz.id_ressource,
            TentativeQuiz.score,
            TentativeQuiz.score_max,
            rang,
        )
        .where(
            TentativeQuiz.statut == StatutTentative.TERMINEE,
            TentativeQuiz.id_apprenant.in_(ids_apprenants),
        )
        .subquery("classees")
    )
    return select(classees).where(classees.c.rang == 1).subquery("dernieres")


@dataclass(frozen=True)
class LigneNotion:
    code: str
    libelle: str
    score: Decimal
    score_max: Decimal
    quiz: int

    @property
    def pourcentage(self) -> int:
        return pourcentage(self.score, self.score_max)


@dataclass(frozen=True)
class Bilan:
    quiz_termines: int
    score: Decimal
    score_max: Decimal

    @property
    def pourcentage(self) -> int | None:
        return pourcentage(self.score, self.score_max) if self.quiz_termines else None


def progression_par_notion(
    session: Session, ids_apprenants: list[UUID]
) -> dict[UUID, list[LigneNotion]]:
    """{apprenant: [notion…]} ; une notion n'apparaît que si un quiz terminé la couvre."""
    resultat: dict[UUID, list[LigneNotion]] = {uid: [] for uid in ids_apprenants}
    if not ids_apprenants:
        return resultat
    d = dernieres_tentatives(ids_apprenants)
    lignes = session.execute(
        select(
            d.c.id_apprenant,
            Notion.code,
            Notion.libelle,
            func.sum(d.c.score),
            func.sum(d.c.score_max),
            func.count(d.c.id_ressource),
        )
        .join(RessourceNotion, RessourceNotion.id_ressource == d.c.id_ressource)
        .join(Notion, Notion.id_notion == RessourceNotion.id_notion)
        .group_by(d.c.id_apprenant, Notion.code, Notion.libelle)
        .order_by(d.c.id_apprenant, Notion.libelle)
    )
    for uid, code, libelle, score, score_max, nombre in lignes:
        resultat[uid].append(LigneNotion(code, libelle, score, score_max, nombre))
    return resultat


def bilans(session: Session, ids_apprenants: list[UUID]) -> dict[UUID, Bilan]:
    """Tous quiz confondus (un quiz à deux notions n'est compté qu'une fois)."""
    resultat = {uid: Bilan(0, Decimal(0), Decimal(0)) for uid in ids_apprenants}
    if not ids_apprenants:
        return resultat
    d = dernieres_tentatives(ids_apprenants)
    lignes = session.execute(
        select(
            d.c.id_apprenant,
            func.count(d.c.id_ressource),
            func.sum(d.c.score),
            func.sum(d.c.score_max),
        ).group_by(d.c.id_apprenant)
    )
    for uid, nombre, score, score_max in lignes:
        resultat[uid] = Bilan(nombre, score, score_max)
    return resultat


def progression_du_groupe(
    par_apprenant: dict[UUID, list[LigneNotion]],
) -> list[tuple[LigneNotion, int]]:
    """Agrégat par notion : Σ des scores des apprenants / Σ des scores maximaux, et le
    nombre d'apprenants concernés."""
    cumul: dict[str, list] = {}
    for lignes in par_apprenant.values():
        for ligne in lignes:
            total = cumul.setdefault(ligne.code, [ligne.libelle, Decimal(0), Decimal(0), 0, 0])
            total[1] += ligne.score
            total[2] += ligne.score_max
            total[3] += ligne.quiz
            total[4] += 1
    return sorted(
        (
            (LigneNotion(code, libelle, score, score_max, quiz), apprenants)
            for code, (libelle, score, score_max, quiz, apprenants) in cumul.items()
        ),
        key=lambda paire: paire[0].libelle,
    )
