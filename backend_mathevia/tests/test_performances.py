"""Mesure des temps de réponse (Sprint 16, T-S16-08, ADR-25).

Le calcul des centiles et le rapport sont vérifiés ici ; une mesure courte en processus
garantit que le script tourne sur toutes les routes. Les seuils eux-mêmes ne sont pas
vérifiés en CI (machines partagées, temps instables) : voir docs/MESURES_PERFORMANCES.md.
"""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from scripts.mesure_temps import SEUILS_MS, Mesure, centile, mesurer, rapport, resumer
from scripts.ressources_depart import charger as charger_ressources
from tests.test_groupes import enseignant_actif
from tests.test_inscription import MOT_DE_PASSE


def test_centile_rang_le_plus_proche():
    valeurs = [float(v) for v in range(1, 101)]
    assert centile(valeurs, 50) == 50.0
    assert centile(valeurs, 95) == 95.0
    assert centile(valeurs, 100) == 100.0
    assert centile([7.0], 95) == 7.0
    with pytest.raises(ValueError):
        centile([], 95)


def test_resume_et_verdict():
    mesure = resumer("lecture", "/sante", [10.0, 20.0, 30.0, 400.0], 0)
    assert (mesure.p50, mesure.p95, mesure.maximum) == (25.0, 400.0, 400.0)
    assert mesure.seuil == SEUILS_MS["lecture"] and not mesure.conforme
    assert resumer("lecture", "/sante", [10.0], 0).conforme
    assert not resumer("lecture", "/sante", [10.0], 1).conforme  # une erreur suffit
    texte = rapport([mesure, Mesure("connexion", "/auth/connexion", 5, 1, 2, 3, 0)])
    assert "HORS SEUIL" in texte and "conforme" in texte and texte.count("\n") == 3


def test_mesure_en_processus(client, nouveau_client, moteur):
    with Session(moteur) as session:
        charger_ressources(session)
        session.commit()
    compte = enseignant_actif(nouveau_client)
    mesures = mesurer(client, 3, compte["email"], MOT_DE_PASSE)
    routes = {m.route for m in mesures}
    assert {"/sante", "/ressources?q=fraction", "/auth/connexion", "/factures"} <= routes
    assert all(m.erreurs == 0 for m in mesures), rapport(mesures)
