"""T-S13-07 — éligibilité, prix TTC et saisie des CGV (cas calculés à la main)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal as D
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models import RoleUtilisateur as R
from app.schemas.abonnements import NouvelleOffre, NouvellesCGV, Souscription
from app.services.abonnements import (
    MAJORITE,
    CodeEligibilite,
    decision_particulier,
    euros,
    prix_ttc,
)

# ---- prix TTC : HT × (1 + TVA), arrondi au centime, demi vers le haut


@pytest.mark.parametrize(
    ("ht", "tva", "ttc"),
    [
        (666, D("20.00"), 799),  # 799,2
        (6658, D("20.00"), 7990),  # 7 989,6
        (1000, D("5.50"), 1055),
        (1, D("50.00"), 2),  # 1,5 → 2 (demi vers le haut)
        (999, D("0"), 999),  # sans TVA
        (125000, D("20.00"), 150000),
    ],
)
def test_prix_ttc(ht, tva, ttc):
    assert prix_ttc(ht, tva) == ttc


@pytest.mark.parametrize(
    ("centimes", "texte"),
    [(799, "7,99 €"), (5, "0,05 €"), (150000, "1 500,00 €"), (100, "1,00 €")],
)
def test_euros(centimes, texte):
    assert euros(centimes) == texte


# ---- éligibilité d'une offre PARTICULIER


@pytest.mark.parametrize(
    ("role", "age", "pour_soi", "lien", "attendu"),
    [
        (R.APPRENANT, MAJORITE, True, False, None),  # 18 ans pile : majeur
        (R.APPRENANT, 30, True, False, None),
        (R.APPRENANT, MAJORITE - 1, True, False, CodeEligibilite.MINEUR_SEUL),
        (R.APPRENANT, 13, True, False, CodeEligibilite.MINEUR_SEUL),
        (R.APPRENANT, None, True, False, CodeEligibilite.MINEUR_SEUL),  # âge inconnu
        (R.APPRENANT, 30, False, True, CodeEligibilite.BENEFICIAIRE_INVALIDE),
        (R.PARENT, 40, False, True, None),
        (R.PARENT, 40, False, False, CodeEligibilite.LIEN_NON_VERIFIE),
        (R.PARENT, 40, True, False, CodeEligibilite.BENEFICIAIRE_INVALIDE),
        (R.ENSEIGNANT_FORMATEUR, 40, True, False, CodeEligibilite.ROLE_NON_ELIGIBLE),
        (R.ENSEIGNANT_FORMATEUR, 40, False, True, CodeEligibilite.ROLE_NON_ELIGIBLE),
        (R.ADMINISTRATEUR_ETABLISSEMENT, 40, True, False, CodeEligibilite.ROLE_NON_ELIGIBLE),
    ],
)
def test_decision_particulier(role, age, pour_soi, lien, attendu):
    assert decision_particulier(role, age, pour_soi, lien) is attendu


# ---- saisies


def test_cgv_versionnees_et_validees():
    texte = "Article 1. " + "x" * 100
    cgv = NouvellesCGV(
        version=" 2027-01 ",
        contenu=texte,
        juriste="Maître Fictif",
        date_validation_juridique=datetime(2027, 1, 1, tzinfo=UTC),
    )
    assert cgv.version == "2027-01"
    for champs in ({"contenu": "trop court"}, {"juriste": ""}, {"version": "  "}):
        with pytest.raises(ValidationError):
            NouvellesCGV(
                **{
                    "version": "v1",
                    "contenu": texte,
                    "juriste": "Maître Fictif",
                    "date_validation_juridique": datetime(2027, 1, 1, tzinfo=UTC),
                    **champs,
                }
            )


def test_souscription_exige_la_decision_sur_les_cgv():
    with pytest.raises(ValidationError):
        Souscription(id_offre=uuid4())
    assert Souscription(id_offre=uuid4(), cgv_acceptees=False).version_cgv is None


def test_offre_code_et_prix():
    base = {
        "libelle": "Essentiel",
        "type_titulaire": "PARTICULIER",
        "periodicite": "MENSUELLE",
        "prix_ht_centimes": 666,
        "taux_tva": "20.00",
    }
    assert NouvelleOffre(code=" essentiel_mensuel ", **base).code == "ESSENTIEL_MENSUEL"
    for code, champs in (
        ("AB", {}),
        ("ok_ok", {"prix_ht_centimes": 0}),
        ("OK_OK", {"taux_tva": "120"}),
    ):
        with pytest.raises(ValidationError):
            NouvelleOffre(code=code, **{**base, **champs})
