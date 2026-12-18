"""Erreurs qui reviennent dans les réponses aux quiz (DG-03, ADR-33).

Sans IA : tout se déduit des réponses enregistrées, à choix ou numériques. Une erreur corrigée
depuis disparaît : seule compte une question dont la **dernière** réponse est fausse.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import (
    Question,
    ReponseApprenant,
    Ressource,
    StatutRessource,
    StatutTentative,
    TentativeQuiz,
    TypeQuestion,
)
from app.services.authentification import maintenant
from app.services.quiz import nombre

PERIODE = timedelta(days=90)
REPETITION = 2  # à partir de deux fois, l'erreur revient
QUESTIONS_MAX = 5
EXEMPLES_MAX = 3
DECALAGES = (-3, -2, -1, 1, 2, 3)  # rangs de virgule


class NatureErreur(StrEnum):
    SIGNE = "SIGNE"  # l'opposé du résultat attendu
    VIRGULE = "VIRGULE"  # le résultat multiplié ou divisé par 10, 100 ou 1 000
    INCOMPLETE = "INCOMPLETE"  # plusieurs réponses attendues, une partie seulement est donnée


@dataclass(frozen=True)
class Exemple:
    enonce: str
    reponse: str


@dataclass(frozen=True)
class Habitude:
    nature: NatureErreur
    questions: int
    exemples: list[Exemple]


@dataclass(frozen=True)
class QuestionRatee:
    enonce: str
    quiz: str
    id_ressource: UUID | None  # quiz du catalogue, à refaire
    reponse: str  # la dernière
    fautes: int
    meme_reponse: bool  # toujours la même réponse fausse


@dataclass(frozen=True)
class ErreursEleve:
    habitudes: list[Habitude]
    questions: list[QuestionRatee]


@dataclass(frozen=True)
class HabitudeClasse:
    nature: NatureErreur
    eleves: int


@dataclass(frozen=True)
class QuestionRateeClasse:
    enonce: str
    quiz: str
    eleves: int
    reponses: int  # élèves qui ont répondu
    reponse_frequente: str | None  # même réponse fausse chez plusieurs élèves
    eleves_frequente: int


@dataclass(frozen=True)
class ErreursClasse:
    habitudes: list[HabitudeClasse]
    questions: list[QuestionRateeClasse]


# ---- règles


@dataclass(frozen=True)
class Reponse:
    juste: bool
    choix: tuple[int, ...] | None
    valeur: Decimal | None

    @property
    def donnee(self) -> tuple:
        return self.choix, self.valeur


def nature(question: Question, reponse: Reponse) -> NatureErreur | None:
    """Nature d'une réponse fausse, quand les nombres ou les choix suffisent à la reconnaître."""
    if question.type_question is TypeQuestion.QCM:
        choisis, attendus = set(reponse.choix or ()), set(question.bonnes_reponses)
        return NatureErreur.INCOMPLETE if choisis and choisis < attendus else None
    attendue, donnee = question.valeur_attendue, reponse.valeur
    if donnee is None or not attendue:
        return None
    if abs(donnee + attendue) <= question.tolerance:
        return NatureErreur.SIGNE
    if any(donnee == attendue.scaleb(rang) for rang in DECALAGES):
        return NatureErreur.VIRGULE
    return None


def lisible(question: Question, reponse: Reponse) -> str:
    if reponse.valeur is not None:
        return nombre(reponse.valeur)
    return " ; ".join(question.options[i - 1] for i in reponse.choix)


# ---- lecture

Historique = dict[UUID, dict[UUID, list[Reponse]]]  # {élève: {question: réponses, dans l'ordre}}


def _historique(
    session: Session, ids_apprenants: list[UUID], id_enseignant: UUID | None
) -> Historique:
    requete = (
        select(
            TentativeQuiz.id_apprenant,
            ReponseApprenant.id_question,
            ReponseApprenant.est_correcte,
            ReponseApprenant.choix,
            ReponseApprenant.valeur_numerique,
        )
        .join(TentativeQuiz, TentativeQuiz.id_tentative == ReponseApprenant.id_tentative)
        .where(
            TentativeQuiz.id_apprenant.in_(ids_apprenants),
            TentativeQuiz.statut == StatutTentative.TERMINEE,
            TentativeQuiz.date_fin >= maintenant() - PERIODE,
            ReponseApprenant.texte.is_(None),  # une réponse rédigée n'est pas corrigée sans IA
            ReponseApprenant.est_correcte.is_not(None),
        )
        .order_by(TentativeQuiz.date_fin, TentativeQuiz.id_tentative)
    )
    if id_enseignant is not None:  # comme les résultats : sans les quiz d'un autre enseignant
        requete = requete.join(
            Ressource, Ressource.id_ressource == TentativeQuiz.id_ressource
        ).where(
            or_(
                Ressource.statut != StatutRessource.CLASSE,
                Ressource.id_auteur == id_enseignant,
            )
        )
    historique: Historique = {uid: {} for uid in ids_apprenants}
    for uid, id_question, juste, choix, valeur in session.execute(requete):
        historique[uid].setdefault(id_question, []).append(
            Reponse(juste, tuple(sorted(choix)) if choix is not None else None, valeur)
        )
    return historique


