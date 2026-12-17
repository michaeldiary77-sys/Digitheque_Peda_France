"""Exigences « École Virtuelle » : suivi par le parent, EV-01, EN-01, EN-03, EN-07, EN-08."""

from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.services.authentification import maintenant
from tests.test_conception import devenir_concepteur
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_espace_enseignant import EXERCICE, QUIZ, creer_contenu, donner
from tests.test_famille_tuteur import parent_de, tuteur_de
from tests.test_groupes import ajouter, creer_groupe, enseignant_actif, passer
from tests.test_profils import creer_compte, profil_apprenant
from tests.test_quiz import Q_NUM, Q_QCM, publier


@pytest.fixture()
def admin(nouveau_client, moteur):
    return creer_admin(nouveau_client, moteur)


@pytest.fixture()
def prof(nouveau_client, boite_courriel):
    return enseignant_actif(nouveau_client)


@pytest.fixture()
def classe(prof):
    return creer_groupe(prof["http"])


@pytest.fixture()
def eleve(nouveau_client, prof, classe):
    compte = apprenant_actif(nouveau_client)
    assert ajouter(prof["http"], classe, compte).status_code == 204
    return compte


def parent_verifie(nouveau_client, *enfants: dict) -> dict:
    parent = parent_de(nouveau_client, *enfants)
    for enfant in enfants:
        (lien,) = enfant["http"].get("/liens").json()["parents"]
        route = f"/liens/parents/{lien['id']}/confirmation"
        assert enfant["http"].post(route).status_code == 204
    return parent


def corriger(prof: dict, eleve: dict, note: int = 14) -> None:
    (travail,) = [
        t for t in eleve["http"].get("/affectations").json() if t["type_ressource"] == "EXERCICE"
    ]
    copie = f"/affectations/{travail['id_affectation']}/copie"
    assert eleve["http"].put(copie, json={"texte": "Je trouve 3/4."}).status_code == 200
    (recue,) = prof["http"].get("/enseignant/copies").json()
    correction = {"note": note, "commentaire": "Bon travail."}
    route = f"/enseignant/copies/{recue['id_copie']}/correction"
    assert prof["http"].put(route, json=correction).status_code == 200


# ---- parent


def test_tableau_de_bord_et_suivi_du_parent(nouveau_client, prof, classe, eleve):
    parent = parent_verifie(nouveau_client, eleve)
    donner(prof, classe, creer_contenu(prof, EXERCICE), jours=2)
    corriger(prof, eleve)
    quiz = creer_contenu(prof, QUIZ, Q_QCM, Q_NUM)
    donner(prof, classe, quiz, jours=3)

    (carte,) = parent["http"].get("/parent/tableau-de-bord").json()
    assert (carte["a_faire"], carte["en_retard"]) == (1, 0)
    assert carte["prochaine_echeance"] is not None
    assert float(carte["derniere_note"]) == 14
    assert carte["derniere_note_titre"] == EXERCICE["titre"]
    assert carte["activites_7_jours"] == 1 and carte["pourcentage"] is None

    passer(eleve["http"], quiz, {"choix": [2]}, {"valeur": "1"})  # 1/3 = 33 %
    (carte,) = parent["http"].get("/parent/tableau-de-bord").json()
    assert (carte["a_faire"], carte["pourcentage"]) == (0, 33)
    assert carte["prochaine_echeance"] is None and carte["a_renforcer"] == ["Fractions"]

    suivi = parent["http"].get(f"/parent/enfants/{eleve['id_utilisateur']}/suivi").json()
    travaux = {t["type_ressource"]: t for t in suivi["travaux"]}
    assert travaux["EXERCICE"]["commentaire"] == "Bon travail."
    assert travaux["EXERCICE"]["classe"] == classe["nom"]
    assert {t["statut"] for t in suivi["travaux"]} == {"FAIT"}
    assert [r["pourcentage"] for r in suivi["resultats"]] == [33]
    assert [(s["quiz"], s["pourcentage"]) for s in suivi["evolution"]] == [(1, 33)]
    assert suivi["a_renforcer"] == ["C3_FRACTIONS"]


