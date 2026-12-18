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
    Copie,
    ElementParcours,
    Groupe,
    Notion,
    Parcours,
    Question,
    Ressource,
    RessourceNotion,
    StatutCompte,
    StatutConsentementParental,
    StatutRessource,
    StatutTentative,
    TentativeQuiz,
    TypeRessource,
    Utilisateur,
)
from app.services.authentification import maintenant
from app.services.comptes import accord_parental_requis
from app.services.conception import ErreurConception
from app.services.consentements import consentement_rgpd_en_vigueur, statut_parental

AFFECTABLES = (TypeRessource.QUIZ, TypeRessource.EXERCICE, TypeRessource.COURS)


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
    NON_SUIVI = "NON_SUIVI"  # cours ou parcours sans quiz : rien à rendre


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


def ajouter_apprenant(session: Session, groupe: Groupe, apprenant: Utilisateur) -> None:
    """L'élève entre dans la classe en acceptant une invitation (0019), jamais d'office."""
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


# ---- affectations (Sprint 11 ; parcours au Sprint 12)


@dataclass(frozen=True)
class Cible:
    """Ce qu'une affectation donne à faire : une ressource ou un parcours (C28)."""

    titre: str
    type_ressource: TypeRessource | None  # None : parcours
    id_ressource: UUID | None
    id_parcours: UUID | None
    quiz: tuple[UUID, ...]  # quiz à terminer ; vide : exercice, cours…

    @property
    def copie_attendue(self) -> bool:
        return self.type_ressource is TypeRessource.EXERCICE

    @property
    def suivie(self) -> bool:
        return bool(self.quiz) or self.copie_attendue


def quiz_du_parcours(session: Session, id_parcours: UUID) -> tuple[UUID, ...]:
    return tuple(
        session.scalars(
            select(ElementParcours.id_ressource)
            .join(Ressource, Ressource.id_ressource == ElementParcours.id_ressource)
            .where(
                ElementParcours.id_parcours == id_parcours,
                Ressource.type_ressource == TypeRessource.QUIZ,
            )
            .order_by(ElementParcours.ordre)
        )
    )


def cible(session: Session, affectation: Affectation) -> Cible:
    if affectation.id_parcours is not None:
        parcours = session.get(Parcours, affectation.id_parcours)
        return Cible(
            parcours.titre,
            None,
            None,
            parcours.id_parcours,
            quiz_du_parcours(session, parcours.id_parcours),
        )
    ressource = session.get(Ressource, affectation.id_ressource)
    quiz = (ressource.id_ressource,) if ressource.type_ressource is TypeRessource.QUIZ else ()
    return Cible(ressource.titre, ressource.type_ressource, ressource.id_ressource, None, quiz)


def verifier_affectation(session: Session, groupe: Groupe, date_echeance: datetime | None) -> None:
    if not membres(session, groupe):
        raise ErreurConception(
            "Le groupe n'a aucun apprenant : la ressource n'est pas affectée.", 409
        )
    if date_echeance is not None and date_echeance <= maintenant():
        raise ErreurConception("L'échéance doit être dans le futur.", 422)


def verifier_contenu_de_classe(session: Session, groupe: Groupe, ressource: Ressource) -> None:
    """0019 : l'enseignant donne à sa classe ses propres cours, exercices et quiz."""
    if ressource.id_auteur != groupe.id_enseignant:
        raise ErreurConception("Ressource publiée introuvable.", 404)
    if ressource.type_ressource is TypeRessource.QUIZ and not session.scalar(
        select(Question.id_question).where(Question.id_ressource == ressource.id_ressource).limit(1)
    ):
        raise ErreurConception("Ajoutez au moins une question à ce quiz.", 409)


def affecter(
    session: Session,
    groupe: Groupe,
    id_ressource: UUID | None,
    date_echeance: datetime | None,
    consigne: str | None,
    id_parcours: UUID | None = None,
) -> Affectation:
    if id_parcours is not None:
        parcours = session.get(Parcours, id_parcours)
        if parcours is None or parcours.id_auteur != groupe.id_enseignant:
            raise ErreurConception("Parcours introuvable parmi les vôtres.", 404)
        if not session.scalar(
            select(ElementParcours.id_element).where(ElementParcours.id_parcours == id_parcours)
        ):
            raise ErreurConception("Ce parcours est vide.", 409)
        condition = Affectation.id_parcours == id_parcours
    else:
        ressource = session.get(Ressource, id_ressource)
        if ressource is not None and ressource.statut is StatutRessource.CLASSE:
            verifier_contenu_de_classe(session, groupe, ressource)
        elif ressource is None or ressource.statut is not StatutRessource.PUBLIE:
            raise ErreurConception("Ressource publiée introuvable.", 404)
        elif ressource.type_ressource not in AFFECTABLES:
            raise ErreurConception(
                "Seuls un cours, un exercice ou un quiz peuvent être affectés.", 422
            )
        condition = Affectation.id_ressource == id_ressource
    verifier_affectation(session, groupe, date_echeance)
    if session.scalar(
        select(Affectation.id_affectation).where(
            Affectation.id_groupe == groupe.id_groupe, condition
        )
    ):
        raise ErreurConception("Déjà affecté à ce groupe.", 409)
    affectation = Affectation(
        id_groupe=groupe.id_groupe,
        id_ressource=id_ressource if id_parcours is None else None,
        id_parcours=id_parcours,
        date_echeance=date_echeance,
        consigne=consigne,
    )
    session.add(affectation)
    session.flush()
    session.refresh(affectation)
    return affectation


