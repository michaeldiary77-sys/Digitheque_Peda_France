"""Conception des quiz par le concepteur (Sprint 9, T-S9-04, H13, ADR-18).

Même cycle que les documents LaTeX (C31) : la vérification tient lieu de compilation, puis
la soumission envoie le quiz en relecture (`/relecture`) et l'administrateur le publie
(`/admin/ressources`). Réservé au rôle CONCEPTEUR, compte ACTIF, auteur du quiz.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependances import Courrier, SessionBD
from app.models import Discipline, Quiz, Ressource, StatutRessource, TypeRessource, Utilisateur
from app.routers.conception import DISCIPLINE, Concepteur, http, vues_relectures
from app.schemas.quiz import NouveauQuiz, Ordre, QuestionConception, QuizConception, SaisieQuestion
from app.schemas.ressources import CodeLibelle, NiveauVue
from app.services import conception, quiz, relecture
from app.services.conception import ErreurConception

routeur = APIRouter(prefix="/conception/quiz", tags=["conception des quiz"])


def mon_quiz(session: Session, id_ressource: UUID, moi: Utilisateur) -> Ressource:
    ressource = session.get(Ressource, id_ressource)
    if (
        ressource is None
        or ressource.type_ressource is not TypeRessource.QUIZ
        or ressource.statut is StatutRessource.CLASSE  # quiz d'un enseignant : `/enseignant`
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz introuvable.")
    if ressource.id_auteur != moi.id_utilisateur:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ce quiz appartient à un autre concepteur.",
        )
    return ressource


def vue(session: Session, ressource: Ressource) -> QuizConception:
    liste = quiz.questions(session, ressource)
    detail = session.get(Quiz, ressource.id_ressource)
    return QuizConception(
        id_ressource=ressource.id_ressource,
        titre=ressource.titre,
        resume=ressource.resume,
        statut=ressource.statut,
        niveau=NiveauVue.model_validate(ressource.niveau),
        notions=[CodeLibelle.model_validate(n) for n in ressource.notions],
        acces=ressource.acces,
        licence=ressource.licence,
        source=ressource.source,
        duree_minutes=detail.duree_minutes if detail else None,
        points_total=quiz.points_total(liste),
        questions=[QuestionConception.model_validate(q) for q in liste],
        relectures=vues_relectures(session, ressource),
    )


def executer(session: Session, action) -> None:
    try:
        action()
    except ErreurConception as erreur:
        session.rollback()
        raise http(erreur) from None
    session.commit()


@routeur.post(
    "", response_model=QuizConception, status_code=status.HTTP_201_CREATED, summary="Créer un quiz"
)
def creer(donnees: NouveauQuiz, moi: Concepteur, session: SessionBD) -> QuizConception:
    try:
        niveau, notions = conception.resoudre_alignement(session, donnees.niveau, donnees.notions)
    except ErreurConception as erreur:
        raise http(erreur) from None
    discipline = session.scalar(select(Discipline).where(Discipline.code == DISCIPLINE))
    ressource = Ressource(
        type_ressource=TypeRessource.QUIZ,
        titre=donnees.titre,
        resume=donnees.resume,
        id_discipline=discipline.id_discipline,
        id_niveau=niveau.id_niveau,
        acces=donnees.acces,
        statut=StatutRessource.BROUILLON,
        licence=donnees.licence,
        source=donnees.source,
        id_auteur=moi.id_utilisateur,
    )
    session.add(ressource)
    session.flush()
    session.add(Quiz(id_ressource=ressource.id_ressource, duree_minutes=donnees.duree_minutes))
    conception.aligner(session, ressource, niveau, notions)
    session.commit()
    return vue(session, ressource)


@routeur.get("/{id_ressource}", response_model=QuizConception, summary="Quiz et questions")
def lire(id_ressource: UUID, moi: Concepteur, session: SessionBD) -> QuizConception:
    return vue(session, mon_quiz(session, id_ressource, moi))


@routeur.post(
    "/{id_ressource}/questions",
    response_model=QuizConception,
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter une question (à la fin)",
)
def ajouter(
    id_ressource: UUID, donnees: SaisieQuestion, moi: Concepteur, session: SessionBD
) -> QuizConception:
    ressource = mon_quiz(session, id_ressource, moi)
    executer(session, lambda: quiz.ajouter_question(session, ressource, donnees))
    return vue(session, ressource)


@routeur.put(
    "/{id_ressource}/questions/{id_question}",
    response_model=QuizConception,
    summary="Modifier une question",
)
def modifier(
    id_ressource: UUID,
    id_question: UUID,
    donnees: SaisieQuestion,
    moi: Concepteur,
    session: SessionBD,
) -> QuizConception:
    ressource = mon_quiz(session, id_ressource, moi)
    executer(session, lambda: quiz.modifier_question(session, ressource, id_question, donnees))
    return vue(session, ressource)


@routeur.delete(
    "/{id_ressource}/questions/{id_question}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une question (les suivantes remontent)",
)
def supprimer(
    id_ressource: UUID, id_question: UUID, moi: Concepteur, session: SessionBD
) -> Response:
    ressource = mon_quiz(session, id_ressource, moi)
    executer(session, lambda: quiz.supprimer_question(session, ressource, id_question))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routeur.put("/{id_ressource}/ordre", response_model=QuizConception, summary="Réordonner")
def reordonner(
    id_ressource: UUID, donnees: Ordre, moi: Concepteur, session: SessionBD
) -> QuizConception:
    ressource = mon_quiz(session, id_ressource, moi)
    executer(session, lambda: quiz.reordonner(session, ressource, donnees.questions))
    return vue(session, ressource)


@routeur.post(
    "/{id_ressource}/verification",
    response_model=QuizConception,
    summary="Vérifier le quiz (tient lieu de compilation : passe en COMPILE)",
)
def verifier(id_ressource: UUID, moi: Concepteur, session: SessionBD) -> QuizConception:
    ressource = mon_quiz(session, id_ressource, moi)
    executer(session, lambda: quiz.verifier(session, ressource))
    return vue(session, ressource)


@routeur.post(
    "/{id_ressource}/soumission", response_model=QuizConception, summary="Soumettre à la relecture"
)
def soumettre(
    id_ressource: UUID, moi: Concepteur, session: SessionBD, courrier: Courrier
) -> QuizConception:
    ressource = mon_quiz(session, id_ressource, moi)
    executer(session, lambda: relecture.soumettre(session, ressource))
    for relecteur in relecture.relecteurs_a_prevenir(session, ressource):
        courrier.envoyer(relecture.courriel_soumission(relecteur, ressource))
    return vue(session, ressource)