def test_suivi_refuse_sans_lien_verifie(nouveau_client, prof, eleve):
    parent = parent_de(nouveau_client, eleve)
    autre = parent_de(nouveau_client, apprenant_actif(nouveau_client))
    uid = eleve["id_utilisateur"]
    for compte in (parent, autre, prof):
        assert compte["http"].get(f"/parent/enfants/{uid}/suivi").status_code in (403, 404)
    assert prof["http"].get("/parent/tableau-de-bord").status_code == 403
    (carte,) = parent["http"].get("/parent/tableau-de-bord").json()  # en attente : sans chiffres
    assert carte["statut"] == "EN_ATTENTE"
    assert carte["a_faire"] is None and carte["pourcentage"] is None


def test_conseils_et_demandes_de_tuteur_vus_par_le_parent(nouveau_client, eleve):
    parent = parent_verifie(nouveau_client, eleve)
    tuteur = tuteur_de(nouveau_client, eleve)
    (carte,) = parent["http"].get("/parent/tableau-de-bord").json()
    assert carte["tuteurs_en_attente"] == 1
    (demande,) = eleve["http"].get("/liens").json()["tuteurs"]
    eleve["http"].post(f"/liens/tuteurs/{demande['id']}/acceptation")
    conseil = tuteur["http"].post(
        f"/tuteur/apprenants/{eleve['id_utilisateur']}/orientations",
        json={"message": "Revoir les tables de multiplication."},
    )
    assert conseil.status_code == 201, conseil.text
    suivi = parent["http"].get(f"/parent/enfants/{eleve['id_utilisateur']}/suivi").json()
    assert [c["message"] for c in suivi["conseils"]] == ["Revoir les tables de multiplication."]


def test_parent_retire_un_enfant(nouveau_client, moteur):
    enfant = apprenant_actif(nouveau_client)
    parent = parent_verifie(nouveau_client, enfant)
    route = f"/parent/enfants/{enfant['id_utilisateur']}"
    autre = parent_de(nouveau_client, apprenant_actif(nouveau_client))
    assert autre["http"].delete(route).status_code == 404
    assert parent["http"].delete(route).status_code == 204
    assert parent["http"].get("/parent/tableau-de-bord").json() == []
    assert parent["http"].get(f"{route}/suivi").status_code in (403, 404)
    with moteur.connect() as connexion:
        actions = connexion.scalars(
            text("SELECT action FROM evenement_audit WHERE id_utilisateur = :u"),
            {"u": enfant["id_utilisateur"]},
        ).all()
    assert "LIEN_PARENT_RETIRE" in actions


# ---- EV-01 : exercices adaptés


def test_suggestions_adaptees_au_niveau_et_aux_resultats(nouveau_client, admin):
    concepteur = devenir_concepteur(nouveau_client, admin)["http"]

    def quiz(notion: str, niveau: str = "CM2") -> str:
        return publier(
            nouveau_client, admin, concepteur, Q_QCM, Q_NUM, niveau=niveau, notions=[notion]
        )

    faible, choisi, neutre = quiz("C3_DECIMAUX"), quiz("C3_FRACTIONS"), quiz("C3_PROPORTIONNALITE")
    reussi, autre_niveau = quiz("C3_PROPORTIONNALITE"), quiz("C3_FRACTIONS", "6E")
    revision = quiz("C3_PROPORTIONNALITE", "CM1")
    compte = creer_compte(nouveau_client)
    profil = profil_apprenant(16, niveau="CM2", notions_a_renforcer=["fractions"])
    assert compte["http"].put("/profil/apprenant", json=profil).status_code == 200

    passer(compte["http"], faible, {"choix": [2]}, {"valeur": "1"})  # 33 %
    passer(compte["http"], reussi, {"choix": [2]}, {"valeur": "0,25"})  # 100 %
    proposes = compte["http"].get("/entrainement/suggestions").json()
    raisons = {s["id_ressource"]: s["raison"] for s in proposes}
    assert raisons[faible] == "A_RENFORCER"
    assert raisons[choisi] == "OBJECTIF" and raisons[neutre] == "NIVEAU"
    assert raisons[revision] == "REVISION"
    assert reussi not in raisons and autre_niveau not in raisons
    ordre = [s["id_ressource"] for s in proposes]
    assert ordre.index(faible) < ordre.index(choisi) < ordre.index(neutre)
    assert ordre.index(neutre) < ordre.index(revision)

    filtres = compte["http"].get("/entrainement/suggestions", params={"notion": "C3_FRACTIONS"})
    trouves = {s["id_ressource"] for s in filtres.json()}
    assert choisi in trouves and not trouves & {faible, neutre, reussi, autre_niveau}
    difficulte = compte["http"].get("/entrainement/suggestions", params={"difficulte": 2})
    assert all(s["difficulte"] == 2 for s in difficulte.json())
    assert admin["http"].get("/entrainement/suggestions").status_code == 403
    assert nouveau_client().get("/entrainement/suggestions").status_code == 401


