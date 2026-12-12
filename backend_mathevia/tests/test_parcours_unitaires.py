"""T-S12-08 — règles unitaires des parcours et des liens."""

from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models import StatutLien, TypeRessource
from app.schemas.encadrement import Elements, NouveauParcours, NouvelEnfant, NouvelleOrientation
from app.services.conception import ErreurConception
from app.services.groupes import StatutAffectation as S
from app.services.liens import verifier
from app.services.parcours import MAX_ELEMENTS, etats, verifier_liste

Q, E, F = TypeRessource.QUIZ, TypeRessource.EXERCICE, TypeRessource.FICHE_METHODE


@pytest.mark.parametrize(
    ("types", "faits", "statuts", "courante"),
    [
        ([Q, E, Q], [False, False, False], [S.A_FAIRE, S.NON_SUIVI, S.A_FAIRE], 1),
        ([Q, E, Q], [True, False, False], [S.FAIT, S.NON_SUIVI, S.A_FAIRE], 3),
        ([Q, E, Q], [True, False, True], [S.FAIT, S.NON_SUIVI, S.FAIT], None),
        # Un quiz fait plus loin ne rend pas fait le précédent : l'étape courante reste 1.
        ([Q, Q], [False, True], [S.A_FAIRE, S.FAIT], 1),
        ([F, E], [False, False], [S.NON_SUIVI, S.NON_SUIVI], None),
        ([], [], [], None),
    ],
)
def test_etats_du_parcours(types, faits, statuts, courante):
    assert etats(types, faits) == (statuts, courante)


def test_etats_longueurs_differentes_refusees():
    with pytest.raises(ValueError):
        etats([Q, Q], [True])


def test_liste_sans_doublon_et_bornee():
    a, b = uuid4(), uuid4()
    verifier_liste([a, b])
    verifier_liste([])
    with pytest.raises(ErreurConception) as erreur:
        verifier_liste([a, b, a])
    assert erreur.value.code == 422
    with pytest.raises(ErreurConception):
        verifier_liste([uuid4() for _ in range(MAX_ELEMENTS + 1)])


def test_saisies_du_parcours():
    assert NouveauParcours(titre="  Fractions ").titre == "Fractions"
    assert NouveauParcours(titre="x").ressources == []
    for champs in ({"titre": ""}, {"titre": "   "}, {"titre": "x" * 201}, {"titre": "x", "y": 1}):
        with pytest.raises(ValidationError):
            NouveauParcours(**champs)
    with pytest.raises(ValidationError):
        Elements(ressources=[uuid4() for _ in range(51)])


def test_saisies_parent_et_orientation():
    with pytest.raises(ValidationError):
        NouvelEnfant(email="a@b.invalid", lien_parente="MERE", attestation_autorite_parentale=False)
    assert NouvelleOrientation(message=" Revois ").message == "Revois"
    for message in ("", "   ", "x" * 1001):
        with pytest.raises(ValidationError):
            NouvelleOrientation(message=message)


def test_verifier_date_le_lien():
    from types import SimpleNamespace

    from app.models import MoyenVerificationLien

    lien = SimpleNamespace(
        statut=StatutLien.EN_ATTENTE, moyen_verification=None, date_verification=None
    )
    verifier(lien, MoyenVerificationLien.CONFIRMATION_APPRENANT)
    assert lien.statut is StatutLien.VERIFIE and lien.date_verification is not None
