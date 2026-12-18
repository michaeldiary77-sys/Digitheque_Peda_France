"""Maîtrise des notions (DG-01) et rigueur des copies (DG-02), ADR-34."""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import text

from app.services.groupes import LigneNotion, Maitrise, progression_du_groupe
from tests.test_droits_administration import apprenant_actif
from tests.test_espace_enseignant import EXERCICE, QUIZ, creer_contenu, donner
from tests.test_groupes import ajouter, creer_groupe, enseignant_actif, passer
from tests.test_quiz import Q_QCM
from tests.test_suivi_eleve import parent_verifie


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


def suivi_classe(prof, classe) -> dict:
    return prof["http"].get(f"/groupes/{classe['id_groupe']}/suivi").json()


# ---- DG-01


def ligne(score: int, questions: int, score_max: int = 100) -> LigneNotion:
    return LigneNotion("N", "Notion", Decimal(score), Decimal(score_max), 1, questions)


@pytest.mark.parametrize(
    ("score", "questions", "attendue"),
    [
        (49, 8, Maitrise.A_RENFORCER),
        (50, 8, Maitrise.EN_COURS),
        (79, 8, Maitrise.EN_COURS),
        (80, 8, Maitrise.ACQUISE),
        (100, 4, Maitrise.EN_COURS),  # trop peu de questions pour conclure
        (0, 1, Maitrise.A_RENFORCER),
    ],
)
def test_niveau_de_maitrise(score, questions, attendue):
    assert ligne(score, questions).maitrise is attendue


def test_petit_quiz_reussi_par_toute_la_classe_ne_suffit_pas():
    ((commune, eleves),) = progression_du_groupe({n: [ligne(100, 2)] for n in range(10)})
    assert eleves == 10 and commune.maitrise is Maitrise.EN_COURS


def test_maitrise_vue_par_l_eleve_et_la_classe(nouveau_client, prof, classe):
    eleve = inscrire(nouveau_client, prof, classe)
    quiz = creer_contenu(prof, QUIZ, *[Q_QCM] * 5)
    donner(prof, classe, quiz)
    juste, faux = {"choix": [2]}, {"choix": [1]}
    for justes, attendue in ((2, "A_RENFORCER"), (3, "EN_COURS"), (4, "ACQUISE")):
        passer(eleve["http"], quiz, *[juste] * justes, *[faux] * (5 - justes))
        (notion,) = eleve["http"].get("/progression").json()
        assert (notion["pourcentage"], notion["maitrise"]) == (justes * 20, attendue)
        assert suivi_classe(prof, classe)["notions"][0]["maitrise"] == attendue


# ---- DG-02


def rendre(prof, classe, *eleves: dict) -> list[str]:
    """Donne un exercice, fait rendre une copie à chacun ; identifiants dans le même ordre."""
    donner(prof, classe, creer_contenu(prof, EXERCICE))
    for eleve in eleves:
        (travail,) = [
            t for t in eleve["http"].get("/affectations").json() if t["statut"] == "A_FAIRE"
        ]
        route = f"/affectations/{travail['id_affectation']}/copie"
        assert eleve["http"].put(route, json={"texte": "3/4"}).status_code == 200
    copies = prof["http"].get("/enseignant/copies").json()
    recues = [c["id_copie"] for c in copies if c["date_correction"] is None]
    assert len(recues) == len(eleves)  # les plus anciennes d'abord
    return recues


def corriger(prof, id_copie: str, **correction):
    return prof["http"].put(f"/enseignant/copies/{id_copie}/correction", json=correction)


