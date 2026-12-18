"""Quiz : conception par le concepteur et passation par l'apprenant (Sprint 9, ADR-18).

Conception (H13, proposition) : le concepteur crée le quiz et ses questions ; le quiz suit
le cycle C31 comme les documents LaTeX. La « vérification » tient lieu de compilation :
elle contrôle que le quiz est complet et le fait passer en COMPILE. Toute modification
des questions ramène à BROUILLON.

Passation : questions une à une, dans l'ordre (C10) ; la réponse n'est corrigée qu'à
l'enregistrement et la correction n'est pas montrée pendant la tentative (C9).

Sprint 10 (ADR-19) :
- modes : ENTRAINEMENT (retour après chaque réponse) ou EVALUATION (rien avant la fin) ;
- reprise : une tentative EN_COURS se reprend avec ses réponses pendant
  `QUIZ_REPRISE_JOURS` jours, puis elle est terminée d'office ;
- texte libre (C61) : auto-évaluation après la fin, comptée en ENTRAINEMENT seulement ;
- correction détaillée seulement une fois la tentative terminée ; les corrections du quiz
  sont validées quand le relecteur valide le quiz.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import (
    Correction,
    ModeQuiz,
    Question,
    QuestionBattle,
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
from app.services.correction import Correction as ResultatCorrection
from app.services.correction import ReponseIllisible, corriger, lire_nombre, score
from app.services.cycle_ressource import Evenement

QUESTIONS_MAX = 50


def deja_joue(session: Session, id_ressource: UUID) -> bool:
    """Quiz commencé par un élève, ou repris dans une Battle : ses questions ne changent plus."""
    tentative = exists().where(TentativeQuiz.id_ressource == id_ressource)
    battle = exists().where(
        QuestionBattle.id_question == Question.id_question,
        Question.id_ressource == id_ressource,
    )
    return session.scalar(select(tentative | battle))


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


def remplir(question: Question, donnees, id_auteur: UUID | None = None) -> None:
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
    texte = donnees.correction_latex
    if texte is None:
        question.correction = None
    elif question.correction is None or question.correction.contenu_latex != texte:
        # Toute rédaction nouvelle est à revalider par le relecteur.
        question.correction = Correction(contenu_latex=texte, id_auteur=id_auteur)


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
    remplir(question, donnees, ressource.id_auteur)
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
    remplir(question, donnees, ressource.id_auteur)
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


def expiree(tentative: TentativeQuiz) -> bool:
    limite = tentative.date_debut + timedelta(days=parametres.quiz_reprise_jours)
    return tentative.statut is StatutTentative.EN_COURS and maintenant() > limite


def expirer_si_besoin(session: Session, tentative: TentativeQuiz) -> None:
    """Règle de reprise (H6, provisoire) : passé le délai, la tentative est terminée."""
    if expiree(tentative):
        terminer(session, tentative)


def tentative_en_cours(
    session: Session, ressource: Ressource, apprenant: Utilisateur
) -> TentativeQuiz | None:
    """La tentative à reprendre, réponses conservées ; None si aucune (ou expirée)."""
    tentative = session.scalar(
        select(TentativeQuiz).where(
            TentativeQuiz.id_ressource == ressource.id_ressource,
            TentativeQuiz.id_apprenant == apprenant.id_utilisateur,
            TentativeQuiz.statut == StatutTentative.EN_COURS,
        )
    )
    if tentative is not None:
        expirer_si_besoin(session, tentative)
        if tentative.statut is StatutTentative.TERMINEE:
            return None
    return tentative


def demarrer(
    session: Session,
    ressource: Ressource,
    apprenant: Utilisateur,
    mode: ModeQuiz = ModeQuiz.ENTRAINEMENT,
) -> TentativeQuiz:
    liste = questions(session, ressource)
    if not liste:
        raise ErreurConception("Ce quiz n'a pas encore de questions.", 409)
    if tentative_en_cours(session, ressource, apprenant) is not None:
        raise ErreurConception(
            "Une tentative de ce quiz est déjà en cours : reprenez-la ou terminez-la.", 409
        )
    tentative = TentativeQuiz(
        id_ressource=ressource.id_ressource,
        id_apprenant=apprenant.id_utilisateur,
        score_max=points_total(liste),
        mode=mode,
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


@dataclass(frozen=True)
class ReponseLue:
    choix: list[int] | None
    valeur: Decimal | None
    texte: str | None
    correction: ResultatCorrection


def lire_reponse(question: Question, donnees) -> ReponseLue:
    """Vérifie la forme de la réponse et la corrige (aussi pour les Battles)."""
    attendu = {
        TypeQuestion.QCM: "choix",
        TypeQuestion.NUMERIQUE: "valeur",
        TypeQuestion.TEXTE_LIBRE: "texte",
    }[question.type_question]
    if getattr(donnees, attendu) is None:
        raise ErreurConception(f"Cette question attend une réponse de type « {attendu} ».", 422)
    choix = valeur = texte = None
    if question.type_question is TypeQuestion.QCM:
        if not all(1 <= c <= len(question.options) for c in donnees.choix):
            raise ErreurConception("Ce choix ne fait pas partie des réponses proposées.", 422)
        if len(question.bonnes_reponses) == 1 and len(donnees.choix) != 1:
            raise ErreurConception("Cette question n'attend qu'une seule réponse.", 422)
        choix = sorted(set(donnees.choix))
    elif question.type_question is TypeQuestion.NUMERIQUE:
        try:
            valeur = lire_nombre(donnees.valeur)
        except ReponseIllisible as erreur:
            raise ErreurConception(str(erreur), 422) from None
    else:
        texte = donnees.texte.strip()
    correction = corriger(
        question.type_question,
        question.points,
        bonnes_reponses=question.bonnes_reponses,
        valeur_attendue=question.valeur_attendue,
        tolerance=question.tolerance,
        choix=choix,
        valeur=valeur,
    )
    return ReponseLue(choix, valeur, texte, correction)


def repondre(session: Session, tentative: TentativeQuiz, donnees) -> ReponseApprenant:
    expirer_si_besoin(session, tentative)
    if tentative.statut is not StatutTentative.EN_COURS:
        raise ErreurConception("Cette tentative est terminée.", 409)
    courante = question_courante(session, tentative)
    if courante is None or courante.id_question != donnees.id_question:
        raise ErreurConception(
            "Répondez à la question affichée : les questions se suivent dans l'ordre.", 409
        )
    lue = lire_reponse(courante, donnees)
    reponse = ReponseApprenant(
        id_tentative=tentative.id_tentative,
        id_question=courante.id_question,
        choix=lue.choix,
        valeur_numerique=lue.valeur,
        texte=lue.texte,
        est_correcte=lue.correction.est_correcte,
        points_obtenus=lue.correction.points_obtenus,
    )
    session.add(reponse)
    session.flush()
    if question_courante(session, tentative) is None:
        terminer(session, tentative)
    return reponse


def terminer(session: Session, tentative: TentativeQuiz) -> None:
    """Les questions sans réponse valent 0 ; le score est figé (sauf auto-évaluation)."""
    if tentative.statut is StatutTentative.TERMINEE:
        raise ErreurConception("Cette tentative est déjà terminée.", 409)
    tentative.score = score([r.points_obtenus for r in reponses(session, tentative).values()])
    tentative.statut = StatutTentative.TERMINEE
    tentative.date_fin = maintenant()
    session.flush()


# ---- Sprint 10 : auto-évaluation, correction détaillée, validation


def auto_evaluer(
    session: Session, tentative: TentativeQuiz, id_question: UUID, juste: bool
) -> ReponseApprenant:
    """C61 : l'apprenant juge sa réponse à texte libre, une seule fois, après la fin.

    ENTRAINEMENT : le jugement donne les points (tout ou rien) et met le score à jour.
    EVALUATION : il est enregistré, mais le score ne change pas (réponse à corriger par un
    enseignant, plus tard)."""
    if tentative.statut is not StatutTentative.TERMINEE:
        raise ErreurConception("L'auto-évaluation se fait une fois le quiz terminé.", 409)
    reponse = reponses(session, tentative).get(id_question)
    question = session.get(Question, id_question)
    if (
        reponse is None
        or question is None
        or question.type_question is not TypeQuestion.TEXTE_LIBRE
    ):
        raise ErreurConception("Seule une réponse à texte libre s'auto-évalue.", 422)
    if reponse.auto_evaluation is not None:
        raise ErreurConception("Cette réponse est déjà auto-évaluée.", 409)
    reponse.auto_evaluation = juste
    if tentative.mode is ModeQuiz.ENTRAINEMENT:
        reponse.est_correcte = juste
        reponse.points_obtenus = question.points if juste else Decimal(0)
        session.flush()
        tentative.score = score([r.points_obtenus for r in reponses(session, tentative).values()])
    session.flush()
    return reponse


def nombre(valeur: Decimal) -> str:
    """Écriture française : 0,665 ; 12."""
    return f"{valeur.normalize():f}".replace(".", ",")


def bonne_reponse(question: Question) -> str:
    if question.type_question is TypeQuestion.QCM:
        return " ; ".join(question.options[i - 1] for i in sorted(question.bonnes_reponses))
    if question.type_question is TypeQuestion.NUMERIQUE:
        texte = nombre(question.valeur_attendue)
        if question.tolerance:
            texte += f" (à {nombre(question.tolerance)} près)"
        return texte
    return question.reponse_modele or "Réponse rédigée : voir la correction."


def reponse_donnee(question: Question, reponse: ReponseApprenant | None) -> str | None:
    if reponse is None:
        return None
    if reponse.choix is not None:
        return " ; ".join(question.options[i - 1] for i in reponse.choix)
    if reponse.valeur_numerique is not None:
        return nombre(reponse.valeur_numerique)
    return reponse.texte


def valider_corrections(session: Session, ressource: Ressource, relecteur: Utilisateur) -> None:
    """T-S10-08 : la validation du quiz par le relecteur valide ses corrections."""
    for question in questions(session, ressource):
        if question.correction is not None and question.correction.id_validateur is None:
            question.correction.id_validateur = relecteur.id_utilisateur
            question.correction.date_validation = maintenant()
    session.flush()


def quiz_publie(session: Session, id_ressource: UUID) -> Ressource | None:
    ressource = session.get(Ressource, id_ressource)
    if ressource is None or ressource.statut is not StatutRessource.PUBLIE:
        return None
    if ressource.type_ressource.value != "QUIZ":
        return None
    return ressource
