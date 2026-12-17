"""Équipe d'un établissement (0021) : ET-01, ET-02, ET-03."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import MembreEtablissement
from app.services import equipe
from app.services.authentification import maintenant
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_espace_enseignant import QUIZ, creer_contenu, donner, effacer
from tests.test_gestion import administrateur_etablissement
from tests.test_groupes import (
    ajouter,
    creer_groupe,
    enseignant_actif,
    exercice_publie,
    passer,
)
from tests.test_inscription import nouvel_email
from tests.test_quiz import Q_NUM, Q_QCM


@pytest.fixture()
def admin(nouveau_client, moteur):
    return creer_admin(nouveau_client, moteur)


@pytest.fixture()
def directeur(nouveau_client, admin, boite_courriel):
    return administrateur_etablissement(nouveau_client, admin)["http"]


@pytest.fixture()
def prof(nouveau_client, boite_courriel):
    return enseignant_actif(nouveau_client)


def inviter(directeur, *emails: str) -> dict:
    reponse = directeur.post("/etablissement/equipe", json={"emails": emails})
    assert reponse.status_code == 200, reponse.text
    return {r["email"]: r["resultat"] for r in reponse.json()["resultats"]}


def rejoindre(directeur, prof: dict) -> str:
    inviter(directeur, prof["email"])
    (invitation,) = prof["http"].get("/enseignant/etablissements").json()
    route = f"/enseignant/etablissements/{invitation['id_membre']}"
    assert prof["http"].post(f"{route}/acceptation").status_code == 204
    return route


def test_invitation_acceptee_puis_depart(nouveau_client, boite_courriel, directeur, prof):
    inconnu = nouvel_email("prof-sans-compte")
    avant = len(boite_courriel.envoyes)
    # Même réponse que l'adresse soit inscrite ou non.
    assert set(inviter(directeur, prof["email"], inconnu).values()) == {"ENVOYEE"}
    assert len(boite_courriel.envoyes) == avant + 2
    assert all("Collège fictif" in c.corps for c in boite_courriel.envoyes[avant:])
    vue = directeur.get("/etablissement/equipe").json()
    assert vue["enseignants"] == 0 and vue["classes"] == []
    assert all(m["nom"] is None and m["statut"] == "INVITE" for m in vue["equipe"])

    creer_groupe(prof["http"], "6e B")
    (invitation,) = prof["http"].get("/enseignant/etablissements").json()
    assert invitation["etablissement"] == "Collège fictif" and invitation["membre"] is False
    route = f"/enseignant/etablissements/{invitation['id_membre']}"
    autre = enseignant_actif(nouveau_client)["http"]
    assert autre.post(f"{route}/acceptation").status_code == 404
    assert prof["http"].delete(route).status_code == 404  # pas encore membre
    assert prof["http"].post(f"{route}/acceptation").status_code == 204

    vue = directeur.get("/etablissement/equipe").json()
    assert vue["enseignants"] == 1 and [c["nom"] for c in vue["classes"]] == ["6e B"]
    assert inviter(directeur, prof["email"]) == {prof["email"]: "DEJA_MEMBRE"}
    assert prof["http"].delete(route).status_code == 204
    vue = directeur.get("/etablissement/equipe").json()
    assert vue["enseignants"] == 0 and vue["classes"] == []


def test_refus_et_relance(moteur, directeur, prof):
    inviter(directeur, prof["email"])
    (invitation,) = prof["http"].get("/enseignant/etablissements").json()
    prof["http"].post(f"/enseignant/etablissements/{invitation['id_membre']}/refus")
    assert prof["http"].get("/enseignant/etablissements").json() == []
    assert inviter(directeur, prof["email"]) == {prof["email"]: "REFUSEE"}

    # Retirer puis réinviter aussitôt n'envoie pas un deuxième message le même jour.
    retrait = directeur.delete(f"/etablissement/equipe/{invitation['id_membre']}")
    assert retrait.status_code == 204
    assert inviter(directeur, prof["email"]) == {prof["email"]: "DEJA_INVITEE"}
    with Session(moteur) as session:
        session.execute(
            update(MembreEtablissement)
            .where(MembreEtablissement.email == prof["email"])
            .values(date_envoi=maintenant() - timedelta(days=2))
        )
        session.commit()
    assert inviter(directeur, prof["email"]) == {prof["email"]: "ENVOYEE"}


def test_limite_quotidienne(monkeypatch, directeur):
    limite = replace(parametres, invitations_max_par_jour=1)
    monkeypatch.setattr("app.services.equipe.parametres", limite)
    inviter(directeur, nouvel_email("un"))
    reponse = directeur.post("/etablissement/equipe", json={"emails": [nouvel_email("deux")]})
    assert reponse.status_code == 429


def test_resultats_moyens_a_partir_de_trois_eleves(nouveau_client, directeur, prof):
    rejoindre(directeur, prof)
    classe = creer_groupe(prof["http"], "6e B", niveau="6E")
    eleves = [apprenant_actif(nouveau_client) for _ in range(3)]
    for eleve in eleves:
        ajouter(prof["http"], classe, eleve)
    quiz = creer_contenu(prof, QUIZ, Q_QCM, Q_NUM)
    donner(prof, classe, quiz)

    def ligne() -> dict:
        (vue,) = directeur.get("/etablissement/equipe").json()["classes"]
        return vue

    for eleve in eleves[:2]:
        passer(eleve["http"], quiz, {"choix": [2]}, {"valeur": "1"})  # 1/3
    avant = ligne()
    assert avant["eleves"] == 3 and avant["travail_fait"] == 67
    assert avant["reussite"] is None and avant["a_renforcer"] == []  # deux élèves seulement
    passer(eleves[2]["http"], quiz, {"choix": [2]}, {"valeur": "1"})
    apres = ligne()
    assert apres["reussite"] == 33 and apres["a_renforcer"] == ["Fractions"]
    assert apres["travail_fait"] == 100

    eleves[2]["http"].post("/consentements/rgpd/retrait")
    assert ligne()["reussite"] is None  # données plus partagées : de nouveau deux élèves


def test_activite_donnee_par_l_etablissement(nouveau_client, moteur, admin, directeur, prof):
    rejoindre(directeur, prof)
    classe = creer_groupe(prof["http"])
    eleve = apprenant_actif(nouveau_client)
    ajouter(prof["http"], classe, eleve)
    route = f"/etablissement/classes/{classe['id_groupe']}/affectations"
    exercice = exercice_publie(moteur)
    corps = {"id_ressource": exercice, "consigne": "Pour tout le niveau."}
    assert directeur.post(route, json=corps).status_code == 204
    (travail,) = eleve["http"].get("/affectations").json()
    assert travail["consigne"] == "Donné par Collège fictif. Pour tout le niveau."

    prive = creer_contenu(prof, QUIZ, Q_QCM)  # contenu personnel de l'enseignant
    assert directeur.post(route, json={"id_ressource": prive}).status_code == 404
    ailleurs = creer_groupe(enseignant_actif(nouveau_client)["http"])
    route = f"/etablissement/classes/{ailleurs['id_groupe']}/affectations"
    assert directeur.post(route, json={"id_ressource": exercice}).status_code == 404


def test_acces_cloisonnes(nouveau_client, admin, directeur, prof):
    rejoindre(directeur, prof)
    (membre,) = directeur.get("/etablissement/equipe").json()["equipe"]
    autre = administrateur_etablissement(nouveau_client, admin)["http"]
    assert autre.get("/etablissement/equipe").json()["equipe"] == []
    assert autre.delete(f"/etablissement/equipe/{membre['id_membre']}").status_code == 404
    assert prof["http"].get("/etablissement/equipe").status_code == 403
    assert directeur.get("/enseignant/etablissements").status_code == 403
    assert nouveau_client().get("/etablissement/equipe").status_code == 401


def test_rgpd_et_purge(moteur, admin, directeur, prof):
    inviter(directeur, nouvel_email("sans-suite"))
    rejoindre(directeur, prof)
    export = prof["http"].post("/droits-rgpd/acces").json()
    assert len(export["appartenances_etablissement"]) == 1
    with Session(moteur) as session:
        assert equipe.purger(session, maintenant() + timedelta(days=31)) >= 1
        session.commit()
    (reste,) = directeur.get("/etablissement/equipe").json()["equipe"]
    assert reste["statut"] == "MEMBRE"  # un membre n'est pas purgé
    effacer(prof, admin["http"])
    assert directeur.get("/etablissement/equipe").json()["equipe"] == []