def test_apprecier_une_copie(nouveau_client, prof, classe):
    eleve = inscrire(nouveau_client, prof, classe)
    (copie,) = rendre(prof, classe, eleve)
    assert corriger(prof, copie).status_code == 422
    assert corriger(prof, copie, calculs="PARFAIT").status_code == 422
    reponse = corriger(prof, copie, redaction="A_REVOIR", calculs="BIEN")  # sans note
    assert reponse.status_code == 200, reponse.text
    detail = reponse.json()
    assert (detail["raisonnement"], detail["redaction"], detail["calculs"]) == (
        None,
        "A_REVOIR",
        "BIEN",
    )
    assert detail["date_correction"] is not None and detail["note"] is None
    (travail,) = eleve["http"].get("/affectations").json()
    vue = eleve["http"].get(f"/affectations/{travail['id_affectation']}").json()
    assert vue["copie"]["redaction"] == "A_REVOIR" and vue["corrige"] is not None
    # Corriger de nouveau remplace tout, comme pour la note.
    assert corriger(prof, copie, note=12).json()["redaction"] is None
    assert eleve["http"].get("/progression/criteres").json() == []


def test_evolution_vue_par_l_eleve_le_parent_et_l_enseignant(nouveau_client, prof, classe):
    a, b = (inscrire(nouveau_client, prof, classe) for _ in range(2))
    for premier, second in (("A_REVOIR", "BIEN"), ("ASSEZ_BIEN", "A_REVOIR")):
        copie_a, copie_b = rendre(prof, classe, a, b)
        assert corriger(prof, copie_a, raisonnement=premier).status_code == 200
        assert corriger(prof, copie_b, raisonnement=second, calculs="BIEN").status_code == 200

    (raisonnement,) = criteres = a["http"].get("/progression/criteres").json()
    assert raisonnement["critere"] == "RAISONNEMENT"
    assert [x["appreciation"] for x in raisonnement["appreciations"]] == ["A_REVOIR", "ASSEZ_BIEN"]
    assert raisonnement["appreciations"][0]["titre"] == EXERCICE["titre"]

    uid = a["id_utilisateur"]
    parent = parent_verifie(nouveau_client, a)
    vu = parent["http"].get(f"/parent/enfants/{uid}/suivi").json()
    assert vu["criteres"] == criteres
    # Corrigées par un avis seul, sans note : elles n'attendent plus de correction.
    assert [bool(t["date_correction"]) for t in vu["travaux"]] == [True, True]
    fiche = f"/enseignant/classes/{classe['id_groupe']}/eleves/{uid}"
    assert prof["http"].get(fiche).json()["criteres"] == criteres

    vide = {"a_revoir": 0, "assez_bien": 0, "bien": 0}
    assert suivi_classe(prof, classe)["criteres"] == [
        {"critere": "RAISONNEMENT", **vide, "a_revoir": 1, "assez_bien": 1},
        {"critere": "CALCULS", **vide, "bien": 1},
    ]
    assert prof["http"].get("/progression/criteres").status_code == 403


def test_un_enseignant_ne_voit_pas_les_copies_d_une_autre_classe(nouveau_client, prof, classe):
    eleve = inscrire(nouveau_client, prof, classe)
    (copie,) = rendre(prof, classe, eleve)
    corriger(prof, copie, redaction="BIEN")
    autre = enseignant_actif(nouveau_client)
    sienne = creer_groupe(autre["http"])
    assert ajouter(autre["http"], sienne, eleve).status_code == 204
    fiche = f"/enseignant/classes/{sienne['id_groupe']}/eleves/{eleve['id_utilisateur']}"
    assert autre["http"].get(fiche).json()["criteres"] == []
    assert suivi_classe(autre, sienne)["criteres"] == []
    assert len(eleve["http"].get("/progression/criteres").json()) == 1
    export = eleve["http"].post("/droits-rgpd/acces").json()
    assert export["copies"][0]["redaction"] == "BIEN"


def test_contrainte_de_la_base(nouveau_client, moteur, prof, classe):
    eleve = inscrire(nouveau_client, prof, classe)
    (copie,) = rendre(prof, classe, eleve)
    with moteur.connect() as connexion, pytest.raises(Exception, match="correction_complete"):
        connexion.execute(
            text("UPDATE copie SET calculs = 'BIEN' WHERE id_copie = :c"), {"c": copie}
        )
