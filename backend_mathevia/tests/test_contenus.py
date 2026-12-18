"""Chapitres des programmes de Madagascar (0022, ADR-30) : fichiers, chargement, catalogue."""

from __future__ import annotations

import shutil
import threading
from collections import Counter
from dataclasses import replace
from itertools import groupby

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import main
from app.config import parametres
from app.models import Question, Ressource, TentativeQuiz
from scripts import dessiner_figures
from scripts.charger_contenus import (
    DOSSIER,
    FIGURE,
    ContenuInvalide,
    charger,
    lire_chapitres,
    textes,
)
from tests.test_droits_administration import apprenant_actif, creer_compte, profil_apprenant
from tests.test_groupes import ajouter, creer_groupe, enseignant_actif

COURS = "Puissances de 10 et notation scientifique"
EXERCICE = "La lumière du Soleil"
QUIZ = "Quiz : puissances de 10 et notation scientifique"
NOTION = "C4_PUISSANCES_DE_10"


def charger_tout(moteur, dossier=DOSSIER):
    with Session(moteur) as session:
        chargeur = charger(session, dossier)
        session.commit()
        return chargeur


@pytest.fixture(scope="module", autouse=True)
def contenus(moteur):
    charger_tout(moteur)


@pytest.fixture()
def eleve(nouveau_client, boite_courriel):
    return apprenant_actif(nouveau_client)


def identifiant(moteur, titre: str) -> str:
    with Session(moteur) as session:
        return str(session.scalars(select(Ressource.id_ressource).filter_by(titre=titre)).one())


def copie_du_dossier(tmp_path, ancien: str, nouveau: str):
    dossier = tmp_path / "contenus"
    shutil.copytree(DOSSIER, dossier)
    fichier = dossier / "4e" / "01-puissances-de-10.toml"
    texte = fichier.read_text("utf-8")
    assert ancien in texte
    fichier.write_text(texte.replace(ancien, nouveau, 1), "utf-8")
    return dossier


# ---- fichiers et chargement


def test_chargement_relance_sans_doublon(moteur):
    attendu = sum(2 + len(c.exercices) for c in lire_chapitres())
    with Session(moteur) as session:
        avant = session.scalar(select(func.count()).select_from(Question))
    bilan = charger_tout(moteur).bilan
    assert bilan["ajoutées"] == 0 and bilan["déjà présentes"] == attendu
    with Session(moteur) as session:
        assert session.scalar(select(func.count()).select_from(Question)) == avant


@pytest.mark.parametrize(
    ("ancien", "nouveau", "message"),
    [
        ("bonnes_reponses = [3]", "bonnes_reponses = [9]", "numéros des options"),
        ("difficulte = 1", "dificulte = 1", "dificulte"),
        ("a) $10^6$", "a) $10^6", "nombre impair"),
        (f'titre = "{EXERCICE}"', 'titre = "Écrire un nombre en notation scientifique"', "déjà"),
        (NOTION, "C4_INCONNUE", "C4_INCONNUE"),
        ("a) $10^6$", "![Un cercle](https://exemple.test/x.png)", "figure mal écrite"),
    ],
)
def test_fichier_faux_refuse_sans_rien_ecrire(moteur, tmp_path, ancien, nouveau, message):
    dossier = copie_du_dossier(tmp_path, ancien, nouveau)
    with Session(moteur) as session, pytest.raises(ContenuInvalide, match=message):
        charger(session, dossier)


def test_texte_corrige_mais_questions_figees_apres_une_tentative(moteur, tmp_path, eleve):
    dossier = copie_du_dossier(tmp_path, "La lumière parcourt environ", "La lumière fait environ")
    assert charger_tout(moteur, dossier).avertissements == []
    ident = identifiant(moteur, EXERCICE)
    detail = eleve["http"].get(f"/ressources/{ident}").json()["detail"]
    assert detail["enonce"].startswith("La lumière fait environ")

    quiz = identifiant(moteur, QUIZ)
    assert eleve["http"].post(f"/quiz/{quiz}/tentatives").status_code == 201
    dossier = copie_du_dossier(tmp_path / "b", "À quoi est égal $10^5$ ?", "Que vaut $10^5$ ?")
    chargeur = charger_tout(moteur, dossier)
    assert len(chargeur.avertissements) == 1 and QUIZ in chargeur.avertissements[0]
    with Session(moteur) as session:
        enonces = session.scalars(select(Question.enonce).where(Question.id_ressource == quiz))
        assert "À quoi est égal $10^5$ ?" in list(enonces)
        assert session.scalar(select(func.count()).where(TentativeQuiz.id_ressource == quiz)) == 1
    charger_tout(moteur)


