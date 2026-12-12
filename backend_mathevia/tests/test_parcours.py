"""T-S12-04 — parcours ordonnés : construction, ordre unique, affectation, avancement."""

from __future__ import annotations

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Ressource
from scripts.ressources_depart import charger
from tests.test_conception import devenir_concepteur
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_groupes import EXERCICE, ajouter, creer_groupe, enseignant_actif, passer
from tests.test_quiz import Q_QCM, QUIZ, publier


@pytest.fixture()
def admin(nouveau_client, moteur):
    return creer_admin(nouveau_client, moteur)


@pytest.fixture()
def concepteur(nouveau_client, admin):
    return devenir_concepteur(nouveau_client, admin)["http"]


@pytest.fixture()
def enseignant(nouveau_client):
    return enseignant_actif(nouveau_client)["http"]


@pytest.fixture()
def exercice(moteur) -> str:
    with Session(moteur) as session:
        charger(session)
        session.commit()
        return str(
            session.scalar(select(Ressource.id_ressource).where(Ressource.titre == EXERCICE))
        )


def creer_parcours(http, *ressources: str, titre: str = "Fractions en 3 étapes") -> dict:
    reponse = http.post("/parcours", json={"titre": titre, "ressources": list(ressources)})
    assert reponse.status_code == 201, reponse.text
    return reponse.json()


def test_construction_et_ordre(nouveau_client, admin, concepteur, enseignant, exercice):
    quiz_1 = publier(nouveau_client, admin, concepteur, Q_QCM, titre="Étape 1")
    quiz_2 = publier(nouveau_client, admin, concepteur, Q_QCM, titre="Étape 3")
    parcours = creer_parcours(enseignant, quiz_1, exercice, quiz_2)
    assert [(e["ordre"], e["titre"]) for e in parcours["etapes"]] == [
        (1, "Étape 1"),
        (2, EXERCICE),
        (3, "Étape 3"),
    ]
    assert parcours["nombre_etapes"] == 3 and parcours["etape_courante"] is None
    route = f"/parcours/{parcours['id_parcours']}"

    reordonne = enseignant.put(f"{route}/etapes", json={"ressources": [quiz_2, quiz_1]})
    assert [e["id_ressource"] for e in reordonne.json()["etapes"]] == [quiz_2, quiz_1]
    assert (
        enseignant.put(f"{route}/etapes", json={"ressources": [quiz_1, quiz_1]}).status_code == 422
    )
    modifie = enseignant.put(route, json={"titre": "Fractions", "description": "Trois étapes."})
    assert modifie.json()["titre"] == "Fractions" and modifie.json()["description"]
    assert [p["titre"] for p in enseignant.get("/parcours").json()] == ["Fractions"]


def test_ressources_publiees_seulement(nouveau_client, concepteur, enseignant):
    brouillon = concepteur.post("/conception/quiz", json={**QUIZ, "titre": "Brouillon"})
    reponse = enseignant.post(
        "/parcours", json={"titre": "x", "ressources": [brouillon.json()["id_ressource"]]}
    )
    assert reponse.status_code == 422
    assert enseignant.post("/parcours", json={"titre": "  "}).status_code == 422
    creer_parcours(enseignant, titre="Vide")
    assert enseignant.post("/parcours", json={"titre": "Vide"}).status_code == 409


def test_parcours_d_un_autre_enseignant_403(nouveau_client, enseignant):
    parcours = creer_parcours(enseignant)
    autre = enseignant_actif(nouveau_client)["http"]
    route = f"/parcours/{parcours['id_parcours']}"
    assert autre.get(route).status_code == 403
    assert autre.put(f"{route}/etapes", json={"ressources": []}).status_code == 403
    assert autre.delete(route).status_code == 403
    groupe = creer_groupe(autre)
    ajouter(autre, groupe, apprenant_actif(nouveau_client)["email"])
    vol = autre.post(
        f"/groupes/{groupe['id_groupe']}/affectations",
        json={"id_parcours": parcours["id_parcours"]},
    )
    assert vol.status_code == 404


