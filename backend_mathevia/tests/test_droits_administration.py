"""Sprint 5 — droits RGPD (S5-1, C4, H2), journal d'audit (S5-2, C35, H16) et gestion des
comptes (S5-3, C36, C70, C71).

Démonstration du sprint : modification de rôle visible au journal
(`test_changement_de_role_visible_au_journal`).
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.models import PerimetreAdministration
from scripts.creer_admin import creer_administrateur
from tests.test_connexion import connecter
from tests.test_inscription import nouvel_email
from tests.test_profils import creer_compte, profil_apprenant

MOT_DE_PASSE_ADMIN = "Administrateur!42"


def creer_admin(nouveau_client, moteur, perimetre=None) -> dict:
    email = nouvel_email("admin")
    with Session(moteur) as session:
        admin = creer_administrateur(
            session,
            email,
            "Admin",
            "Alice",
            MOT_DE_PASSE_ADMIN,
            perimetre or list(PerimetreAdministration),
        )
        session.commit()
        identifiant = str(admin.id_utilisateur)
    http = nouveau_client()
    assert connecter(http, email, MOT_DE_PASSE_ADMIN).status_code == 200
    return {"http": http, "email": email, "id_utilisateur": identifiant}


@pytest.fixture()
def admin(nouveau_client, moteur):
    return creer_admin(nouveau_client, moteur)


def apprenant_actif(nouveau_client) -> dict:
    compte = creer_compte(nouveau_client)
    assert compte["http"].put("/profil/apprenant", json=profil_apprenant(16)).status_code == 200
    return compte


def journal(http, **filtres) -> dict:
    reponse = http.get("/admin/journal", params=filtres)
    assert reponse.status_code == 200
    return reponse.json()


def valeur(moteur, requete: str, **valeurs):
    with moteur.connect() as connexion:
        return connexion.scalar(text(requete), valeurs)


# ---- droit d'accès (S5-1)


def test_export_complet_sans_secret(nouveau_client):
    compte = apprenant_actif(nouveau_client)
    reponse = compte["http"].post("/droits-rgpd/acces")
    assert reponse.status_code == 200
    export = reponse.json()
    assert export["compte"]["email"] == compte["email"]
    assert export["profil"]["niveau"] == "4E"
    assert [c["decision"] for c in export["consentements_rgpd"]] == [True]
    assert export["sessions"] and export["journal_audit"]
    brut = reponse.text
    assert "mot_de_passe_hash" not in brut and "jeton_hash" not in brut


def test_export_trace_comme_demande_traitee(nouveau_client):
    compte = creer_compte(nouveau_client)
    compte["http"].post("/droits-rgpd/acces")
    (demande,) = compte["http"].get("/droits-rgpd").json()
    assert demande["type_droit"] == "ACCES" and demande["statut"] == "TRAITEE"
    debut = datetime.fromisoformat(demande["date_demande"])
    assert datetime.fromisoformat(demande["echeance"]) - debut == timedelta(days=30)  # H2


def test_droits_accessibles_apres_retrait_du_consentement(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    http = compte["http"]
    http.post("/consentements/rgpd/retrait")
    connecter(http, compte["email"])
    assert http.post("/droits-rgpd/acces").status_code == 200
    reponse = http.post("/droits-rgpd", json={"type_droit": "EFFACEMENT"})
    assert reponse.status_code == 201


def test_droits_sans_connexion_401(client):
    assert client.post("/droits-rgpd/acces").status_code == 401
    assert client.get("/droits-rgpd").status_code == 401


# ---- demandes à traiter (S5-1)


def test_demande_d_effacement_enregistree_une_seule_fois(nouveau_client):
    compte = creer_compte(nouveau_client)
    premiere = compte["http"].post("/droits-rgpd", json={"type_droit": "EFFACEMENT"})
    assert premiere.status_code == 201
    assert premiere.json()["statut"] == "ENREGISTREE"
    doublon = compte["http"].post("/droits-rgpd", json={"type_droit": "EFFACEMENT"})
    assert doublon.status_code == 409


def test_le_droit_d_acces_ne_passe_pas_par_une_demande(nouveau_client):
    compte = creer_compte(nouveau_client)
    reponse = compte["http"].post("/droits-rgpd", json={"type_droit": "ACCES"})
    assert reponse.status_code == 422


def test_effacement_anonymise_le_compte(nouveau_client, boite_courriel, moteur, admin):
    compte = apprenant_actif(nouveau_client)
    id_demande = (
        compte["http"]
        .post("/droits-rgpd", json={"type_droit": "EFFACEMENT"})
        .json()["id_demande_droit_rgpd"]
    )
    en_attente = admin["http"].get("/admin/droits-rgpd").json()
    assert id_demande in [d["id_demande_droit_rgpd"] for d in en_attente]

    reponse = admin["http"].post(f"/admin/droits-rgpd/{id_demande}/traiter")
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "TRAITEE"
    assert boite_courriel.envoyes[-1].destinataire == compte["email"]  # prévenu avant

    uid = compte["id_utilisateur"]
    ligne = "SELECT {} FROM utilisateur WHERE id_utilisateur = :id"
    assert valeur(moteur, ligne.format("email"), id=uid) == f"{uid}@anonyme.invalid"
    assert valeur(moteur, ligne.format("nom || prenom"), id=uid) == "AnonymeAnonyme"
    assert valeur(moteur, ligne.format("statut_compte::text"), id=uid) == "SUSPENDU"
    assert (
        valeur(moteur, "SELECT count(*) FROM profil_apprenant WHERE id_utilisateur = :id", id=uid)
        == 0
    )
    assert valeur(moteur, "SELECT count(*) FROM session WHERE id_utilisateur = :id", id=uid) == 0
    # Les preuves restent (C4, H16).
    assert (
        valeur(moteur, "SELECT count(*) FROM consentement_rgpd WHERE id_utilisateur = :id", id=uid)
        == 1
    )
    assert (
        valeur(moteur, "SELECT count(*) FROM evenement_audit WHERE id_utilisateur = :id", id=uid)
        > 0
    )
    # L'ancienne adresse ne permet plus de se connecter.
    assert connecter(nouveau_client(), compte["email"]).status_code == 401
    # Une demande traitée ne se traite pas deux fois.
    assert admin["http"].post(f"/admin/droits-rgpd/{id_demande}/traiter").status_code == 409


def test_effacement_d_un_parent_efface_son_adresse_chez_l_enfant(
    nouveau_client, boite_courriel, moteur, admin
):
    parent = creer_compte(nouveau_client, "PARENT")
    eleve = creer_compte(nouveau_client)
    profil = profil_apprenant(13, email_parent=parent["email"])
    assert eleve["http"].put("/profil/apprenant", json=profil).status_code == 200
    id_demande = (
        parent["http"]
        .post("/droits-rgpd", json={"type_droit": "EFFACEMENT"})
        .json()["id_demande_droit_rgpd"]
    )
    admin["http"].post(f"/admin/droits-rgpd/{id_demande}/traiter")
    requete = "SELECT email_parent FROM consentement_parental WHERE id_utilisateur = :id"
    assert valeur(moteur, requete, id=eleve["id_utilisateur"]) == "parent@anonyme.invalid"


def test_rectification_close_sans_anonymiser(nouveau_client, boite_courriel, moteur, admin):
    compte = creer_compte(nouveau_client)
    id_demande = (
        compte["http"]
        .post("/droits-rgpd", json={"type_droit": "RECTIFICATION"})
        .json()["id_demande_droit_rgpd"]
    )
    traitee = admin["http"].post(f"/admin/droits-rgpd/{id_demande}/traiter").json()
    assert traitee["statut"] == "TRAITEE" and traitee["date_traitement"]
    assert traitee["en_retard"] is False
    assert connecter(nouveau_client(), compte["email"]).status_code == 200


# ---- autorisations (périmètres d'administration)


def test_administration_interdite_aux_autres_roles(nouveau_client):
    compte = apprenant_actif(nouveau_client)
    for route in ("/admin/journal", "/admin/comptes", "/admin/droits-rgpd"):
        assert compte["http"].get(route).status_code == 403


def test_administration_sans_connexion_401(client):
    assert client.get("/admin/journal").status_code == 401


def test_perimetre_d_administration_respecte(nouveau_client, moteur):
    auditeur = creer_admin(nouveau_client, moteur, [PerimetreAdministration.JOURNAL_AUDIT])
    assert auditeur["http"].get("/admin/journal").status_code == 200
    assert auditeur["http"].get("/admin/comptes").status_code == 403
    assert auditeur["http"].get("/admin/droits-rgpd").status_code == 403


# ---- journal d'audit (S5-2, H16)


def test_journal_filtre_et_pagine(nouveau_client, admin):
    compte = creer_compte(nouveau_client)
    page = journal(admin["http"], id_utilisateur=compte["id_utilisateur"], limite=1)
    assert page["total"] >= 1 and len(page["evenements"]) == 1
    page = journal(
        admin["http"], action="consentement_rgpd_donne", id_utilisateur=compte["id_utilisateur"]
    )
    assert [e["action"] for e in page["evenements"]] == ["CONSENTEMENT_RGPD_DONNE"]


def test_journal_non_modifiable_en_base(moteur):
    with moteur.begin() as connexion:  # au moins une ligne, quel que soit l'ordre des tests
        connexion.execute(
            text(
                "INSERT INTO evenement_audit (type_evenement, action) "
                "VALUES ('MODIFICATION_COMPTE', 'TEST_IMMUABLE')"
            )
        )
    for ordre in (
        "UPDATE evenement_audit SET details = 'modifié'",
        "DELETE FROM evenement_audit",
    ):
        with pytest.raises(DBAPIError, match="ne peut pas être modifié"):
            with moteur.begin() as connexion:
                connexion.execute(text(ordre))


# ---- gestion des comptes (S5-3, C36, C70, C71)


def test_changement_de_role_visible_au_journal(nouveau_client, moteur, admin):
    compte = apprenant_actif(nouveau_client)
    uid = compte["id_utilisateur"]
    reponse = admin["http"].put(
        f"/admin/comptes/{uid}/role", json={"role": "TUTEUR", "motif": "demande du compte"}
    )
    assert reponse.status_code == 200
    assert reponse.json()["role"] == "TUTEUR"
    assert reponse.json()["statut_compte"] == "EN_ATTENTE_ACTIVATION"

    (evenement,) = journal(admin["http"], action="CHANGEMENT_ROLE", id_utilisateur=uid)[
        "evenements"
    ]
    assert evenement["details"] == "APPRENANT -> TUTEUR ; motif : demande du compte"
    assert evenement["id_utilisateur_auteur"] == admin["id_utilisateur"]
    assert evenement["type_evenement"] == "MODIFICATION_COMPTE"

    # Sessions fermées, date de naissance effacée (réservée à l'apprenant), profil à compléter.
    assert compte["http"].get("/profil").status_code == 401
    requete = "SELECT date_naissance FROM utilisateur WHERE id_utilisateur = :id"
    assert valeur(moteur, requete, id=uid) is None
    etat = connecter(nouveau_client(), compte["email"]).json()
    assert etat["role"] == "TUTEUR" and etat["etape_suivante"] == "COMPLETER_PROFIL"


def test_changement_de_role_refuse(nouveau_client, admin):
    compte = creer_compte(nouveau_client)
    route = f"/admin/comptes/{compte['id_utilisateur']}/role"
    assert admin["http"].put(route, json={"role": "APPRENANT"}).status_code == 409
    assert admin["http"].put(route, json={"role": "ADMINISTRATEUR"}).status_code == 422
    soi_meme = f"/admin/comptes/{admin['id_utilisateur']}/role"
    assert admin["http"].put(soi_meme, json={"role": "TUTEUR"}).status_code == 403
    inconnu = "/admin/comptes/00000000-0000-0000-0000-000000000000/role"
    assert admin["http"].put(inconnu, json={"role": "TUTEUR"}).status_code == 404


def test_recherche_de_comptes(nouveau_client, admin):
    compte = creer_compte(nouveau_client, "PARENT")
    page = admin["http"].get("/admin/comptes", params={"email": compte["email"]}).json()
    assert page["total"] == 1 and page["comptes"][0]["role"] == "PARENT"
    assert "mot_de_passe_hash" not in page["comptes"][0]
    page = admin["http"].get("/admin/comptes", params={"email": "%"}).json()
    assert page["total"] == 0  # caractères génériques neutralisés


def test_suspension_puis_reactivation(nouveau_client, admin):
    compte = apprenant_actif(nouveau_client)
    route = f"/admin/comptes/{compte['id_utilisateur']}/statut"
    suspendu = admin["http"].post(route, json={"action": "SUSPENDRE", "motif": "abus signalé"})
    assert suspendu.json()["statut_compte"] == "SUSPENDU"
    assert compte["http"].get("/profil").status_code == 401  # sessions fermées
    assert connecter(nouveau_client(), compte["email"]).status_code == 403  # C70
    assert admin["http"].post(route, json={"action": "SUSPENDRE"}).status_code == 409

    reactive = admin["http"].post(route, json={"action": "REACTIVER"})
    assert reactive.json()["statut_compte"] == "ACTIF"
    actions = [
        e["action"]
        for e in journal(
            admin["http"],
            id_utilisateur=compte["id_utilisateur"],
            type_evenement="MODIFICATION_COMPTE",
        )["evenements"]
    ]
    assert actions[:2] == ["REACTIVATION_COMPTE", "SUSPENSION_COMPTE"]


# ---- script de création d'administrateur


def test_creation_admin_refuse_mot_de_passe_court_et_doublon(session):
    with pytest.raises(ValueError, match="au moins"):
        creer_administrateur(
            session,
            nouvel_email("admin"),
            "A",
            "B",
            "court",
            [PerimetreAdministration.JOURNAL_AUDIT],
        )
    email = nouvel_email("admin")
    creer_administrateur(
        session, email, "A", "B", MOT_DE_PASSE_ADMIN, [PerimetreAdministration.JOURNAL_AUDIT]
    )
    with pytest.raises(ValueError, match="existe déjà"):
        creer_administrateur(
            session, email, "A", "B", MOT_DE_PASSE_ADMIN, [PerimetreAdministration.JOURNAL_AUDIT]
        )
