"""ADR-11 — assistant IA désactivé par défaut, fournisseur remplaçable."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.dependances import utilisateur_courant
from app.main import app
from app.models import RoleUtilisateur, StatutCompte, Utilisateur
from app.routers.assistant import fournisseur_ia
from app.services.ia import (
    FournisseurDesactive,
    FournisseurSimule,
    ReponseFournisseur,
    StatutQuestionIA,
    creer_fournisseur,
)

client = TestClient(app)


def faux_utilisateur(role: RoleUtilisateur) -> Utilisateur:
    return Utilisateur(
        email="eleve@exemple.invalid",
        nom="Nom",
        prenom="Prenom",
        role=role,
        statut_compte=StatutCompte.ACTIF,
    )


@pytest.fixture(autouse=True)
def apprenant_connecte(monkeypatch):
    """Ces tests portent sur l'IA : la connexion est testée dans test_connexion.py, et
    l'assistant coupé pendant une Battle dans test_battles.py."""
    monkeypatch.setattr("app.routers.assistant.battles.en_jeu", lambda *_: False)
    app.dependency_overrides[utilisateur_courant] = lambda: faux_utilisateur(
        RoleUtilisateur.APPRENANT
    )
    yield
    app.dependency_overrides.pop(utilisateur_courant, None)


@pytest.fixture()
def ia_simulee():
    app.dependency_overrides[fournisseur_ia] = FournisseurSimule
    yield
    app.dependency_overrides.pop(fournisseur_ia, None)


@pytest.fixture()
def ia_desactivee():
    app.dependency_overrides[fournisseur_ia] = FournisseurDesactive
    yield
    app.dependency_overrides.pop(fournisseur_ia, None)


def test_par_defaut_aucun_fournisseur():
    assert creer_fournisseur("aucun", "developpement").actif is False
    assert creer_fournisseur("nom-inconnu", "developpement").actif is False


def test_simulation_interdite_en_production():
    assert creer_fournisseur("simule", "developpement").actif is True
    assert creer_fournisseur("simule", "production").actif is False


def test_statut_ia_desactivee(ia_desactivee):
    corps = client.get("/assistant/statut").json()
    assert corps["actif"] is False
    assert corps["fournisseur"] == "aucun"
    assert "ERREUR_MATHEMATIQUE" in corps["motifs_signalement"]


def test_question_refusee_en_503_si_ia_desactivee(ia_desactivee):
    reponse = client.post("/assistant/questions", json={"question": "Théorème de Pythagore ?"})
    assert reponse.status_code == 503
    assert reponse.json()["detail"]["code"] == "IA_DESACTIVEE"


def test_reponse_simulee_cite_ses_sources(ia_simulee):
    reponse = client.post("/assistant/questions", json={"question": "Théorème de Pythagore ?"})
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["statut"] == "REPONDUE"
    assert corps["sources"]


def test_information_absente_sans_source(ia_simulee):
    corps = client.post("/assistant/questions", json={"question": "Quelle heure est-il ?"}).json()
    assert corps["statut"] == "INFORMATION_ABSENTE"
    assert corps["sources"] == []


def test_question_trop_courte_refusee(ia_simulee):
    assert client.post("/assistant/questions", json={"question": "?"}).status_code == 422


def test_reponse_sans_source_interdite():
    # C15/C16 : la règle est portée par le service, quel que soit le fournisseur.
    with pytest.raises(ValueError):
        ReponseFournisseur(StatutQuestionIA.REPONDUE, "Réponse sans source")


def test_question_reservee_aux_apprenants(ia_simulee):
    app.dependency_overrides[utilisateur_courant] = lambda: faux_utilisateur(RoleUtilisateur.PARENT)
    reponse = client.post("/assistant/questions", json={"question": "Théorème de Pythagore ?"})
    assert reponse.status_code == 403


def test_question_sans_connexion_401(ia_simulee):
    app.dependency_overrides.pop(utilisateur_courant, None)
    reponse = client.post("/assistant/questions", json={"question": "Théorème de Pythagore ?"})
    assert reponse.status_code == 401  # aucun cookie : refus avant toute lecture en base


def test_routes_documentees_dans_openapi():
    chemins = client.get("/openapi.json").json()["paths"]
    assert "/assistant/statut" in chemins
    assert "/assistant/questions" in chemins
