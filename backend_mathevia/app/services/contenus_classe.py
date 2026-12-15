"""Contenus d'un enseignant pour ses classes : cours, exercices et quiz (migration 0019).

Un contenu au statut CLASSE ne passe ni par la relecture ni par l'administration : il n'est
jamais au catalogue, et un élève ne l'ouvre que s'il est donné à une de ses classes.

Un cours ou un exercice se corrige à tout moment. Les questions d'un quiz sont figées dès qu'il
est donné ou qu'un élève y a répondu : toute la classe répond au même quiz.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import (
    Affectation,
    AppartenanceGroupe,
    Cours,
    Discipline,
    Exercice,
    Groupe,
    NiveauAcces,
    Quiz,
    Ressource,
    StatutRessource,
    TentativeQuiz,
    TypeQuestion,
    TypeRessource,
    Utilisateur,
)
from app.services import conception
from app.services.conception import ErreurConception

LICENCE = "Contenu de l'enseignant, réservé à ses classes"
DIFFICULTE = 3  # colonne obligatoire du catalogue, sans objet pour une classe


def mes_contenus(session: Session, enseignant: Utilisateur) -> list[Ressource]:
    return list(
        session.scalars(
            select(Ressource)
            .where(
                Ressource.id_auteur == enseignant.id_utilisateur,
                Ressource.statut == StatutRessource.CLASSE,
            )
            .order_by(Ressource.date_creation.desc())
        )
    )


def mon_contenu(session: Session, id_ressource: UUID, enseignant: Utilisateur) -> Ressource:
    ressource = session.get(Ressource, id_ressource)
    if (
        ressource is None
        or ressource.statut is not StatutRessource.CLASSE
        or ressource.id_auteur != enseignant.id_utilisateur
    ):
        raise ErreurConception("Contenu introuvable parmi les vôtres.", 404)
    return ressource


def classes(session: Session, ressource: Ressource) -> list[str]:
    return list(
        session.scalars(
            select(Groupe.nom)
            .join(Affectation, Affectation.id_groupe == Groupe.id_groupe)
            .where(Affectation.id_ressource == ressource.id_ressource)
            .order_by(Groupe.nom)
        )
    )


def a_des_reponses(session: Session, ressource: Ressource) -> bool:
    return session.scalar(
        select(exists().where(TentativeQuiz.id_ressource == ressource.id_ressource))
    )


def questions_modifiables(session: Session, ressource: Ressource) -> bool:
    return not classes(session, ressource) and not a_des_reponses(session, ressource)


def creer(session: Session, enseignant: Utilisateur, donnees) -> Ressource:
    niveau, notions = conception.resoudre_alignement(session, donnees.niveau, donnees.notions)
    discipline = session.scalar(select(Discipline).where(Discipline.code == "MATHEMATIQUES"))
    ressource = Ressource(
        type_ressource=TypeRessource(donnees.type_ressource.value),
        titre=donnees.titre,
        resume=donnees.resume,
        id_discipline=discipline.id_discipline,
        id_niveau=niveau.id_niveau,
        acces=NiveauAcces.CONNECTE,
        statut=StatutRessource.CLASSE,
        licence=LICENCE,
        id_auteur=enseignant.id_utilisateur,
    )
    session.add(ressource)
    session.flush()
    if ressource.type_ressource is TypeRessource.COURS:
        detail = Cours(id_ressource=ressource.id_ressource, contenu=donnees.texte)
    elif ressource.type_ressource is TypeRessource.EXERCICE:
        detail = Exercice(
            id_ressource=ressource.id_ressource,
            enonce=donnees.texte,
            difficulte=DIFFICULTE,
            indication=donnees.indication,
            corrige=donnees.corrige,
        )
    else:
        detail = Quiz(id_ressource=ressource.id_ressource, duree_minutes=donnees.duree_minutes)
    session.add(detail)
    conception.aligner(session, ressource, niveau, notions)
    return ressource


def modifier(session: Session, ressource: Ressource, donnees) -> None:
    if ressource.type_ressource.value != donnees.type_ressource.value:
        raise ErreurConception("Le type d'un contenu ne change pas.", 422)
    niveau, notions = conception.resoudre_alignement(session, donnees.niveau, donnees.notions)
    ressource.titre = donnees.titre
    ressource.resume = donnees.resume
    conception.aligner(session, ressource, niveau, notions)
    if ressource.type_ressource is TypeRessource.COURS:
        session.get(Cours, ressource.id_ressource).contenu = donnees.texte
    elif ressource.type_ressource is TypeRessource.EXERCICE:
        exercice = session.get(Exercice, ressource.id_ressource)
        exercice.enonce = donnees.texte
        exercice.indication = donnees.indication
        exercice.corrige = donnees.corrige
    else:
        session.get(Quiz, ressource.id_ressource).duree_minutes = donnees.duree_minutes
    session.flush()


def supprimer(session: Session, ressource: Ressource) -> None:
    if classes(session, ressource):
        raise ErreurConception("Retirez d'abord ce contenu des classes à qui il est donné.", 409)
    if a_des_reponses(session, ressource):
        raise ErreurConception(
            "Des élèves ont répondu à ce quiz : le supprimer effacerait leurs résultats.", 409
        )
    session.delete(ressource)
    session.flush()


def quiz_modifiable(session: Session, id_ressource: UUID, enseignant: Utilisateur) -> Ressource:
    ressource = mon_contenu(session, id_ressource, enseignant)
    if ressource.type_ressource is not TypeRessource.QUIZ:
        raise ErreurConception("Ce contenu n'est pas un quiz.", 404)
    if not questions_modifiables(session, ressource):
        raise ErreurConception(
            "Ce quiz est donné à une classe ou des élèves y ont répondu : ses questions ne "
            "changent plus.",
            409,
        )
    return ressource


def verifier_question(donnees) -> None:
    if donnees.type_question is TypeQuestion.TEXTE_LIBRE:
        raise ErreurConception(
            "Pour une réponse rédigée, créez un exercice : vous corrigerez les copies.", 422
        )


def donne_a(session: Session, ressource: Ressource, apprenant: Utilisateur) -> bool:
    """Le contenu est donné à une classe dont l'élève est membre."""
    return session.scalar(
        select(
            exists()
            .where(Affectation.id_ressource == ressource.id_ressource)
            .where(AppartenanceGroupe.id_groupe == Affectation.id_groupe)
            .where(AppartenanceGroupe.id_apprenant == apprenant.id_utilisateur)
        )
    )