def test_figure_ajoutee_a_un_quiz_commence(moteur, tmp_path, eleve):
    quiz = identifiant(moteur, QUIZ)
    assert eleve["http"].post(f"/quiz/{quiz}/tentatives").status_code == 201

    def questions():
        with Session(moteur) as session:
            requete = select(Question).filter_by(id_ressource=quiz).order_by(Question.ordre)
            return [(q.id_question, q.enonce) for q in session.scalars(requete)]

    avant = questions()
    ancien = "enonce = 'À quoi est égal $10^5$ ?'"
    avec = "enonce = '''À quoi est égal $10^5$ ?\n![Un carré](quiz-carre)'''"
    dossier = copie_du_dossier(tmp_path, ancien, avec)
    assert charger_tout(moteur, dossier).avertissements == []
    apres = questions()
    assert [ident for ident, _ in apres] == [ident for ident, _ in avant]
    assert sum("![Un carré](quiz-carre)" in enonce for _, enonce in apres) == 1
    charger_tout(moteur)
    assert questions() == avant


def test_les_deux_programmes_sont_complets():
    chapitres = lire_chapitres()
    assert Counter(c.niveau.value for c in chapitres) == {"4E": 24, "2NDE": 14}
    assert all(len(c.exercices) == 4 and len(c.quiz.questions) == 8 for c in chapitres)


def test_figures_dessinees_et_toutes_utilisees():
    chapitres = [t for c in lire_chapitres() for t in textes(c.model_dump())]
    citees = {nom for texte in chapitres for nom in FIGURE.findall(texte)}
    assert citees == set(dessiner_figures.FIGURES)
    fichiers = {f.stem: f.read_text("utf-8") for f in dessiner_figures.DOSSIER.glob("*.svg")}
    # à relancer après un changement : python scripts/dessiner_figures.py
    assert fichiers == {nom: f().svg() for nom, f in dessiner_figures.FIGURES.items()}


# ---- ce que voit l'élève


def test_catalogue_dans_l_ordre_des_chapitres(moteur, eleve):
    attendus = [c.cours.titre for c in lire_chapitres() if c.niveau.value == "4E"]
    with Session(moteur) as session:
        charger_neuf = charger(session)
        charger_neuf.bilan["ajoutées"] = 1  # comme après l'ajout d'un chapitre
        charger_neuf.dater()
        session.commit()
    filtres = {"niveau": "4E", "type_ressource": "COURS", "limite": 500}
    page = eleve["http"].get("/ressources", params=filtres).json()
    assert [r["titre"] for r in page["ressources"] if r["titre"] in attendus] == attendus
    assert eleve["http"].get("/ressources", params={"limite": 501}).status_code == 422


@pytest.mark.parametrize("niveau", ["4E", "2NDE"])
def test_quiz_du_niveau_de_l_eleve_d_abord(nouveau_client, boite_courriel, niveau):
    http = creer_compte(nouveau_client)["http"]
    profil = {**profil_apprenant(16), "niveau": niveau}
    assert http.put("/profil/apprenant", json=profil).status_code == 200
    niveaux = [q["niveau"]["code"] for q in http.get("/quiz").json()]
    assert niveaux[0] == niveau
    assert len(list(groupby(niveaux))) == len(set(niveaux))  # un seul bloc par niveau


