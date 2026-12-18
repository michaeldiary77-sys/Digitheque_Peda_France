"""Battles de mathématiques (BT-01 à BT-05, ADR-32)."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.models import Battle, FormatBattle, ParticipationBattle
from app.services import battles
from app.services.authentification import maintenant
from tests.test_conception import devenir_concepteur
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_espace_enseignant import QUIZ, creer_contenu, effacer
from tests.test_groupes import ajouter, creer_groupe, enseignant_actif
from tests.test_quiz import Q_NUM, Q_QCM, publier

NOTIONS = ["C4_CALCUL_LITTERAL"]
BONNES = {"QCM": {"choix": [2]}, "NUMERIQUE": {"valeur": "1/4"}}


@pytest.fixture(autouse=True)
def sans_battles(moteur):
    """Chaque test part sans duel en attente laissé par un autre."""
    with Session(moteur) as session:
        session.execute(delete(Battle))
        session.commit()


@pytest.fixture()
def prof(nouveau_client, boite_courriel):
    return enseignant_actif(nouveau_client)


def joueur(nouveau_client) -> dict:
    compte = apprenant_actif(nouveau_client)
    reponse = compte["http"].post("/battles/joueur")
    assert reponse.status_code == 200, reponse.text
    return compte | {"pseudonyme": reponse.json()["pseudonyme"]}


def question(compte, ident: str) -> dict:
    reponse = compte["http"].post(f"/battles/{ident}/question")
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def repondre(compte, ident: str, **reponse):
    q = question(compte, ident)["question"]
    corps = {"id_question": q["id_question"], **(reponse or {})}
    return compte["http"].post(f"/battles/{ident}/reponses", json=corps)


def jouer(compte, ident: str, justes: int = 99) -> None:
    """Répond juste aux `justes` premières questions, passe les autres."""
    rang = 0
    while (q := question(compte, ident)["question"]) is not None:
        bonne = BONNES[q["type_question"]] if rang < justes else {}
        corps = {"id_question": q["id_question"], **bonne}
        assert compte["http"].post(f"/battles/{ident}/reponses", json=corps).status_code == 200
        rang += 1


def lire(compte, ident: str) -> dict:
    reponse = compte["http"].get(f"/battles/{ident}")
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def modifier(moteur, modele, condition, **valeurs) -> None:
    with Session(moteur) as session:
        session.execute(update(modele).where(condition).values(**valeurs))
        session.commit()


# ---- règles pures


def p(points=0, duree=0, equipe=None, parti=True) -> SimpleNamespace:
    return SimpleNamespace(
        points=points, duree_ms=duree, equipe=equipe, date_debut=parti or None, date_fin=None
    )


def test_points_et_rangs():
    assert [battles.points(True, ms) for ms in (0, 30_000, 60_000, 63_000)] == [150, 125, 100, 100]
    assert battles.points(False, 0) == 0
    a, b, c, d = p(200, 9), p(200, 5), p(200, 5), p(parti=False)
    assert battles.classer([a, d, b, c]) == [(1, b), (1, c), (3, a), (None, d)]


def test_vainqueurs():
    duel = SimpleNamespace(format=FormatBattle.DUEL)
    equipes = SimpleNamespace(format=FormatBattle.EQUIPES)
    a, b = p(300), p(200)
    assert battles.vainqueurs(duel, [a, b]) == [a]
    assert battles.vainqueurs(duel, [a, p(parti=False)]) == []  # sans adversaire
    assert battles.vainqueurs(duel, [p(), p(duree=5)]) == []  # aucun point
    # La moyenne compte : deux joueurs à 200 ne battent pas un joueur à 300.
    u, v, w = p(300, equipe=1), p(200, equipe=2), p(200, equipe=2)
    assert battles.vainqueurs(equipes, [u, v, w]) == [u]
    assert battles.vainqueurs(equipes, [p(200, equipe=1), v]) == []  # égalité


# ---- duels


@pytest.fixture()
def catalogue(nouveau_client, moteur):
    """Six questions publiées en 4e, niveau des élèves de test."""
    admin = creer_admin(nouveau_client, moteur)
    concepteur = devenir_concepteur(nouveau_client, admin)["http"]
    champs = {"titre": "Quiz des duels", "resume": "Six questions.", "acces": "CONNECTE"}
    champs |= {"niveau": "4E", "notions": NOTIONS}  # hors du catalogue public de test_catalogue
    publier(nouveau_client, admin, concepteur, *[Q_QCM, Q_NUM] * 3, **champs)


def test_participation_volontaire_et_pseudonyme(nouveau_client, catalogue):
    eleve = apprenant_actif(nouveau_client)["http"]
    assert eleve.get("/battles").json()["pseudonyme"] is None
    assert eleve.post("/battles/duels", json={}).status_code == 409
    premier = eleve.post("/battles/joueur").json()["pseudonyme"]
    assert eleve.get("/battles").json()["pseudonyme"] == premier
    assert eleve.post("/battles/joueur").status_code == 200  # un autre, tiré au hasard


def test_duel_public_du_debut_a_la_fin(nouveau_client, catalogue):
    a, b = joueur(nouveau_client), joueur(nouveau_client)
    duel = a["http"].post("/battles/duels", json={}).json()
    ident = duel["id_battle"]
    assert (duel["joueurs"], duel["questions"], duel["code"]) == (1, 5, None)
    assert a["http"].post("/battles/duels", json={}).json()["id_battle"] == ident  # le même
    assert b["http"].get(f"/battles/{ident}").status_code == 404  # pas encore inscrit
    assert b["http"].post("/battles/duels", json={}).json()["id_battle"] == ident

    # Les mêmes questions, dans le même ordre, sans la bonne réponse.
    qa, qb = question(a, ident), question(b, ident)
    assert qa["question"] == qb["question"] and qa["total"] == 5
    assert "bonnes_reponses" not in qa["question"]
    assert question(a, ident)["restant_ms"] <= qa["restant_ms"] <= 60_000  # pas remis à zéro

    jouer(b, ident, justes=2)
    vue = lire(b, ident)
    assert vue["etat"] == "FINI" and vue["terminee"] is False and vue["corrections"] == []
    en_cours = lire(a, ident)
    assert en_cours["etat"] == "EN_COURS" and en_cours["classement"] == []  # score caché
    jouer(a, ident)

    fin = lire(a, ident)
    assert fin["terminee"] and fin["victoire"] is True and len(fin["corrections"]) == 5
    assert [(x["rang"], x["pseudonyme"], x["justes"], x["moi"]) for x in fin["classement"]] == [
        (1, a["pseudonyme"], 5, True),
        (2, b["pseudonyme"], 2, False),
    ]
    assert all(x["nom"] is None for x in fin["classement"])
    assert lire(b, ident)["victoire"] is False
    assert question(a, ident)["question"] is None

    espace = a["http"].get("/battles").json()
    assert espace["bilan"] == {"jouees": 1, "victoires": 1, "reussite": 100}
    obtenus = {x["code"] for x in espace["badges"] if x["obtenu"]}
    assert obtenus == {"PREMIERE", "SANS_FAUTE", "ECLAIR"}
    classement = b["http"].get("/battles/classement").json()
    assert [(x["rang"], x["victoires"], x["moi"]) for x in classement["lignes"][:2]] == [
        (1, 1, False),
        (2, 0, True),
    ]


def test_duel_prive_par_code(nouveau_client, catalogue):
    a, b, c = (joueur(nouveau_client) for _ in range(3))
    duel = a["http"].post("/battles/duels", json={"prive": True}).json()
    # Un duel privé n'est jamais proposé à un inconnu.
    public = b["http"].post("/battles/duels", json={}).json()
    assert public["id_battle"] != duel["id_battle"]
    saisi = {"code": f" {duel['code'].lower()} "}
    assert b["http"].post("/battles/code", json=saisi).json()["joueurs"] == 2
    assert c["http"].post("/battles/code", json=saisi).status_code == 409  # complet
    assert c["http"].post("/battles/code", json={"code": "AAAAAA"}).status_code == 404
    jouer(a, duel["id_battle"])
    jouer(b, duel["id_battle"])
    assert a["http"].get("/battles/classement").json()["lignes"] == []  # hors classement


def test_temps_ecoule_mesure_par_le_serveur(nouveau_client, moteur, catalogue):
    a = joueur(nouveau_client)
    ident = a["http"].post("/battles/duels", json={}).json()["id_battle"]
    q = question(a, ident)["question"]
    trop_tard = maintenant() - timedelta(seconds=70)
    modifier(moteur, ParticipationBattle, True, question_debut=trop_tard)
    corps = {"id_question": q["id_question"], **BONNES[q["type_question"]]}
    retour = a["http"].post(f"/battles/{ident}/reponses", json=corps).json()
    assert retour["est_correcte"] is False and retour["points"] == 0  # juste, mais trop tard

    question(a, ident)
    modifier(moteur, ParticipationBattle, True, question_debut=trop_tard)
    assert question(a, ident)["ordre"] == 3  # la question 2 est passée d'office
    # Répondre à une question déjà passée, ou sans l'avoir affichée : refusé.
    assert a["http"].post(f"/battles/{ident}/reponses", json=corps).status_code == 409


def test_date_limite_et_quota(nouveau_client, moteur, monkeypatch, catalogue):
    a = joueur(nouveau_client)
    ident = a["http"].post("/battles/duels", json={}).json()["id_battle"]
    jouer(a, ident)
    modifier(moteur, Battle, True, date_limite=maintenant() - timedelta(minutes=1))
    vue = lire(a, ident)
    assert vue["terminee"] and vue["victoire"] is None  # personne en face
    assert a["http"].get("/battles/classement").json()["lignes"] == []
    monkeypatch.setattr(battles, "DUELS_PAR_JOUR", 1)
    assert a["http"].post("/battles/duels", json={}).status_code == 429


def test_niveau_sans_question(nouveau_client, moteur):
    a = joueur(nouveau_client)
    modifier(moteur, Battle, True, titre="x")
    with Session(moteur) as session:
        from app.models import ProfilApprenant, Utilisateur

        uid = session.scalar(
            select(Utilisateur.id_utilisateur).where(Utilisateur.email == a["email"])
        )
        session.execute(
            update(ProfilApprenant).where(ProfilApprenant.id_utilisateur == uid).values(niveau="CP")
        )
        session.commit()
    assert a["http"].get("/battles").json()["duel_possible"] is False
    assert a["http"].post("/battles/duels", json={}).status_code == 409


# ---- Battle de classe


def test_battle_de_classe_en_equipes(nouveau_client, prof):
    classe = creer_groupe(prof["http"], "6e B", niveau="6E")
    quiz = creer_contenu(prof, QUIZ, Q_QCM, Q_NUM, Q_QCM)
    route = f"/groupes/{classe['id_groupe']}/battles"
    corps = {"id_ressource": quiz, "equipes": True}
    assert prof["http"].post(route, json=corps).status_code == 409  # classe vide
    eleves = [joueur(nouveau_client) for _ in range(3)]
    for eleve in eleves:
        ajouter(prof["http"], classe, eleve)
    reponse = prof["http"].post(route, json=corps)
    assert reponse.status_code == 201, reponse.text
    ident = reponse.json()["id_battle"]

    etranger = joueur(nouveau_client)
    assert etranger["http"].post(f"/battles/{ident}/participation").status_code == 404
    (proposee,) = eleves[0]["http"].get("/battles").json()["a_rejoindre"]
    assert proposee["classe"] == "6e B" and proposee["etat"] is None
    for eleve in eleves:
        assert eleve["http"].post(f"/battles/{ident}/participation").status_code == 200
        jouer(eleve, ident, justes=3 if eleve is eleves[0] else 1)

    (suivi,) = prof["http"].get(route).json()
    assert sorted(x["equipe"] for x in suivi["classement"]) == [1, 1, 2]
    assert all(x["nom"] for x in suivi["classement"])  # l'enseignant voit ses élèves
    assert prof["http"].post(f"{route}/{ident}/cloture").json()["terminee"] is True
    fin = lire(eleves[0], ident)
    assert {e["equipe"]: e["joueurs"] for e in fin["equipes"]} == {1: 2, 2: 1}
    assert fin["victoire"] is True and all(x["nom"] is None for x in fin["classement"])

    autre = enseignant_actif(nouveau_client)["http"]
    assert autre.get(route).status_code == 403
    assert autre.post(route, json=corps).status_code == 403
    assert eleves[0]["http"].get(route).status_code == 403


def test_questions_figees_pendant_et_apres_une_battle(nouveau_client, prof):
    classe = creer_groupe(prof["http"], "6e B", niveau="6E")
    ajouter(prof["http"], classe, apprenant_actif(nouveau_client))
    quiz = creer_contenu(prof, QUIZ, Q_QCM, Q_NUM, Q_QCM)
    route = f"/groupes/{classe['id_groupe']}/battles"
    assert prof["http"].post(route, json={"id_ressource": quiz}).status_code == 201
    contenu = f"/enseignant/contenus/{quiz}"
    assert prof["http"].post(f"{contenu}/questions", json=Q_NUM).status_code == 409
    assert prof["http"].delete(contenu).status_code == 409


def test_quiz_refuses_pour_une_battle(nouveau_client, prof):
    classe = creer_groupe(prof["http"], "6e B", niveau="6E")
    ajouter(prof["http"], classe, apprenant_actif(nouveau_client))
    route = f"/groupes/{classe['id_groupe']}/battles"
    court = creer_contenu(prof, QUIZ, Q_QCM)
    assert prof["http"].post(route, json={"id_ressource": court}).status_code == 409
    ailleurs = creer_contenu(enseignant_actif(nouveau_client), QUIZ, Q_QCM, Q_NUM, Q_QCM)
    for ident in (ailleurs, str(uuid4())):
        assert prof["http"].post(route, json={"id_ressource": ident}).status_code == 404


# ---- assistant, données personnelles, purge


def test_assistant_coupe_pendant_une_battle(nouveau_client, catalogue):
    a = joueur(nouveau_client)
    ident = a["http"].post("/battles/duels", json={}).json()["id_battle"]
    demande = {"question": "Comment additionner deux fractions ?"}
    avant = a["http"].post("/assistant/questions", json=demande).status_code
    question(a, ident)
    assert a["http"].post("/assistant/questions", json=demande).status_code == 409
    jouer(a, ident)
    assert a["http"].post("/assistant/questions", json=demande).status_code == avant != 409


def test_rgpd_et_purge(nouveau_client, moteur, catalogue):
    a, b = joueur(nouveau_client), joueur(nouveau_client)
    ident = a["http"].post("/battles/duels", json={}).json()["id_battle"]
    b["http"].post("/battles/duels", json={})
    jouer(a, ident)
    jouer(b, ident)
    export = a["http"].post("/droits-rgpd/acces").json()
    assert export["joueur_battle"][0]["pseudonyme"] == a["pseudonyme"]
    assert len(export["participations_battle"]) == 1

    assert b["http"].delete("/battles/joueur").status_code == 204
    assert b["http"].get("/battles").json()["terminees"] == []
    assert len(lire(a, ident)["classement"]) == 1
    effacer(a, creer_admin(nouveau_client, moteur)["http"])
    with Session(moteur) as session:
        assert session.scalars(select(ParticipationBattle)).all() == []
        assert battles.purger(session, maintenant() + timedelta(days=360)) == 0
        assert battles.purger(session, maintenant() + timedelta(days=370)) == 1
