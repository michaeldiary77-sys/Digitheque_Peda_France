"""Passation des quiz par l'apprenant (Sprint 9, T-S9-06, ADR-18).

Réservé au rôle APPRENANT, compte ACTIF. Le quiz doit être publié et accessible selon son
niveau d'accès (service du Sprint 6 : un quiz « abonnés » reste refusé jusqu'au S13).
Questions une à une, dans l'ordre (C10) ; aucune correction pendant la tentative (C9).
Sprint 10 (ADR-19) : modes ENTRAINEMENT / EVALUATION, reprise d'une tentative EN_COURS,
correction détaillée après la fin, auto-évaluation du texte libre (C61).
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependances import SessionBD, exiger_roles
from app.models import (
    ModeQuiz,
    Niveau,
    ProfilApprenant,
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
    AutoEvaluation,
    CorrectionDetaillee,
    CorrectionQuestion,
    Demarrage,
    QuestionPosee,
    QuizDisponible,
    Reponse,
    Resultat,
    ResultatQuestion,
    Retour,
    TentativeEtat,
    TentativeResume,
)
from app.schemas.ressources import NiveauVue
from app.services import quiz as service
from app.services.acces import etat_abonnement, mention, verifier_droits_acces
from app.services.conception import ErreurConception
from app.services.contenus_classe import donne_a

routeur = APIRouter(prefix="/quiz", tags=["quiz"])

Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT, actif=True))]
INTROUVABLE = "Quiz introuvable."


def accessible(session: Session, id_ressource: UUID, moi: Utilisateur) -> Ressource:
    """Quiz publié selon son niveau d'accès, ou quiz d'un enseignant donné à ma classe (0019)."""
    ressource = session.get(Ressource, id_ressource)
    if (
        ressource is not None
        and ressource.type_ressource is TypeRessource.QUIZ
        and ressource.statut is StatutRessource.CLASSE
        and donne_a(session, ressource, moi)
    ):
        return ressource
    ressource = service.quiz_publie(session, id_ressource)
    if ressource is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=INTROUVABLE)
    decision = verifier_droits_acces(ressource.acces, moi, etat_abonnement(session, moi))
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
    if service.expiree(tentative):  # règle de reprise : terminée d'office après le délai
        service.terminer(session, tentative)
        session.commit()
    return tentative


def retour(question: Question, reponse) -> Retour:
    return Retour(
        ordre=question.ordre,
        est_correcte=reponse.est_correcte,
        bonne_reponse=service.bonne_reponse(question),
        explication=question.explication,
    )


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


def etat(
    session: Session, tentative: TentativeQuiz, dernier_retour: Retour | None = None
) -> TentativeEtat:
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
        mode=tentative.mode,
        date_debut=tentative.date_debut,
        statut=tentative.statut,
        total=len(service.questions(session, ressource)),
        repondues=len(service.reponses(session, tentative)),
        question=courante and posee(courante),
        retour=dernier_retour,
    )


@routeur.get("", response_model=list[QuizDisponible], summary="Quiz publiés")
def lister(moi: Apprenant, session: SessionBD) -> list[QuizDisponible]:
    """Les quiz du niveau de l'élève d'abord, puis les autres niveaux, dans l'ordre du catalogue."""
    profil = session.get(ProfilApprenant, moi.id_utilisateur)
    ressources = session.scalars(
        select(Ressource)
        .where(
            Ressource.type_ressource == TypeRessource.QUIZ,
            Ressource.statut == StatutRessource.PUBLIE,
        )
        .join(Niveau, Niveau.id_niveau == Ressource.id_niveau)
        .order_by(
            (Niveau.code == profil.niveau).desc() if profil else Niveau.ordre,
            Niveau.ordre,
            Ressource.date_publication.desc(),
            Ressource.titre,
        )
    )
    abonnement = etat_abonnement(session, moi)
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
                accessible=verifier_droits_acces(ressource.acces, moi, abonnement).autorise,
            )
        )
    return resultat


@routeur.post(
    "/{id_ressource}/tentatives",
    response_model=TentativeEtat,
    status_code=status.HTTP_201_CREATED,
    summary="Démarrer une tentative (première question)",
)
def demarrer(
    id_ressource: UUID, moi: Apprenant, session: SessionBD, donnees: Demarrage | None = None
) -> TentativeEtat:
    """Mode ENTRAINEMENT par défaut. 409 si une tentative est en cours : son identifiant
    est dans l'en-tête `X-Tentative-En-Cours` (reprise : `GET …/tentative-en-cours`)."""
    ressource = accessible(session, id_ressource, moi)
    mode = donnees.mode if donnees else ModeQuiz.ENTRAINEMENT
    en_cours = service.tentative_en_cours(session, ressource, moi)
    session.commit()  # une tentative expirée a pu être terminée
    if en_cours is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Une tentative de ce quiz est déjà en cours : reprenez-la ou terminez-la.",
            headers={"X-Tentative-En-Cours": str(en_cours.id_tentative)},
        )
    try:
        tentative = service.demarrer(session, ressource, moi, mode)
    except ErreurConception as erreur:
        raise http(erreur) from None
    session.commit()
    return etat(session, tentative)


