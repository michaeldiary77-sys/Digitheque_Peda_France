"""Quiz : conception par le concepteur et passation par l'apprenant (Sprint 9, ADR-18).

Conception (H13, proposition) : le concepteur crée le quiz et ses questions ; le quiz suit
le cycle C31 comme les documents LaTeX. La « vérification » tient lieu de compilation :
elle contrôle que le quiz est complet et le fait passer en COMPILE. Toute modification
des questions ramène à BROUILLON.

Passation : questions une à une, dans l'ordre (C10) ; la réponse n'est corrigée qu'à
l'enregistrement et la correction n'est pas montrée pendant la tentative (C9).
"""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Question,
    Quiz,
    ReponseApprenant,
    Ressource,
    StatutRessource,
    StatutTentative,
    TentativeQuiz,
    TypeQuestion,
    Utilisateur,
)
from app.services.authentification import maintenant
from app.services.conception import ErreurConception, appliquer
from app.services.correction import ReponseIllisible, corriger, lire_nombre, score
from app.services.cycle_ressource import Evenement

QUESTIONS_MAX = 50


def questions(session: Session, ressource: Ressource) -> list[Question]:
    return list(
        session.scalars(
            select(Question)
            .where(Question.id_ressource == ressource.id_ressource)
            .order_by(Question.ordre)
        )
    )


def points_total(liste: list[Question]) -> Decimal:
    return sum((q.points for q in liste), Decimal(0))


# ---- conception (T-S9-04)


def remplir(question: Question, donnees) -> None:
    for champ in (
        "type_question",
        "enonce",
        "options",
        "bonnes_reponses",
        "valeur_attendue",
        "tolerance",
        "reponse_modele",
        "explication",
        "points",
    ):
        setattr(question, champ, getattr(donnees, champ))


def ajouter_question(session: Session, ressource: Ressource, donnees) -> Question:
    appliquer(ressource, Evenement.NOUVELLE_VERSION)
    session.execute(
        select(Ressource.id_ressource)
        .where(Ressource.id_ressource == ressource.id_ressource)
        .with_for_update()
    )
    nombre = session.scalar(
        select(func.count()).where(Question.id_ressource == ressource.id_ressource)
    )
    if nombre >= QUESTIONS_MAX:
        raise ErreurConception(f"Un quiz compte au plus {QUESTIONS_MAX} questions.", 422)
    question = Question(id_ressource=ressource.id_ressource, ordre=nombre + 1)
    remplir(question, donnees)
    session.add(question)
    session.flush()
    return question


def question_du_quiz(session: Session, ressource: Ressource, id_question: UUID) -> Question:
    question = session.get(Question, id_question)
    if question is None or question.id_ressource != ressource.id_ressource:
        raise ErreurConception("Question introuvable.", 404)
    return question


def modifier_question(session: Session, ressource: Ressource, id_question: UUID, donnees):
    question = question_du_quiz(session, ressource, id_question)
    appliquer(ressource, Evenement.NOUVELLE_VERSION)
    remplir(question, donnees)
    session.flush()
    return question


def supprimer_question(session: Session, ressource: Ressource, id_question: UUID) -> None:
    question = question_du_quiz(session, ressource, id_question)
    appliquer(ressource, Evenement.NOUVELLE_VERSION)
    session.delete(question)
    session.flush()
    for ordre, restante in enumerate(questions(session, ressource), start=1):
        restante.ordre = ordre  # contrainte d'unicité différée à la fin de la transaction
    session.flush()


def reordonner(session: Session, ressource: Ressource, ordre: list[UUID]) -> None:
    liste = questions(session, ressource)
    if len(ordre) != len(liste) or set(ordre) != {q.id_question for q in liste}:
        raise ErreurConception("Donnez chaque question du quiz une seule fois.", 422)
    appliquer(ressource, Evenement.NOUVELLE_VERSION)
    par_id = {q.id_question: q for q in liste}
    for position, identifiant in enumerate(ordre, start=1):
        par_id[identifiant].ordre = position
    session.flush()


def verifier(session: Session, ressource: Ressource) -> None:
    """Tient lieu de compilation (C33) : quiz complet → COMPILE."""
    liste = questions(session, ressource)
    if not liste:
        raise ErreurConception("Ajoutez au moins une question avant de vérifier le quiz.", 409)
    appliquer(ressource, Evenement.COMPILATION_REUSSIE)
    detail = session.get(Quiz, ressource.id_ressource)
    detail.nombre_questions = len(liste)
    session.flush()


# ---- passation (T-S9-06)


