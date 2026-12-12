"""T-S9-09 — conception d'un quiz, cycle jusqu'à la publication, tentative complète.

Le score attendu est calculé à la main pour chaque tentative (commentaires).
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Question, Ressource
from scripts.ressources_depart import QUESTIONS_DE_TEST, QUIZ_DE_TEST, charger
from tests.test_conception import devenir_concepteur
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_profils import creer_compte
from tests.test_relecture import DROITS, devenir_relecteur

QUIZ = {
    "titre": "Fractions décimales",
    "resume": "Trois questions pour s'entraîner.",
    "niveau": "6E",
    "notions": ["C3_FRACTIONS", "C3_DECIMAUX"],
    "acces": "PUBLIC",
    "duree_minutes": 10,
}
Q_QCM = {
    "type_question": "QCM",
    "enonce": "Quelle fraction vaut 0,5 ?",
    "options": ["1/3", "1/2", "2/3"],
    "bonnes_reponses": [2],
}
Q_NUM = {
    "type_question": "NUMERIQUE",
    "enonce": "Écris 1/4 sous forme décimale.",
    "valeur_attendue": "0.25",
    "tolerance": "0",
    "points": "2",
}
Q_LIBRE = {"type_question": "TEXTE_LIBRE", "enonce": "Explique ta méthode.", "reponse_modele": "…"}


@pytest.fixture()
def admin(nouveau_client, moteur):
    return creer_admin(nouveau_client, moteur)


@pytest.fixture()
def concepteur(nouveau_client, admin):
    return devenir_concepteur(nouveau_client, admin)["http"]


def creer_quiz(http, *questions, **champs) -> tuple[str, dict]:
    reponse = http.post("/conception/quiz", json={**QUIZ, **champs})
    assert reponse.status_code == 201, reponse.text
    base = f"/conception/quiz/{reponse.json()['id_ressource']}"
    quiz = reponse.json()
    for q in questions:
        reponse = http.post(f"{base}/questions", json=q)
        assert reponse.status_code == 201, reponse.text
        quiz = reponse.json()
    return base, quiz


def publier(nouveau_client, admin, concepteur, *questions, **champs) -> str:
    """Quiz complet, vérifié, relu, droits renseignés et publié ; renvoie son identifiant."""
    base, quiz = creer_quiz(concepteur, *questions, **champs)
    ident = quiz["id_ressource"]
    assert concepteur.post(f"{base}/verification").json()["statut"] == "COMPILE"
    assert concepteur.post(f"{base}/soumission").json()["statut"] == "EN_ATTENTE_RELECTURE"
    relecteur = devenir_relecteur(nouveau_client, admin)["http"]
    detail = relecteur.get(f"/relecture/ressources/{ident}").json()
    assert detail["contenu_latex"] is None and len(detail["questions"]) == len(questions)
    decision = relecteur.post(
        f"/relecture/ressources/{ident}/decision", json={"decision": "VALIDE"}
    )
    assert decision.json()["statut"] == "VALIDE"
    admin["http"].put(f"/admin/ressources/{ident}/droits-auteur", json=DROITS)
    assert admin["http"].post(f"/admin/ressources/{ident}/publication").status_code == 200
    return ident


def repondre(http, tentative: dict, **reponse) -> dict:
    question = tentative["question"]
    resultat = http.post(
        f"/quiz/tentatives/{tentative['id_tentative']}/reponses",
        json={"id_question": question["id_question"], **reponse},
    )
    assert resultat.status_code == 200, resultat.text
    return resultat.json()


# ---- conception (T-S9-04)


def test_conception_reservee_au_concepteur(nouveau_client, concepteur):
    apprenant = apprenant_actif(nouveau_client)["http"]
    assert apprenant.post("/conception/quiz", json=QUIZ).status_code == 403
    base, _ = creer_quiz(concepteur)
    assert apprenant.get(base).status_code == 403
    assert nouveau_client().get(base).status_code == 401


def test_quiz_d_un_autre_concepteur_403(nouveau_client, admin, concepteur):
    base, _ = creer_quiz(concepteur)
    autre = devenir_concepteur(nouveau_client, admin)["http"]
    assert autre.get(base).status_code == 403
    assert autre.post(f"{base}/questions", json=Q_QCM).status_code == 403


def test_questions_ajoutees_dans_l_ordre_et_reordonnees(concepteur):
    base, quiz = creer_quiz(concepteur, Q_QCM, Q_NUM, Q_LIBRE)
    assert [q["ordre"] for q in quiz["questions"]] == [1, 2, 3]
    assert quiz["points_total"] == "4.00"  # 1 + 2 + 1
    ids = [q["id_question"] for q in quiz["questions"]]

    reordonne = concepteur.put(f"{base}/ordre", json={"questions": [ids[2], ids[0], ids[1]]})
    assert [q["enonce"] for q in reordonne.json()["questions"]] == [
        Q_LIBRE["enonce"],
        Q_QCM["enonce"],
        Q_NUM["enonce"],
    ]
    assert concepteur.put(f"{base}/ordre", json={"questions": ids[:2]}).status_code == 422

    assert concepteur.delete(f"{base}/questions/{ids[2]}").status_code == 204  # la 1re
    restantes = concepteur.get(base).json()["questions"]
    assert [(q["ordre"], q["enonce"]) for q in restantes] == [
        (1, Q_QCM["enonce"]),
        (2, Q_NUM["enonce"]),
    ]
    modifie = concepteur.put(
        f"{base}/questions/{ids[0]}", json={**Q_QCM, "enonce": "Nouvel énoncé"}
    )
    assert modifie.json()["questions"][0]["enonce"] == "Nouvel énoncé"


def test_question_incoherente_refusee(concepteur):
    base, _ = creer_quiz(concepteur)
    reponse = concepteur.post(f"{base}/questions", json={**Q_QCM, "bonnes_reponses": [4]})
    assert reponse.status_code == 422


def test_verification_puis_modification_ramene_au_brouillon(concepteur):
    base, quiz = creer_quiz(concepteur)
    assert concepteur.post(f"{base}/verification").status_code == 409  # aucune question
    assert concepteur.post(f"{base}/soumission").status_code == 409
    concepteur.post(f"{base}/questions", json=Q_QCM)
    assert concepteur.post(f"{base}/verification").json()["statut"] == "COMPILE"
    concepteur.post(f"{base}/questions", json=Q_NUM)
    assert concepteur.get(base).json()["statut"] == "BROUILLON"
    assert concepteur.post(f"{base}/soumission").status_code == 409


def test_quiz_soumis_non_modifiable(concepteur):
    base, _ = creer_quiz(concepteur, Q_QCM)
    concepteur.post(f"{base}/verification")
    concepteur.post(f"{base}/soumission")
    assert concepteur.post(f"{base}/questions", json=Q_NUM).status_code == 409


def test_ordre_unique_en_base(concepteur, moteur):
    _, quiz = creer_quiz(concepteur, Q_QCM, Q_NUM)
    with pytest.raises(IntegrityError), moteur.begin() as connexion:
        connexion.execute(
            text("UPDATE question SET ordre = 1 WHERE id_question = :id"),
            {"id": quiz["questions"][1]["id_question"]},
        )


# ---- tentative complète (T-S9-06, T-S9-09)


def test_tentative_complete_score_exact(nouveau_client, admin, concepteur):
    ident = publier(nouveau_client, admin, concepteur, Q_QCM, Q_NUM, Q_LIBRE)
    apprenant = apprenant_actif(nouveau_client)["http"]
    assert ident in [q["id_ressource"] for q in apprenant.get("/quiz").json()]

    tentative = apprenant.post(f"/quiz/{ident}/tentatives").json()
    assert tentative["total"] == 3 and tentative["repondues"] == 0
    premiere = tentative["question"]
    assert premiere["ordre"] == 1 and premiere["options"] == Q_QCM["options"]
    assert "bonnes_reponses" not in premiere and premiere["plusieurs_reponses"] is False
    assert apprenant.post(f"/quiz/{ident}/tentatives").status_code == 409  # déjà en cours
    resultat_route = f"/quiz/tentatives/{tentative['id_tentative']}/resultat"
    assert apprenant.get(resultat_route).status_code == 409  # pas avant la fin

    # Questions une à une : impossible de répondre à la 2e avant la 1re.
    hors_ordre = apprenant.post(
        f"/quiz/tentatives/{tentative['id_tentative']}/reponses",
        json={"id_question": tentative["id_tentative"], "choix": [1]},
    )
    assert hors_ordre.status_code == 409
    mauvaise_forme = apprenant.post(
        f"/quiz/tentatives/{tentative['id_tentative']}/reponses",
        json={"id_question": premiere["id_question"], "valeur": "2"},
    )
    assert mauvaise_forme.status_code == 422

    etat = repondre(apprenant, tentative, choix=[2])  # juste : 1 point
    assert etat["question"]["ordre"] == 2 and etat["repondues"] == 1
    illisible = apprenant.post(
        f"/quiz/tentatives/{tentative['id_tentative']}/reponses",
        json={"id_question": etat["question"]["id_question"], "valeur": "un quart"},
    )
    assert illisible.status_code == 422
    etat = repondre(apprenant, etat, valeur="0,25")  # juste : 2 points
    etat = repondre(apprenant, etat, texte="J'ai divisé 1 par 4.")  # à corriger plus tard
    assert etat["statut"] == "TERMINEE" and etat["question"] is None

    resultat = apprenant.get(resultat_route).json()
    assert Decimal(resultat["score"]) == Decimal(3) and Decimal(resultat["score_max"]) == 4
    assert resultat["a_corriger"] == 1 and resultat["repondues"] == 3
    assert [q["est_correcte"] for q in resultat["questions"]] == [True, True, None]

    deuxieme = apprenant.post(f"/quiz/{ident}/tentatives")  # nouvelle tentative possible
    assert deuxieme.status_code == 201


def test_terminer_avant_la_fin(nouveau_client, admin, concepteur):
    ident = publier(nouveau_client, admin, concepteur, Q_QCM, Q_NUM)
    apprenant = apprenant_actif(nouveau_client)["http"]
    tentative = apprenant.post(f"/quiz/{ident}/tentatives").json()
    repondre(apprenant, tentative, choix=[1])  # faux
    route = f"/quiz/tentatives/{tentative['id_tentative']}"
    resultat = apprenant.post(f"{route}/terminer").json()
    assert Decimal(resultat["score"]) == 0 and resultat["repondues"] == 1
    assert resultat["questions"][1]["repondue"] is False
    assert apprenant.post(f"{route}/terminer").status_code == 409
    assert (
        apprenant.post(
            f"{route}/reponses", json={"id_question": tentative["id_tentative"], "valeur": "1"}
        ).status_code
        == 409
    )


def test_tentative_d_un_autre_apprenant_403(nouveau_client, admin, concepteur):
    ident = publier(nouveau_client, admin, concepteur, Q_QCM)
    tentative = apprenant_actif(nouveau_client)["http"].post(f"/quiz/{ident}/tentatives").json()
    autre = apprenant_actif(nouveau_client)["http"]
    assert autre.get(f"/quiz/tentatives/{tentative['id_tentative']}").status_code == 403


# ---- contrôle d'accès (T-S9-06)


def test_quiz_reserve_aux_apprenants_actifs(nouveau_client, admin, concepteur):
    ident = publier(nouveau_client, admin, concepteur, Q_QCM)
    assert nouveau_client().post(f"/quiz/{ident}/tentatives").status_code == 401
    tuteur = creer_compte(nouveau_client, "TUTEUR")["http"]
    assert tuteur.post(f"/quiz/{ident}/tentatives").status_code == 403
    en_attente = creer_compte(nouveau_client)["http"]  # profil non complété
    assert en_attente.post(f"/quiz/{ident}/tentatives").status_code == 403


def test_quiz_non_publie_ou_abonnes_refuse(nouveau_client, admin, concepteur):
    base, quiz = creer_quiz(concepteur, Q_QCM)
    apprenant = apprenant_actif(nouveau_client)["http"]
    assert apprenant.post(f"/quiz/{quiz['id_ressource']}/tentatives").status_code == 404
    abonnes = publier(nouveau_client, admin, concepteur, Q_QCM, acces="ABONNE")
    refus = apprenant.post(f"/quiz/{abonnes}/tentatives")
    assert refus.status_code == 403 and refus.headers["x-code-acces"] == "ABONNEMENT_REQUIS"
    liste = {q["id_ressource"]: q for q in apprenant.get("/quiz").json()}
    assert liste[abonnes]["accessible"] is False


# ---- quiz de test (T-S9-07)


def test_quiz_de_test_cinq_questions(moteur, nouveau_client):
    with Session(moteur) as session:
        charger(session)
        session.commit()
        ressource = session.scalar(select(Ressource).where(Ressource.titre == QUIZ_DE_TEST))
        questions = session.scalars(
            select(Question).where(Question.id_ressource == ressource.id_ressource)
        ).all()
        assert len(questions) == len(QUESTIONS_DE_TEST) == 5
        ident = str(ressource.id_ressource)

    apprenant = apprenant_actif(nouveau_client)["http"]
    etat = apprenant.post(f"/quiz/{ident}/tentatives").json()
    etat = repondre(apprenant, etat, choix=[2])  # 3/8 : juste (1)
    etat = repondre(apprenant, etat, valeur="0,67")  # dans [0,66 ; 0,67] : juste (1)
    assert etat["question"]["plusieurs_reponses"] is True
    etat = repondre(apprenant, etat, choix=[1, 2])  # 5/10 oublié : faux (0 sur 2)
    etat = repondre(apprenant, etat, valeur="12")  # juste (1)
    etat = repondre(apprenant, etat, texte="Les tiers sont plus grands que les cinquièmes.")
    resultat = apprenant.get(f"/quiz/tentatives/{etat['id_tentative']}/resultat").json()
    assert Decimal(resultat["score"]) == 3 and Decimal(resultat["score_max"]) == 6
    assert resultat["a_corriger"] == 1
