"""Suivi d'un élève (exigences « École Virtuelle » EN-07, EN-08, DG-01, EV-01 ; C19, C22).

Un seul calcul, utilisé par le parent (tout le travail de l'enfant) et par l'enseignant (sa
classe seulement) : travail donné avec sa note, résultats récents, progression semaine par
semaine et notions à renforcer. Le droit de voir l'élève est vérifié par l'appelant.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Affectation,
    Copie,
    Exercice,
    Groupe,
    Niveau,
    Notion,
    ProfilApprenant,
    Ressource,
    RessourceNotion,
    StatutRessource,
    StatutTentative,
    TentativeQuiz,
    TypeRessource,
    Utilisateur,
)
from app.services import groupes
from app.services.acces import EtatAbonnement, verifier_droits_acces
from app.services.authentification import maintenant
from app.services.groupes import Cible, LigneNotion, StatutAffectation, pourcentage

SEUIL_A_RENFORCER = 50  # % de réussite : en dessous, la notion est à renforcer
SEUIL_ACQUIS = 80  # un quiz réussi à ce niveau n'est plus proposé
SEMAINES = 6
RESULTATS_RECENTS = 8


def a_renforcer(notions: list[LigneNotion]) -> list[LigneNotion]:
    faibles = [n for n in notions if n.pourcentage < SEUIL_A_RENFORCER]
    return sorted(faibles, key=lambda n: (n.pourcentage, n.libelle))


# ---- travail donné


@dataclass(frozen=True)
class Travail:
    affectation: Affectation
    cible: Cible
    groupe: Groupe
    statut: StatutAffectation
    copie: Copie | None


def travaux(session: Session, apprenant: Utilisateur, groupe: Groupe | None = None):
    """Travail donné par ses classes (ou par `groupe` seulement), avec la copie rendue."""
    uid = apprenant.id_utilisateur
    lignes = [
        ligne
        for ligne in groupes.affectations_de(session, apprenant)
        if groupe is None or ligne[2].id_groupe == groupe.id_groupe
    ]
    copies = {
        c.id_affectation: c
        for c in session.scalars(
            select(Copie).where(
                Copie.id_apprenant == uid,
                Copie.id_affectation.in_([a.id_affectation for a, _, _ in lignes]),
            )
        )
    }
    resultat = []
    for affectation, cible, classe in lignes:
        copie = copies.get(affectation.id_affectation)
        fait = (
            copie is not None
            if cible.copie_attendue
            else uid in groupes.faits(session, affectation, [uid], cible)
        )
        statut = groupes.statut_affectation(affectation, cible, fait)
        resultat.append(Travail(affectation, cible, classe, statut, copie))
    return resultat


# ---- quiz terminés


@dataclass(frozen=True)
class Resultat:
    titre: str
    date_fin: datetime
    pourcentage: int


def resultats_recents(
    session: Session, id_apprenant: UUID, id_enseignant: UUID | None = None
) -> list[Resultat]:
    """`id_enseignant` : sans les quiz de classe d'un autre enseignant."""
    requete = (
        select(
            Ressource.titre, TentativeQuiz.date_fin, TentativeQuiz.score, TentativeQuiz.score_max
        )
        .join(Ressource, Ressource.id_ressource == TentativeQuiz.id_ressource)
        .where(
            TentativeQuiz.id_apprenant == id_apprenant,
            TentativeQuiz.statut == StatutTentative.TERMINEE,
        )
        .order_by(TentativeQuiz.date_fin.desc())
        .limit(RESULTATS_RECENTS)
    )
    if id_enseignant is not None:
        requete = requete.where(
            or_(
                Ressource.statut != StatutRessource.CLASSE,
                Ressource.id_auteur == id_enseignant,
            )
        )
    return [
        Resultat(titre, fin, pourcentage(score or Decimal(0), score_max))
        for titre, fin, score, score_max in session.execute(requete)
    ]


@dataclass(frozen=True)
class Semaine:
    debut: datetime
    quiz: int
    pourcentage: int


def evolution(session: Session, ids_apprenants: list[UUID]) -> list[Semaine]:
    """Réussite aux quiz des dernières semaines où il y en a eu, de la plus ancienne à la
    plus récente."""
    if not ids_apprenants:
        return []
    semaine = func.date_trunc("week", TentativeQuiz.date_fin)
    lignes = session.execute(
        select(
            semaine,
            func.count(),
            func.sum(func.coalesce(TentativeQuiz.score, 0)),
            func.sum(TentativeQuiz.score_max),
        )
        .where(
            TentativeQuiz.id_apprenant.in_(ids_apprenants),
            TentativeQuiz.statut == StatutTentative.TERMINEE,
            TentativeQuiz.date_fin >= maintenant() - timedelta(weeks=SEMAINES),
        )
        .group_by(semaine)
        .order_by(semaine)
    )
    return [Semaine(debut, n, pourcentage(score, maxi)) for debut, n, score, maxi in lignes]