def tentative_en_cours(
    session: Session, ressource: Ressource, apprenant: Utilisateur
) -> TentativeQuiz | None:
    return session.scalar(
        select(TentativeQuiz).where(
            TentativeQuiz.id_ressource == ressource.id_ressource,
            TentativeQuiz.id_apprenant == apprenant.id_utilisateur,
            TentativeQuiz.statut == StatutTentative.EN_COURS,
        )
    )


def demarrer(session: Session, ressource: Ressource, apprenant: Utilisateur) -> TentativeQuiz:
    liste = questions(session, ressource)
    if not liste:
        raise ErreurConception("Ce quiz n'a pas encore de questions.", 409)
    if tentative_en_cours(session, ressource, apprenant) is not None:
        raise ErreurConception(
            "Une tentative de ce quiz est déjà en cours : terminez-la d'abord.", 409
        )
    tentative = TentativeQuiz(
        id_ressource=ressource.id_ressource,
        id_apprenant=apprenant.id_utilisateur,
        score_max=points_total(liste),
    )
    session.add(tentative)
    session.flush()
    return tentative


def reponses(session: Session, tentative: TentativeQuiz) -> dict[UUID, ReponseApprenant]:
    return {
        r.id_question: r
        for r in session.scalars(
            select(ReponseApprenant).where(ReponseApprenant.id_tentative == tentative.id_tentative)
        )
    }


def question_courante(session: Session, tentative: TentativeQuiz) -> Question | None:
    ressource = session.get(Ressource, tentative.id_ressource)
    deja = reponses(session, tentative)
    return next((q for q in questions(session, ressource) if q.id_question not in deja), None)


def repondre(session: Session, tentative: TentativeQuiz, donnees) -> ReponseApprenant:
    if tentative.statut is not StatutTentative.EN_COURS:
        raise ErreurConception("Cette tentative est terminée.", 409)
    courante = question_courante(session, tentative)
    if courante is None or courante.id_question != donnees.id_question:
        raise ErreurConception(
            "Répondez à la question affichée : les questions se suivent dans l'ordre.", 409
        )
    reponse = ReponseApprenant(
        id_tentative=tentative.id_tentative, id_question=courante.id_question
    )
    attendu = {
        TypeQuestion.QCM: "choix",
        TypeQuestion.NUMERIQUE: "valeur",
        TypeQuestion.TEXTE_LIBRE: "texte",
    }[courante.type_question]
    if getattr(donnees, attendu) is None:
        raise ErreurConception(f"Cette question attend une réponse de type « {attendu} ».", 422)
    valeur = None
    if courante.type_question is TypeQuestion.QCM:
        if not all(1 <= c <= len(courante.options) for c in donnees.choix):
            raise ErreurConception("Ce choix ne fait pas partie des réponses proposées.", 422)
        if len(courante.bonnes_reponses) == 1 and len(donnees.choix) != 1:
            raise ErreurConception("Cette question n'attend qu'une seule réponse.", 422)
        reponse.choix = sorted(set(donnees.choix))
    elif courante.type_question is TypeQuestion.NUMERIQUE:
        try:
            valeur = lire_nombre(donnees.valeur)
        except ReponseIllisible as erreur:
            raise ErreurConception(str(erreur), 422) from None
        reponse.valeur_numerique = valeur
    else:
        reponse.texte = donnees.texte.strip()
    correction = corriger(
        courante.type_question,
        courante.points,
        bonnes_reponses=courante.bonnes_reponses,
        valeur_attendue=courante.valeur_attendue,
        tolerance=courante.tolerance,
        choix=reponse.choix,
        valeur=valeur,
    )
    reponse.est_correcte = correction.est_correcte
    reponse.points_obtenus = correction.points_obtenus
    session.add(reponse)
    session.flush()
    if question_courante(session, tentative) is None:
        terminer(session, tentative)
    return reponse


def terminer(session: Session, tentative: TentativeQuiz) -> None:
    """Les questions sans réponse valent 0 ; le score est figé."""
    if tentative.statut is StatutTentative.TERMINEE:
        raise ErreurConception("Cette tentative est déjà terminée.", 409)
    tentative.score = score([r.points_obtenus for r in reponses(session, tentative).values()])
    tentative.statut = StatutTentative.TERMINEE
    tentative.date_fin = maintenant()
    session.flush()


def quiz_publie(session: Session, id_ressource: UUID) -> Ressource | None:
    ressource = session.get(Ressource, id_ressource)
    if ressource is None or ressource.statut is not StatutRessource.PUBLIE:
        return None
    if ressource.type_ressource.value != "QUIZ":
        return None
    return ressource
