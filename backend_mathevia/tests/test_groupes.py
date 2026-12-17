"""T-S11-09 — groupes, droits de l'enseignant, mineur sans accord (C23), affectations, suivi.

Quiz A (notions C3_FRACTIONS et C3_DECIMAUX) : QCM 1 point + numérique 2 points (max 3).
Quiz B (notion C3_FRACTIONS seule) : QCM 1 point (max 1).
Les pourcentages attendus sont calculés à la main (commentaires).
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Ressource
from app.services.authentification import maintenant
from scripts.ressources_depart import charger
from tests.test_conception import devenir_concepteur
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_parcours_consentements import decider, eleve_de_13_ans
from tests.test_profils import creer_compte
from tests.test_quiz import Q_NUM, Q_QCM, QUIZ, publier, repondre

PROFIL_ENSEIGNANT = {
    "statut_enseignant": "COLLEGE",
    "niveaux_enseignes": ["6E"],
    "etablissement_nom": "Collège fictif",
    "type_etablissement": "COLLEGE",
}
EXERCICE = "Calculer l'hypoténuse avec le théorème de Pythagore"


@pytest.fixture()
def admin(nouveau_client, moteur):
    return creer_admin(nouveau_client, moteur)


@pytest.fixture()
def concepteur(nouveau_client, admin):
    return devenir_concepteur(nouveau_client, admin)["http"]


def enseignant_actif(nouveau_client) -> dict:
    compte = creer_compte(nouveau_client, "ENSEIGNANT_FORMATEUR")
    assert compte["http"].put("/profil/enseignant", json=PROFIL_ENSEIGNANT).status_code == 200
    return compte


@pytest.fixture()
def enseignant(nouveau_client):
    return enseignant_actif(nouveau_client)["http"]


def creer_groupe(http, nom: str = "6e B", **champs) -> dict:
    reponse = http.post("/groupes", json={"nom": nom, **champs})
    assert reponse.status_code == 201, reponse.text
    return reponse.json()


def inviter(http, groupe: dict, *emails: str):
    return http.post(f"/groupes/{groupe['id_groupe']}/invitations", json={"emails": emails})


def ajouter(http, groupe: dict, eleve: dict):
    """Invitation de l'enseignant puis acceptation de l'élève ; rend la dernière réponse."""
    envoi = inviter(http, groupe, eleve["email"])
    if envoi.status_code != 200:
        return envoi
    recues = eleve["http"].get("/invitations")
    if recues.status_code != 200:
        return recues
    (invitation,) = [i for i in recues.json() if i["classe"] == groupe["nom"]]
    return eleve["http"].post(f"/invitations/{invitation['id_invitation']}/acceptation")


def passer(http, ident: str, *reponses: dict) -> None:
    etat = http.post(f"/quiz/{ident}/tentatives").json()
    for reponse in reponses:
        etat = repondre(http, etat, **reponse)
    assert etat["statut"] == "TERMINEE"


def exercice_publie(moteur) -> str:
    with Session(moteur) as session:
        charger(session)
        session.commit()
        return str(
            session.scalar(select(Ressource.id_ressource).where(Ressource.titre == EXERCICE))
        )


# ---- droits (T-S11-05)


def test_groupes_reserves_a_l_enseignant_actif(nouveau_client, enseignant):
    groupe = creer_groupe(enseignant, niveau="6E")
    assert groupe["niveau"] == "6E" and groupe["apprenants"] == []
    apprenant = apprenant_actif(nouveau_client)["http"]
    assert apprenant.post("/groupes", json={"nom": "x"}).status_code == 403
    assert apprenant.get(f"/groupes/{groupe['id_groupe']}").status_code == 403
    sans_profil = creer_compte(nouveau_client, "ENSEIGNANT_FORMATEUR")["http"]
    assert sans_profil.get("/groupes").status_code == 403  # compte non activé
    assert nouveau_client().get("/groupes").status_code == 401
    assert enseignant.post("/groupes", json={"nom": "  6e B "}).status_code == 409  # même nom
    assert enseignant.post("/groupes", json={"nom": "   "}).status_code == 422


def test_ses_groupes_seulement(nouveau_client, enseignant):
    groupe = creer_groupe(enseignant)
    autre = enseignant_actif(nouveau_client)["http"]
    route = f"/groupes/{groupe['id_groupe']}"
    assert autre.get(route).status_code == 403
    assert autre.get(f"{route}/suivi").status_code == 403
    assert ajouter(autre, groupe, apprenant_actif(nouveau_client)).status_code == 403
    assert autre.delete(route).status_code == 403
    assert [g["nom"] for g in autre.get("/groupes").json()] == []
    assert [g["id_groupe"] for g in enseignant.get("/groupes").json()] == [groupe["id_groupe"]]


def test_ajout_et_retrait_d_apprenants(nouveau_client, boite_courriel, enseignant):
    groupe = creer_groupe(enseignant)
    eleve = apprenant_actif(nouveau_client)
    assert ajouter(enseignant, groupe, eleve).status_code == 204
    membres = enseignant.get(f"/groupes/{groupe['id_groupe']}").json()["apprenants"]
    assert [m["id_apprenant"] for m in membres] == [eleve["id_utilisateur"]]
    assert "email" not in membres[0]  # données minimales

    route = f"/groupes/{groupe['id_groupe']}/apprenants/{eleve['id_utilisateur']}"
    assert enseignant.delete(route).status_code == 204
    assert enseignant.delete(route).status_code == 404
    assert enseignant.get(f"/groupes/{groupe['id_groupe']}").json()["nombre_apprenants"] == 0


def test_mineur_sans_accord_parental_refuse(nouveau_client, boite_courriel, enseignant):
    groupe = creer_groupe(enseignant)
    compte, jeton, _ = eleve_de_13_ans(nouveau_client, boite_courriel)
    assert ajouter(enseignant, groupe, compte).status_code == 403  # compte pas encore actif
    assert enseignant.get(f"/groupes/{groupe['id_groupe']}").json()["apprenants"] == []

    assert decider(nouveau_client(), jeton).status_code == 204  # le parent confirme
    (invitation,) = compte["http"].get("/invitations").json()  # elle attendait
    route = f"/invitations/{invitation['id_invitation']}/acceptation"
    assert compte["http"].post(route).status_code == 204


def test_mineur_dont_le_parent_refuse_reste_exclu(nouveau_client, boite_courriel, enseignant):
    groupe = creer_groupe(enseignant)
    compte, jeton, _ = eleve_de_13_ans(nouveau_client, boite_courriel)
    assert decider(nouveau_client(), jeton, "REFUSE").status_code == 204
    assert ajouter(enseignant, groupe, compte).status_code == 403


# ---- affectations (T-S11-06)


def test_affectation_sans_destinataire_non_assignee(nouveau_client, admin, concepteur, enseignant):
    quiz = publier(nouveau_client, admin, concepteur, Q_QCM)
    groupe = creer_groupe(enseignant)
    route = f"/groupes/{groupe['id_groupe']}/affectations"
    vide = enseignant.post(route, json={"id_ressource": quiz})
    assert vide.status_code == 409
    assert enseignant.get(f"/groupes/{groupe['id_groupe']}").json()["affectations"] == []


def test_affectation_quiz_et_exercice(nouveau_client, admin, concepteur, enseignant, moteur):
    quiz = publier(nouveau_client, admin, concepteur, Q_QCM)
    exercice = exercice_publie(moteur)
    groupe = creer_groupe(enseignant)
    eleve = apprenant_actif(nouveau_client)
    ajouter(enseignant, groupe, eleve)
    route = f"/groupes/{groupe['id_groupe']}/affectations"

    echeance = (maintenant() + timedelta(days=7)).isoformat()
    cree = enseignant.post(
        route, json={"id_ressource": quiz, "date_echeance": echeance, "consigne": "Avant lundi."}
    )
    assert cree.status_code == 201, cree.text
    sans_echeance = enseignant.post(route, json={"id_ressource": exercice})  # facultative
    assert sans_echeance.status_code == 201
    affectations = {a["type_ressource"]: a for a in sans_echeance.json()["affectations"]}
    assert affectations["QUIZ"]["faits"] == 0 and affectations["QUIZ"]["destinataires"] == 1
    assert affectations["EXERCICE"]["faits"] == 0  # copies rendues (0019)
    assert affectations["EXERCICE"]["date_echeance"] is None

    assert enseignant.post(route, json={"id_ressource": quiz}).status_code == 409  # déjà
    passee = (maintenant() - timedelta(days=1)).isoformat()
    hier = {"id_ressource": exercice, "date_echeance": passee}
    assert enseignant.post(route, json=hier).status_code == 422
    sans_fuseau = {"id_ressource": exercice, "date_echeance": "2099-01-01T12:00:00"}
    assert enseignant.post(route, json=sans_fuseau).status_code == 422  # et non 500

    # Côté apprenant : le travail donné et son état.
    mes = {a["type_ressource"]: a for a in eleve["http"].get("/affectations").json()}
    assert mes["QUIZ"]["statut"] == "A_FAIRE" and mes["QUIZ"]["groupe"] == "6e B"
    assert mes["QUIZ"]["consigne"] == "Avant lundi." and mes["EXERCICE"]["statut"] == "A_FAIRE"
    passer(eleve["http"], quiz, {"choix": [1]})  # fait, même faux
    mes = {a["type_ressource"]: a for a in eleve["http"].get("/affectations").json()}
    assert mes["QUIZ"]["statut"] == "FAIT"
    detail = enseignant.get(f"/groupes/{groupe['id_groupe']}").json()
    assert {a["type_ressource"]: a["faits"] for a in detail["affectations"]}["QUIZ"] == 1

    id_affectation = affectations["QUIZ"]["id_affectation"]
    assert enseignant.delete(f"{route}/{id_affectation}").status_code == 204
    assert len(eleve["http"].get("/affectations").json()) == 1


def test_affectation_refusee_hors_quiz_exercice_ou_non_publiee(
    nouveau_client, admin, concepteur, enseignant, moteur
):
    exercice_publie(moteur)
    groupe = creer_groupe(enseignant)
    ajouter(enseignant, groupe, apprenant_actif(nouveau_client))
    route = f"/groupes/{groupe['id_groupe']}/affectations"
    with moteur.connect() as connexion:
        fiche = connexion.scalar(
            text(
                "SELECT id_ressource FROM ressource WHERE type_ressource = 'FICHE_METHODE' "
                "AND statut = 'PUBLIE' LIMIT 1"
            )
        )
    assert enseignant.post(route, json={"id_ressource": str(fiche)}).status_code == 422
    brouillon = concepteur.post("/conception/quiz", json={**QUIZ, "titre": "Brouillon"})
    brouillon = brouillon.json()["id_ressource"]
    assert enseignant.post(route, json={"id_ressource": brouillon}).status_code == 404


def test_affectation_en_retard(nouveau_client, admin, concepteur, enseignant, moteur):
    quiz = publier(nouveau_client, admin, concepteur, Q_QCM)
    groupe = creer_groupe(enseignant)
    eleve = apprenant_actif(nouveau_client)
    ajouter(enseignant, groupe, eleve)
    echeance = (maintenant() + timedelta(days=1)).isoformat()
    enseignant.post(
        f"/groupes/{groupe['id_groupe']}/affectations",
        json={"id_ressource": quiz, "date_echeance": echeance},
    )
    with moteur.begin() as connexion:  # trois jours plus tard
        connexion.execute(
            text(
                "UPDATE affectation SET date_affectation = date_affectation - interval '3 days',"
                " date_echeance = date_echeance - interval '3 days' WHERE id_groupe = :g"
            ),
            {"g": groupe["id_groupe"]},
        )
    assert eleve["http"].get("/affectations").json()[0]["statut"] == "EN_RETARD"
    suivi = enseignant.get(f"/groupes/{groupe['id_groupe']}/suivi").json()
    assert suivi["apprenants"][0]["affectations"][0]["statut"] == "EN_RETARD"


# ---- progression et suivi (T-S11-04, T-S11-07)


def test_progression_et_suivi_calcules_a_la_main(nouveau_client, admin, concepteur, enseignant):
    quiz_a = publier(nouveau_client, admin, concepteur, Q_QCM, Q_NUM)
    quiz_b = publier(nouveau_client, admin, concepteur, Q_QCM, notions=["C3_FRACTIONS"])
    groupe = creer_groupe(enseignant)
    un, deux = apprenant_actif(nouveau_client), apprenant_actif(nouveau_client)
    ajouter(enseignant, groupe, un)
    ajouter(enseignant, groupe, deux)
    assert un["http"].get("/progression").json() == []  # aucun quiz terminé

    passer(un["http"], quiz_a, {"choix": [1]}, {"valeur": "0,25"})  # 2/3, remplacée ensuite
    passer(un["http"], quiz_a, {"choix": [2]}, {"valeur": "0,25"})  # 3/3 : la dernière compte
    passer(un["http"], quiz_b, {"choix": [3]})  # 0/1
    passer(deux["http"], quiz_a, {"choix": [2]}, {"valeur": "1"})  # 1/3
    en_cours = deux["http"].post(f"/quiz/{quiz_b}/tentatives").json()  # non terminée : ignorée
    assert en_cours["statut"] == "EN_COURS"

    # Apprenant 1 : fractions (3 + 0) / (3 + 1) = 75 % ; décimaux 3 / 3 = 100 %.
    progression = {n["code"]: n for n in un["http"].get("/progression").json()}
    assert progression["C3_FRACTIONS"]["pourcentage"] == 75
    assert progression["C3_FRACTIONS"]["quiz"] == 2
    assert progression["C3_DECIMAUX"]["pourcentage"] == 100
    assert set(progression["C3_FRACTIONS"]) >= {"notion", "pourcentage"}  # forme du frontend

    suivi = enseignant.get(f"/groupes/{groupe['id_groupe']}/suivi").json()
    par_id = {a["id_apprenant"]: a for a in suivi["apprenants"]}
    premier = par_id[un["id_utilisateur"]]
    assert premier["quiz_termines"] == 2 and premier["pourcentage"] == 75  # (3 + 0) / (3 + 1)
    assert {n["code"]: n["pourcentage"] for n in premier["notions"]} == {
        "C3_FRACTIONS": 75,
        "C3_DECIMAUX": 100,
    }
    second = par_id[deux["id_utilisateur"]]
    assert second["quiz_termines"] == 1 and second["pourcentage"] == 33  # 1/3 = 33,3
    # Même progression des deux côtés (C22).
    vue_apprenant = {n["code"]: n["pourcentage"] for n in deux["http"].get("/progression").json()}
    assert vue_apprenant == {n["code"]: n["pourcentage"] for n in second["notions"]}

    # Groupe : fractions (3 + 0 + 1) / (3 + 1 + 3) = 4/7 = 57 % ; décimaux (3 + 1) / 6 = 67 %.
    notions = {n["code"]: n for n in suivi["notions"]}
    assert notions["C3_FRACTIONS"]["pourcentage"] == 57
    assert notions["C3_FRACTIONS"]["apprenants"] == 2
    assert notions["C3_DECIMAUX"]["pourcentage"] == 67


def test_donnees_masquees_apres_retrait_du_consentement(
    nouveau_client, admin, concepteur, enseignant, boite_courriel
):
    quiz = publier(nouveau_client, admin, concepteur, Q_QCM)
    groupe = creer_groupe(enseignant)
    eleve = apprenant_actif(nouveau_client)
    ajouter(enseignant, groupe, eleve)
    passer(eleve["http"], quiz, {"choix": [2]})
    route = f"/groupes/{groupe['id_groupe']}/suivi"
    assert enseignant.get(route).json()["apprenants"][0]["pourcentage"] == 100

    assert eleve["http"].post("/consentements/rgpd/retrait").status_code == 204
    ligne = enseignant.get(route).json()["apprenants"][0]
    assert ligne["donnees_visibles"] is False and ligne["pourcentage"] is None
    assert ligne["notions"] == [] and enseignant.get(route).json()["notions"] == []


def test_effacement_rgpd_retire_l_apprenant_et_ses_resultats(
    nouveau_client, admin, concepteur, enseignant, boite_courriel, moteur
):
    quiz = publier(nouveau_client, admin, concepteur, Q_QCM)
    groupe = creer_groupe(enseignant)
    eleve, autre = apprenant_actif(nouveau_client), apprenant_actif(nouveau_client)
    ajouter(enseignant, groupe, eleve)
    ajouter(enseignant, groupe, autre)
    passer(eleve["http"], quiz, {"choix": [2]})  # 1/1
    passer(autre["http"], quiz, {"choix": [1]})  # 0/1
    route = f"/groupes/{groupe['id_groupe']}/suivi"
    assert enseignant.get(route).json()["notions"][0]["pourcentage"] == 50

    export = eleve["http"].post("/droits-rgpd/acces").json()
    assert len(export["tentatives_quiz"]) == 1 and len(export["appartenances_groupe"]) == 1
    demande = eleve["http"].post("/droits-rgpd", json={"type_droit": "EFFACEMENT"}).json()
    assert (
        admin["http"]
        .post(f"/admin/droits-rgpd/{demande['id_demande_droit_rgpd']}/traiter")
        .status_code
        == 200
    )

    suivi = enseignant.get(route).json()
    assert [a["id_apprenant"] for a in suivi["apprenants"]] == [autre["id_utilisateur"]]
    assert suivi["notions"][0]["pourcentage"] == 0  # seul reste 0/1
    with moteur.connect() as connexion:
        restantes = connexion.scalar(
            text("SELECT count(*) FROM tentative_quiz WHERE id_apprenant = :u"),
            {"u": eleve["id_utilisateur"]},
        )
    assert restantes == 0


def test_effacement_d_un_enseignant_supprime_ses_groupes(
    nouveau_client, admin, boite_courriel, moteur
):
    compte = enseignant_actif(nouveau_client)
    groupe = creer_groupe(compte["http"])
    ajouter(compte["http"], groupe, apprenant_actif(nouveau_client))
    demande = compte["http"].post("/droits-rgpd", json={"type_droit": "EFFACEMENT"}).json()
    admin["http"].post(f"/admin/droits-rgpd/{demande['id_demande_droit_rgpd']}/traiter")
    with moteur.connect() as connexion:
        assert (
            connexion.scalar(
                text("SELECT count(*) FROM groupe WHERE id_groupe = :g"), {"g": groupe["id_groupe"]}
            )
            == 0
        )
        assert (
            connexion.scalar(
                text("SELECT count(*) FROM appartenance_groupe WHERE id_groupe = :g"),
                {"g": groupe["id_groupe"]},
            )
            == 0
        )


def test_suppression_du_groupe(nouveau_client, admin, concepteur, enseignant):
    quiz = publier(nouveau_client, admin, concepteur, Q_QCM)
    groupe = creer_groupe(enseignant)
    eleve = apprenant_actif(nouveau_client)
    ajouter(enseignant, groupe, eleve)
    enseignant.post(f"/groupes/{groupe['id_groupe']}/affectations", json={"id_ressource": quiz})
    assert enseignant.delete(f"/groupes/{groupe['id_groupe']}").status_code == 204
    assert enseignant.get(f"/groupes/{groupe['id_groupe']}").status_code == 404
    assert eleve["http"].get("/affectations").json() == []
