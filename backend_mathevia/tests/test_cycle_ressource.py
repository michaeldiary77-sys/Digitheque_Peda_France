"""T-S8-09 — machine à états de la ressource (C31) : toutes les transitions couvertes.

La table attendue est écrite ici indépendamment du code : chaque couple (statut,
événement) est testé, autorisé ou refusé.
"""

from __future__ import annotations

from itertools import product

import pytest

from app.models import StatutRessource
from app.services.cycle_ressource import (
    TRANSITIONS,
    Evenement,
    TransitionInterdite,
    possible,
    suivant,
)

S, E = StatutRessource, Evenement

ATTENDUES = {
    (S.BROUILLON, E.NOUVELLE_VERSION): S.BROUILLON,
    (S.BROUILLON, E.ALIGNEMENT): S.BROUILLON,
    (S.BROUILLON, E.COMPILATION_REUSSIE): S.COMPILE,
    (S.COMPILE, E.NOUVELLE_VERSION): S.BROUILLON,
    (S.COMPILE, E.ALIGNEMENT): S.BROUILLON,
    (S.COMPILE, E.COMPILATION_REUSSIE): S.COMPILE,
    (S.COMPILE, E.SOUMISSION): S.EN_ATTENTE_RELECTURE,
    (S.EN_ATTENTE_RELECTURE, E.VALIDATION): S.VALIDE,
    (S.EN_ATTENTE_RELECTURE, E.REFUS): S.REFUSE,
    (S.REFUSE, E.NOUVELLE_VERSION): S.BROUILLON,
    (S.REFUSE, E.ALIGNEMENT): S.REFUSE,
    (S.REFUSE, E.COMPILATION_REUSSIE): S.COMPILE,
    (S.VALIDE, E.PUBLICATION): S.PUBLIE,
    # Contenu d'un enseignant pour ses classes : se modifie, ne se soumet ni ne se publie.
    (S.CLASSE, E.NOUVELLE_VERSION): S.CLASSE,
    (S.CLASSE, E.ALIGNEMENT): S.CLASSE,
}
TOUS = list(product(StatutRessource, Evenement))


def test_table_complete_et_conforme():
    assert TRANSITIONS == ATTENDUES
    assert len(TOUS) == 7 * 7


@pytest.mark.parametrize(("statut", "evenement"), [c for c in TOUS if c in ATTENDUES])
def test_transition_autorisee(statut, evenement):
    assert possible(statut, evenement)
    assert suivant(statut, evenement) is ATTENDUES[(statut, evenement)]


@pytest.mark.parametrize(("statut", "evenement"), [c for c in TOUS if c not in ATTENDUES])
def test_transition_interdite(statut, evenement):
    assert not possible(statut, evenement)
    with pytest.raises(TransitionInterdite) as erreur:
        suivant(statut, evenement)
    assert erreur.value.statut is statut and erreur.value.message


def test_soumission_exige_une_compilation_reussie():
    with pytest.raises(TransitionInterdite, match="Compilez la dernière version"):
        suivant(S.BROUILLON, E.SOUMISSION)


def test_publication_exige_la_validation():
    for statut in (S.BROUILLON, S.COMPILE, S.EN_ATTENTE_RELECTURE, S.REFUSE):
        with pytest.raises(TransitionInterdite, match="validée par un relecteur"):
            suivant(statut, E.PUBLICATION)


def test_publie_est_final():
    assert not [e for e in Evenement if possible(S.PUBLIE, e)]


def test_cycle_nominal():
    statut = S.BROUILLON
    for evenement in (
        E.COMPILATION_REUSSIE,
        E.SOUMISSION,
        E.REFUS,
        E.NOUVELLE_VERSION,
        E.COMPILATION_REUSSIE,
        E.SOUMISSION,
        E.VALIDATION,
        E.PUBLICATION,
    ):
        statut = suivant(statut, evenement)
    assert statut is S.PUBLIE
