"""T-S10-10 — interruption, reprise, correction détaillée, modes et auto-évaluation.

Quiz : QCM (1 point, bonne réponse « 1/2 »), numérique (2 points, 0,25), texte libre (1 point).
Score maximal : 4. Les scores attendus sont calculés à la main (commentaires).
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Correction, Question, Ressource
from scripts.ressources_depart import CORRECTIONS_DE_TEST, QUIZ_DE_TEST, charger
from tests.test_conception import devenir_concepteur
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_inscription import MOT_DE_PASSE
from tests.test_quiz import Q_LIBRE, Q_NUM, Q_QCM, creer_quiz, publier, repondre
from tests.test_relecture import devenir_relecteur

CORRECTION_QCM = r"Le numérateur est la moitié du dénominateur : $\dfrac{1}{2} = 0{,}5$."
QCM_CORRIGE = {**Q_QCM, "correction_latex": CORRECTION_QCM, "explication": "0,5 = 5/10 = 1/2."}


@pytest.fixture()
def admin(nouveau_client, moteur):
    return creer_admin(nouveau_client, moteur)


@pytest.fixture()
def concepteur(nouveau_client, admin):
    return devenir_concepteur(nouveau_client, admin)["http"]


def reconnecter(nouveau_client, compte: dict):
    """Interruption : nouveau navigateur, nouvelle connexion."""
    http = nouveau_client()
    connexion = http.post(
        "/auth/connexion", json={"email": compte["email"], "mot_de_passe": MOT_DE_PASSE}
    )
    assert connexion.status_code == 200
    return http


def test_evaluation_interrompue_reprise_puis_corrigee(nouveau_client, admin, concepteur):
    ident = publier(nouveau_client, admin, concepteur, QCM_CORRIGE, Q_NUM, Q_LIBRE)
    compte = apprenant_actif(nouveau_client)
    apprenant = compte["http"]

    tentative = apprenant.post(f"/quiz/{ident}/tentatives", json={"mode": "EVALUATION"}).json()
    assert tentative["mode"] == "EVALUATION" and tentative["retour"] is None
    route = f"/quiz/tentatives/{tentative['id_tentative']}"
    etat = repondre(apprenant, tentative, choix=[1])  # « 1/3 » : faux, 0 point
    assert etat["retour"] is None  # évaluation : aucune correction avant la fin (C9)
    assert apprenant.get(f"{route}/correction").status_code == 409
    avant = apprenant.post(
        f"{route}/auto-evaluation",
        json={"id_question": etat["question"]["id_question"], "juste": True},
    )
    assert avant.status_code == 409

    # Interruption : l'apprenant revient depuis un autre navigateur.
    apprenant = reconnecter(nouveau_client, compte)
    nouvelle = apprenant.post(f"/quiz/{ident}/tentatives")
    assert nouvelle.status_code == 409
    assert nouvelle.headers["x-tentative-en-cours"] == tentative["id_tentative"]
    en_cours = apprenant.get("/quiz/tentatives", params={"statut": "EN_COURS"}).json()
    assert [t["id_tentative"] for t in en_cours] == [tentative["id_tentative"]]
    reprise = apprenant.get(f"/quiz/{ident}/tentative-en-cours").json()
    assert reprise["id_tentative"] == tentative["id_tentative"]
    assert reprise["repondues"] == 1 and reprise["question"]["ordre"] == 2  # réponse conservée
    assert reprise["mode"] == "EVALUATION"

    etat = repondre(apprenant, reprise, valeur="0,25")  # juste : 2 points
    etat = repondre(apprenant, etat, texte="J'ai écrit 1/2 = 5/10.")
    assert etat["statut"] == "TERMINEE"
    assert apprenant.get(f"/quiz/{ident}/tentative-en-cours").status_code == 404

    correction = apprenant.get(f"{route}/correction").json()
    assert correction["mode"] == "EVALUATION" and correction["auto_evaluation_comptee"] is False
    assert Decimal(correction["score"]) == 2 and Decimal(correction["score_max"]) == 4
    qcm, num, libre = correction["questions"]
    assert qcm["votre_reponse"] == "1/3" and qcm["bonne_reponse"] == "1/2"
    assert qcm["est_correcte"] is False and qcm["explication"] == "0,5 = 5/10 = 1/2."
    assert qcm["correction_latex"] == CORRECTION_QCM and qcm["correction_validee"] is True
    assert num["votre_reponse"] == "0,25" and num["bonne_reponse"] == "0,25"
    assert num["correction_latex"] is None and num["correction_validee"] is False
    assert libre["est_correcte"] is None and libre["peut_s_auto_evaluer"] is True

    assert apprenant.get(route).json()["question"] is None  # plus de question courante
    detail = concepteur.get(f"/conception/quiz/{ident}").json()
    id_libre = detail["questions"][2]["id_question"]
    # Sprint 17 : la correction donne l'identifiant de chaque question (auto-évaluation du front).
    assert [q["id_question"] for q in correction["questions"]] == [
        q["id_question"] for q in detail["questions"]
    ]
    id_qcm = detail["questions"][0]["id_question"]

    # Auto-évaluation en évaluation : enregistrée, mais le score ne bouge pas.
    juge = apprenant.post(f"{route}/auto-evaluation", json={"id_question": id_libre, "juste": True})
    assert juge.status_code == 200, juge.text
    libre = juge.json()["questions"][2]
    assert libre["auto_evaluation"] is True and libre["peut_s_auto_evaluer"] is False
    assert libre["est_correcte"] is None and Decimal(juge.json()["score"]) == 2
    encore = apprenant.post(
        f"{route}/auto-evaluation", json={"id_question": id_libre, "juste": False}
    )
    assert encore.status_code == 409
    qcm_juge = apprenant.post(
        f"{route}/auto-evaluation", json={"id_question": id_qcm, "juste": True}
    )
    assert qcm_juge.status_code == 422

    autre = apprenant_actif(nouveau_client)["http"]
    assert autre.get(f"{route}/correction").status_code == 403


def test_entrainement_retour_immediat_et_auto_evaluation_comptee(nouveau_client, admin, concepteur):
    ident = publier(nouveau_client, admin, concepteur, QCM_CORRIGE, Q_NUM, Q_LIBRE)
    apprenant = apprenant_actif(nouveau_client)["http"]
    tentative = apprenant.post(f"/quiz/{ident}/tentatives").json()  # mode par défaut
    assert tentative["mode"] == "ENTRAINEMENT"
    etat = repondre(apprenant, tentative, choix=[2])  # juste : 1 point
    assert etat["retour"] == {
        "ordre": 1,
        "est_correcte": True,
        "bonne_reponse": "1/2",
        "explication": "0,5 = 5/10 = 1/2.",
    }
    etat = repondre(apprenant, etat, valeur="0,3")  # faux : 0 point
    assert etat["retour"]["est_correcte"] is False and etat["retour"]["bonne_reponse"] == "0,25"
    etat = repondre(apprenant, etat, texte="Un quart, c'est 25 centièmes.")
    assert etat["retour"]["est_correcte"] is None and etat["retour"]["bonne_reponse"] == "…"

    route = f"/quiz/tentatives/{tentative['id_tentative']}"
    id_libre = concepteur.get(f"/conception/quiz/{ident}").json()["questions"][2]["id_question"]
    juge = apprenant.post(f"{route}/auto-evaluation", json={"id_question": id_libre, "juste": True})
    assert juge.json()["auto_evaluation_comptee"] is True
    assert Decimal(juge.json()["score"]) == 2  # 1 + 0 + 1 (auto-évaluation comptée)
    resultat = apprenant.get(f"{route}/resultat").json()
    assert Decimal(resultat["score"]) == 2 and resultat["mode"] == "ENTRAINEMENT"
    assert [q["est_correcte"] for q in resultat["questions"]] == [True, False, True]


def test_auto_evaluation_negative_et_question_sans_reponse(nouveau_client, admin, concepteur):
    ident = publier(nouveau_client, admin, concepteur, Q_QCM, Q_LIBRE)
    apprenant = apprenant_actif(nouveau_client)["http"]
    tentative = apprenant.post(f"/quiz/{ident}/tentatives").json()
    route = f"/quiz/tentatives/{tentative['id_tentative']}"
    id_libre = concepteur.get(f"/conception/quiz/{ident}").json()["questions"][1]["id_question"]
    repondre(apprenant, tentative, choix=[2])  # 1 point
    apprenant.post(f"{route}/terminer")  # texte libre laissé sans réponse
    correction = apprenant.get(f"{route}/correction").json()
    assert correction["questions"][1]["votre_reponse"] is None
    assert correction["questions"][1]["peut_s_auto_evaluer"] is False
    refus = apprenant.post(
        f"{route}/auto-evaluation", json={"id_question": id_libre, "juste": True}
    )
    assert refus.status_code == 422

    deuxieme = apprenant.post(f"/quiz/{ident}/tentatives").json()
    etat = repondre(apprenant, deuxieme, choix=[2])
    repondre(apprenant, etat, texte="Je ne sais pas.")
    route = f"/quiz/tentatives/{deuxieme['id_tentative']}"
    juge = apprenant.post(
        f"{route}/auto-evaluation", json={"id_question": id_libre, "juste": False}
    )
    assert Decimal(juge.json()["score"]) == 1  # 1 + 0
    assert juge.json()["questions"][1]["est_correcte"] is False
    historique = apprenant.get("/quiz/tentatives", params={"statut": "TERMINEE"}).json()
    assert {t["id_tentative"] for t in historique} == {
        tentative["id_tentative"],
        deuxieme["id_tentative"],
    }


def test_tentative_expiree_terminee_d_office(nouveau_client, admin, concepteur, moteur):
    ident = publier(nouveau_client, admin, concepteur, Q_QCM, Q_NUM)
    apprenant = apprenant_actif(nouveau_client)["http"]
    tentative = apprenant.post(f"/quiz/{ident}/tentatives").json()
    etat = repondre(apprenant, tentative, choix=[2])  # 1 point
    with moteur.begin() as connexion:  # 8 jours plus tard (délai de reprise : 7 jours)
        connexion.execute(
            text(
                "UPDATE tentative_quiz SET date_debut = date_debut - interval '8 days'"
                " WHERE id_tentative = :id"
            ),
            {"id": tentative["id_tentative"]},
        )
    assert apprenant.get(f"/quiz/{ident}/tentative-en-cours").status_code == 404
    route = f"/quiz/tentatives/{tentative['id_tentative']}"
    assert apprenant.get(route).json()["statut"] == "TERMINEE"
    resultat = apprenant.get(f"{route}/resultat").json()
    assert Decimal(resultat["score"]) == 1 and resultat["repondues"] == 1  # réponse conservée
    tardive = apprenant.post(
        f"{route}/reponses", json={"id_question": etat["question"]["id_question"], "valeur": "1"}
    )
    assert tardive.status_code == 409
    assert apprenant.post(f"/quiz/{ident}/tentatives").status_code == 201


def test_expiree_terminee_au_demarrage(nouveau_client, admin, concepteur, moteur):
    ident = publier(nouveau_client, admin, concepteur, Q_QCM)
    apprenant = apprenant_actif(nouveau_client)["http"]
    ancienne = apprenant.post(f"/quiz/{ident}/tentatives").json()
    with moteur.begin() as connexion:
        connexion.execute(
            text(
                "UPDATE tentative_quiz SET date_debut = now() - interval '30 days'"
                " WHERE id_tentative = :id"
            ),
            {"id": ancienne["id_tentative"]},
        )
    assert apprenant.post(f"/quiz/{ident}/tentatives").status_code == 201
    statuts = {t["id_tentative"]: t["statut"] for t in apprenant.get("/quiz/tentatives").json()}
    assert statuts[ancienne["id_tentative"]] == "TERMINEE"


# ---- conception et relecture des corrections (T-S10-03, T-S10-08)


def test_correction_saisie_modifiee_puis_validee_a_la_relecture(nouveau_client, admin, concepteur):
    base, quiz = creer_quiz(concepteur, QCM_CORRIGE, Q_NUM)
    question = quiz["questions"][0]
    assert question["correction_latex"] == CORRECTION_QCM
    assert question["correction_validee"] is False
    ids = [q["id_question"] for q in quiz["questions"]]
    modifie = concepteur.put(
        f"{base}/questions/{ids[1]}", json={**Q_NUM, "correction_latex": r"$1 \div 4 = 0{,}25$"}
    )
    assert modifie.json()["questions"][1]["correction_latex"] == r"$1 \div 4 = 0{,}25$"
    retiree = concepteur.put(f"{base}/questions/{ids[0]}", json=Q_QCM)
    assert retiree.json()["questions"][0]["correction_latex"] is None
    concepteur.put(f"{base}/questions/{ids[0]}", json=QCM_CORRIGE)
    vide = concepteur.post(f"{base}/questions", json={**Q_LIBRE, "correction_latex": ""})
    assert vide.status_code == 422

    concepteur.post(f"{base}/verification")
    concepteur.post(f"{base}/soumission")
    relecteur = devenir_relecteur(nouveau_client, admin)["http"]
    ident = quiz["id_ressource"]
    detail = relecteur.get(f"/relecture/ressources/{ident}").json()
    assert detail["questions"][0]["correction_latex"] == CORRECTION_QCM  # relue avec le quiz
    relecteur.post(f"/relecture/ressources/{ident}/decision", json={"decision": "VALIDE"})
    apres = concepteur.get(base).json()["questions"]
    assert [q["correction_validee"] for q in apres] == [True, True]


def test_correction_refusee_reste_a_valider(nouveau_client, admin, concepteur):
    base, quiz = creer_quiz(concepteur, QCM_CORRIGE)
    concepteur.post(f"{base}/verification")
    concepteur.post(f"{base}/soumission")
    relecteur = devenir_relecteur(nouveau_client, admin)["http"]
    refus = relecteur.post(
        f"/relecture/ressources/{quiz['id_ressource']}/decision",
        json={"decision": "REFUSE", "motif": "La correction confond 1/2 et 2/1."},
    )
    assert refus.status_code == 200, refus.text
    assert concepteur.get(base).json()["questions"][0]["correction_validee"] is False


def test_auto_evaluation_reservee_au_texte_libre_en_base(nouveau_client, admin, concepteur, moteur):
    ident = publier(nouveau_client, admin, concepteur, Q_QCM)
    apprenant = apprenant_actif(nouveau_client)["http"]
    repondre(apprenant, apprenant.post(f"/quiz/{ident}/tentatives").json(), choix=[2])
    with pytest.raises(IntegrityError), moteur.begin() as connexion:
        connexion.execute(text("UPDATE reponse_apprenant SET auto_evaluation = true"))


# ---- corrections du quiz de test (T-S10-08)


def test_corrections_du_quiz_de_test(moteur):
    with Session(moteur) as session:
        charger(session)
        charger(session)  # idempotent
        session.commit()
        ressource = session.scalar(select(Ressource).where(Ressource.titre == QUIZ_DE_TEST))
        questions = session.scalars(
            select(Question)
            .where(Question.id_ressource == ressource.id_ressource)
            .order_by(Question.ordre)
        ).all()
        assert [q.correction_latex for q in questions] == list(CORRECTIONS_DE_TEST)
        assert not any(q.correction_validee for q in questions)  # à valider (mathématicien)
        nombre = session.scalar(
            select(func.count())
            .select_from(Correction)
            .join(Question, Question.id_question == Correction.id_question)
            .where(Question.id_ressource == ressource.id_ressource)
        )
        assert nombre == 5
