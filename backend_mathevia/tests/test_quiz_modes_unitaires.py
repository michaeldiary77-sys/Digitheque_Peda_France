"""T-S10-09 — règles unitaires : modes, reprise (délai), correction affichée, auto-évaluation."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.config import parametres
from app.models import ModeQuiz, StatutTentative, TypeQuestion
from app.schemas.quiz import AutoEvaluation, Demarrage, SaisieQuestion
from app.services import quiz as service
from app.services.authentification import maintenant
from app.services.conception import ErreurConception

# ---- écriture des nombres et bonne réponse affichée


@pytest.mark.parametrize(
    ("valeur", "texte"),
    [(D("0.665"), "0,665"), (D("12.00"), "12"), (D("0.250"), "0,25"), (D("1E+1"), "10")],
)
def test_nombre_en_ecriture_francaise(valeur, texte):
    assert service.nombre(valeur) == texte


def question(type_question, **champs):
    return SimpleNamespace(
        type_question=type_question,
        options=champs.get("options"),
        bonnes_reponses=champs.get("bonnes_reponses"),
        valeur_attendue=champs.get("valeur_attendue"),
        tolerance=champs.get("tolerance"),
        reponse_modele=champs.get("reponse_modele"),
        points=champs.get("points", D(1)),
    )


def test_bonne_reponse_qcm_plusieurs_reponses_dans_l_ordre():
    q = question(TypeQuestion.QCM, options=["a", "b", "c", "d"], bonnes_reponses=[4, 1, 2])
    assert service.bonne_reponse(q) == "a ; b ; d"


def test_bonne_reponse_numerique_avec_et_sans_tolerance():
    avec = question(TypeQuestion.NUMERIQUE, valeur_attendue=D("0.665"), tolerance=D("0.005"))
    assert service.bonne_reponse(avec) == "0,665 (à 0,005 près)"
    sans = question(TypeQuestion.NUMERIQUE, valeur_attendue=D("12"), tolerance=D("0"))
    assert service.bonne_reponse(sans) == "12"


def test_bonne_reponse_texte_libre():
    assert service.bonne_reponse(question(TypeQuestion.TEXTE_LIBRE, reponse_modele="2/3")) == "2/3"
    assert "correction" in service.bonne_reponse(question(TypeQuestion.TEXTE_LIBRE))


def test_reponse_donnee_selon_la_forme():
    q = question(TypeQuestion.QCM, options=["a", "b", "c"])
    choix = SimpleNamespace(choix=[1, 3], valeur_numerique=None, texte=None)
    assert service.reponse_donnee(q, choix) == "a ; c"
    valeur = SimpleNamespace(choix=None, valeur_numerique=D("0.50"), texte=None)
    assert service.reponse_donnee(q, valeur) == "0,5"
    assert service.reponse_donnee(q, None) is None


# ---- reprise : délai (H6, provisoire)


def tentative(statut=StatutTentative.EN_COURS, jours=0, mode=ModeQuiz.ENTRAINEMENT):
    return SimpleNamespace(
        statut=statut, date_debut=maintenant() - timedelta(days=jours), mode=mode
    )


def test_tentative_reprenable_dans_le_delai():
    assert not service.expiree(tentative(jours=0))
    assert not service.expiree(tentative(jours=parametres.quiz_reprise_jours - 1))


def test_tentative_expiree_au_dela_du_delai():
    assert service.expiree(tentative(jours=parametres.quiz_reprise_jours + 1))


def test_tentative_terminee_jamais_expiree():
    assert not service.expiree(tentative(StatutTentative.TERMINEE, jours=365))


# ---- modes et auto-évaluation : validation des saisies


def test_mode_par_defaut_entrainement():
    assert Demarrage().mode is ModeQuiz.ENTRAINEMENT
    assert Demarrage(mode="EVALUATION").mode is ModeQuiz.EVALUATION
    with pytest.raises(ValidationError):
        Demarrage(mode="EXAMEN")


def test_auto_evaluation_exige_un_jugement():
    with pytest.raises(ValidationError):
        AutoEvaluation(id_question="00000000-0000-0000-0000-000000000000")


def test_correction_latex_bornee():
    base = {"type_question": "TEXTE_LIBRE", "enonce": "Explique."}
    assert SaisieQuestion(**base, correction_latex=r"$\frac{1}{2}$").correction_latex
    with pytest.raises(ValidationError):
        SaisieQuestion(**base, correction_latex="")
    with pytest.raises(ValidationError):
        SaisieQuestion(**base, correction_latex="x" * 10001)


def test_auto_evaluation_refusee_avant_la_fin():
    with pytest.raises(ErreurConception) as erreur:
        service.auto_evaluer(None, tentative(), None, True)
    assert erreur.value.code == 409
