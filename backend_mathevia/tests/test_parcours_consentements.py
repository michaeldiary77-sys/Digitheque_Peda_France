"""Sprint 4 — consentements RGPD (S4-1, S4-3, DS_02, C1) et parental (S4-2, S4-4, DS_03, C8).

Démonstration du sprint : parcours complet d'un élève de moins de 15 ans
(`test_parcours_complet_eleve_de_moins_de_15_ans`).
"""

from __future__ import annotations

import re

from sqlalchemy import text

from app.services.authentification import empreinte
from tests.test_connexion import COOKIE, connecter, evenements
from tests.test_inscription import inscription, nouvel_email
from tests.test_profils import creer_compte, profil_apprenant


def compter(moteur, requete: str, **valeurs) -> int:
    with moteur.connect() as connexion:
        return connexion.scalar(text(requete), valeurs)


def jeton_parental(courriel) -> str:
    return re.search(r"/consentement-parental/(\S+)", courriel.corps).group(1)


def decider(http, jeton: str, decision: str = "CONFIRME", attestation: bool = True):
    return http.post(
        "/consentements/parental/decision",
        json={"jeton": jeton, "decision": decision, "attestation_autorite_parentale": attestation},
    )


def eleve_de_13_ans(nouveau_client, boite_courriel, email_parent: str | None = None):
    """Inscrit un apprenant de 13 ans et envoie la demande ; renvoie (compte, jeton, parent)."""
    compte = creer_compte(nouveau_client)
    email_parent = email_parent or nouvel_email("parent")
    reponse = compte["http"].put(
        "/profil/apprenant", json=profil_apprenant(13, email_parent=email_parent)
    )
    assert reponse.status_code == 200
    return compte, jeton_parental(boite_courriel.envoyes[-1]), email_parent


# ---- consentement RGPD à l'inscription (C1, H27)


def test_inscription_sans_accord_refus_anonyme_et_aucun_compte(client, moteur):
    email = nouvel_email()
    refus_avant = compter(moteur, "SELECT count(*) FROM refus_consentement_rgpd")
    reponse = client.post("/auth/inscription", json=inscription(email, consentement_rgpd=False))
    assert reponse.status_code == 400
    assert compter(moteur, "SELECT count(*) FROM utilisateur WHERE email = :e", e=email) == 0
    assert compter(moteur, "SELECT count(*) FROM refus_consentement_rgpd") == refus_avant + 1


def test_inscription_sans_le_champ_422(client):
    donnees = inscription()
    del donnees["consentement_rgpd"]
    assert client.post("/auth/inscription", json=donnees).status_code == 422


def test_inscription_enregistre_l_accord_date(nouveau_client, moteur):
    compte = creer_compte(nouveau_client)
    etat = compte["http"].get("/consentements").json()
    assert etat["consentement_rgpd"] is True
    assert [d["decision"] for d in etat["historique_rgpd"]] == [True]
    assert etat["historique_rgpd"][0]["date_heure"]
    assert compte["consentement_rgpd"] is True
    assert ("CONSENTEMENT_RGPD_DONNE", None) in evenements(moteur, compte["email"])


# ---- retrait et nouvel accord (S4-1, S4-3)


def test_retrait_ferme_les_sessions_et_bloque_l_acces(nouveau_client, boite_courriel, moteur):
    compte = creer_compte(nouveau_client)
    http = compte["http"]
    ancien_cookie = http.cookies.get(COOKIE)

    assert http.post("/consentements/rgpd/retrait").status_code == 204
    assert COOKIE not in http.cookies
    assert boite_courriel.envoyes[-1].destinataire == compte["email"]
    assert ("CONSENTEMENT_RGPD_RETIRE", None) in evenements(moteur, compte["email"])

    http.cookies.set(COOKIE, ancien_cookie)  # l'ancienne session est fermée
    assert http.get("/profil").status_code == 401
    http.cookies.clear()

    etat = connecter(http, compte["email"]).json()
    assert etat["consentement_rgpd"] is False
    assert etat["etape_suivante"] == "CONSENTEMENT_RGPD"
    assert http.get("/profil").status_code == 200  # l'état reste lisible
    assert http.put("/profil/apprenant", json=profil_apprenant(16)).status_code == 403


