"""Jeu de ressources de départ (Sprint 6, T-S6-10).

Contenus **originaux** rédigés pour AutoPed, sous licence CC BY-SA 4.0 : aucun extrait de
manuel d'éditeur. Le chargement est idempotent (une ressource déjà présente, même titre,
n'est pas recréée).

Sprint 9 : le quiz « Fractions : premiers pas » reçoit ses 5 questions (quiz de test,
T-S9-07, réponses attendues à faire relire par un mathématicien de l'équipe).

Sprint 10 : chaque question du quiz de test reçoit sa correction détaillée en LaTeX
(T-S10-08) ; elle reste « à valider » tant qu'un mathématicien ne l'a pas relue.

Sprint 8 : chaque ressource reçoit ses droits d'auteur (création originale de l'équipe) et
le marqueur indexable si elle est publique, comme une ressource publiée par l'API.

Usage, depuis backend_mathevia, après `alembic upgrade head` :
    python scripts/ressources_depart.py            # base DATABASE_URL (.env)
"""

from __future__ import annotations

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from decimal import Decimal  # noqa: E402

from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.config import parametres  # noqa: E402
from app.models import (  # noqa: E402
    Correction,
    Discipline,
    DroitsAuteur,
    Exercice,
    FicheMethode,
    Livre,
    NatureDroits,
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

LICENCE = "CC BY-SA 4.0 — contenu original AutoPed"
TITULAIRE = "Équipe AutoPed"
SOURCE = "Rédigé par l'équipe AutoPed (aucun manuel d'éditeur)"

RESSOURCES = (
    {
        "type": TypeRessource.EXERCICE,
        "titre": "Calculer l'hypoténuse avec le théorème de Pythagore",
        "resume": "Un triangle rectangle, deux côtés connus : calculer le troisième.",
        "niveau": NiveauScolaire.QUATRIEME,
        "notions": ["C4_PYTHAGORE"],
        "acces": NiveauAcces.PUBLIC,
        "detail": {
            "enonce": "Le triangle ABC est rectangle en A, avec AB = 6 cm et AC = 8 cm. "
            "Calculer la longueur BC.",
            "difficulte": 2,
            "indication": "Dans un triangle rectangle en A : BC² = AB² + AC².",
            "raisonnement": "DEDUCTIF",
        },
    },
    {
        "type": TypeRessource.FICHE_METHODE,
        "titre": "Résoudre une équation du premier degré",
        "resume": "La méthode pas à pas pour isoler l'inconnue, puis vérifier.",
        "niveau": NiveauScolaire.QUATRIEME,
        "notions": ["C4_EQUATIONS", "C4_CALCUL_LITTERAL"],
        "acces": NiveauAcces.PUBLIC,
        "detail": {
            "objectif": "Trouver la valeur de x qui rend l'égalité vraie.",
            "etapes": [
                "Développer et réduire chaque membre de l'équation.",
                "Regrouper les termes en x dans un membre et les nombres dans l'autre.",
                "Diviser les deux membres par le coefficient de x, s'il n'est pas nul.",
                "Vérifier la solution en la remplaçant dans l'équation de départ.",
            ],
        },
    },
    {
        "type": TypeRessource.FICHE_METHODE,
        "titre": "Reconnaître une situation de proportionnalité",
        "resume": "Tableau de valeurs : comment savoir s'il y a proportionnalité.",
        "niveau": NiveauScolaire.SIXIEME,
        "notions": ["C3_PROPORTIONNALITE"],
        "acces": NiveauAcces.PUBLIC,
        "detail": {
            "objectif": "Décider si deux grandeurs sont proportionnelles.",
            "etapes": [
                "Diviser chaque valeur de la seconde ligne par la valeur correspondante "
                "de la première ligne.",
                "Si tous les quotients sont égaux, c'est un tableau de proportionnalité : "
                "ce quotient est le coefficient de proportionnalité.",
                "Sinon, un seul quotient différent suffit pour conclure qu'il n'y a pas "
                "proportionnalité.",
            ],
        },
    },
    {
        "type": TypeRessource.EXERCICE,
        "titre": "Les tables de multiplication en situation",
        "resume": "Un problème de rangées pour utiliser la table de 7.",
        "niveau": NiveauScolaire.CE2,
        "notions": ["C2_MULTIPLICATION"],
        "acces": NiveauAcces.PUBLIC,
        "detail": {
            "enonce": "Une boîte contient 6 rangées de 7 chocolats. "
            "Combien de chocolats y a-t-il dans la boîte ?",
            "difficulte": 1,
            "indication": "Combien de fois 7 chocolats y a-t-il ?",
            "raisonnement": None,
        },
    },
    {
        "type": TypeRessource.EXERCICE,
        "titre": "Démontrer une formule par récurrence",
        "resume": "La somme des n premiers entiers, démontrée par récurrence.",
        "niveau": NiveauScolaire.TERMINALE,
        "notions": ["LY_SUITES"],
        "acces": NiveauAcces.PUBLIC,
        "detail": {
            "enonce": "Démontrer que, pour tout entier naturel n non nul, "
            "1 + 2 + … + n = n(n + 1)/2.",
            "difficulte": 3,
            "indication": "Initialisation pour n = 1, puis supposer la formule vraie au rang n "
            "et ajouter n + 1 aux deux membres.",
            "raisonnement": "RECURRENCE",
        },
    },
    {
        "type": TypeRessource.QUIZ,
        "titre": "Probabilités : expériences aléatoires",
        "resume": "Huit questions pour vérifier le vocabulaire des probabilités.",
        "niveau": NiveauScolaire.TROISIEME,
        "notions": ["C4_PROBABILITES"],
        "acces": NiveauAcces.PUBLIC,
        "detail": {"duree_minutes": 15, "nombre_questions": 8},
    },
    {
        "type": TypeRessource.QUIZ,
        "titre": "Fractions : premiers pas",
        "resume": "Cinq questions sur le partage et l'écriture fractionnaire.",
        "niveau": NiveauScolaire.CM2,
        "notions": ["C3_FRACTIONS"],
        "acces": NiveauAcces.CONNECTE,
        "detail": {"duree_minutes": 10, "nombre_questions": 5},
    },
    {
        "type": TypeRessource.EXERCICE,
        "titre": "Étudier le signe d'un trinôme du second degré",
        "resume": "Racines, discriminant et tableau de signes.",
        "niveau": NiveauScolaire.PREMIERE,
        "notions": ["LY_SECOND_DEGRE"],
        "acces": NiveauAcces.CONNECTE,
        "detail": {
            "enonce": "Étudier le signe de f(x) = x² − 5x + 6 pour tout réel x.",
            "difficulte": 3,
            "indication": "Le discriminant vaut 1 : cherchez les deux racines.",
            "raisonnement": "DISJONCTION_DES_CAS",
        },
    },
    {
        "type": TypeRessource.LIVRE,
        "titre": "Fonctions exponentielle et logarithme",
        "resume": "Un livre complet pour la Terminale : propriétés, limites, études de fonctions.",
        "niveau": NiveauScolaire.TERMINALE,
        "notions": ["LY_EXPONENTIELLE", "LY_LOGARITHME"],
        "acces": NiveauAcces.ABONNE,
        "detail": {"nombre_chapitres": 6, "isbn": None},
    },
)


def _par_code(session: Session, modele, code):
    return session.scalar(select(modele).where(modele.code == code))


QUIZ_DE_TEST = "Fractions : premiers pas"
QUESTIONS_DE_TEST = (
    {
        "type_question": TypeQuestion.QCM,
        "enonce": "Une pizza est partagée en 8 parts égales. Léa en mange 3. "
        "Quelle fraction de la pizza a-t-elle mangée ?",
        "options": ["3/5", "3/8", "8/3", "5/8"],
        "bonnes_reponses": [2],
        "explication": "La pizza compte 8 parts égales (dénominateur), Léa en mange 3 "
        "(numérateur) : 3/8.",
    },
    {
        "type_question": TypeQuestion.NUMERIQUE,
        "enonce": "Donne une valeur approchée de 2/3 au centième près.",
        "valeur_attendue": Decimal("0.665"),
        "tolerance": Decimal("0.005"),  # 0,66 et 0,67 sont acceptées
        "explication": "2/3 = 0,666… ; au centième près : 0,66 (par défaut) ou 0,67 (arrondi).",
    },
    {
        "type_question": TypeQuestion.QCM,
        "enonce": "Quelles fractions sont égales à 1/2 ? (plusieurs réponses)",
        "options": ["2/4", "3/6", "2/3", "5/10"],
        "bonnes_reponses": [1, 2, 4],
        "points": Decimal(2),
        "explication": "2/4, 3/6 et 5/10 : le numérateur est la moitié du dénominateur. "
        "2/3 n'est pas égale à 1/2.",
    },
    {
        "type_question": TypeQuestion.NUMERIQUE,
        "enonce": "Combien valent les 2/5 de 30 ?",
        "valeur_attendue": Decimal(12),
        "tolerance": Decimal(0),
        "explication": "30 ÷ 5 = 6, puis 6 × 2 = 12.",
    },
    {
        "type_question": TypeQuestion.TEXTE_LIBRE,
        "enonce": "Explique avec tes mots pourquoi 2/3 est plus grand que 2/5.",
        "reponse_modele": "Les deux fractions ont le même numérateur. Une unité partagée en "
        "3 donne des parts plus grandes qu'une unité partagée en 5 : 2 parts sur 3 font donc "
        "plus que 2 parts sur 5.",
    },
)


# Corrections détaillées (texte et formules LaTeX entre $…$), dans l'ordre des questions.
CORRECTIONS_DE_TEST = (
    r"La pizza est partagée en $8$ parts égales : le dénominateur est $8$. Léa en mange $3$ :"
    r" le numérateur est $3$. Elle a mangé $\dfrac{3}{8}$ de la pizza."
    r" Attention : $\dfrac{3}{5}$ compterait les parts mangées sur les parts restantes.",
    r"$2 \div 3 = 0{,}666\ldots$ (le chiffre $6$ se répète). Au centième près, on garde deux"
    r" chiffres après la virgule : $0{,}66$ par défaut ou $0{,}67$ en arrondissant, car le"
    r" chiffre suivant ($6$) est supérieur ou égal à $5$.",
    r"Une fraction est égale à $\dfrac{1}{2}$ quand son numérateur est la moitié de son"
    r" dénominateur : $\dfrac{2}{4} = \dfrac{3}{6} = \dfrac{5}{10} = \dfrac{1}{2}$."
    r" En revanche $\dfrac{2}{3}$ n'en fait pas partie : $2 \times 2 = 4 \neq 3$."
    r" Il fallait cocher les trois bonnes réponses pour obtenir les $2$ points.",
    r"Prendre les $\dfrac{2}{5}$ de $30$, c'est partager $30$ en $5$ parts égales puis en"
    r" prendre $2$ : $30 \div 5 = 6$, puis $6 \times 2 = 12$. Donc"
    r" $\dfrac{2}{5} \times 30 = 12$.",
    r"Les deux fractions ont le même numérateur $2$. Partager l'unité en $3$ donne des parts"
    r" plus grandes que la partager en $5$ : $\dfrac{1}{3} > \dfrac{1}{5}$. Deux grandes"
    r" parts valent donc plus que deux petites : $\dfrac{2}{3} > \dfrac{2}{5}$.",
)


def questions_de_test(session: Session) -> None:
    """Idempotent : ajoute les questions si le quiz n'en a aucune, puis les corrections
    manquantes (base chargée avant le Sprint 10)."""
    ressource = session.scalar(select(Ressource).where(Ressource.titre == QUIZ_DE_TEST))
    if ressource is None:
        return
    if not session.scalar(
        select(Question.id_question).where(Question.id_ressource == ressource.id_ressource)
    ):
        for ordre, donnees in enumerate(QUESTIONS_DE_TEST, start=1):
            session.add(Question(id_ressource=ressource.id_ressource, ordre=ordre, **donnees))
        session.flush()
    questions = session.scalars(
        select(Question)
        .where(Question.id_ressource == ressource.id_ressource)
        .order_by(Question.ordre)
    ).all()
    for question, texte in zip(questions, CORRECTIONS_DE_TEST, strict=False):
        if question.correction is None:
            question.correction = Correction(contenu_latex=texte)


def droits_de_depart(id_ressource) -> DroitsAuteur:
    return DroitsAuteur(
        id_ressource=id_ressource,
        nature=NatureDroits.CREATION_ORIGINALE,
        titulaire=TITULAIRE,
        licence=LICENCE,
    )


def charger(session: Session) -> int:
    """Ajoute les ressources absentes, publiées ; renvoie le nombre ajouté."""
    mathematiques = _par_code(session, Discipline, "MATHEMATIQUES")
    ajoutees = 0
    for donnees in RESSOURCES:
        existante = session.scalar(
            select(Ressource.id_ressource).where(Ressource.titre == donnees["titre"])
        )
        if existante:
            if session.get(DroitsAuteur, existante) is None:  # base chargée avant le Sprint 8
                session.add(droits_de_depart(existante))
            continue
        ressource = Ressource(
            type_ressource=donnees["type"],
            titre=donnees["titre"],
            resume=donnees["resume"],
            id_discipline=mathematiques.id_discipline,
            id_niveau=_par_code(session, Niveau, donnees["niveau"]).id_niveau,
            acces=donnees["acces"],
            statut=StatutRessource.PUBLIE,
            licence=LICENCE,
            source=SOURCE,
            date_publication=maintenant(),
            indexable=donnees["acces"] is NiveauAcces.PUBLIC,
        )
        ressource.notions = [_par_code(session, Notion, code) for code in donnees["notions"]]
        session.add(ressource)
        session.flush()
        session.add(droits_de_depart(ressource.id_ressource))
        detail = dict(donnees["detail"])
        if donnees["type"] is TypeRessource.EXERCICE:
            code = detail.pop("raisonnement")
            raisonnement = _par_code(session, TypeRaisonnement, code) if code else None
            session.add(
                Exercice(
                    id_ressource=ressource.id_ressource,
                    id_type_raisonnement=raisonnement.id_type_raisonnement
                    if raisonnement
                    else None,
                    **detail,
                )
            )
        else:
            modele = {
                TypeRessource.FICHE_METHODE: FicheMethode,
                TypeRessource.QUIZ: Quiz,
                TypeRessource.LIVRE: Livre,
            }[donnees["type"]]
            session.add(modele(id_ressource=ressource.id_ressource, **detail))
        ajoutees += 1
    session.flush()
    questions_de_test(session)
    return ajoutees


def main() -> None:
    moteur = create_engine(parametres.url_base_donnees)
    try:
        with Session(moteur) as session:
            ajoutees = charger(session)
            session.commit()
        print(f"{ajoutees} ressource(s) ajoutée(s) ({len(RESSOURCES)} au total dans le jeu).")
    finally:
        moteur.dispose()


if __name__ == "__main__":
    main()