def _ratees(historique: Historique) -> dict[UUID, dict[UUID, list[Reponse]]]:
    """Ne garde que les questions dont la dernière réponse est fausse."""
    return {
        uid: {q: reponses for q, reponses in questions.items() if not reponses[-1].juste}
        for uid, questions in historique.items()
    }


def _questions(session: Session, ids: set[UUID]) -> dict[UUID, tuple[Question, Ressource]]:
    return {
        question.id_question: (question, ressource)
        for question, ressource in session.execute(
            select(Question, Ressource)
            .join(Ressource, Ressource.id_ressource == Question.id_ressource)
            .where(Question.id_question.in_(ids))
        )
    }


def _habitudes(
    ratees: dict[UUID, list[Reponse]], connues: dict[UUID, tuple[Question, Ressource]]
) -> list[Habitude]:
    """Même nature d'erreur dans plusieurs questions différentes."""
    exemples: dict[NatureErreur, list[Exemple]] = {}
    for id_question, reponses in ratees.items():
        question, _ = connues[id_question]
        trouvee = nature(question, reponses[-1])
        if trouvee is not None:
            exemple = Exemple(question.enonce, lisible(question, reponses[-1]))
            exemples.setdefault(trouvee, []).append(exemple)
    habitudes = [
        Habitude(n, len(liste), liste[-EXEMPLES_MAX:])
        for n, liste in exemples.items()
        if len(liste) >= REPETITION
    ]
    return sorted(habitudes, key=lambda h: (-h.questions, h.nature))


def d_un_eleve(
    session: Session, id_apprenant: UUID, id_enseignant: UUID | None = None
) -> ErreursEleve:
    """`id_enseignant` : sans les quiz de classe d'un autre enseignant."""
    ratees = _ratees(_historique(session, [id_apprenant], id_enseignant))[id_apprenant]
    connues = _questions(session, set(ratees))
    questions = []
    for id_question, reponses in ratees.items():
        fausses = [r for r in reponses if not r.juste]
        if len(fausses) < REPETITION:
            continue
        question, ressource = connues[id_question]
        publie = ressource.statut is StatutRessource.PUBLIE
        questions.append(
            QuestionRatee(
                enonce=question.enonce,
                quiz=ressource.titre,
                id_ressource=ressource.id_ressource if publie else None,
                reponse=lisible(question, fausses[-1]),
                fautes=len(fausses),
                meme_reponse=len({r.donnee for r in fausses}) == 1,
            )
        )
    questions.sort(key=lambda q: (-q.fautes, q.quiz, q.enonce))
    return ErreursEleve(_habitudes(ratees, connues), questions[:QUESTIONS_MAX])


def d_une_classe(
    session: Session, ids_apprenants: list[UUID], id_enseignant: UUID
) -> ErreursClasse:
    """Questions ratées par plusieurs élèves, et nombre d'élèves par habitude d'erreur."""
    historique = _historique(session, ids_apprenants, id_enseignant)
    ratees = _ratees(historique)
    connues = _questions(session, {q for questions in ratees.values() for q in questions})
    natures = Counter(
        h.nature for questions in ratees.values() for h in _habitudes(questions, connues)
    )
    lignes = []
    for id_question, (question, ressource) in connues.items():
        fausses = [q[id_question][-1] for q in ratees.values() if id_question in q]
        if len(fausses) < REPETITION:
            continue
        donnee, memes = Counter(r.donnee for r in fausses).most_common(1)[0]
        frequente = next(r for r in fausses if r.donnee == donnee)
        lignes.append(
            QuestionRateeClasse(
                enonce=question.enonce,
                quiz=ressource.titre,
                eleves=len(fausses),
                reponses=sum(id_question in q for q in historique.values()),
                reponse_frequente=lisible(question, frequente) if memes >= REPETITION else None,
                eleves_frequente=memes if memes >= REPETITION else 0,
            )
        )
    lignes.sort(key=lambda q: (-q.eleves, q.reponses, q.quiz, q.enonce))
    return ErreursClasse(
        [HabitudeClasse(n, eleves) for n, eleves in natures.most_common()], lignes[:QUESTIONS_MAX]
    )
