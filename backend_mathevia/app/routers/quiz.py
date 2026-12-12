"""Passation des quiz par l'apprenant (Sprint 9, T-S9-06, ADR-18).

Réservé au rôle APPRENANT, compte ACTIF. Le quiz doit être publié et accessible selon son
niveau d'accès (service du Sprint 6 : un quiz « abonnés » reste refusé jusqu'au S13).
Questions une à une, dans l'ordre (C10) ; aucune correction pendant la tentative (C9).
Reprise d'une tentative et modes entraînement / évaluation : Sprint 10.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependances import SessionBD, exiger_roles
from app.models import (
    Question,
    Quiz,
    Ressource,
    RoleUtilisateur,
    StatutRessource,
    StatutTentative,
    TentativeQuiz,
    TypeQuestion,
    TypeRessource,
    Utilisateur,
)
from app.routers.conception import http
from app.schemas.quiz import (
    QuestionPosee,
    QuizDisponible,
    Reponse,
    Resultat,
    ResultatQuestion,
    TentativeEtat,
)
from app.schemas.ressources import NiveauVue
from app.services import quiz as service
from app.services.acces import mention, verifier_droits_acces
from app.services.conception import ErreurConception

routeur = APIRouter(prefix="/quiz", tags=["quiz"])

Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT, actif=True))]
INTROUVABLE = "Quiz introuvable."


def accessible(session: Session, id_ressource: UUID, moi: Utilisateur) -> Ressource:
    ressource = service.quiz_publie(session, id_ressource)
    if ressource is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=INTROUVABLE)
    decision = verifier_droits_acces(ressource.acces, moi)
    if not decision.autorise:
        raise HTTPException(
            status_code=decision.statut_http,
            detail=decision.message,
            headers={"X-Code-Acces": decision.code.value},
        )
    return ressource


def ma_tentative(session: Session, id_tentative: UUID, moi: Utilisateur) -> TentativeQuiz:
    tentative = session.get(TentativeQuiz, id_tentative)
    if tentative is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tentative introuvable.")
    if tentative.id_apprenant != moi.id_utilisateur:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Cette tentative n'est pas la vôtre."
        )
    return tentative


def posee(question: Question) -> QuestionPosee:
    return QuestionPosee(
        id_question=question.id_question,
        ordre=question.ordre,
        type_question=question.type_question,
        enonce=question.enonce,
        options=list(question.options) if question.options else None,
        plusieurs_reponses=bool(question.bonnes_reponses and len(question.bonnes_reponses) > 1),
        points=question.points,
    )


def etat(session: Session, tentative: TentativeQuiz) -> TentativeEtat:
    ressource = session.get(Ressource, tentative.id_ressource)
    courante = (
        service.question_courante(session, tentative)
        if tentative.statut is StatutTentative.EN_COURS
        else None
    )
    return TentativeEtat(
        id_tentative=tentative.id_tentative,
        id_ressource=ressource.id_ressource,
        titre=ressource.titre,
        statut=tentative.statut,
        total=len(service.questions(session, ressource)),
        repondues=len(service.reponses(session, tentative)),
        question=courante and posee(courante),
    )


@routeur.get("", response_model=list[QuizDisponible], summary="Quiz publiés")
def lister(moi: Apprenant, session: SessionBD) -> list[QuizDisponible]:
    ressources = session.scalars(
        select(Ressource)
        .where(
            Ressource.type_ressource == TypeRessource.QUIZ,
            Ressource.statut == StatutRessource.PUBLIE,
        )
        .order_by(Ressource.titre)
    )
    resultat = []
    for ressource in ressources:
        nombre = len(service.questions(session, ressource))
        if nombre == 0:
            continue  # quiz du catalogue sans questions saisies
        detail = session.get(Quiz, ressource.id_ressource)
        resultat.append(
            QuizDisponible(
                id_ressource=ressource.id_ressource,
                titre=ressource.titre,
                niveau=NiveauVue.model_validate(ressource.niveau),
                nombre_questions=nombre,
                duree_minutes=detail.duree_minutes if detail else None,
                mention=mention(ressource.acces),
                accessible=verifier_droits_acces(ressource.acces, moi).autorise,
            )
        )
    return resultat


@routeur.post(
    "/{id_ressource}/tentatives",
    response_model=TentativeEtat,
    status_code=status.HTTP_201_CREATED,
    summary="Démarrer une tentative (première question)",
)
def demarrer(id_ressource: UUID, moi: Apprenant, session: SessionBD) -> TentativeEtat:
    ressource = accessible(session, id_ressource, moi)
    try:
        tentative = service.demarrer(session, ressource, moi)
    except ErreurConception as erreur:
        raise http(erreur) from None
    session.commit()
    return etat(session, tentative)


@routeur.get(
    "/tentatives/{id_tentative}", response_model=TentativeEtat, summary="Question courante"
)
def lire_tentative(id_tentative: UUID, moi: Apprenant, session: SessionBD) -> TentativeEtat:
    return etat(session, ma_tentative(session, id_tentative, moi))


@routeur.post(
    "/tentatives/{id_tentative}/reponses",
    response_model=TentativeEtat,
    summary="Répondre à la question courante (question suivante en retour)",
)
def repondre(
    id_tentative: UUID, donnees: Reponse, moi: Apprenant, session: SessionBD
) -> TentativeEtat:
    tentative = ma_tentative(session, id_tentative, moi)
    try:
        service.repondre(session, tentative, donnees)
    except ErreurConception as erreur:
        session.rollback()
        raise http(erreur) from None
    session.commit()
    return etat(session, tentative)


@routeur.post(
    "/tentatives/{id_tentative}/terminer",
    response_model=Resultat,
    summary="Terminer (questions sans réponse : 0 point)",
)
def terminer(id_tentative: UUID, moi: Apprenant, session: SessionBD) -> Resultat:
    tentative = ma_tentative(session, id_tentative, moi)
    try:
        service.terminer(session, tentative)
    except ErreurConception as erreur:
        raise http(erreur) from None
    session.commit()
    return resultat(session, tentative)


@routeur.get(
    "/tentatives/{id_tentative}/resultat", response_model=Resultat, summary="Score de la tentative"
)
def lire_resultat(id_tentative: UUID, moi: Apprenant, session: SessionBD) -> Resultat:
    tentative = ma_tentative(session, id_tentative, moi)
    if tentative.statut is not StatutTentative.TERMINEE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Le résultat sera disponible à la fin du quiz.",
        )
    return resultat(session, tentative)


def resultat(session: Session, tentative: TentativeQuiz) -> Resultat:
    ressource = session.get(Ressource, tentative.id_ressource)
    deja = service.reponses(session, tentative)
    lignes = []
    for question in service.questions(session, ressource):
        reponse = deja.get(question.id_question)
        lignes.append(
            ResultatQuestion(
                ordre=question.ordre,
                type_question=question.type_question,
                points=question.points,
                repondue=reponse is not None,
                est_correcte=reponse.est_correcte if reponse else False,
                points_obtenus=reponse.points_obtenus if reponse else 0,
            )
        )
    a_corriger = sum(
        1
        for q in service.questions(session, ressource)
        if q.type_question is TypeQuestion.TEXTE_LIBRE and q.id_question in deja
    )
    return Resultat(
        id_tentative=tentative.id_tentative,
        titre=ressource.titre,
        date_debut=tentative.date_debut,
        date_fin=tentative.date_fin,
        score=tentative.score,
        score_max=tentative.score_max,
        total=len(lignes),
        repondues=len(deja),
        a_corriger=a_corriger,
        questions=lignes,
    )
