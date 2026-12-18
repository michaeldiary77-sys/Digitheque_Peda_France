"""Charge dans PostgreSQL les chapitres rédigés dans `contenus/` (ADR-30).

Un fichier TOML par chapitre : un cours, des exercices corrigés et un quiz. Format et conseils
de rédaction : `contenus/README.md`.

- Tout est vérifié avant la première écriture : un fichier faux arrête le chargement.
- Le script se relance sans doublon. Une ressource se reconnaît à son type, son niveau et son
  titre : le texte corrigé dans un fichier remplace celui de la base.
- Les questions d'un quiz déjà commencé par un élève ne changent plus : elles sont gardées et
  le script le signale. Seule exception : l'ajout ou le retrait d'une figure, qui ne change
  ni la question ni les réponses.

Usage, depuis backend_mathevia, après `alembic upgrade head` :
    python scripts/charger_contenus.py             # base DATABASE_URL (.env)
    python scripts/charger_contenus.py --verifier  # contrôle des fichiers seulement, sans base
"""

from __future__ import annotations

import re
import sys
import tomllib
from collections import Counter
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Annotated

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from pydantic import (  # noqa: E402
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)
from sqlalchemy import create_engine, delete, func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.config import parametres  # noqa: E402
from app.models import (  # noqa: E402
    Correction,
    Cours,
    Discipline,
    DroitsAuteur,
    Exercice,
    Niveau,
    NiveauAcces,
    NiveauScolaire,
    Notion,
    Question,
    Quiz,
    Ressource,
    StatutRessource,
    TypeQuestion,
    TypeRaisonnement,
    TypeRessource,
)
from app.services.authentification import maintenant  # noqa: E402
from app.services.quiz import deja_joue  # noqa: E402
from scripts.ressources_depart import LICENCE, droits_de_depart  # noqa: E402

DOSSIER = RACINE / "contenus"
VERROU = 30  # ADR-30
# Une figure, seule sur sa ligne : ![description](nom), dessinée par scripts/dessiner_figures.py
FIGURE = re.compile(r"^!\[[^\]\n$*]+\]\(([a-z0-9-]+)\)$", re.MULTILINE)

Texte = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Titre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class ContenuInvalide(Exception):
    """Fichier mal rédigé, ou notion absente du référentiel."""


# ---- format des fichiers


class Bloc(BaseModel):
    model_config = ConfigDict(extra="forbid")  # une faute de frappe dans un champ est signalée


class BlocCours(Bloc):
    titre: Titre
    resume: Texte
    contenu: Texte


class BlocExercice(Bloc):
    titre: Titre
    resume: Texte
    difficulte: int = Field(ge=1, le=5)
    enonce: Texte
    corrige: Texte
    indication: Texte | None = None
    raisonnement: str | None = None


class BlocQuestion(Bloc):
    type: TypeQuestion
    enonce: Texte
    correction: Annotated[Texte, Field(max_length=10000)]
    options: list[Texte] | None = None
    bonnes_reponses: list[int] | None = None  # numéros des options, à partir de 1
    valeur_attendue: Decimal | None = None
    tolerance: Decimal | None = Field(default=None, ge=0)
    reponse_modele: Texte | None = None
    points: Decimal = Field(default=Decimal(1), gt=0)

    @model_validator(mode="after")
    def complete(self) -> BlocQuestion:
        if self.type is TypeQuestion.QCM:
            if not self.options or len(self.options) < 2 or not self.bonnes_reponses:
                raise ValueError("un QCM demande au moins 2 options et 1 bonne réponse")
            if len(set(self.options)) != len(self.options):
                raise ValueError("deux options sont identiques")
            if not set(self.bonnes_reponses) <= set(range(1, len(self.options) + 1)):
                raise ValueError("bonnes_reponses : numéros des options, à partir de 1")
        elif self.options or self.bonnes_reponses:
            raise ValueError("options et bonnes_reponses sont réservées aux QCM")
        if self.type is TypeQuestion.NUMERIQUE:
            if self.valeur_attendue is None:
                raise ValueError("une question numérique demande valeur_attendue")
            self.tolerance = self.tolerance or Decimal(0)
        elif self.valeur_attendue is not None or self.tolerance is not None:
            raise ValueError("valeur_attendue et tolerance sont réservées au type NUMERIQUE")
        return self

    def colonnes(self) -> dict:
        return {
            "type_question": self.type,
            "enonce": self.enonce,
            "options": self.options,
            "bonnes_reponses": sorted(self.bonnes_reponses) if self.bonnes_reponses else None,
            "valeur_attendue": self.valeur_attendue,
            "tolerance": self.tolerance,
            "reponse_modele": self.reponse_modele,
            "points": self.points,
        }


