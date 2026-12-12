"""T-S9-08 — tolérance numérique, lecture des nombres, QCM, score et ordre des questions.

Les cas ont été calculés à la main (voir les commentaires).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from pydantic import ValidationError

from app.models import TypeQuestion
from app.schemas.quiz import Ordre, Reponse, SaisieQuestion
from app.services.correction import (
    ReponseIllisible,
    corriger,
    lire_nombre,
    numerique_juste,
    qcm_juste,
    score,
)

# ---- lecture des nombres


@pytest.mark.parametrize(
    ("saisie", "attendu"),
    [
        ("12", D("12")),
        ("3,5", D("3.5")),
        ("3.5", D("3.5")),
        ("-0,25", D("-0.25")),
        (",5", D("0.5")),
        ("1 000", D("1000")),
        ("3/4", D("0.75")),
        ("-6 / 8", D("-0.75")),
        ("+2", D("2")),
    ],
)
def test_nombres_acceptes(saisie, attendu):
    assert lire_nombre(saisie) == attendu


@pytest.mark.parametrize("saisie", ["", "abc", "3,5,2", "1e3", "3/0", "nan", "Infinity", "--1"])
def test_nombres_refuses(saisie):
    with pytest.raises(ReponseIllisible):
        lire_nombre(saisie)


# ---- tolérance (bornes incluses, calcul exact)


@pytest.mark.parametrize(
    ("valeur", "juste"),
    [
        (D("0.66"), True),  # 0,665 − 0,005 : borne basse incluse
        (D("0.67"), True),  # borne haute incluse
        (D("0.6667"), True),
        (D("0.659"), False),
        (D("0.671"), False),
    ],
)
def test_tolerance_absolue(valeur, juste):
    assert numerique_juste(D("0.665"), D("0.005"), valeur) is juste


def test_tolerance_nulle_et_decimaux_exacts():
    assert numerique_juste(D("0.3"), D(0), lire_nombre("0,1") + lire_nombre("0,2"))
    assert not numerique_juste(D(12), D(0), D("12.000001"))
    assert numerique_juste(D("0.75"), D(0), lire_nombre("3/4"))


# ---- QCM


def test_qcm_ensemble_exact():
    assert qcm_juste([2], [2])
    assert qcm_juste([1, 2, 4], [4, 1, 2])
    assert not qcm_juste([1, 2, 4], [1, 2])  # incomplet : aucun point partiel
    assert not qcm_juste([1, 2, 4], [1, 2, 3, 4])


def test_correction_et_points():
    qcm = corriger(TypeQuestion.QCM, D(2), bonnes_reponses=[1, 3], choix=[3, 1])
    assert qcm.est_correcte and qcm.points_obtenus == D(2)
    faux = corriger(
        TypeQuestion.NUMERIQUE, D(1), valeur_attendue=D(12), tolerance=D(0), valeur=D(11)
    )
    assert faux.est_correcte is False and faux.points_obtenus == D(0)
    libre = corriger(TypeQuestion.TEXTE_LIBRE, D(3))
    assert libre.est_correcte is None and libre.points_obtenus is None


def test_score_somme_les_points_corriges():
    # 1 + 0 + 2 + (texte libre non corrigé) = 3
    assert score([D(1), D(0), D(2), None]) == D(3)
    assert score([]) == D(0)


# ---- saisie des questions


def question(**champs):
    return SaisieQuestion(**{"enonce": "Énoncé", **champs})


def test_qcm_valide_et_tolerance_par_defaut():
    q = question(type_question="QCM", options=["a", "b", "c"], bonnes_reponses=[1, 3])
    assert q.points == D(1)
    assert question(type_question="NUMERIQUE", valeur_attendue="1.5").tolerance == D(0)


@pytest.mark.parametrize(
    "champs",
    [
        {"type_question": "QCM", "options": ["seule"], "bonnes_reponses": [1]},
        {"type_question": "QCM", "options": ["a", "b"], "bonnes_reponses": []},
        {"type_question": "QCM", "options": ["a", "b"], "bonnes_reponses": [3]},
        {"type_question": "QCM", "options": ["a", "b"], "bonnes_reponses": [1, 1]},
        {
            "type_question": "QCM",
            "options": ["a", "b"],
            "bonnes_reponses": [1],
            "valeur_attendue": 1,
        },
        {"type_question": "NUMERIQUE"},
        {"type_question": "NUMERIQUE", "valeur_attendue": 1, "tolerance": -1},
        {"type_question": "NUMERIQUE", "valeur_attendue": 1, "options": ["a", "b"]},
        {"type_question": "TEXTE_LIBRE", "valeur_attendue": 1},
        {"type_question": "TEXTE_LIBRE", "points": 0},
    ],
)
def test_questions_incoherentes_refusees(champs):
    with pytest.raises(ValidationError):
        question(**champs)


def test_reponse_sous_une_seule_forme():
    with pytest.raises(ValidationError):
        Reponse(id_question="00000000-0000-0000-0000-000000000001", choix=[1], valeur="2")
    with pytest.raises(ValidationError):
        Reponse(id_question="00000000-0000-0000-0000-000000000001")


def test_ordre_non_vide():
    with pytest.raises(ValidationError):
        Ordre(questions=[])
