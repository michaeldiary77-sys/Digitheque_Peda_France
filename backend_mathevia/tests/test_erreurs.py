"""Erreurs qui reviennent (DG-03, ADR-33)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import Question, TentativeQuiz, TypeQuestion
from app.services.authentification import maintenant
from app.services.erreurs import NatureErreur, Reponse, nature
from tests.test_droits_administration import apprenant_actif
from tests.test_espace_enseignant import QUIZ, creer_contenu, donner
from tests.test_groupes import ajouter, creer_groupe, enseignant_actif, passer
from tests.test_suivi_eleve import parent_verifie


def numerique(enonce: str, valeur: str) -> dict:
    return {
        "type_question": "NUMERIQUE",
        "enonce": enonce,
        "valeur_attendue": valeur,
        "tolerance": "0",
    }


MULTIPLE = {
    "type_question": "QCM",
    "enonce": "Quels nombres sont pairs ?",
    "options": ["2", "3", "4"],
    "bonnes_reponses": [1, 3],
}
QUESTIONS = [numerique("3 - 8 ?", "-5"), numerique("2 - 9 ?", "-7"), MULTIPLE]
SIGNES = ({"valeur": "5"}, {"valeur": "7"}, {"choix": [1]})
JUSTES = ({"valeur": "-5"}, {"valeur": "-7"}, {"choix": [1, 3]})
VIDE = {"habitudes": [], "questions": []}


@pytest.fixture()
def prof(nouveau_client, boite_courriel):
    return enseignant_actif(nouveau_client)


@pytest.fixture()
def classe(prof):
    return creer_groupe(prof["http"])


def inscrire(nouveau_client, prof, classe) -> dict:
    compte = apprenant_actif(nouveau_client)
    assert ajouter(prof["http"], classe, compte).status_code == 204
    return compte


def erreurs(eleve: dict) -> dict:
    reponse = eleve["http"].get("/progression/erreurs")
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


@pytest.mark.parametrize(
    ("attendue", "tolerance", "donnee", "resultat"),
    [
        ("-5", "0", "5", NatureErreur.SIGNE),
        ("3.14", "0.01", "-3.15", NatureErreur.SIGNE),
        ("0.25", "0", "2.5", NatureErreur.VIRGULE),
        ("3048", "0", "3.048", NatureErreur.VIRGULE),
        ("12", "0", "13", None),
        ("0", "0", "4", None),
    ],
)
def test_nature_d_une_reponse_numerique(attendue, tolerance, donnee, resultat):
    question = Question(
        type_question=TypeQuestion.NUMERIQUE,
        valeur_attendue=Decimal(attendue),
        tolerance=Decimal(tolerance),
    )
    assert nature(question, Reponse(False, None, Decimal(donnee))) is resultat


@pytest.mark.parametrize(
    ("choix", "resultat"), [((1,), NatureErreur.INCOMPLETE), ((1, 2), None), ((2,), None)]
)
def test_nature_d_un_qcm(choix, resultat):
    question = Question(type_question=TypeQuestion.QCM, bonnes_reponses=[1, 3])
    assert nature(question, Reponse(False, choix, None)) is resultat


def test_une_erreur_revient_puis_disparait_une_fois_corrigee(nouveau_client, prof, classe):
    eleve = inscrire(nouveau_client, prof, classe)
    quiz = creer_contenu(prof, QUIZ, *QUESTIONS)
    donner(prof, classe, quiz)
    assert erreurs(eleve) == VIDE

    passer(eleve["http"], quiz, *SIGNES)
    vue = erreurs(eleve)
    assert vue["questions"] == []  # une seule fois
    (signe,) = vue["habitudes"]  # deux questions différentes ; INCOMPLETE : une seule
    assert (signe["nature"], signe["questions"]) == ("SIGNE", 2)
    assert {"enonce": "3 - 8 ?", "reponse": "5"} in signe["exemples"]

    passer(eleve["http"], quiz, {"valeur": "5"}, {"valeur": "1"}, {"choix": [1, 3]})
    vue = erreurs(eleve)
    assert vue["habitudes"] == []  # plus qu'une question avec un signe faux
    ratees = {q["enonce"]: q for q in vue["questions"]}
    assert set(ratees) == {"3 - 8 ?", "2 - 9 ?"}  # le QCM est corrigé
    assert (ratees["3 - 8 ?"]["fautes"], ratees["3 - 8 ?"]["meme_reponse"]) == (2, True)
    assert (ratees["2 - 9 ?"]["reponse"], ratees["2 - 9 ?"]["meme_reponse"]) == ("1", False)
    assert ratees["3 - 8 ?"]["id_ressource"] is None  # quiz de classe, hors catalogue
    assert "-5" not in str(vue)  # la bonne réponse n'est pas donnée

    passer(eleve["http"], quiz, *JUSTES)
    assert erreurs(eleve) == VIDE


def test_les_erreurs_anciennes_sont_oubliees(nouveau_client, moteur, prof, classe):
    eleve = inscrire(nouveau_client, prof, classe)
    quiz = creer_contenu(prof, QUIZ, *QUESTIONS)
    donner(prof, classe, quiz)
    passer(eleve["http"], quiz, *SIGNES)
    with Session(moteur) as session:
        session.execute(
            update(TentativeQuiz)
            .where(TentativeQuiz.id_ressource == quiz)
            .values(
                date_debut=maintenant() - timedelta(days=92),
                date_fin=maintenant() - timedelta(days=91),
            )
        )
        session.commit()
    assert erreurs(eleve) == VIDE


def test_vue_de_la_classe_du_parent_et_de_l_enseignant(nouveau_client, prof, classe):
    a, b, c = (inscrire(nouveau_client, prof, classe) for _ in range(3))
    quiz = creer_contenu(prof, QUIZ, *QUESTIONS)
    donner(prof, classe, quiz)
    passer(a["http"], quiz, *SIGNES)
    passer(b["http"], quiz, {"valeur": "5"}, {"valeur": "-7"}, {"choix": [2]})
    passer(c["http"], quiz, *JUSTES)

    vue = prof["http"].get(f"/groupes/{classe['id_groupe']}/suivi").json()["erreurs"]
    assert vue["habitudes"] == [{"nature": "SIGNE", "eleves": 1}]
    soustraction, pairs = sorted(vue["questions"], key=lambda q: q["enonce"])
    assert (soustraction["eleves"], soustraction["reponses"]) == (2, 3)
    assert (soustraction["reponse_frequente"], soustraction["eleves_frequente"]) == ("5", 2)
    assert (pairs["eleves"], pairs["reponse_frequente"], pairs["eleves_frequente"]) == (2, None, 0)

    uid = a["id_utilisateur"]
    parent = parent_verifie(nouveau_client, a)
    suivis = [
        parent["http"].get(f"/parent/enfants/{uid}/suivi"),
        prof["http"].get(f"/enseignant/classes/{classe['id_groupe']}/eleves/{uid}"),
    ]
    for suivi in suivis:
        assert suivi.status_code == 200, suivi.text
        assert suivi.json()["erreurs"] == erreurs(a)
    assert prof["http"].get("/progression/erreurs").status_code == 403


def test_un_enseignant_ne_voit_pas_le_quiz_de_classe_d_un_autre(nouveau_client, prof, classe):
    eleve = inscrire(nouveau_client, prof, classe)
    quiz = creer_contenu(prof, QUIZ, *QUESTIONS)
    donner(prof, classe, quiz)
    passer(eleve["http"], quiz, *SIGNES)
    autre = enseignant_actif(nouveau_client)
    sienne = creer_groupe(autre["http"])
    assert ajouter(autre["http"], sienne, eleve).status_code == 204
    route = f"/enseignant/classes/{sienne['id_groupe']}/eleves/{eleve['id_utilisateur']}"
    assert autre["http"].get(route).json()["erreurs"] == VIDE
    assert autre["http"].get(f"/groupes/{sienne['id_groupe']}/suivi").json()["erreurs"] == VIDE
    assert erreurs(eleve)["habitudes"] != []