# ---- enseignant


def test_modifier_une_classe(nouveau_client, prof, classe):
    route = f"/groupes/{classe['id_groupe']}"
    vue = prof["http"].put(route, json={"nom": "5e A", "niveau": "5E"})
    assert vue.status_code == 200
    assert (vue.json()["nom"], vue.json()["niveau"]) == ("5e A", "5E")
    creer_groupe(prof["http"], "5e B")
    assert prof["http"].put(route, json={"nom": "5e B"}).status_code == 409
    intrus = enseignant_actif(nouveau_client)["http"]
    assert intrus.put(route, json={"nom": "Pris"}).status_code == 403


def test_modifier_echeance_et_consigne(nouveau_client, prof, classe, eleve):
    detail = donner(prof, classe, creer_contenu(prof, EXERCICE), jours=2)
    assert detail.status_code == 201
    (travail,) = eleve["http"].get("/affectations").json()
    route = f"/groupes/{classe['id_groupe']}/affectations/{travail['id_affectation']}"
    nouvelle = (maintenant() + timedelta(days=9)).isoformat()
    corps = {"date_echeance": nouvelle, "consigne": "  Détaille les calculs. "}
    assert prof["http"].put(route, json=corps).status_code == 200
    (travail,) = eleve["http"].get("/affectations").json()
    assert travail["consigne"] == "Détaille les calculs."
    passee = {"date_echeance": (maintenant() - timedelta(days=1)).isoformat()}
    assert prof["http"].put(route, json=passee).status_code == 422
    inconnue = f"/groupes/{classe['id_groupe']}/affectations/{uuid4()}"
    assert prof["http"].put(inconnue, json={}).status_code == 404
    intrus = enseignant_actif(nouveau_client)["http"]
    assert intrus.put(route, json={}).status_code == 403


def test_suivi_individuel_limite_a_sa_classe(nouveau_client, prof, classe, eleve):
    collegue = enseignant_actif(nouveau_client)
    autre_classe = creer_groupe(collegue["http"], "Club")
    ajouter(collegue["http"], autre_classe, eleve)
    chez_collegue = {**QUIZ, "titre": "Quiz du collègue"}
    for compte, groupe, donnees in ((prof, classe, QUIZ), (collegue, autre_classe, chez_collegue)):
        ident = creer_contenu(compte, donnees, Q_QCM, Q_NUM)
        assert donner(compte, groupe, ident).status_code == 201
        passer(eleve["http"], ident, {"choix": [2]}, {"valeur": "1"})

    route = f"/enseignant/classes/{classe['id_groupe']}/eleves/{eleve['id_utilisateur']}"
    suivi = prof["http"].get(route).json()
    assert [t["titre"] for t in suivi["travaux"]] == [QUIZ["titre"]]
    assert [r["titre"] for r in suivi["resultats"]] == [QUIZ["titre"]]
    assert "conseils" not in suivi
    assert collegue["http"].get(route).status_code == 403
    inconnu = apprenant_actif(nouveau_client)["id_utilisateur"]
    hors_classe = f"/enseignant/classes/{classe['id_groupe']}/eleves/{inconnu}"
    assert prof["http"].get(hors_classe).status_code == 404
    eleve["http"].post("/consentements/rgpd/retrait")
    assert prof["http"].get(route).status_code == 403


def test_difficultes_communes_et_evolution_de_la_classe(prof, classe, eleve):
    ident = creer_contenu(prof, QUIZ, Q_QCM, Q_NUM)
    donner(prof, classe, ident)
    passer(eleve["http"], ident, {"choix": [2]}, {"valeur": "1"})  # 33 %
    suivi = prof["http"].get(f"/groupes/{classe['id_groupe']}/suivi").json()
    assert suivi["a_renforcer"] == ["C3_FRACTIONS"]
    assert [(s["quiz"], s["pourcentage"]) for s in suivi["evolution"]] == [(1, 33)]
