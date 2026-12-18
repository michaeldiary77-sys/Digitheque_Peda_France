"""Rapport d'activité d'un établissement sur une période (ET-04, ADR-31).

Calculé à la demande, rien n'est enregistré. Mêmes règles que les indicateurs (ADR-29) :
résultats **moyens**, jamais ceux d'un élève, et seulement à partir de `EFFECTIF_MIN` élèves.
Les totaux n'additionnent que les classes affichées : on ne peut pas retrouver une petite
classe masquée par soustraction. La réussite porte sur tous les quiz terminés pendant la
période ; la période précédente a la même durée.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Abonnement,
    Affectation,
    Copie,
    Etablissement,
    Groupe,
    Notion,
    Place,
    RessourceNotion,
    StatutTentative,
    TentativeQuiz,
)
from app.services import equipe, groupes, suivi_eleve
from app.services.authentification import maintenant
from app.services.conception import ErreurConception
from app.services.equipe import EFFECTIF_MIN
from app.services.facture_pdf import PARIS
from app.services.groupes import LigneNotion, pourcentage
from app.services.pdf import Page, assembler
from app.services.places import EN_VIGUEUR

JOURS_PAR_DEFAUT = 30
JOURS_MAX = 366
PREMIERE_DATE = date(2020, 1, 1)


@dataclass(frozen=True)
class Periode:
    """Jours entiers, heure de Paris, bornes comprises."""

    debut: date
    fin: date

    @property
    def bornes(self) -> tuple[datetime, datetime]:
        return (
            datetime.combine(self.debut, time(), PARIS),
            datetime.combine(self.fin + timedelta(days=1), time(), PARIS),
        )

    @property
    def precedente(self) -> Periode:
        jours = self.fin - self.debut
        fin = self.debut - timedelta(days=1)
        return Periode(fin - jours, fin)


def periode(debut: date | None, fin: date | None) -> Periode:
    fin = fin or maintenant().astimezone(PARIS).date()
    if fin.year > 2100 or fin < PREMIERE_DATE:
        raise ErreurConception("Date de fin incorrecte.", 422)
    debut = debut or fin - timedelta(days=JOURS_PAR_DEFAUT - 1)
    if debut > fin:
        raise ErreurConception("La date de début doit précéder la date de fin.", 422)
    if debut < PREMIERE_DATE:
        raise ErreurConception("La période commence au plus tôt en 2020.", 422)
    if (fin - debut).days >= JOURS_MAX:
        raise ErreurConception("La période ne peut pas dépasser un an.", 422)
    return Periode(debut, fin)


@dataclass(frozen=True)
class Mesures:
    """None : moins de `EFFECTIF_MIN` élèves concernés."""

    actifs: int | None  # au moins un quiz terminé ou une copie rendue
    quiz_termines: int | None
    copies_rendues: int | None
    copies_corrigees: int | None
    reussite: int | None
    reussite_precedente: int | None


@dataclass(frozen=True)
class LigneClasse:
    groupe: Groupe
    enseignant: str
    eleves: int
    travaux_donnes: int
    mesures: Mesures
    a_renforcer: list[str]


@dataclass(frozen=True)
class Rapport:
    etablissement: Etablissement
    periode: Periode
    enseignants: int
    eleves: int
    places: int | None  # None : pas d'abonnement en cours
    places_attribuees: int | None
    travaux_donnes: int
    mesures: Mesures
    classes: list[LigneClasse]


@dataclass(frozen=True)
class _Quiz:
    nombre: int
    score: Decimal
    score_max: Decimal


def _quiz(session: Session, ids: set[UUID], p: Periode) -> dict[UUID, _Quiz]:
    debut, fin = p.bornes
    lignes = session.execute(
        select(
            TentativeQuiz.id_apprenant,
            func.count(),
            func.sum(TentativeQuiz.score),
            func.sum(TentativeQuiz.score_max),
        )
        .where(
            TentativeQuiz.id_apprenant.in_(ids),
            TentativeQuiz.statut == StatutTentative.TERMINEE,
            TentativeQuiz.date_fin >= debut,
            TentativeQuiz.date_fin < fin,
        )
        .group_by(TentativeQuiz.id_apprenant)
    )
    return {uid: _Quiz(n, score, maxi) for uid, n, score, maxi in lignes}


def _copies(
    session: Session, ids_groupes: list[UUID], p: Periode
) -> dict[UUID, dict[UUID, tuple[int, int]]]:
    """{classe: {élève: (copies rendues, dont corrigées)}}"""
    debut, fin = p.bornes
    resultat: dict[UUID, dict[UUID, tuple[int, int]]] = defaultdict(dict)
    for id_groupe, uid, rendues, corrigees in session.execute(
        select(
            Affectation.id_groupe,
            Copie.id_apprenant,
            func.count(),
            func.count(Copie.date_correction),
        )
        .join(Affectation, Affectation.id_affectation == Copie.id_affectation)
        .where(
            Affectation.id_groupe.in_(ids_groupes),
            Copie.date_rendu >= debut,
            Copie.date_rendu < fin,
        )
        .group_by(Affectation.id_groupe, Copie.id_apprenant)
    ):
        resultat[id_groupe][uid] = (rendues, corrigees)
    return resultat


def _notions(session: Session, ids: set[UUID], p: Periode) -> dict[UUID, list[LigneNotion]]:
    debut, fin = p.bornes
    resultat: dict[UUID, list[LigneNotion]] = defaultdict(list)
    for uid, *ligne in session.execute(
        select(
            TentativeQuiz.id_apprenant,
            Notion.code,
            Notion.libelle,
            func.sum(TentativeQuiz.score),
            func.sum(TentativeQuiz.score_max),
            func.count(),
        )
        .join(RessourceNotion, RessourceNotion.id_ressource == TentativeQuiz.id_ressource)
        .join(Notion, Notion.id_notion == RessourceNotion.id_notion)
        .where(
            TentativeQuiz.id_apprenant.in_(ids),
            TentativeQuiz.statut == StatutTentative.TERMINEE,
            TentativeQuiz.date_fin >= debut,
            TentativeQuiz.date_fin < fin,
        )
        .group_by(TentativeQuiz.id_apprenant, Notion.code, Notion.libelle)
    ):
        resultat[uid].append(LigneNotion(*ligne))
    return resultat


def _reussite(quiz: dict[UUID, _Quiz], ids: set[UUID]) -> int | None:
    lignes = [quiz[uid] for uid in ids if uid in quiz]
    if len(lignes) < EFFECTIF_MIN:
        return None
    return pourcentage(
        sum((q.score for q in lignes), Decimal(0)), sum((q.score_max for q in lignes), Decimal(0))
    )


def _places(session: Session, etablissement: Etablissement) -> tuple[int | None, int | None]:
    abonnement = session.scalars(
        select(Abonnement)
        .where(
            Abonnement.id_etablissement == etablissement.id_etablissement,
            Abonnement.statut.in_(EN_VIGUEUR),
        )
        .limit(1)
    ).first()
    if abonnement is None:
        return None, None
    return session.execute(
        select(func.count(), func.count(Place.id_utilisateur)).where(
            Place.id_abonnement == abonnement.id_abonnement
        )
    ).one()


def rapport(session: Session, etablissement: Etablissement, p: Periode) -> Rapport:
    classes = equipe.classes(session, etablissement)
    ids_groupes = [g.id_groupe for g, _ in classes]
    membres = {g.id_groupe: groupes.membres(session, g) for g, _ in classes}
    uniques = {m.id_utilisateur: m for liste in membres.values() for m in liste}
    visibles = {uid for uid, m in uniques.items() if groupes.donnees_visibles(session, m)}

    quiz, avant = _quiz(session, visibles, p), _quiz(session, visibles, p.precedente)
    copies = _copies(session, ids_groupes, p)
    notions = _notions(session, visibles, p)
    debut, fin = p.bornes
    travaux = {
        id_groupe: nombre
        for id_groupe, nombre in session.execute(
            select(Affectation.id_groupe, func.count())
            .where(
                Affectation.id_groupe.in_(ids_groupes),
                Affectation.date_affectation >= debut,
                Affectation.date_affectation < fin,
            )
            .group_by(Affectation.id_groupe)
        )
    }

    lignes = []
    montres: set[UUID] = set()  # élèves des classes assez grandes
    notes: set[UUID] = set()  # élèves des classes dont la réussite est affichée
    notes_avant: set[UUID] = set()
    actifs: set[UUID] = set()
    total_rendues = total_corrigees = 0
    for groupe, enseignant in classes:
        ids = {m.id_utilisateur for m in membres[groupe.id_groupe]} & visibles
        rendues = {u: c for u, c in copies[groupe.id_groupe].items() if u in ids}
        mesures = Mesures(None, None, None, None, None, None)
        faibles: list[str] = []
        if len(ids) >= EFFECTIF_MIN:
            classe_active = {u for u in ids if u in quiz or u in rendues}
            mesures = Mesures(
                actifs=len(classe_active),
                quiz_termines=sum(quiz[u].nombre for u in ids if u in quiz),
                copies_rendues=sum(r for r, _ in rendues.values()),
                copies_corrigees=sum(c for _, c in rendues.values()),
                reussite=_reussite(quiz, ids),
                reussite_precedente=_reussite(avant, ids),
            )
            montres |= ids
            actifs |= classe_active
            total_rendues += mesures.copies_rendues
            total_corrigees += mesures.copies_corrigees
            if mesures.reussite is not None:
                notes |= ids
            if mesures.reussite_precedente is not None:
                notes_avant |= ids
            communes = groupes.progression_du_groupe({u: notions[u] for u in ids if u in notions})
            faibles = [
                n.libelle
                for n in suivi_eleve.a_renforcer([n for n, nb in communes if nb >= EFFECTIF_MIN])
            ][:3]
        lignes.append(
            LigneClasse(
                groupe=groupe,
                enseignant=f"{enseignant.prenom} {enseignant.nom}",
                eleves=len(membres[groupe.id_groupe]),
                travaux_donnes=travaux.get(groupe.id_groupe, 0),
                mesures=mesures,
                a_renforcer=faibles,
            )
        )

    vide = not montres
    places, attribuees = _places(session, etablissement)
    return Rapport(
        etablissement=etablissement,
        periode=p,
        enseignants=sum(
            m.date_acceptation is not None for m in equipe.equipe(session, etablissement)
        ),
        eleves=len(uniques),
        places=places,
        places_attribuees=attribuees,
        travaux_donnes=sum(travaux.values()),
        mesures=Mesures(
            actifs=None if vide else len(actifs),
            quiz_termines=None if vide else sum(q.nombre for u, q in quiz.items() if u in montres),
            copies_rendues=None if vide else total_rendues,
            copies_corrigees=None if vide else total_corrigees,
            reussite=_reussite(quiz, notes),
            reussite_precedente=_reussite(avant, notes_avant),
        ),
        classes=lignes,
    )


# ---- PDF


def _valeur(valeur: int | None, unite: str = "") -> str:
    return "non affiché" if valeur is None else f"{valeur}{unite}"


def _evolution(m: Mesures) -> str:
    if m.reussite is None:
        return "non affichée"
    if m.reussite_precedente is None:
        return f"{m.reussite} %"
    ecart = m.reussite - m.reussite_precedente
    return f"{m.reussite} % ({ecart:+d} points, période précédente : {m.reussite_precedente} %)"


def pdf(r: Rapport) -> bytes:
    jours = f"du {r.periode.debut:%d/%m/%Y} au {r.periode.fin:%d/%m/%Y}"
    page = Page()
    page.ligne("Rapport d'activité", taille=18, gras=True)
    page.bloc(r.etablissement.nom, largeur=70, taille=13, gras=True)
    page.ligne(f"Période {jours}")
    page.ligne()
    lignes = [
        ("Enseignants", str(r.enseignants)),
        ("Classes", str(len(r.classes))),
        ("Élèves", str(r.eleves)),
        ("Élèves actifs", _valeur(r.mesures.actifs)),
        ("Travaux donnés", str(r.travaux_donnes)),
        ("Quiz terminés", _valeur(r.mesures.quiz_termines)),
        ("Copies rendues", _valeur(r.mesures.copies_rendues)),
        ("Copies corrigées", _valeur(r.mesures.copies_corrigees)),
        ("Réussite aux quiz", _evolution(r.mesures)),
    ]
    if r.places is not None:
        lignes.append(("Places attribuées", f"{r.places_attribuees} sur {r.places}"))
    for libelle, valeur in lignes:
        page.ecrire(libelle)
        page.ligne(valeur, x=200, gras=True)
    page.ligne()
    page.ligne("Classes", taille=14, gras=True)
    if not r.classes:
        page.ligne("Aucune classe pour le moment.")
    for c in r.classes:
        page.reserver(90)
        m = c.mesures
        page.bloc(f"{c.groupe.nom} - {c.enseignant}", largeur=85, taille=11, gras=True)
        page.ligne(f"Élèves : {c.eleves}. Travaux donnés : {c.travaux_donnes}.")
        if m.actifs is None:
            page.ligne(f"Résultats non affichés : moins de {EFFECTIF_MIN} élèves.")
        else:
            page.ligne(
                f"Élèves actifs : {m.actifs}. Quiz terminés : {m.quiz_termines}. "
                f"Copies rendues : {m.copies_rendues}, dont corrigées : {m.copies_corrigees}."
            )
            page.ligne(f"Réussite aux quiz : {_evolution(m)}")
        if c.a_renforcer:
            page.bloc(f"À renforcer : {', '.join(c.a_renforcer)}")
        page.ligne()
    page.reserver(60)
    page.bloc(
        f"Les résultats sont des moyennes, affichées à partir de {EFFECTIF_MIN} élèves. Les totaux "
        "ne comptent que les classes affichées. La réussite porte sur tous les quiz terminés "
        "pendant la période. Aucun résultat d'élève ne figure dans ce rapport.",
        taille=9,
        largeur=105,
    )
    return assembler(page.pages(), f"Rapport d'activité {jours}")