def test_ordre_unique_en_base(nouveau_client, admin, concepteur, enseignant, exercice, moteur):
    quiz = publier(nouveau_client, admin, concepteur, Q_QCM)
    parcours = creer_parcours(enseignant, quiz, exercice)
    with pytest.raises(IntegrityError), moteur.begin() as connexion:
        connexion.execute(
            text("UPDATE element_parcours SET ordre = 1 WHERE id_parcours = :p"),
            {"p": parcours["id_parcours"]},
        )


def test_parcours_affecte_avancement_de_l_apprenant(
    nouveau_client, admin, concepteur, enseignant, exercice
):
    quiz_1 = publier(nouveau_client, admin, concepteur, Q_QCM, titre="Premier quiz")
    quiz_2 = publier(nouveau_client, admin, concepteur, Q_QCM, titre="Second quiz")
    parcours = creer_parcours(enseignant, quiz_1, exercice, quiz_2)
    route = f"/parcours/{parcours['id_parcours']}"
    groupe = creer_groupe(enseignant)
    eleve, absent = apprenant_actif(nouveau_client), apprenant_actif(nouveau_client)
    assert eleve["http"].get(route).status_code == 403  # pas encore affecté
    ajouter(enseignant, groupe, eleve["email"])
    affectations = f"/groupes/{groupe['id_groupe']}/affectations"
    cree = enseignant.post(affectations, json={"id_parcours": parcours["id_parcours"]})
    assert cree.status_code == 201
    vue = cree.json()["affectations"][0]
    assert vue["type_ressource"] is None and vue["id_parcours"] == parcours["id_parcours"]
    assert vue["faits"] == 0
    double = enseignant.post(affectations, json={"id_parcours": parcours["id_parcours"]})
    assert double.status_code == 409
    assert absent["http"].get(route).status_code == 403  # pas dans le groupe

    etat = eleve["http"].get(route).json()
    assert [e["statut"] for e in etat["etapes"]] == ["A_FAIRE", "NON_SUIVI", "A_FAIRE"]
    assert etat["etape_courante"] == 1
    passer(eleve["http"], quiz_1, {"choix": [1]})  # terminé (même faux) : fait
    etat = eleve["http"].get(route).json()
    assert [e["statut"] for e in etat["etapes"]] == ["FAIT", "NON_SUIVI", "A_FAIRE"]
    assert etat["etape_courante"] == 3
    mes = eleve["http"].get("/affectations").json()
    assert mes[0]["statut"] == "A_FAIRE" and mes[0]["titre"] == parcours["titre"]

    passer(eleve["http"], quiz_2, {"choix": [2]})
    assert eleve["http"].get(route).json()["etape_courante"] is None
    assert eleve["http"].get("/affectations").json()[0]["statut"] == "FAIT"
    suivi = enseignant.get(f"/groupes/{groupe['id_groupe']}/suivi").json()
    assert suivi["apprenants"][0]["affectations"][0]["statut"] == "FAIT"
    assert enseignant.get(f"/groupes/{groupe['id_groupe']}").json()["affectations"][0]["faits"] == 1


def test_parcours_vide_non_affecte_et_suppression(nouveau_client, admin, concepteur, enseignant):
    vide = creer_parcours(enseignant, titre="Vide")
    groupe = creer_groupe(enseignant)
    eleve = apprenant_actif(nouveau_client)
    ajouter(enseignant, groupe, eleve["email"])
    route = f"/groupes/{groupe['id_groupe']}/affectations"
    assert enseignant.post(route, json={"id_parcours": vide["id_parcours"]}).status_code == 409
    deux = {"id_parcours": vide["id_parcours"], "id_ressource": vide["id_parcours"]}
    assert enseignant.post(route, json=deux).status_code == 422

    quiz = publier(nouveau_client, admin, concepteur, Q_QCM)
    plein = creer_parcours(enseignant, quiz, titre="Plein")
    enseignant.post(route, json={"id_parcours": plein["id_parcours"]})
    assert enseignant.delete(f"/parcours/{plein['id_parcours']}").status_code == 204
    assert eleve["http"].get("/affectations").json() == []  # affectation supprimée avec lui
