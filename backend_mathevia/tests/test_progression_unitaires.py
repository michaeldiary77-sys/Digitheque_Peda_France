"""T-S11-08 — agrégats de progression et état des affectations (calculés à la main)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal as D
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models import TypeRessource
from app.schemas.groupes import NouveauGroupe, NouvelleAffectation
from app.services.authentification import maintenant
from app.services.groupes import (
    Bilan,
    Cible,
    LigneNotion,
    StatutAffectation,
    pourcentage,
    progression_du_groupe,
    statut_affectation,
)

# ---- pourcentage : arrondi à l'unité, demi vers le haut


@pytest.mark.parametrize(
    ("score", "score_max", "attendu"),
    [
        (D(3), D(4), 75),
        (D(1), D(3), 33),  # 33,33…
        (D(2), D(3), 67),  # 66,66…
        (D(1), D(8), 13),  # 12,5 → 13
        (D("0.5"), D(200), 0),  # 0,25
        (D(0), D(5), 0),
        (D(5), D(5), 100),
        (D(0), D(0), 0),  # aucun point possible
    ],
)
def test_pourcentage(score, score_max, attendu):
    assert pourcentage(score, score_max) == attendu


def test_bilan_sans_quiz_sans_pourcentage():
    assert Bilan(0, D(0), D(0)).pourcentage is None
    assert Bilan(2, D(3), D(4)).pourcentage == 75


# ---- agrégat du groupe : Σ scores / Σ maximums (pas la moyenne des pourcentages)


def test_progression_du_groupe_ponderee_par_les_points():
    fractions = "C3_FRACTIONS"
    un, deux, trois = uuid4(), uuid4(), uuid4()
    par_apprenant = {
        un: [
            LigneNotion(fractions, "Fractions", D(3), D(4), 2),
            LigneNotion("D", "Décimaux", D(3), D(3), 1),
        ],
        deux: [LigneNotion(fractions, "Fractions", D(1), D(3), 1)],
        trois: [],  # aucun quiz terminé : ne compte pas
    }
    groupe = {ligne.code: (ligne, nombre) for ligne, nombre in progression_du_groupe(par_apprenant)}
    ligne, nombre = groupe[fractions]
    # (3 + 1) / (4 + 3) = 57,1 % ; la moyenne des pourcentages (75 + 33) / 2 donnerait 54.
    assert (ligne.score, ligne.score_max, ligne.pourcentage, nombre) == (D(4), D(7), 57, 2)
    assert ligne.quiz == 3
    assert groupe["D"][0].pourcentage == 100 and groupe["D"][1] == 1
    assert [ligne.libelle for ligne, _ in progression_du_groupe(par_apprenant)] == [
        "Décimaux",
        "Fractions",
    ]


def test_progression_du_groupe_vide():
    assert progression_du_groupe({}) == []


# ---- état d'une affectation


def affectation(echeance_jours: int | None):
    echeance = None if echeance_jours is None else maintenant() + timedelta(days=echeance_jours)
    return SimpleNamespace(date_echeance=echeance)


QUIZ = Cible("Quiz", TypeRessource.QUIZ, uuid4(), None, (uuid4(),))
EXERCICE = Cible("Exercice", TypeRessource.EXERCICE, uuid4(), None, ())
COURS = Cible("Cours", TypeRessource.COURS, uuid4(), None, ())
PARCOURS_SANS_QUIZ = Cible("Parcours", None, None, uuid4(), ())


@pytest.mark.parametrize(
    ("echeance", "ressource", "fait", "attendu"),
    [
        (None, QUIZ, False, StatutAffectation.A_FAIRE),  # sans échéance : jamais en retard
        (3, QUIZ, False, StatutAffectation.A_FAIRE),
        (-1, QUIZ, False, StatutAffectation.EN_RETARD),
        (-1, QUIZ, True, StatutAffectation.FAIT),
        (None, EXERCICE, False, StatutAffectation.A_FAIRE),  # copie attendue (0019)
        (-1, EXERCICE, False, StatutAffectation.EN_RETARD),
        (-1, EXERCICE, True, StatutAffectation.FAIT),
        (-1, COURS, False, StatutAffectation.NON_SUIVI),
        (-1, PARCOURS_SANS_QUIZ, False, StatutAffectation.NON_SUIVI),
    ],
)
def test_statut_affectation(echeance, ressource, fait, attendu):
    assert statut_affectation(affectation(echeance), ressource, fait) is attendu


# ---- saisies


def test_nom_de_groupe_nettoye_et_borne():
    assert NouveauGroupe(nom="  6e B ").nom == "6e B"
    for nom in ("", "   ", "x" * 121):
        with pytest.raises(ValidationError):
            NouveauGroupe(nom=nom)


def test_affectation_echeance_facultative_et_une_seule_cible():
    assert NouvelleAffectation(id_ressource=uuid4()).date_echeance is None
    assert NouvelleAffectation(id_parcours=uuid4()).id_ressource is None
    for cibles in ({}, {"id_ressource": uuid4(), "id_parcours": uuid4()}):
        with pytest.raises(ValidationError):
            NouvelleAffectation(**cibles)
    with pytest.raises(ValidationError):
        NouvelleAffectation(id_ressource=uuid4(), consigne="")