class BlocQuiz(Bloc):
    titre: Titre
    resume: Texte
    duree_minutes: int = Field(ge=1, le=240)
    questions: list[BlocQuestion] = Field(min_length=1)


class Chapitre(Bloc):
    niveau: NiveauScolaire
    notions: list[str] = Field(min_length=1)
    acces: NiveauAcces = NiveauAcces.CONNECTE
    cours: BlocCours
    exercices: list[BlocExercice] = Field(min_length=1)
    quiz: BlocQuiz

    @model_validator(mode="after")
    def formules_et_figures(self) -> Chapitre:
        """Un `$` oublié casserait tout le reste du texte à l'affichage."""
        for texte in textes(self.model_dump()):
            if texte.count("$") % 2:
                raise ValueError(f"nombre impair de « $ » : {texte[:70]!r}")
            if texte.count("![") != len(FIGURE.findall(texte)):
                raise ValueError(f"figure mal écrite : {texte[texte.index('![') :][:70]!r}")
        return self


def textes(valeur):
    if isinstance(valeur, str):
        yield valeur
    elif isinstance(valeur, dict | list):
        for v in valeur.values() if isinstance(valeur, dict) else valeur:
            yield from textes(v)


def sans_figures(texte: str) -> str:
    return FIGURE.sub("", texte).strip()


def lire_chapitres(dossier: Path = DOSSIER) -> list[Chapitre]:
    chapitres, vus = [], set()
    for fichier in sorted(dossier.glob("*/*.toml")):
        nom = fichier.relative_to(dossier)
        try:
            chapitre = Chapitre.model_validate(tomllib.loads(fichier.read_text("utf-8")))
        except (tomllib.TOMLDecodeError, ValidationError) as erreur:
            raise ContenuInvalide(f"{nom} : {erreur}") from erreur
        cles = [("COURS", chapitre.cours.titre), ("QUIZ", chapitre.quiz.titre)]
        cles += [("EXERCICE", e.titre) for e in chapitre.exercices]
        for genre, titre in cles:
            cle = (genre, chapitre.niveau, titre)
            if cle in vus:
                raise ContenuInvalide(f"{nom} : titre déjà utilisé pour ce niveau : {titre}")
            vus.add(cle)
        chapitres.append(chapitre)
    return chapitres


# ---- chargement


def par_code(session: Session, modele, code):
    ligne = session.scalar(select(modele).where(modele.code == code))
    if ligne is None:
        raise ContenuInvalide(f"Code absent du référentiel ({modele.__tablename__}) : {code}")
    return ligne