@routeur.get(
    "/{id_ressource}/tentative-en-cours",
    response_model=TentativeEtat,
    summary="Reprendre la tentative en cours (réponses conservées)",
)
def reprendre(id_ressource: UUID, moi: Apprenant, session: SessionBD) -> TentativeEtat:
    ressource = accessible(session, id_ressource, moi)
    tentative = service.tentative_en_cours(session, ressource, moi)
    session.commit()
    if tentative is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Aucune tentative en cours à reprendre."
        )
    return etat(session, tentative)


@routeur.get("/tentatives", response_model=list[TentativeResume], summary="Mes tentatives")
def mes_tentatives(
    moi: Apprenant, session: SessionBD, statut: StatutTentative | None = None
) -> list[TentativeResume]:
    requete = (
        select(TentativeQuiz, Ressource.titre)
        .join(Ressource, Ressource.id_ressource == TentativeQuiz.id_ressource)
        .where(TentativeQuiz.id_apprenant == moi.id_utilisateur)
        .order_by(TentativeQuiz.date_debut.desc())
    )
    lignes = session.execute(requete).all()
    for tentative, _ in lignes:
        service.expirer_si_besoin(session, tentative)
    session.commit()
    return [
        TentativeResume(
            id_tentative=t.id_tentative,
            id_ressource=t.id_ressource,
            titre=titre,
            mode=t.mode,
            statut=t.statut,
            date_debut=t.date_debut,
            date_fin=t.date_fin,
            score=t.score,
            score_max=t.score_max,
        )
        for t, titre in lignes
        if statut is None or t.statut is statut
    ]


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
    """ENTRAINEMENT : `retour` donne la correction de la question répondue ; EVALUATION :
    aucun retour avant la fin (C9)."""
    tentative = ma_tentative(session, id_tentative, moi)
    try:
        reponse = service.repondre(session, tentative, donnees)
    except ErreurConception as erreur:
        session.rollback()
        raise http(erreur) from None
    session.commit()
    dernier = None
    if tentative.mode is ModeQuiz.ENTRAINEMENT:
        dernier = retour(session.get(Question, reponse.id_question), reponse)
    return etat(session, tentative, dernier)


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
        mode=tentative.mode,
        date_debut=tentative.date_debut,
        date_fin=tentative.date_fin,
        score=tentative.score,
        score_max=tentative.score_max,
        total=len(lignes),
        repondues=len(deja),
        a_corriger=a_corriger,
        questions=lignes,
    )


# ---- Sprint 10 : correction détaillée et auto-évaluation


def correction(session: Session, tentative: TentativeQuiz) -> CorrectionDetaillee:
    ressource = session.get(Ressource, tentative.id_ressource)
    deja = service.reponses(session, tentative)
    lignes = []
    for question in service.questions(session, ressource):
        reponse = deja.get(question.id_question)
        libre = question.type_question is TypeQuestion.TEXTE_LIBRE
        lignes.append(
            CorrectionQuestion(
                id_question=question.id_question,
                ordre=question.ordre,
                type_question=question.type_question,
                enonce=question.enonce,
                options=list(question.options) if question.options else None,
                votre_reponse=service.reponse_donnee(question, reponse),
                bonne_reponse=service.bonne_reponse(question),
                explication=question.explication,
                correction_latex=question.correction_latex,
                correction_validee=question.correction_validee,
                points=question.points,
                est_correcte=reponse.est_correcte if reponse else False,
                points_obtenus=reponse.points_obtenus if reponse else 0,
                auto_evaluation=reponse.auto_evaluation if reponse else None,
                peut_s_auto_evaluer=bool(libre and reponse and reponse.auto_evaluation is None),
            )
        )
    return CorrectionDetaillee(
        id_tentative=tentative.id_tentative,
        titre=ressource.titre,
        mode=tentative.mode,
        score=tentative.score,
        score_max=tentative.score_max,
        auto_evaluation_comptee=tentative.mode is ModeQuiz.ENTRAINEMENT,
        questions=lignes,
    )


@routeur.get(
    "/tentatives/{id_tentative}/correction",
    response_model=CorrectionDetaillee,
    summary="Correction détaillée (une fois la tentative terminée)",
)
def lire_correction(id_tentative: UUID, moi: Apprenant, session: SessionBD) -> CorrectionDetaillee:
    tentative = ma_tentative(session, id_tentative, moi)
    if tentative.statut is not StatutTentative.TERMINEE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La correction sera disponible à la fin du quiz.",
        )
    return correction(session, tentative)


@routeur.post(
    "/tentatives/{id_tentative}/auto-evaluation",
    response_model=CorrectionDetaillee,
    summary="Auto-évaluer une réponse à texte libre (C61)",
)
def auto_evaluer(
    id_tentative: UUID, donnees: AutoEvaluation, moi: Apprenant, session: SessionBD
) -> CorrectionDetaillee:
    tentative = ma_tentative(session, id_tentative, moi)
    try:
        service.auto_evaluer(session, tentative, donnees.id_question, donnees.juste)
    except ErreurConception as erreur:
        session.rollback()
        raise http(erreur) from None
    session.commit()
    return correction(session, tentative)
