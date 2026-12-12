"""T-S12-09 — accès du parent, du tuteur et de l'enseignant : aucun lien sans vérification.

Quiz (notions C3_FRACTIONS et C3_DECIMAUX) : QCM 1 point + numérique 2 points (max 3).
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from tests.test_conception import devenir_concepteur
from tests.test_connexion import connecter
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_groupes import ajouter, creer_groupe, enseignant_actif, passer
from tests.test_inscription import inscription, nouvel_email
from tests.test_parcours_consentements import decider, eleve_de_13_ans
from tests.test_profils import creer_compte, profil_parent
from tests.test_quiz import Q_NUM, Q_QCM, publier

PROFIL_TUTEUR = {
    "type_accompagnement": "ASSOCIATION",
    "niveaux_accompagnes": ["4E"],
    "attestation_legitimite": True,
}


@pytest.fixture()
def admin(nouveau_client, moteur):
    return creer_admin(nouveau_client, moteur)


@pytest.fixture()
def concepteur(nouveau_client, admin):
    return devenir_concepteur(nouveau_client, admin)["http"]


def compte_avec_adresse(nouveau_client, email: str, role: str) -> dict:
    http = nouveau_client()
    reponse = http.post("/auth/inscription", json=inscription(email, role=role))
    assert reponse.status_code == 201
    assert connecter(http, email).status_code == 200
    return {**reponse.json(), "http": http, "email": email}


def parent_de(nouveau_client, *enfants: dict, email: str | None = None) -> dict:
    parent = compte_avec_adresse(nouveau_client, email or nouvel_email("parent"), "PARENT")
    reponse = parent["http"].put(
        "/profil/parent", json=profil_parent(*(e["email"] for e in enfants))
    )
    assert reponse.status_code == 200, reponse.text
    return parent


def tuteur_de(nouveau_client, *apprenants: dict) -> dict:
    tuteur = creer_compte(nouveau_client, "TUTEUR")
    reponse = tuteur["http"].put(
        "/profil/tuteur", json={**PROFIL_TUTEUR, "apprenants": [a["email"] for a in apprenants]}
    )
    assert reponse.status_code == 200, reponse.text
    return tuteur


def enfants(parent: dict) -> dict:
    return {e["id_enfant"]: e for e in parent["http"].get("/parent/enfants").json()}


# ---- parent (T-S12-05, T-S12-06)


def test_lien_declare_sans_verification_aucun_acces(nouveau_client):
    eleve = apprenant_actif(nouveau_client)  # 16 ans
    parent = parent_de(nouveau_client, eleve)
    lien = enfants(parent)[eleve["id_utilisateur"]]
    assert lien["statut"] == "EN_ATTENTE" and lien["moyen_verification"] is None
    route = f"/parent/enfants/{eleve['id_utilisateur']}/progression"
    assert parent["http"].get(route).status_code == 403

    # L'enfant de 15 ans ou plus confirme lui-même.
    demandes = eleve["http"].get("/liens").json()["parents"]
    assert [d["statut"] for d in demandes] == ["EN_ATTENTE"]
    confirme = eleve["http"].post(f"/liens/parents/{demandes[0]['id']}/confirmation")
    assert confirme.status_code == 204
    assert eleve["http"].post(f"/liens/parents/{demandes[0]['id']}/confirmation").status_code == 409
    lien = enfants(parent)[eleve["id_utilisateur"]]
    assert lien["statut"] == "VERIFIE" and lien["moyen_verification"] == "CONFIRMATION_APPRENANT"
    assert parent["http"].get(route).status_code == 200


def test_enfant_refuse_le_lien(nouveau_client, moteur):
    eleve = apprenant_actif(nouveau_client)
    parent = parent_de(nouveau_client, eleve)
    demande = eleve["http"].get("/liens").json()["parents"][0]
    assert eleve["http"].post(f"/liens/parents/{demande['id']}/refus").status_code == 204
    assert enfants(parent) == {}
    autre = apprenant_actif(nouveau_client)["http"]
    assert autre.post(f"/liens/parents/{demande['id']}/refus").status_code == 404
    with moteur.connect() as connexion:
        actions = connexion.scalars(
            text("SELECT action FROM evenement_audit WHERE id_utilisateur = :u"),
            {"u": eleve["id_utilisateur"]},
        ).all()
    assert "LIEN_PARENT_REFUSE" in actions


def test_moins_de_15_ans_verifie_par_l_accord_parental(nouveau_client, boite_courriel):
    email_parent = nouvel_email("parent")
    compte, jeton, _ = eleve_de_13_ans(nouveau_client, boite_courriel, email_parent)
    parent = parent_de(nouveau_client, compte, email=email_parent)
    assert enfants(parent)[compte["id_utilisateur"]]["statut"] == "EN_ATTENTE"
    route = f"/parent/enfants/{compte['id_utilisateur']}/progression"
    assert parent["http"].get(route).status_code == 403

    assert decider(nouveau_client(), jeton).status_code == 204  # accord depuis cette adresse
    lien = enfants(parent)[compte["id_utilisateur"]]
    assert lien["statut"] == "VERIFIE" and lien["moyen_verification"] == "ACCORD_PARENTAL"
    progression = parent["http"].get(route).json()
    assert progression["quiz_termines"] == 0 and progression["notions"] == []

    # Un autre adulte ne peut pas se faire confirmer par l'enfant de 13 ans.
    intrus = parent_de(nouveau_client, compte)
    demande = next(
        d for d in compte["http"].get("/liens").json()["parents"] if d["statut"] == "EN_ATTENTE"
    )
    assert compte["http"].post(f"/liens/parents/{demande['id']}/confirmation").status_code == 403
    assert intrus["http"].get(route).status_code == 403


def test_progression_de_l_enfant_identique(nouveau_client, admin, concepteur):
    quiz = publier(nouveau_client, admin, concepteur, Q_QCM, Q_NUM)
    eleve = apprenant_actif(nouveau_client)
    parent = parent_de(nouveau_client, eleve)
    lien = eleve["http"].get("/liens").json()["parents"][0]
    eleve["http"].post(f"/liens/parents/{lien['id']}/confirmation")
    passer(eleve["http"], quiz, {"choix": [2]}, {"valeur": "1"})  # 1/3 = 33 %
    vue = parent["http"].get(f"/parent/enfants/{eleve['id_utilisateur']}/progression").json()
    assert vue["quiz_termines"] == 1 and vue["pourcentage"] == 33
    assert {n["code"]: n["pourcentage"] for n in vue["notions"]} == {
        n["code"]: n["pourcentage"] for n in eleve["http"].get("/progression").json()
    }


def test_profil_parent_resoumis_garde_la_verification(nouveau_client):
    eleve, frere = apprenant_actif(nouveau_client), apprenant_actif(nouveau_client)
    parent = parent_de(nouveau_client, eleve)
    lien = eleve["http"].get("/liens").json()["parents"][0]
    eleve["http"].post(f"/liens/parents/{lien['id']}/confirmation")
    reponse = parent["http"].put(
        "/profil/parent", json=profil_parent(eleve["email"], frere["email"])
    )
    assert reponse.status_code == 200
    statuts = {k: v["statut"] for k, v in enfants(parent).items()}
    assert statuts == {eleve["id_utilisateur"]: "VERIFIE", frere["id_utilisateur"]: "EN_ATTENTE"}
    parent["http"].put("/profil/parent", json=profil_parent(frere["email"]))  # retire l'aîné
    assert set(enfants(parent)) == {frere["id_utilisateur"]}


def test_parent_declare_un_enfant(nouveau_client):
    eleve = apprenant_actif(nouveau_client)
    parent = parent_de(nouveau_client, apprenant_actif(nouveau_client))
    corps = {
        "email": eleve["email"],
        "lien_parente": "PERE",
        "attestation_autorite_parentale": True,
    }
    assert parent["http"].post("/parent/enfants", json=corps).status_code == 201
    assert parent["http"].post("/parent/enfants", json=corps).status_code == 409
    inconnu = {**corps, "email": "personne@exemple.invalid"}
    assert parent["http"].post("/parent/enfants", json=inconnu).status_code == 404
    sans = {**corps, "attestation_autorite_parentale": False}
    assert parent["http"].post("/parent/enfants", json=sans).status_code == 422
    assert eleve["http"].get("/parent/enfants").status_code == 403  # rôle


# ---- tuteur (T-S12-07)


def test_tuteur_accepte_par_l_apprenant_suivi_minimal(nouveau_client, admin, concepteur):
    quiz = publier(nouveau_client, admin, concepteur, Q_QCM, Q_NUM)
    eleve = apprenant_actif(nouveau_client)
    tuteur = tuteur_de(nouveau_client, eleve)
    passer(eleve["http"], quiz, {"choix": [2]}, {"valeur": "0,25"})  # 3/3
    suivi = f"/tuteur/apprenants/{eleve['id_utilisateur']}/suivi"
    assert tuteur["http"].get("/tuteur/apprenants").json()[0]["statut"] == "EN_ATTENTE"
    assert tuteur["http"].get(suivi).status_code == 403
    orientations = f"/tuteur/apprenants/{eleve['id_utilisateur']}/orientations"
    assert tuteur["http"].post(orientations, json={"message": "Bravo"}).status_code == 403

    demande = eleve["http"].get("/liens").json()["tuteurs"][0]
    assert eleve["http"].post(f"/liens/tuteurs/{demande['id']}/acceptation").status_code == 204
    vue = tuteur["http"].get(suivi).json()
    assert set(vue) == {"id_apprenant", "prenom", "notions"}  # strict nécessaire
    assert set(vue["notions"][0]) == {"code", "notion", "pourcentage"}
    assert {n["code"]: n["pourcentage"] for n in vue["notions"]} == {
        "C3_FRACTIONS": 100,
        "C3_DECIMAUX": 100,
    }

    # Orientation vers une ressource publiée, lue par l'apprenant.
    cree = tuteur["http"].post(
        orientations, json={"message": "  Revois les décimaux.  ", "id_ressource": quiz}
    )
    assert cree.status_code == 201 and cree.json()["message"] == "Revois les décimaux."
    inconnue = {"message": "x", "id_ressource": eleve["id_utilisateur"]}
    assert tuteur["http"].post(orientations, json=inconnue).status_code == 404
    assert tuteur["http"].post(orientations, json={"message": "   "}).status_code == 422
    recues = eleve["http"].get("/orientations").json()
    assert len(recues) == 1 and recues[0]["titre_ressource"] and recues[0]["date_lecture"] is None
    lue = eleve["http"].post(f"/orientations/{recues[0]['id_orientation']}/lecture").json()
    assert lue["date_lecture"] is not None
    autre = apprenant_actif(nouveau_client)["http"]
    assert autre.post(f"/orientations/{recues[0]['id_orientation']}/lecture").status_code == 404
    assert len(tuteur["http"].get(orientations).json()) == 1


def test_tuteur_d_un_mineur_accepte_par_le_parent(nouveau_client, boite_courriel):
    email_parent = nouvel_email("parent")
    compte, jeton, _ = eleve_de_13_ans(nouveau_client, boite_courriel, email_parent)
    decider(nouveau_client(), jeton)
    tuteur = tuteur_de(nouveau_client, compte)
    demande = compte["http"].get("/liens").json()["tuteurs"][0]
    assert compte["http"].post(f"/liens/tuteurs/{demande['id']}/acceptation").status_code == 403

    intrus = parent_de(nouveau_client, compte)  # lien non vérifié
    assert intrus["http"].post(f"/parent/tuteurs/{demande['id']}/acceptation").status_code == 403
    parent = parent_de(nouveau_client, compte, email=email_parent)  # vérifié par l'accord
    tuteurs = parent["http"].get(f"/parent/enfants/{compte['id_utilisateur']}/tuteurs").json()
    assert [t["id_rattachement"] for t in tuteurs] == [demande["id"]]
    assert parent["http"].post(f"/parent/tuteurs/{demande['id']}/acceptation").status_code == 204
    suivi = tuteur["http"].get(f"/tuteur/apprenants/{compte['id_utilisateur']}/suivi")
    assert suivi.status_code == 200


def test_tuteur_refuse_et_consentement_retire(nouveau_client, boite_courriel):
    eleve, autre = apprenant_actif(nouveau_client), apprenant_actif(nouveau_client)
    tuteur = tuteur_de(nouveau_client, eleve, autre)
    for compte in (eleve, autre):
        demande = compte["http"].get("/liens").json()["tuteurs"][0]
        compte["http"].post(f"/liens/tuteurs/{demande['id']}/acceptation")
    demande = autre["http"].get("/liens").json()["tuteurs"][0]
    assert autre["http"].post(f"/liens/tuteurs/{demande['id']}/refus").status_code == 204
    assert (
        tuteur["http"].get(f"/tuteur/apprenants/{autre['id_utilisateur']}/suivi").status_code == 403
    )

    route = f"/tuteur/apprenants/{eleve['id_utilisateur']}/suivi"
    assert tuteur["http"].get(route).status_code == 200
    eleve["http"].post("/consentements/rgpd/retrait")
    assert tuteur["http"].get(route).status_code == 403  # données plus partagées


# ---- enseignant et rôles croisés


def test_acces_croises_interdits(nouveau_client):
    eleve = apprenant_actif(nouveau_client)
    parent = parent_de(nouveau_client, eleve)
    tuteur = tuteur_de(nouveau_client, eleve)
    enseignant = enseignant_actif(nouveau_client)["http"]
    uid = eleve["id_utilisateur"]
    assert enseignant.get(f"/parent/enfants/{uid}/progression").status_code == 403
    assert enseignant.get(f"/tuteur/apprenants/{uid}/suivi").status_code == 403
    assert parent["http"].get(f"/tuteur/apprenants/{uid}/suivi").status_code == 403
    assert tuteur["http"].get(f"/parent/enfants/{uid}/progression").status_code == 403
    assert parent["http"].get("/groupes").status_code == 403
    assert tuteur["http"].post("/parcours", json={"titre": "x"}).status_code == 403
    assert eleve["http"].get("/tuteur/apprenants").status_code == 403
    assert nouveau_client().get("/liens").status_code == 401
    # L'enseignant ne voit un apprenant que dans ses groupes.
    groupe = creer_groupe(enseignant)
    ajouter(enseignant, groupe, eleve["email"])
    autre = enseignant_actif(nouveau_client)["http"]
    assert autre.get(f"/groupes/{groupe['id_groupe']}/suivi").status_code == 403


def test_effacement_supprime_liens_et_orientations(nouveau_client, admin, boite_courriel, moteur):
    eleve = apprenant_actif(nouveau_client)
    tuteur = tuteur_de(nouveau_client, eleve)
    demande = eleve["http"].get("/liens").json()["tuteurs"][0]
    eleve["http"].post(f"/liens/tuteurs/{demande['id']}/acceptation")
    orientations = f"/tuteur/apprenants/{eleve['id_utilisateur']}/orientations"
    tuteur["http"].post(orientations, json={"message": "Continue."})
    export = eleve["http"].post("/droits-rgpd/acces").json()
    assert len(export["orientations"]) == 1
    id_demande = (
        eleve["http"]
        .post("/droits-rgpd", json={"type_droit": "EFFACEMENT"})
        .json()["id_demande_droit_rgpd"]
    )
    admin["http"].post(f"/admin/droits-rgpd/{id_demande}/traiter")
    with moteur.connect() as connexion:
        assert (
            connexion.scalar(
                text("SELECT count(*) FROM orientation WHERE id_apprenant = :u"),
                {"u": eleve["id_utilisateur"]},
            )
            == 0
        )
    assert tuteur["http"].get("/tuteur/apprenants").json() == []