class Chargeur:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.bilan: Counter[str] = Counter()
        self.avertissements: list[str] = []
        self.ressources: list[Ressource] = []
        self.discipline = par_code(session, Discipline, "MATHEMATIQUES")

    def ressource(self, chapitre: Chapitre, genre: TypeRessource, bloc) -> Ressource:
        """Crée ou retrouve la ressource ; les contenus des utilisateurs ne sont jamais touchés."""
        niveau = par_code(self.session, Niveau, chapitre.niveau)
        ressource = self.session.scalar(
            select(Ressource).where(
                Ressource.id_auteur.is_(None),
                Ressource.statut == StatutRessource.PUBLIE,
                Ressource.type_ressource == genre,
                Ressource.id_niveau == niveau.id_niveau,
                Ressource.titre == bloc.titre,
            )
        )
        if ressource is None:
            ressource = Ressource(
                type_ressource=genre,
                titre=bloc.titre,
                id_discipline=self.discipline.id_discipline,
                id_niveau=niveau.id_niveau,
                statut=StatutRessource.PUBLIE,
                date_publication=maintenant(),
            )
            self.session.add(ressource)
            self.bilan["ajoutées"] += 1
        else:
            self.bilan["déjà présentes"] += 1
        ressource.resume = bloc.resume
        ressource.acces = chapitre.acces
        ressource.indexable = chapitre.acces is NiveauAcces.PUBLIC
        ressource.licence = LICENCE
        ressource.source = (
            f"Rédigé avec l'aide d'une IA, d'après le programme de Madagascar ({niveau.libelle})"
        )
        ressource.notions = [par_code(self.session, Notion, code) for code in chapitre.notions]
        self.session.flush()
        if self.session.get(DroitsAuteur, ressource.id_ressource) is None:
            self.session.add(droits_de_depart(ressource.id_ressource))
        self.ressources.append(ressource)
        return ressource

    def dater(self) -> None:
        """Le catalogue montre d'abord le plus récent : une seconde d'écart par ressource lui
        fait suivre l'ordre des chapitres. Sans nouveauté, les dates ne bougent pas."""
        if self.bilan["ajoutées"]:
            debut = maintenant()
            for rang, ressource in enumerate(self.ressources):
                ressource.date_publication = debut - timedelta(seconds=rang)
            self.session.flush()

    def detail(self, modele, ressource: Ressource, **colonnes) -> None:
        ligne = self.session.get(modele, ressource.id_ressource)
        if ligne is None:
            self.session.add(modele(id_ressource=ressource.id_ressource, **colonnes))
        else:
            for nom, valeur in colonnes.items():
                setattr(ligne, nom, valeur)
        self.session.flush()

    def chapitre(self, chapitre: Chapitre) -> None:
        cours = self.ressource(chapitre, TypeRessource.COURS, chapitre.cours)
        self.detail(Cours, cours, contenu=chapitre.cours.contenu)
        for bloc in chapitre.exercices:
            raisonnement = bloc.raisonnement and par_code(
                self.session, TypeRaisonnement, bloc.raisonnement
            )
            self.detail(
                Exercice,
                self.ressource(chapitre, TypeRessource.EXERCICE, bloc),
                enonce=bloc.enonce,
                difficulte=bloc.difficulte,
                indication=bloc.indication,
                corrige=bloc.corrige,
                id_type_raisonnement=raisonnement.id_type_raisonnement if raisonnement else None,
            )
        quiz = self.ressource(chapitre, TypeRessource.QUIZ, chapitre.quiz)
        self.detail(Quiz, quiz, duree_minutes=chapitre.quiz.duree_minutes)
        self.questions(quiz, chapitre.quiz.questions)

    def questions(self, quiz: Ressource, blocs: list[BlocQuestion]) -> None:
        ident = quiz.id_ressource
        anciennes = list(
            self.session.scalars(
                select(Question).where(Question.id_ressource == ident).order_by(Question.ordre)
            )
        )
        identiques = len(anciennes) == len(blocs) and all(
            getattr(question, nom) == valeur
            or (nom == "enonce" and sans_figures(question.enonce) == sans_figures(valeur))
            for question, bloc in zip(anciennes, blocs, strict=True)
            for nom, valeur in bloc.colonnes().items()
        )
        if not identiques:
            if deja_joue(self.session, ident):
                self.avertissements.append(
                    f"« {quiz.titre} » : des élèves l'ont joué, ses questions sont gardées."
                )
                return
            self.session.execute(delete(Question).where(Question.id_ressource == ident))
            self.session.expire_all()
            anciennes = [
                Question(id_ressource=ident, ordre=ordre, **bloc.colonnes())
                for ordre, bloc in enumerate(blocs, start=1)
            ]
            self.session.add_all(anciennes)
        for question, bloc in zip(anciennes, blocs, strict=True):
            question.enonce = bloc.enonce  # au plus une figure de différence : les réponses restent
            question.explication = bloc.correction  # montrée tout de suite en entraînement
            if question.correction is None:
                question.correction = Correction(contenu_latex=bloc.correction)
            elif question.correction.contenu_latex != bloc.correction:
                question.correction.contenu_latex = bloc.correction
                question.correction.id_validateur = None  # texte nouveau : à revalider
                question.correction.date_validation = None
        self.session.get(Quiz, ident).nombre_questions = len(blocs)
        self.session.flush()


def charger(session: Session, dossier: Path = DOSSIER) -> Chargeur:
    chapitres = lire_chapitres(dossier)
    chargeur = Chargeur(session)
    for chapitre in chapitres:
        chargeur.chapitre(chapitre)
    chargeur.dater()
    return chargeur


def charger_base(url: str) -> str:
    """Charge et valide la transaction ; renvoie le bilan. Un verrou évite que deux instances
    de l'API qui démarrent ensemble créent les ressources deux fois."""
    moteur = create_engine(url)
    try:
        with Session(moteur) as session:
            session.execute(select(func.pg_advisory_xact_lock(VERROU)))
            chargeur = charger(session)
            session.commit()
    finally:
        moteur.dispose()
    bilan = chargeur.bilan
    lignes = [f"{bilan['ajoutées']} ressource(s) ajoutée(s), {bilan['déjà présentes']} à jour."]
    return "\n".join(lignes + [f"Attention : {a}" for a in chargeur.avertissements])


def main() -> int:
    try:
        if "--verifier" in sys.argv[1:]:
            print(f"{len(lire_chapitres())} chapitre(s) bien formé(s).")
            return 0
        print(charger_base(parametres.url_base_donnees))
    except ContenuInvalide as erreur:
        print(f"Rien n'a été chargé. {erreur}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