def activite(session: Session, id_apprenant: UUID) -> tuple[datetime | None, int]:
    """(dernier quiz terminé ou copie rendue, nombre sur les 7 derniers jours)."""
    depuis = maintenant() - timedelta(days=7)
    derniere, recents = None, 0
    for colonne, condition in (
        (
            TentativeQuiz.date_fin,
            (TentativeQuiz.id_apprenant == id_apprenant)
            & (TentativeQuiz.statut == StatutTentative.TERMINEE),
        ),
        (Copie.date_rendu, Copie.id_apprenant == id_apprenant),
    ):
        date, nombre = session.execute(
            select(func.max(colonne), func.count().filter(colonne >= depuis)).where(condition)
        ).one()
        recents += nombre
        if date is not None and (derniere is None or date > derniere):
            derniere = date
    return derniere, recents


# ---- EV-01 : exercices et quiz adaptés au niveau de l'élève


class Raison(StrEnum):
    A_RENFORCER = "A_RENFORCER"  # résultats faibles sur cette notion
    OBJECTIF = "OBJECTIF"  # notion choisie dans son profil
    NIVEAU = "NIVEAU"  # de son niveau, pas encore réussi
    REVISION = "REVISION"  # niveau inférieur du même cycle


@dataclass(frozen=True)
class Suggestion:
    ressource: Ressource
    difficulte: int | None
    raison: Raison


# Choix larges du profil : ils couvrent tout un thème du référentiel.
THEMES_DU_PROFIL = {
    "calcul_numerique": "Nombres et calculs",
    "geometrie_plane": "Espace et géométrie",
    "fonctions": "Fonctions",
}


def est_choisie(notion: Notion, choix: list[str]) -> bool:
    """Le profil enregistre « fractions », le référentiel « C3_FRACTIONS »."""
    code = notion.code.partition("_")[2].lower()
    return code in choix or any(THEMES_DU_PROFIL.get(c) == notion.theme for c in choix)


def suggestions(
    session: Session,
    apprenant: Utilisateur,
    abonnement: EtatAbonnement,
    notion: str | None = None,
    difficulte: int | None = None,
    limite: int = 6,
) -> list[Suggestion]:
    """Exercices et quiz publiés qu'il a le droit d'ouvrir, de son niveau ou d'un niveau
    inférieur du même cycle : d'abord les notions mal réussies, puis celles de son profil,
    puis son niveau, puis la révision. Un quiz déjà bien réussi n'est plus proposé."""
    profil = session.get(ProfilApprenant, apprenant.id_utilisateur)
    if profil is None:
        return []
    mien = session.scalars(select(Niveau).where(Niveau.code == profil.niveau)).one()
    requete = (
        select(Ressource, Exercice.difficulte)
        .outerjoin(Exercice, Exercice.id_ressource == Ressource.id_ressource)
        .options(selectinload(Ressource.notions))
        .where(
            Ressource.statut == StatutRessource.PUBLIE,
            Ressource.type_ressource.in_((TypeRessource.EXERCICE, TypeRessource.QUIZ)),
            Ressource.niveau.has(
                and_(Niveau.id_cycle == mien.id_cycle, Niveau.ordre <= mien.ordre)
            ),
        )
    )
    if notion is not None:
        requete = requete.where(
            Ressource.id_ressource.in_(
                select(RessourceNotion.id_ressource)
                .join(Notion, Notion.id_notion == RessourceNotion.id_notion)
                .where(Notion.code == notion)
            )
        )
    if difficulte is not None:
        requete = requete.where(Exercice.difficulte == difficulte)

    uid = apprenant.id_utilisateur
    d = groupes.dernieres_tentatives([uid])
    reussites = {
        ident: pourcentage(score or Decimal(0), score_max)
        for ident, score, score_max in session.execute(
            select(d.c.id_ressource, d.c.score, d.c.score_max)
        )
    }
    faibles = {
        n.code: n.pourcentage
        for n in a_renforcer(groupes.progression_par_notion(session, [uid])[uid])
    }
    choix = [n.lower() for n in profil.notions_a_renforcer or []]

    classees = []
    for ressource, niveau_difficulte in session.execute(requete):
        if not verifier_droits_acces(ressource.acces, apprenant, abonnement).autorise:
            continue
        reussite = reussites.get(ressource.id_ressource)
        if reussite is not None and reussite >= SEUIL_ACQUIS:
            continue
        codes = {n.code for n in ressource.notions}
        pires = [faibles[c] for c in codes if c in faibles]
        if pires:
            raison, rang = Raison.A_RENFORCER, (0, min(pires))
        elif any(est_choisie(n, choix) for n in ressource.notions):
            raison, rang = Raison.OBJECTIF, (1, 0)
        elif ressource.id_niveau == mien.id_niveau:
            raison, rang = Raison.NIVEAU, (2, 0)
        else:
            raison, rang = Raison.REVISION, (3, 0)
        classees.append(
            (
                (
                    *rang,
                    ressource.id_niveau != mien.id_niveau,
                    reussite is not None,
                    niveau_difficulte or 0,
                    ressource.titre,
                ),
                Suggestion(ressource, niveau_difficulte, raison),
            )
        )
    classees.sort(key=lambda paire: paire[0])
    return [s for _, s in classees[:limite]]