def affectations(session: Session, groupe: Groupe) -> list[tuple[Affectation, Cible]]:
    liste = session.scalars(
        select(Affectation)
        .where(Affectation.id_groupe == groupe.id_groupe)
        .order_by(Affectation.date_affectation, Affectation.id_affectation)
    )
    return [(a, cible(session, a)) for a in liste]


def quiz_termines_depuis(
    session: Session, quiz: tuple[UUID, ...], depuis: datetime, ids_apprenants: list[UUID]
) -> dict[UUID, set[UUID]]:
    """{apprenant: quiz terminés depuis la date}, parmi les quiz donnés."""
    resultat: dict[UUID, set[UUID]] = {}
    if not quiz or not ids_apprenants:
        return resultat
    lignes = session.execute(
        select(TentativeQuiz.id_apprenant, TentativeQuiz.id_ressource)
        .where(
            TentativeQuiz.id_ressource.in_(quiz),
            TentativeQuiz.id_apprenant.in_(ids_apprenants),
            TentativeQuiz.statut == StatutTentative.TERMINEE,
            TentativeQuiz.date_fin >= depuis,
        )
        .distinct()
    )
    for uid, id_quiz in lignes:
        resultat.setdefault(uid, set()).add(id_quiz)
    return resultat


def faits(
    session: Session,
    affectation: Affectation,
    ids_apprenants: list[UUID],
    cible_: Cible | None = None,
) -> set[UUID]:
    """Apprenants ayant terminé, depuis l'affectation, tous les quiz de la cible ; pour un
    exercice, ceux qui ont rendu leur copie (0019)."""
    cible_ = cible_ or cible(session, affectation)
    if cible_.copie_attendue:
        return set(
            session.scalars(
                select(Copie.id_apprenant).where(
                    Copie.id_affectation == affectation.id_affectation,
                    Copie.id_apprenant.in_(ids_apprenants),
                )
            )
        )
    termines = quiz_termines_depuis(
        session, cible_.quiz, affectation.date_affectation, ids_apprenants
    )
    return {uid for uid, quiz in termines.items() if len(quiz) == len(cible_.quiz)}


def statut_affectation(affectation: Affectation, cible_: Cible, fait: bool) -> StatutAffectation:
    if not cible_.suivie:
        return StatutAffectation.NON_SUIVI
    if fait:
        return StatutAffectation.FAIT
    if affectation.date_echeance is not None and affectation.date_echeance < maintenant():
        return StatutAffectation.EN_RETARD
    return StatutAffectation.A_FAIRE


def affectations_de(
    session: Session, apprenant: Utilisateur
) -> list[tuple[Affectation, Cible, Groupe]]:
    lignes = session.execute(
        select(Affectation, Groupe)
        .join(Groupe, Groupe.id_groupe == Affectation.id_groupe)
        .join(AppartenanceGroupe, AppartenanceGroupe.id_groupe == Groupe.id_groupe)
        .where(AppartenanceGroupe.id_apprenant == apprenant.id_utilisateur)
        .order_by(Affectation.date_echeance.asc().nulls_last(), Affectation.date_affectation)
    ).all()
    return [(a, cible(session, a), g) for a, g in lignes]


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


SEUIL_A_RENFORCER = 50  # % de réussite : en dessous, la notion est à renforcer
SEUIL_ACQUIS = 80
QUESTIONS_ACQUIS = 5  # une ou deux réponses justes ne suffisent pas à conclure


class Maitrise(StrEnum):
    """Niveau de maîtrise d'une notion (DG-01, ADR-34)."""

    A_RENFORCER = "A_RENFORCER"
    EN_COURS = "EN_COURS"
    ACQUISE = "ACQUISE"


@dataclass(frozen=True)
class LigneNotion:
    code: str
    libelle: str
    score: Decimal
    score_max: Decimal
    quiz: int
    questions: int = 0

    @property
    def pourcentage(self) -> int:
        return pourcentage(self.score, self.score_max)

    @property
    def maitrise(self) -> Maitrise:
        if self.pourcentage < SEUIL_A_RENFORCER:
            return Maitrise.A_RENFORCER
        if self.pourcentage >= SEUIL_ACQUIS and self.questions >= QUESTIONS_ACQUIS:
            return Maitrise.ACQUISE
        return Maitrise.EN_COURS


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
    tailles = (
        select(Question.id_ressource, func.count().label("questions"))
        .group_by(Question.id_ressource)
        .subquery("tailles")
    )
    lignes = session.execute(
        select(
            d.c.id_apprenant,
            Notion.code,
            Notion.libelle,
            func.sum(d.c.score),
            func.sum(d.c.score_max),
            func.count(d.c.id_ressource),
            func.sum(tailles.c.questions),
        )
        .join(tailles, tailles.c.id_ressource == d.c.id_ressource)
        .join(RessourceNotion, RessourceNotion.id_ressource == d.c.id_ressource)
        .join(Notion, Notion.id_notion == RessourceNotion.id_notion)
        .group_by(d.c.id_apprenant, Notion.code, Notion.libelle)
        .order_by(d.c.id_apprenant, Notion.libelle)
    )
    for uid, *champs in lignes:
        resultat[uid].append(LigneNotion(*champs))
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
            total = cumul.setdefault(ligne.code, [ligne.libelle, Decimal(0), Decimal(0), 0, 0, 0])
            total[1] += ligne.score
            total[2] += ligne.score_max
            total[3] += ligne.quiz
            total[4] = max(total[4], ligne.questions)  # par élève, pas au total
            total[5] += 1
    return sorted(
        (
            (LigneNotion(code, libelle, score, score_max, quiz, questions), apprenants)
            for code, (libelle, score, score_max, quiz, questions, apprenants) in cumul.items()
        ),
        key=lambda paire: paire[0].libelle,
    )
