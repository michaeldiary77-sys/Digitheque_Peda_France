"""T-S16-04 — test système de bout en bout : un parcours complet à travers F1 à F6.

Un visiteur découvre le catalogue ; un apprenant majeur s'inscrit, active son compte et
rejoint le groupe d'un enseignant ; il fait le quiz donné ; il s'abonne et paie, ouvre une
ressource « abonnés » et télécharge sa facture ; il exporte ses données puis demande
l'effacement, que l'administrateur traite. Chaque étape vérifie aussi le journal d'audit.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import Ressource
from app.services.prestataire import SimulateurHorsLigne
from scripts.ressources_depart import charger as charger_ressources
from tests.test_abonnements import creer_offre, publier_cgv, souscrire
from tests.test_conception import devenir_concepteur
from tests.test_droits_administration import creer_admin
from tests.test_groupes import ajouter, creer_groupe, enseignant_actif, passer
from tests.test_inscription import MOT_DE_PASSE
from tests.test_profils import creer_compte, profil_apprenant
from tests.test_quiz import Q_QCM, publier

LIVRE = "Fonctions exponentielle et logarithme"


@pytest.fixture()
def environnement(monkeypatch):
    """Abonnements ouverts et simulateur de paiement (conditionnel, S13 à S15)."""
    from app.main import app
    from app.routers.paiements import prestataire_paiement

    ouverts = replace(parametres, abonnements_ouverts=True)
    monkeypatch.setattr("app.services.abonnements.parametres", ouverts)
    monkeypatch.setattr("app.routers.abonnements.parametres", ouverts)
    simulateur = SimulateurHorsLigne()
    app.dependency_overrides[prestataire_paiement] = lambda: simulateur
    yield simulateur
    app.dependency_overrides.pop(prestataire_paiement, None)


def actions(admin, type_evenement: str) -> set[str]:
    reponse = admin["http"].get("/admin/journal", params={"type_evenement": type_evenement})
    return {e["action"] for e in reponse.json()["evenements"]}


def test_parcours_complet(nouveau_client, moteur, environnement):
    admin = creer_admin(nouveau_client, moteur)
    with Session(moteur) as session:
        charger_ressources(session)
        session.commit()
        livre = str(session.scalar(select(Ressource.id_ressource).where(Ressource.titre == LIVRE)))

    # F3 — un visiteur ne voit que le public, et les offres.
    visiteur = nouveau_client()
    catalogue = visiteur.get("/ressources", params={"limite": 100}).json()
    assert catalogue["total"] >= 1
    assert {r["acces"] for r in catalogue["ressources"]} == {"PUBLIC"}
    assert visiteur.get(f"/ressources/{livre}").status_code == 401
    assert visiteur.get("/offres").status_code == 200

    # F1 — inscription, connexion, profil : le compte devient actif.
    eleve = creer_compte(nouveau_client)
    assert eleve["http"].get("/profil").json()["statut_compte"] == "EN_ATTENTE_ACTIVATION"
    assert eleve["http"].put("/profil/apprenant", json=profil_apprenant(20)).status_code == 200
    assert eleve["http"].get("/profil").json()["statut_compte"] == "ACTIF"

    # F5 — l'enseignant l'ajoute à son groupe et lui donne un quiz (F4).
    concepteur = devenir_concepteur(nouveau_client, admin)["http"]
    quiz = publier(nouveau_client, admin, concepteur, Q_QCM)
    enseignant = enseignant_actif(nouveau_client)["http"]
    groupe = creer_groupe(enseignant, "Terminale A")
    assert ajouter(enseignant, groupe, eleve["email"]).status_code == 201
    route = f"/groupes/{groupe['id_groupe']}/affectations"
    assert enseignant.post(route, json={"id_ressource": quiz}).status_code == 201
    (travail,) = eleve["http"].get("/affectations").json()
    assert travail["statut"] == "A_FAIRE"
    passer(eleve["http"], quiz, {"choix": [2]})
    (travail,) = eleve["http"].get("/affectations").json()
    assert travail["statut"] == "FAIT"
    suivi = enseignant.get(f"/groupes/{groupe['id_groupe']}/suivi")
    assert suivi.status_code == 200 and len(suivi.json()["apprenants"]) == 1

    # F6 — abonnement, paiement, accès « abonnés », facture.
    assert eleve["http"].get(f"/ressources/{livre}").headers["x-code-acces"] == "ABONNEMENT_REQUIS"
    offre = creer_offre(admin)
    version = publier_cgv(admin)
    abonnement = souscrire(eleve["http"], offre, version)
    assert abonnement.status_code == 201
    id_abonnement = abonnement.json()["id_abonnement"]
    carte = eleve["http"].post("/moyens-paiement", json={"jeton": "sim_ok_4242"}).json()
    paiement = eleve["http"].post(
        f"/souscriptions/{id_abonnement}/paiement",
        json={"id_moyen_paiement": carte["id_moyen_paiement"]},
    )
    assert paiement.status_code == 201 and paiement.json()["statut"] == "REUSSI"
    assert eleve["http"].get(f"/ressources/{livre}").status_code == 200
    (facture,) = eleve["http"].get("/factures").json()
    pdf = eleve["http"].get(f"/factures/{facture['id_facture']}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    tableau = admin["http"].get("/admin/tableau-de-bord").json()
    assert tableau["encaisse_total_centimes"] >= 799

    # F2 — export RGPD complet, puis effacement traité par l'administrateur.
    export = eleve["http"].post("/droits-rgpd/acces").json()
    for rubrique in ("compte", "profil", "tentatives_quiz", "abonnements", "factures"):
        assert export[rubrique], rubrique
    demande = eleve["http"].post("/droits-rgpd", json={"type_droit": "EFFACEMENT"}).json()
    traitee = admin["http"].post(f"/admin/droits-rgpd/{demande['id_demande_droit_rgpd']}/traiter")
    assert traitee.status_code == 200
    reconnexion = nouveau_client().post(
        "/auth/connexion", json={"email": eleve["email"], "mot_de_passe": MOT_DE_PASSE}
    )
    assert reconnexion.status_code == 401  # adresse et mot de passe effacés
    with moteur.connect() as connexion:
        compte = connexion.execute(
            text("SELECT nom, email, statut_compte FROM utilisateur WHERE id_utilisateur = :u"),
            {"u": eleve["id_utilisateur"]},
        ).one()
        factures = connexion.scalar(
            text("SELECT count(*) FROM facture WHERE id_abonnement = :a"), {"a": id_abonnement}
        )
        places = connexion.scalar(
            text("SELECT count(*) FROM place WHERE id_utilisateur = :u"),
            {"u": eleve["id_utilisateur"]},
        )
    assert eleve["email"] not in compte.email and compte.statut_compte == "SUSPENDU"
    assert factures == 1  # conservée (obligation comptable)
    assert places == 0  # place libérée

    # Journal d'audit : chaque domaine a laissé sa trace.
    assert "SOUSCRIPTION_EN_ATTENTE_PAIEMENT" in actions(admin, "SOUSCRIPTION")
    assert "PAIEMENT_REUSSI" in actions(admin, "PAIEMENT")
    assert actions(admin, "DROIT_RGPD")