def test_redonner_l_accord_rouvre_l_acces_et_garde_l_historique(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    http = compte["http"]
    http.post("/consentements/rgpd/retrait")
    connecter(http, compte["email"])

    etat = http.post("/consentements/rgpd").json()
    assert etat["consentement_rgpd"] is True
    assert [d["decision"] for d in etat["historique_rgpd"]] == [True, False, True]
    assert http.put("/profil/apprenant", json=profil_apprenant(16)).status_code == 200


def test_redonner_un_accord_deja_en_vigueur_n_ajoute_rien(nouveau_client):
    compte = creer_compte(nouveau_client)
    etat = compte["http"].post("/consentements/rgpd").json()
    assert len(etat["historique_rgpd"]) == 1


def test_consentements_sans_connexion_401(client):
    assert client.get("/consentements").status_code == 401
    assert client.post("/consentements/rgpd/retrait").status_code == 401


# ---- parcours de l'élève de moins de 15 ans (S4-2, S4-4, DS_03)


def test_parcours_complet_eleve_de_moins_de_15_ans(nouveau_client, boite_courriel, moteur):
    compte, jeton, email_parent = eleve_de_13_ans(nouveau_client, boite_courriel)
    eleve = compte["http"]

    # 1. Le compte attend l'accord ; l'assistant IA lui est fermé.
    etat = eleve.get("/profil").json()
    assert etat["statut_compte"] == "EN_ATTENTE_ACTIVATION"
    assert etat["etape_suivante"] == "ATTENTE_CONSENTEMENT_PARENTAL"
    assert etat["consentement_parental"] == "EN_ATTENTE"
    assert eleve.post("/assistant/questions", json={"question": "Pythagore ?"}).status_code == 403
    assert boite_courriel.envoyes[-1].destinataire == email_parent

    # 2. Le parent, sans compte, ouvre le lien puis accepte.
    parent = nouveau_client()
    vue = parent.post("/consentements/parental/consulter", json={"jeton": jeton}).json()
    assert vue["prenom_enfant"] == "Aina" and vue["nom_enfant"] == "Rakoto"
    assert decider(parent, jeton).status_code == 204

    # 3. Le compte est actif, l'élève est prévenu, la décision est datée et tracée.
    etat = connecter(nouveau_client(), compte["email"]).json()
    assert etat["statut_compte"] == "ACTIF"
    assert etat["etape_suivante"] == "ESPACE"
    assert etat["consentement_parental"] == "CONFIRME"
    assert boite_courriel.envoyes[-1].destinataire == compte["email"]
    demande = eleve.get("/consentements").json()["demande_parentale"]
    assert demande["statut"] == "CONFIRME" and demande["date_decision"]
    assert ("CONSENTEMENT_PARENTAL_CONFIRME", "moyen de vérification : EMAIL_LIEN") in (
        evenements(moteur, compte["email"])
    )

    # 4. Le lien ne sert qu'une fois.
    assert decider(parent, jeton).status_code == 400


def test_moins_de_15_ans_sans_adresse_parent_422(nouveau_client):
    compte = creer_compte(nouveau_client)
    reponse = compte["http"].put("/profil/apprenant", json=profil_apprenant(13))
    assert reponse.status_code == 422


def test_adresse_parent_identique_a_celle_de_l_eleve_422(nouveau_client):
    compte = creer_compte(nouveau_client)
    profil = profil_apprenant(13, email_parent=compte["email"])
    assert compte["http"].put("/profil/apprenant", json=profil).status_code == 422


def test_jeton_parental_stocke_sous_forme_d_empreinte(nouveau_client, boite_courriel, moteur):
    _, jeton, _ = eleve_de_13_ans(nouveau_client, boite_courriel)
    requete = "SELECT count(*) FROM consentement_parental WHERE jeton_hash = :h"
    assert compter(moteur, requete, h=empreinte(jeton)) == 1
    assert compter(moteur, requete, h=jeton) == 0


def test_refus_du_parent_laisse_le_compte_en_attente(nouveau_client, boite_courriel, moteur):
    compte, jeton, _ = eleve_de_13_ans(nouveau_client, boite_courriel)
    assert decider(nouveau_client(), jeton, "REFUSE").status_code == 204
    etat = compte["http"].get("/profil").json()
    assert etat["statut_compte"] == "EN_ATTENTE_ACTIVATION"
    assert etat["consentement_parental"] == "REFUSE"
    assert "n'a pas donné son accord" in boite_courriel.envoyes[-1].corps
    action = evenements(moteur, compte["email"])[-1][0]
    assert action == "CONSENTEMENT_PARENTAL_REFUSE"


def test_apres_un_refus_l_eleve_peut_solliciter_l_autre_parent(nouveau_client, boite_courriel):
    compte, jeton, _ = eleve_de_13_ans(nouveau_client, boite_courriel)
    decider(nouveau_client(), jeton, "REFUSE")
    autre_parent = nouvel_email("autre-parent")
    reponse = compte["http"].post(
        "/consentements/parental/demande", json={"email_parent": autre_parent}
    )
    assert reponse.status_code == 202
    assert reponse.json()["demande_parentale"]["statut"] == "EN_ATTENTE"
    nouveau = jeton_parental(boite_courriel.envoyes[-1])
    assert decider(nouveau_client(), nouveau).status_code == 204
    assert compte["http"].get("/profil").json()["statut_compte"] == "ACTIF"


def test_compte_parent_existant_cite_comme_auteur(nouveau_client, boite_courriel, moteur):
    parent = creer_compte(nouveau_client, "PARENT")
    compte, jeton, _ = eleve_de_13_ans(nouveau_client, boite_courriel, parent["email"])
    decider(nouveau_client(), jeton)
    with moteur.connect() as connexion:
        id_parent, auteur = connexion.execute(
            text(
                "SELECT c.id_parent, e.id_utilisateur_auteur FROM consentement_parental c "
                "JOIN evenement_audit e ON e.id_utilisateur = c.id_utilisateur "
                "WHERE c.id_utilisateur = :id AND e.action = 'CONSENTEMENT_PARENTAL_CONFIRME'"
            ),
            {"id": compte["id_utilisateur"]},
        ).one()
    assert str(id_parent) == str(auteur) == parent["id_utilisateur"]


def test_parent_sans_compte_auteur_nul(nouveau_client, boite_courriel, moteur):
    compte, jeton, _ = eleve_de_13_ans(nouveau_client, boite_courriel)
    decider(nouveau_client(), jeton)
    requete = (
        "SELECT count(*) FROM evenement_audit WHERE id_utilisateur = :id "
        "AND action = 'CONSENTEMENT_PARENTAL_CONFIRME' AND id_utilisateur_auteur IS NULL"
    )
    assert compter(moteur, requete, id=compte["id_utilisateur"]) == 1


def test_attestation_d_autorite_parentale_obligatoire(nouveau_client, boite_courriel):
    _, jeton, _ = eleve_de_13_ans(nouveau_client, boite_courriel)
    assert decider(nouveau_client(), jeton, attestation=False).status_code == 422


def test_lien_inconnu_400(client):
    reponse = client.post("/consentements/parental/consulter", json={"jeton": "x" * 43})
    assert reponse.status_code == 400


def test_lien_expire_apres_7_jours(nouveau_client, boite_courriel, moteur):
    compte, jeton, _ = eleve_de_13_ans(nouveau_client, boite_courriel)
    with moteur.begin() as connexion:
        connexion.execute(
            text(
                "UPDATE consentement_parental SET date_demande = now() - interval '8 days' "
                "WHERE id_utilisateur = :id"
            ),
            {"id": compte["id_utilisateur"]},
        )
    assert decider(nouveau_client(), jeton).status_code == 400
    demande = compte["http"].get("/consentements").json()["demande_parentale"]
    assert demande["lien_valable_jusqu_au"] is None


def test_nouvelle_demande_remplace_l_ancien_lien(nouveau_client, boite_courriel):
    compte, ancien, email_parent = eleve_de_13_ans(nouveau_client, boite_courriel)
    compte["http"].post("/consentements/parental/demande", json={"email_parent": email_parent})
    nouveau = jeton_parental(boite_courriel.envoyes[-1])
    assert nouveau != ancien
    assert decider(nouveau_client(), ancien).status_code == 400
    assert decider(nouveau_client(), nouveau).status_code == 204


def test_au_plus_3_envois_par_jour(nouveau_client, boite_courriel):
    compte, _, email_parent = eleve_de_13_ans(nouveau_client, boite_courriel)
    corps = {"email_parent": email_parent}
    for _ in range(2):
        assert compte["http"].post("/consentements/parental/demande", json=corps).status_code == 202
    assert compte["http"].post("/consentements/parental/demande", json=corps).status_code == 429


def test_profil_resoumis_sans_renvoi_inutile(nouveau_client, boite_courriel):
    compte, _, email_parent = eleve_de_13_ans(nouveau_client, boite_courriel)
    envoyes = len(boite_courriel.envoyes)
    meme = profil_apprenant(13, email_parent=email_parent)
    assert compte["http"].put("/profil/apprenant", json=meme).status_code == 200
    sans_adresse = profil_apprenant(13)  # la demande en cours suffit
    assert compte["http"].put("/profil/apprenant", json=sans_adresse).status_code == 200
    assert len(boite_courriel.envoyes) == envoyes


def test_demande_inutile_apres_accord_409(nouveau_client, boite_courriel):
    compte, jeton, email_parent = eleve_de_13_ans(nouveau_client, boite_courriel)
    decider(nouveau_client(), jeton)
    reponse = compte["http"].post(
        "/consentements/parental/demande", json={"email_parent": email_parent}
    )
    assert reponse.status_code == 409
    etat = compte["http"].put("/profil/apprenant", json=profil_apprenant(13)).json()
    assert etat["statut_compte"] == "ACTIF"  # l'accord reste valable


def test_demande_parentale_inutile_apres_15_ans_400(nouveau_client):
    compte = creer_compte(nouveau_client)
    compte["http"].put("/profil/apprenant", json=profil_apprenant(16))
    reponse = compte["http"].post(
        "/consentements/parental/demande", json={"email_parent": nouvel_email("parent")}
    )
    assert reponse.status_code == 400


def test_changer_sa_date_de_naissance_ne_contourne_pas_l_accord(nouveau_client, boite_courriel):
    compte = creer_compte(nouveau_client)
    http = compte["http"]
    assert http.put("/profil/apprenant", json=profil_apprenant(16)).json()["statut_compte"] == (
        "ACTIF"
    )
    assert http.put("/profil/apprenant", json=profil_apprenant(13)).status_code == 422
    profil = profil_apprenant(13, email_parent=nouvel_email("parent"))
    etat = http.put("/profil/apprenant", json=profil).json()
    assert etat["statut_compte"] == "EN_ATTENTE_ACTIVATION"
    assert etat["etape_suivante"] == "ATTENTE_CONSENTEMENT_PARENTAL"