def test_cours_et_corrige_au_catalogue(moteur, eleve, client):
    cours = identifiant(moteur, COURS)
    assert client.get(f"/ressources/{cours}").status_code == 401  # gratuit, avec un compte
    vue = eleve["http"].get(f"/ressources/{cours}").json()
    assert vue["niveau"]["code"] == "4E" and [n["code"] for n in vue["notions"]] == [NOTION]
    assert "## 3. La notation scientifique" in vue["detail"]["contenu"]
    liste = eleve["http"].get("/ressources", params={"type_ressource": "COURS", "niveau": "2NDE"})
    assert "Équations et inéquations du second degré" in [
        r["titre"] for r in liste.json()["ressources"]
    ]
    exercice = eleve["http"].get(f"/ressources/{identifiant(moteur, EXERCICE)}").json()["detail"]
    assert "8$ minutes" in exercice["corrige"] and exercice["corrige_apres_copie"] is False


def test_corrige_cache_jusqu_a_la_correction_de_la_copie(
    moteur, nouveau_client, boite_courriel, eleve
):
    prof = enseignant_actif(nouveau_client)["http"]
    classe = creer_groupe(prof, niveau="4E")
    assert ajouter(prof, classe, eleve).status_code == 204
    route = f"/groupes/{classe['id_groupe']}/affectations"
    for titre in (EXERCICE, COURS):
        donne = prof.post(route, json={"id_ressource": identifiant(moteur, titre)})
        assert donne.status_code == 201, donne.text

    page = f"/ressources/{identifiant(moteur, EXERCICE)}"
    detail = eleve["http"].get(page).json()["detail"]
    assert detail["corrige"] is None and detail["corrige_apres_copie"] is True
    assert prof.get(page).json()["detail"]["corrige"]  # l'enseignant le voit

    travaux = {t["titre"]: t["id_affectation"] for t in eleve["http"].get("/affectations").json()}
    cours = eleve["http"].get(f"/affectations/{travaux[COURS]}").json()
    assert "notation scientifique" in cours["texte"]

    copie = f"/affectations/{travaux[EXERCICE]}/copie"
    assert eleve["http"].put(copie, json={"texte": "500 s"}).status_code == 200
    (recue,) = prof.get("/enseignant/copies").json()
    corriger = prof.put(
        f"/enseignant/copies/{recue['id_copie']}/correction",
        json={"note": 16, "commentaire": "Bien."},
    )
    assert corriger.status_code == 200, corriger.text
    detail = eleve["http"].get(page).json()["detail"]
    assert detail["corrige"] and detail["corrige_apres_copie"] is False


# ---- mise en ligne


def attendre_le_chargement() -> None:
    for fil in threading.enumerate():
        if fil.name == "contenus":
            fil.join(timeout=10)
            assert not fil.is_alive()


def test_demarrage_en_production_charge_les_contenus_sans_bloquer(moteur, monkeypatch):
    appels, suite = [], threading.Event()

    def chargement(url):
        suite.wait(timeout=10)
        appels.append(url)

    monkeypatch.setattr("scripts.charger_contenus.charger_base", chargement)
    with TestClient(main.app):
        attendre_le_chargement()
        assert appels == []  # jamais hors production
    monkeypatch.setattr(main, "parametres", replace(parametres, environnement="production"))
    with TestClient(main.app) as http:
        assert http.get("/sante").status_code == 200 and appels == []  # déjà ouverte
        suite.set()
        attendre_le_chargement()
        assert appels == [parametres.url_base_donnees]


def test_un_chargement_en_echec_n_arrete_pas_l_api(monkeypatch):
    journal = []

    def echec(url):
        raise ContenuInvalide("faux")

    monkeypatch.setattr("scripts.charger_contenus.charger_base", echec)
    monkeypatch.setattr(main, "parametres", replace(parametres, environnement="production"))
    monkeypatch.setattr(main.journal, "exception", journal.append)
    with TestClient(main.app) as http:
        attendre_le_chargement()
        assert http.get("/sante").status_code == 200
    assert journal == ["Contenus non chargés"]


def test_visiteur_informe_des_ressources_reservees(client):
    filtres = {"type_ressource": "COURS", "niveau": "4E"}
    page = client.get("/ressources", params=filtres).json()
    assert page["total"] == 0
    assert page["message"] == "24 ressources correspondent : connectez-vous pour les voir."
    recherche = client.get("/ressources", params={**filtres, "q": "puissances"}).json()
    assert "Aucune ressource" in recherche["message"]
