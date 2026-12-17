"""T-S6-12 — référentiel, catalogue et consultation (visiteur, filtres, recherche vide).

Le jeu de ressources de départ (`scripts/ressources_depart.py`) est chargé une fois.
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.models import (
    Discipline,
    Niveau,
    NiveauAcces,
    NiveauScolaire,
    Ressource,
    StatutRessource,
    TypeRessource,
)
from scripts.ressources_depart import LICENCE, RESSOURCES, charger
from tests.test_droits_administration import apprenant_actif
from tests.test_profils import creer_compte

PYTHAGORE = "Calculer l'hypoténuse avec le théorème de Pythagore"
FRACTIONS = "Fractions : premiers pas"  # CONNECTE
LIVRE = "Fonctions exponentielle et logarithme"  # ABONNE


@pytest.fixture(scope="module", autouse=True)
def ressources_de_depart(moteur):
    with Session(moteur) as session:
        charger(session)
        session.commit()


def ids_par_titre(moteur) -> dict[str, str]:
    with Session(moteur) as session:
        return {
            r.titre: str(r.id_ressource)
            for r in session.scalars(select(Ressource).where(Ressource.licence == LICENCE))
        }


def catalogue(http, **filtres) -> dict:
    reponse = http.get("/ressources", params=filtres)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def titres(page: dict) -> list[str]:
    return [r["titre"] for r in page["ressources"]]


# ---- référentiel (US-S6-02, T-S6-04, T-S6-05)


def test_referentiel_complet_et_source_notee(client):
    ref = client.get("/referentiel").json()
    assert "Programmes officiels" in ref["source"]
    assert [c["code"] for c in ref["cycles"]] == [
        "CYCLE_2",
        "CYCLE_3",
        "CYCLE_4",
        "LYCEE",
        "SUPERIEUR",
    ]
    niveaux = {n["code"]: c["code"] for c in ref["cycles"] for n in c["niveaux"]}
    assert set(niveaux) == {n.value for n in NiveauScolaire}  # aucune valeur du S2 perdue
    assert niveaux["6E"] == "CYCLE_3" and niveaux["5E"] == "CYCLE_4"
    assert ref["disciplines"] == [{"code": "MATHEMATIQUES", "libelle": "Mathématiques"}]
    assert {n["cycle"] for n in ref["notions"]} == {"CYCLE_2", "CYCLE_3", "CYCLE_4", "LYCEE"}
    assert "RECURRENCE" in {t["code"] for t in ref["types_raisonnement"]}


def test_niveau_du_profil_relie_au_referentiel(moteur):
    cles = inspect(moteur).get_foreign_keys("profil_apprenant")
    lien = next(c for c in cles if c["name"] == "fk_profil_apprenant_niveau")
    assert lien["referred_table"] == "niveau" and lien["referred_columns"] == ["code"]


def test_profil_apprenant_toujours_accepte_apres_migration(nouveau_client):
    assert apprenant_actif(nouveau_client)["http"].get("/profil").status_code == 200


# ---- catalogue : visiteur et utilisateur connecté (T-S6-08)


def test_visiteur_ne_voit_que_les_ressources_publiques(client):
    page = catalogue(client, limite=100)
    assert page["total"] >= 6
    assert {r["acces"] for r in page["ressources"]} == {"PUBLIC"}
    assert FRACTIONS not in titres(page) and LIVRE not in titres(page)
    assert all(r["accessible"] and r["mention"] == "GRATUIT" for r in page["ressources"])


def test_connecte_voit_tout_avec_la_mention(nouveau_client):
    eleve = apprenant_actif(nouveau_client)
    page = catalogue(eleve["http"], limite=100)
    par_titre = {r["titre"]: r for r in page["ressources"]}
    assert par_titre[FRACTIONS]["mention"] == "GRATUIT" and par_titre[FRACTIONS]["accessible"]
    assert par_titre[LIVRE]["mention"] == "ABONNES" and not par_titre[LIVRE]["accessible"]


def test_compte_non_actif_voit_le_catalogue_sans_y_acceder(nouveau_client):
    compte = creer_compte(nouveau_client)  # profil non complété
    par_titre = {r["titre"]: r for r in catalogue(compte["http"], limite=100)["ressources"]}
    assert par_titre[FRACTIONS]["accessible"] is False


# ---- filtres


def test_filtre_par_niveau_cycle_notion_type(client):
    assert {r["niveau"]["code"] for r in catalogue(client, niveau="4E")["ressources"]} == {"4E"}
    cycle = catalogue(client, cycle="cycle_4", limite=100)["ressources"]
    assert cycle and {r["cycle"]["code"] for r in cycle} == {"CYCLE_4"}
    notion = catalogue(client, notion="C4_PYTHAGORE")
    assert titres(notion) == [PYTHAGORE]
    quiz = catalogue(client, type_ressource="QUIZ")["ressources"]
    assert quiz and {r["type_ressource"] for r in quiz} == {"QUIZ"}


def test_filtre_par_mention(nouveau_client):
    eleve = apprenant_actif(nouveau_client)
    abonnes = catalogue(eleve["http"], mention="ABONNES", limite=100)
    assert LIVRE in titres(abonnes)
    assert {r["mention"] for r in abonnes["ressources"]} == {"ABONNES"}


def test_filtres_invalides_422(client):
    assert client.get("/ressources", params={"niveau": "7E"}).status_code == 422
    assert client.get("/ressources", params={"limite": 0}).status_code == 422


def test_pagination(client):
    tout = catalogue(client, limite=100)
    premiere = catalogue(client, limite=2)
    seconde = catalogue(client, limite=2, decalage=2)
    assert premiere["total"] == tout["total"]
    assert titres(premiere) + titres(seconde) == titres(tout)[:4]


# ---- recherche plein texte


def test_recherche_plein_texte(client):
    assert titres(catalogue(client, q="Pythagore"))[0] == PYTHAGORE
    assert "Démontrer une formule par récurrence" in titres(catalogue(client, q="récurrences"))
    assert "Résoudre une équation du premier degré" in titres(catalogue(client, q="équation"))


def test_recherche_sans_resultat(client):
    page = catalogue(client, q="xylophone quantique")
    assert page["total"] == 0 and page["ressources"] == []
    assert page["message"] == "Aucune ressource ne correspond à votre recherche."


def test_recherche_ne_revele_pas_les_ressources_privees_au_visiteur(client):
    assert catalogue(client, q="fractions")["total"] == 0


# ---- consultation (T-S6-09)


def test_visiteur_consulte_une_ressource_publique(client, moteur):
    reponse = client.get(f"/ressources/{ids_par_titre(moteur)[PYTHAGORE]}")
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["licence"] == LICENCE
    assert "AB = 6 cm" in corps["detail"]["enonce"]
    assert corps["detail"]["type_raisonnement"]["code"] == "DEDUCTIF"


def test_ressource_non_publique_protegee(client, nouveau_client, moteur):
    ids = ids_par_titre(moteur)
    visiteur = client.get(f"/ressources/{ids[FRACTIONS]}")
    assert visiteur.status_code == 401
    assert visiteur.headers["X-Code-Acces"] == "CONNEXION_REQUISE"

    inactif = creer_compte(nouveau_client)["http"].get(f"/ressources/{ids[FRACTIONS]}")
    assert inactif.status_code == 403 and "pas encore activé" in inactif.json()["detail"]

    eleve = apprenant_actif(nouveau_client)["http"]
    fractions = eleve.get(f"/ressources/{ids[FRACTIONS]}")
    assert fractions.status_code == 200 and fractions.json()["detail"]["nombre_questions"] == 5

    livre = eleve.get(f"/ressources/{ids[LIVRE]}")
    assert livre.status_code == 403
    assert livre.headers["X-Code-Acces"] == "ABONNEMENT_REQUIS"


def test_brouillon_et_ressource_inconnue_404(client, moteur):
    with Session(moteur) as session:
        brouillon = Ressource(
            type_ressource=TypeRessource.EXERCICE,
            titre="Brouillon non publié",
            resume="Pas encore relu.",
            id_discipline=session.scalar(select(Discipline.id_discipline)),
            id_niveau=session.scalar(select(Niveau.id_niveau).where(Niveau.code == "4E")),
            acces=NiveauAcces.PUBLIC,
            statut=StatutRessource.BROUILLON,
            licence=LICENCE,
        )
        session.add(brouillon)
        session.commit()
        id_brouillon = brouillon.id_ressource
    assert client.get(f"/ressources/{id_brouillon}").status_code == 404
    assert "Brouillon non publié" not in titres(catalogue(client, limite=100))
    assert client.get(f"/ressources/{uuid4()}").status_code == 404


# ---- jeu de départ (T-S6-10)


def test_jeu_de_depart_idempotent_et_sous_licence(moteur):
    with Session(moteur) as session:
        assert charger(session) == 0  # déjà chargé par la fixture
    ressources = ids_par_titre(moteur)
    assert set(ressources) >= {r["titre"] for r in RESSOURCES}
    # Un cours n'existe que pour les classes de son enseignant (0019), jamais au catalogue.
    assert {r["type"] for r in RESSOURCES} == set(TypeRessource) - {TypeRessource.COURS}
    assert LICENCE.startswith("CC BY-SA") and "original" in LICENCE
