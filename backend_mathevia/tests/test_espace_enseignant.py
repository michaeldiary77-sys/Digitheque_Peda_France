"""Espace de l'enseignant (0019) : invitations, contenus de classe, copies, tutorat."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import Copie, InvitationClasse, Ressource
from app.services.authentification import maintenant
from app.services.courriel import CourrielEchec
from scripts.purge import purger
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_groupes import ajouter, creer_groupe, enseignant_actif, inviter, passer
from tests.test_inscription import nouvel_email
from tests.test_quiz import Q_LIBRE, Q_NUM, Q_QCM

COURS = {
    "type_ressource": "COURS",
    "titre": "Les fractions",
    "texte": "Une fraction $\\frac{a}{b}$ est un quotient.",
    "niveau": "6E",
    "notions": ["C3_FRACTIONS"],
}
EXERCICE = {
    **COURS,
    "type_ressource": "EXERCICE",
    "titre": "Partager une tarte",
    "texte": "Calcule $\\frac{1}{2} + \\frac{1}{4}$.",
    "indication": "Même dénominateur.",
    "corrige": "$\\frac{3}{4}$",
}
QUIZ = {
    "type_ressource": "QUIZ",
    "titre": "Quiz de la classe",
    "niveau": "6E",
    "notions": ["C3_FRACTIONS"],
    "duree_minutes": 15,
}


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


def creer_contenu(compte: dict, donnees: dict, *questions: dict) -> str:
    reponse = compte["http"].post("/enseignant/contenus", json=donnees)
    assert reponse.status_code == 201, reponse.text
    ident = reponse.json()["id_ressource"]
    for question in questions:
        ajout = compte["http"].post(f"/enseignant/contenus/{ident}/questions", json=question)
        assert ajout.status_code == 201, ajout.text
    return ident


def donner(compte: dict, classe: dict, ident: str, jours: int | None = None):
    echeance = jours and (maintenant() + timedelta(days=jours)).isoformat()
    return compte["http"].post(
        f"/groupes/{classe['id_groupe']}/affectations",
        json={"id_ressource": ident, "date_echeance": echeance},
    )


def travail_donne(prof: dict, classe: dict, eleve: dict, donnees=EXERCICE, jours=None) -> str:
    assert donner(prof, classe, creer_contenu(prof, donnees), jours).status_code == 201
    (travail,) = eleve["http"].get("/affectations").json()
    return f"/affectations/{travail['id_affectation']}"


def vieillir(moteur, email: str, **delai) -> None:
    with Session(moteur) as session:
        session.execute(
            update(InvitationClasse)
            .where(InvitationClasse.email == email)
            .values(date_envoi=maintenant() - timedelta(**delai))
        )
        session.commit()


# ---- invitations


def test_inviter_ne_revele_pas_si_l_adresse_est_inscrite(
    nouveau_client, boite_courriel, prof, classe
):
    inscrit, inconnu = apprenant_actif(nouveau_client)["email"], nouvel_email("sans-compte")
    avant = len(boite_courriel.envoyes)
    reponse = inviter(prof["http"], classe, inscrit, inconnu, inconnu.upper())
    assert reponse.status_code == 200
    assert {r["email"]: r["resultat"] for r in reponse.json()["resultats"]} == {
        inscrit: "ENVOYEE",
        inconnu: "ENVOYEE",
    }
    envoyes = boite_courriel.envoyes[avant:]
    assert {c.destinataire for c in envoyes} == {inscrit, inconnu}
    assert all(classe["nom"] in c.corps for c in envoyes)
    detail = prof["http"].get(f"/groupes/{classe['id_groupe']}").json()
    assert len(detail["invitations"]) == 2 and detail["apprenants"] == []


def test_l_eleve_accepte_ou_refuse_seul(nouveau_client, prof, classe):
    eleve, autre = apprenant_actif(nouveau_client), apprenant_actif(nouveau_client)
    inviter(prof["http"], classe, eleve["email"])
    (recue,) = eleve["http"].get("/invitations").json()
    assert recue["classe"] == classe["nom"]
    route = f"/invitations/{recue['id_invitation']}"
    assert autre["http"].get("/invitations").json() == []
    assert autre["http"].post(f"{route}/acceptation").status_code == 404
    assert prof["http"].get("/invitations").status_code == 403

    assert eleve["http"].post(f"{route}/refus").status_code == 204
    assert eleve["http"].get("/invitations").json() == []
    assert eleve["http"].post(f"{route}/acceptation").status_code == 404
    (resultat,) = inviter(prof["http"], classe, eleve["email"]).json()["resultats"]
    assert resultat["resultat"] == "REFUSEE"  # pas de relance après un refus


def test_resultats_des_invitations_repetees(moteur, nouveau_client, prof, classe, eleve):
    (membre,) = inviter(prof["http"], classe, eleve["email"]).json()["resultats"]
    assert membre["resultat"] == "DEJA_MEMBRE"
    email = nouvel_email("invite")
    inviter(prof["http"], classe, email)
    assert inviter(prof["http"], classe, email).json()["resultats"][0]["resultat"] == "DEJA_INVITEE"
    vieillir(moteur, email, days=2)
    renvoi = inviter(prof["http"], classe, email).json()
    assert renvoi["resultats"][0]["resultat"] == "ENVOYEE" and len(renvoi["invitations"]) == 1


def test_invitation_annulee_ou_expiree_ne_s_accepte_plus(moteur, nouveau_client, prof, classe):
    eleve = apprenant_actif(nouveau_client)
    invitations = inviter(prof["http"], classe, eleve["email"]).json()["invitations"]
    vieillir(moteur, eleve["email"], days=31)
    assert eleve["http"].get("/invitations").json() == []
    (vue,) = prof["http"].get(f"/groupes/{classe['id_groupe']}").json()["invitations"]
    assert vue["expiree"] is True

    inviter(prof["http"], classe, eleve["email"])
    (recue,) = eleve["http"].get("/invitations").json()
    route = f"/groupes/{classe['id_groupe']}/invitations/{invitations[0]['id_invitation']}"
    etranger = enseignant_actif(nouveau_client)["http"]
    assert etranger.delete(route).status_code == 403
    assert prof["http"].delete(route).status_code == 204
    assert prof["http"].delete(route).status_code == 404
    accepter = f"/invitations/{recue['id_invitation']}/acceptation"
    assert eleve["http"].post(accepter).status_code == 404


def test_limite_quotidienne_meme_apres_annulation(monkeypatch, prof, classe):
    limite = replace(parametres, invitations_max_par_jour=2)
    monkeypatch.setattr("app.services.invitations.parametres", limite)
    reponse = inviter(prof["http"], classe, nouvel_email("a"), nouvel_email("b")).json()
    ident = reponse["invitations"][0]["id_invitation"]
    route = f"/groupes/{classe['id_groupe']}/invitations/{ident}"
    assert prof["http"].delete(route).status_code == 204
    refus = inviter(prof["http"], classe, nouvel_email("c"))
    assert refus.status_code == 429 and "0 aujourd'hui" in refus.json()["detail"]


def test_email_non_parti_signale_et_renvoyable(monkeypatch, boite_courriel, prof, classe):
    def en_panne(courriel):
        raise CourrielEchec("panne")

    email = nouvel_email("panne")
    with monkeypatch.context() as panne:
        panne.setattr(boite_courriel, "envoyer", en_panne)
        (resultat,) = inviter(prof["http"], classe, email).json()["resultats"]
    assert resultat["resultat"] == "EMAIL_NON_ENVOYE"
    assert inviter(prof["http"], classe, email).json()["resultats"][0]["resultat"] == "ENVOYEE"


def test_purge_des_invitations_perimees(moteur, prof, classe):
    perimee, recente = nouvel_email("perimee"), nouvel_email("recente")
    inviter(prof["http"], classe, perimee, recente)
    vieillir(moteur, perimee, days=31)
    with Session(moteur) as session:
        assert purger(session).invitations >= 1
        restantes = set(session.scalars(select(InvitationClasse.email)))
    assert recente in restantes and perimee not in restantes


# ---- contenus


def test_contenus_prives_a_leur_enseignant(nouveau_client, prof, classe, eleve):
    ident = creer_contenu(prof, COURS)
    route = f"/enseignant/contenus/{ident}"
    autre = enseignant_actif(nouveau_client)
    assert autre["http"].get(route).status_code == 404
    assert autre["http"].delete(route).status_code == 404
    autre_classe = creer_groupe(autre["http"], "Chez l'autre")
    assert donner(autre, autre_classe, ident).status_code == 404
    assert eleve["http"].get(route).status_code == 403
    for client in (eleve["http"], prof["http"], nouveau_client()):
        assert client.get(f"/ressources/{ident}").status_code == 404  # jamais au catalogue
    assert [c["id_ressource"] for c in prof["http"].get("/enseignant/contenus").json()] == [ident]


def test_contenus_de_classe_absents_de_la_conception_et_de_l_administration(
    nouveau_client, moteur, prof
):
    ident = creer_contenu(prof, EXERCICE)
    admin = creer_admin(nouveau_client, moteur)["http"]
    assert ident not in admin.get("/admin/ressources").text
    assert admin.post(f"/admin/ressources/{ident}/publication").status_code in (404, 409)


@pytest.mark.parametrize(
    "donnees",
    [
        {**COURS, "texte": None},
        {**COURS, "corrige": "x"},
        {**COURS, "duree_minutes": 5},
        {**QUIZ, "texte": "x"},
        {**COURS, "type_ressource": "LIVRE"},
        {**COURS, "notions": ["INCONNUE"]},
    ],
)
def test_contenus_incoherents_refuses(prof, donnees):
    assert prof["http"].post("/enseignant/contenus", json=donnees).status_code == 422


def test_cours_donne_puis_modifie_et_supprime(prof, classe, eleve):
    route_travail = travail_donne(prof, classe, eleve, COURS)
    vue = eleve["http"].get(route_travail).json()
    assert vue["texte"] == COURS["texte"] and vue["statut"] == "NON_SUIVI"
    assert eleve["http"].put(f"{route_travail}/copie", json={"texte": "x"}).status_code == 422

    (contenu,) = prof["http"].get("/enseignant/contenus").json()
    assert contenu["classes"] == [classe["nom"]]
    route = f"/enseignant/contenus/{contenu['id_ressource']}"
    assert prof["http"].put(route, json={**COURS, "texte": "Corrigé."}).status_code == 200
    assert eleve["http"].get(route_travail).json()["texte"] == "Corrigé."
    assert prof["http"].put(route, json=EXERCICE).status_code == 422  # type figé
    assert prof["http"].delete(route).status_code == 409  # donné à une classe
    ident = route_travail.rsplit("/", 1)[1]
    retrait = prof["http"].delete(f"/groupes/{classe['id_groupe']}/affectations/{ident}")
    assert retrait.status_code == 204
    assert eleve["http"].get(route_travail).status_code == 404
    assert prof["http"].delete(route).status_code == 204


def test_quiz_de_classe_du_debut_a_la_fin(nouveau_client, prof, classe, eleve):
    vide = creer_contenu(prof, QUIZ)
    assert donner(prof, classe, vide).status_code == 409  # sans question
    route = f"/enseignant/contenus/{vide}"
    assert prof["http"].post(f"{route}/questions", json=Q_LIBRE).status_code == 422
    for question in (Q_QCM, Q_NUM):
        assert prof["http"].post(f"{route}/questions", json=question).status_code == 201
    ids = [q["id_question"] for q in prof["http"].get(route).json()["questions"]]
    ordre = prof["http"].put(f"{route}/ordre", json={"questions": ids[::-1]})
    assert [q["id_question"] for q in ordre.json()["questions"]] == ids[::-1]
    prof["http"].put(f"{route}/ordre", json={"questions": ids})

    assert eleve["http"].post(f"/quiz/{vide}/tentatives").status_code == 404  # pas encore donné
    assert donner(prof, classe, vide).status_code == 201
    assert prof["http"].get(route).json()["questions_modifiables"] is False
    assert prof["http"].delete(f"{route}/questions/{ids[0]}").status_code == 409

    etranger = apprenant_actif(nouveau_client)["http"]
    assert etranger.post(f"/quiz/{vide}/tentatives").status_code == 404
    passer(eleve["http"], vide, {"choix": [2]}, {"valeur": "0.25"})
    (travail,) = eleve["http"].get("/affectations").json()
    assert travail["statut"] == "FAIT"
    assert prof["http"].delete(route).status_code == 409


# ---- copies


def test_copie_rendue_puis_corrigee(prof, classe, eleve):
    route = travail_donne(prof, classe, eleve, jours=3)
    vue = eleve["http"].get(route).json()
    assert (vue["statut"], vue["copie"], vue["corrige"]) == ("A_FAIRE", None, None)
    assert vue["indication"] == EXERCICE["indication"]
    assert eleve["http"].put(f"{route}/copie", json={"texte": "  "}).status_code == 422
    for texte in ("Brouillon", "Je trouve 3/4."):
        rendu = eleve["http"].put(f"{route}/copie", json={"texte": texte})
        assert rendu.status_code == 200 and rendu.json()["corrige"] is None
    assert rendu.json()["statut"] == "FAIT" and rendu.json()["copie"]["en_retard"] is False

    (copie,) = prof["http"].get("/enseignant/copies").json()
    ma_copie = f"/enseignant/copies/{copie['id_copie']}"
    detail = prof["http"].get(ma_copie).json()
    assert detail["texte"] == "Je trouve 3/4." and detail["corrige"] == EXERCICE["corrige"]
    for invalide in ({}, {"note": "21"}, {"note": "-1"}):
        assert prof["http"].put(f"{ma_copie}/correction", json=invalide).status_code == 422
    correction = {"note": "17.5", "commentaire": "Bien, détaille le calcul."}
    assert prof["http"].put(f"{ma_copie}/correction", json=correction).status_code == 200

    vue = eleve["http"].get(route).json()
    assert float(vue["copie"]["note"]) == 17.5
    assert vue["copie"]["commentaire"] == correction["commentaire"]
    assert vue["corrige"] == EXERCICE["corrige"]
    assert eleve["http"].put(f"{route}/copie", json={"texte": "Encore"}).status_code == 409
    revue = prof["http"].put(f"{ma_copie}/correction", json={"note": "18"})
    assert revue.json()["commentaire"] is None


def test_copie_en_retard_acceptee_et_signalee(moteur, prof, classe, eleve):
    from app.models import Affectation

    route = travail_donne(prof, classe, eleve, jours=1)
    with Session(moteur) as session:
        session.execute(
            update(Affectation)
            .where(Affectation.id_affectation == route.rsplit("/", 1)[1])
            .values(
                date_affectation=maintenant() - timedelta(days=3),
                date_echeance=maintenant() - timedelta(days=1),
            )
        )
        session.commit()
    assert eleve["http"].get(route).json()["statut"] == "EN_RETARD"
    rendu = eleve["http"].put(f"{route}/copie", json={"texte": "3/4"}).json()
    assert rendu["copie"]["en_retard"] is True and rendu["statut"] == "FAIT"


def test_copies_cloisonnees(nouveau_client, prof, classe, eleve):
    route = travail_donne(prof, classe, eleve)
    eleve["http"].put(f"{route}/copie", json={"texte": "3/4"})
    (copie,) = prof["http"].get("/enseignant/copies").json()
    ma_copie = f"/enseignant/copies/{copie['id_copie']}"

    autre = enseignant_actif(nouveau_client)["http"]
    assert autre.get(ma_copie).status_code == 404
    assert autre.put(f"{ma_copie}/correction", json={"note": "1"}).status_code == 404
    etranger = apprenant_actif(nouveau_client)["http"]
    assert etranger.get(route).status_code == 404
    assert etranger.put(f"{route}/copie", json={"texte": "x"}).status_code == 404

    # L'élève quitte la classe : l'enseignant ne voit plus ses copies (C23).
    membre = f"/groupes/{classe['id_groupe']}/apprenants/{eleve['id_utilisateur']}"
    assert prof["http"].delete(membre).status_code == 204
    assert prof["http"].get("/enseignant/copies").json() == []
    assert prof["http"].get(ma_copie).status_code == 404


# ---- tutorat


def test_enseignant_tuteur_d_un_eleve(nouveau_client, prof):
    eleve = apprenant_actif(nouveau_client)
    demande = {"email": eleve["email"]}
    (suivi,) = prof["http"].post("/tuteur/apprenants", json=demande).json()
    assert suivi["statut"] == "EN_ATTENTE"
    assert prof["http"].post("/tuteur/apprenants", json=demande).status_code == 409
    route = f"/tuteur/apprenants/{eleve['id_utilisateur']}"
    assert prof["http"].get(f"{route}/suivi").status_code == 403  # pas encore accepté
    inconnu = {"email": nouvel_email("inconnu")}
    assert prof["http"].post("/tuteur/apprenants", json=inconnu).status_code == 404
    assert prof["http"].delete(route).status_code == 204
    assert prof["http"].delete(route).status_code == 404
    assert prof["http"].get("/tuteur/apprenants").json() == []


# ---- droits RGPD


def effacer(compte: dict, admin) -> None:
    demande = compte["http"].post("/droits-rgpd", json={"type_droit": "EFFACEMENT"}).json()
    assert (
        admin.post(f"/admin/droits-rgpd/{demande['id_demande_droit_rgpd']}/traiter").status_code
        == 200
    )


def test_export_et_effacement(nouveau_client, moteur, prof, classe, eleve):
    route = travail_donne(prof, classe, eleve)
    eleve["http"].put(f"{route}/copie", json={"texte": "Ma copie"})
    inviter(prof["http"], classe, nouvel_email("attente"))
    export_eleve = eleve["http"].post("/droits-rgpd/acces").json()
    assert [c["texte"] for c in export_eleve["copies"]] == ["Ma copie"]
    export_prof = prof["http"].post("/droits-rgpd/acces").json()
    assert len(export_prof["invitations_classe"]) == 1
    assert [c["titre"] for c in export_prof["contenus_classe"]] == [EXERCICE["titre"]]

    def compter(modele, colonne, compte) -> int:
        with Session(moteur) as session:
            return session.scalar(
                select(func.count()).select_from(modele).where(colonne == compte["id_utilisateur"])
            )

    admin = creer_admin(nouveau_client, moteur)["http"]
    effacer(eleve, admin)
    assert compter(Copie, Copie.id_apprenant, eleve) == 0
    effacer(prof, admin)
    assert compter(Ressource, Ressource.id_auteur, prof) == 0
    assert compter(InvitationClasse, InvitationClasse.id_enseignant, prof) == 0
