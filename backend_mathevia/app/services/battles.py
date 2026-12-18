"""Battles de mathématiques (BT-01 à BT-05, ADR-32).

- **Duel** : deux élèves du même niveau, cinq questions tirées des quiz publiés de ce niveau.
  Public (le premier adversaire disponible) ou privé (un code à donner à un camarade).
- **Battle de classe** : lancée par l'enseignant sur un de ses quiz, chacun pour soi ou en deux
  équipes.

Chacun joue quand il veut avant la date limite. Les questions et leur ordre sont les mêmes pour
tous. Le temps est mesuré par le serveur ; une minute par question. Une réponse juste vaut 100
points, plus un bonus de rapidité de 50 points au plus. La rédaction et la rigueur ne sont pas
notées (il faudrait une correction humaine ou par IA). Les points d'une Battle ne comptent pas
dans la progression scolaire.

Un élève ne joue que s'il l'a choisi, sous un pseudonyme donné par la plateforme : aucun texte
libre, aucun nom affiché aux autres élèves.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.orm import Session, aliased

from app.models import (
    AppartenanceGroupe,
    Battle,
    FormatBattle,
    Groupe,
    JoueurBattle,
    Niveau,
    NiveauAcces,
    ParticipationBattle,
    ProfilApprenant,
    Question,
    QuestionBattle,
    ReponseBattle,
    Ressource,
    StatutCompte,
    StatutRessource,
    TypeQuestion,
    TypeRessource,
    Utilisateur,
)
from app.services import groupes
from app.services.authentification import maintenant
from app.services.conception import ErreurConception
from app.services.facture_pdf import PARIS
from app.services.quiz import lire_reponse

QUESTIONS_DUEL = 5
QUESTIONS_CLASSE_MIN = 3
QUESTIONS_CLASSE_MAX = 10
LIMITE_MS = 60_000  # par question
MARGE_MS = 3_000  # trajet de la réponse
POINTS_JUSTE = 100
BONUS_RAPIDITE = 50
DUREE_DUEL = timedelta(hours=24)
DUELS_PAR_JOUR = 10
CONSERVATION = timedelta(days=365)
EN_JEU = timedelta(minutes=15)
CLASSEMENT_TAILLE = 20
RECENTES = 10

CORRIGEABLES = (TypeQuestion.QCM, TypeQuestion.NUMERIQUE)
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sans I, L, O, 0, 1
ANIMAUX = (
    "Renard Lynx Dauphin Faucon Koala Panda Tigre Castor Colibri Hibou Dragon Loup Ours Zèbre "
    "Gecko Puma Narval Cobra Jaguar Pingouin"
).split()
QUALITES = (
    "Agile Malin Rapide Brave Calme Curieux Futé Habile Joyeux Lucide Rusé Solide Vif Zélé "
    "Audacieux Patient"
).split()


class EtatJoueur(StrEnum):
    A_JOUER = "A_JOUER"
    EN_COURS = "EN_COURS"
    FINI = "FINI"


def etat(p: ParticipationBattle) -> EtatJoueur:
    if p.date_fin is not None:
        return EtatJoueur.FINI
    return EtatJoueur.A_JOUER if p.date_debut is None else EtatJoueur.EN_COURS


# ---- joueur (participation volontaire, BT-05)


def joueur(session: Session, apprenant: Utilisateur) -> JoueurBattle:
    """Verrouillé : deux demandes simultanées du même élève se suivent."""
    ligne = session.scalars(
        select(JoueurBattle)
        .where(JoueurBattle.id_apprenant == apprenant.id_utilisateur)
        .with_for_update()
    ).first()
    if ligne is None:
        raise ErreurConception("Choisissez d'abord votre pseudonyme.", 409)
    return ligne


def nouveau_pseudonyme(session: Session) -> str:
    while True:
        numero = secrets.randbelow(900) + 100
        pseudo = f"{secrets.choice(ANIMAUX)} {secrets.choice(QUALITES)} {numero}"
        if not session.scalar(select(JoueurBattle).where(JoueurBattle.pseudonyme == pseudo)):
            return pseudo


def participer(session: Session, apprenant: Utilisateur) -> JoueurBattle:
    """S'inscrire aux Battles, ou tirer un autre pseudonyme."""
    ligne = session.get(JoueurBattle, apprenant.id_utilisateur)
    pseudo = nouveau_pseudonyme(session)
    if ligne is None:
        ligne = JoueurBattle(id_apprenant=apprenant.id_utilisateur, pseudonyme=pseudo)
        session.add(ligne)
    else:
        ligne.pseudonyme = pseudo
    session.flush()
    return ligne


def quitter(session: Session, id_apprenant: UUID) -> None:
    """Ne plus participer : pseudonyme, participations et points sont effacés."""
    session.execute(delete(JoueurBattle).where(JoueurBattle.id_apprenant == id_apprenant))


# ---- création


def mon_niveau(session: Session, apprenant: Utilisateur) -> Niveau:
    profil = session.get(ProfilApprenant, apprenant.id_utilisateur)
    if profil is None:
        raise ErreurConception("Complétez d'abord votre profil.", 409)
    return session.scalars(select(Niveau).where(Niveau.code == profil.niveau)).one()


def _questions_du_niveau(id_niveau: UUID):
    """Quiz ouverts à tout compte : un duel ne dépend pas d'un abonnement."""
    return (
        select(Question.id_question)
        .join(Ressource, Ressource.id_ressource == Question.id_ressource)
        .where(
            Ressource.type_ressource == TypeRessource.QUIZ,
            Ressource.statut == StatutRessource.PUBLIE,
            Ressource.acces != NiveauAcces.ABONNE,
            Ressource.id_niveau == id_niveau,
            Question.type_question.in_(CORRIGEABLES),
        )
    )


def duel_possible(session: Session, niveau: Niveau) -> bool:
    ids = session.scalars(_questions_du_niveau(niveau.id_niveau).limit(QUESTIONS_DUEL)).all()
    return len(ids) == QUESTIONS_DUEL


def _creer(session: Session, battle: Battle, ids_questions: list[UUID]) -> Battle:
    session.add(battle)
    session.flush()
    session.add_all(
        QuestionBattle(id_battle=battle.id_battle, id_question=ident, ordre=ordre)
        for ordre, ident in enumerate(ids_questions, start=1)
    )
    session.flush()
    return battle


def _inscrire(session: Session, battle: Battle, id_apprenant: UUID, equipe: int | None = None):
    session.add(
        ParticipationBattle(id_battle=battle.id_battle, id_apprenant=id_apprenant, equipe=equipe)
    )
    session.flush()


def _verifier_quota(session: Session, id_apprenant: UUID) -> None:
    recents = session.scalar(
        select(func.count())
        .select_from(ParticipationBattle)
        .join(Battle, Battle.id_battle == ParticipationBattle.id_battle)
        .where(
            ParticipationBattle.id_apprenant == id_apprenant,
            Battle.format == FormatBattle.DUEL,
            ParticipationBattle.date_inscription > maintenant() - timedelta(days=1),
        )
    )
    if recents >= DUELS_PAR_JOUR:
        raise ErreurConception(f"{DUELS_PAR_JOUR} duels par jour au maximum : revenez demain.", 429)


def _adversaire(session: Session, niveau: Niveau, id_apprenant: UUID) -> Battle | None:
    """Duel public du même niveau où il manque un joueur, le plus ancien d'abord."""
    p = aliased(ParticipationBattle)
    inscrits = select(func.count()).where(p.id_battle == Battle.id_battle).scalar_subquery()
    battle = session.scalars(
        select(Battle)
        .where(
            Battle.format == FormatBattle.DUEL,
            Battle.code.is_(None),
            Battle.id_niveau == niveau.id_niveau,
            Battle.date_cloture.is_(None),
            Battle.date_limite > maintenant() + EN_JEU,  # le temps de jouer
            inscrits == 1,
            ~select(ParticipationBattle.id_participation)
            .where(
                ParticipationBattle.id_battle == Battle.id_battle,
                ParticipationBattle.id_apprenant == id_apprenant,
            )
            .exists(),
        )
        .order_by(Battle.date_creation)
        .limit(1)
        .with_for_update(skip_locked=True, of=Battle)
    ).first()
    # Recompté une fois la ligne verrouillée : un autre élève a pu prendre la place.
    if battle is not None and len(participations(session, battle)) == 1:
        return battle
    return None


def lancer_duel(session: Session, apprenant: Utilisateur, prive: bool) -> Battle:
    joueur(session, apprenant)
    uid = apprenant.id_utilisateur
    niveau = mon_niveau(session, apprenant)
    if not prive:
        # Un duel public encore sans adversaire : on le rend au lieu d'en ouvrir un autre.
        for battle, _ in mes_battles(session, uid, terminees=False):
            if (
                battle.format is FormatBattle.DUEL
                and battle.code is None
                and len(participations(session, battle)) == 1
            ):
                return battle
    _verifier_quota(session, uid)
    battle = None if prive else _adversaire(session, niveau, uid)
    if battle is None:
        questions = session.scalars(
            _questions_du_niveau(niveau.id_niveau).order_by(func.random()).limit(QUESTIONS_DUEL)
        ).all()
        if len(questions) < QUESTIONS_DUEL:
            raise ErreurConception("Pas encore assez de questions pour votre niveau.", 409)
        code = "".join(secrets.choice(ALPHABET) for _ in range(6)) if prive else None
        battle = _creer(
            session,
            Battle(
                format=FormatBattle.DUEL,
                titre="Duel",
                id_niveau=niveau.id_niveau,
                code=code,
                date_limite=maintenant() + DUREE_DUEL,
            ),
            list(questions),
        )
    _inscrire(session, battle, uid)
    return battle


def rejoindre_par_code(session: Session, apprenant: Utilisateur, code: str) -> Battle:
    joueur(session, apprenant)
    uid = apprenant.id_utilisateur
    battle = session.scalars(select(Battle).where(Battle.code == code).with_for_update()).first()
    if battle is None:
        raise ErreurConception("Aucun duel ne porte ce code.", 404)
    inscrits = participations(session, battle)
    if any(p.id_apprenant == uid for p in inscrits):
        return battle
    verifier_ouverte(battle)
    if battle.id_niveau != mon_niveau(session, apprenant).id_niveau:
        raise ErreurConception("Ce duel est réservé aux élèves d'un autre niveau.", 409)
    if len(inscrits) >= 2:
        raise ErreurConception("Ce duel a déjà ses deux joueurs.", 409)
    _verifier_quota(session, uid)
    _inscrire(session, battle, uid)
    return battle


def creer_pour_classe(
    session: Session, groupe: Groupe, id_ressource: UUID, equipes: bool, jours: int
) -> Battle:
    ressource = session.get(Ressource, id_ressource)
    a_moi = (
        ressource is not None
        and ressource.statut is StatutRessource.CLASSE
        and ressource.id_auteur == groupe.id_enseignant
    )
    publie = (
        ressource is not None
        and ressource.statut is StatutRessource.PUBLIE
        and ressource.acces is not NiveauAcces.ABONNE
    )
    if not (a_moi or publie) or ressource.type_ressource is not TypeRessource.QUIZ:
        raise ErreurConception("Choisissez un de vos quiz, ou un quiz gratuit du catalogue.", 404)
    if not groupes.membres(session, groupe):
        raise ErreurConception("Invitez d'abord des élèves dans cette classe.", 409)
    questions = session.scalars(
        select(Question.id_question)
        .where(Question.id_ressource == id_ressource, Question.type_question.in_(CORRIGEABLES))
        .order_by(Question.ordre)
        .limit(QUESTIONS_CLASSE_MAX)
    ).all()
    if len(questions) < QUESTIONS_CLASSE_MIN:
        raise ErreurConception(
            f"Il faut au moins {QUESTIONS_CLASSE_MIN} questions à choix ou à réponse numérique.",
            409,
        )
    return _creer(
        session,
        Battle(
            format=FormatBattle.EQUIPES if equipes else FormatBattle.CLASSE,
            titre=ressource.titre,
            id_niveau=ressource.id_niveau,
            id_groupe=groupe.id_groupe,
            date_limite=maintenant() + timedelta(days=jours),
        ),
        list(questions),
    )


def rejoindre_classe(session: Session, apprenant: Utilisateur, id_battle: UUID) -> Battle:
    joueur(session, apprenant)
    uid = apprenant.id_utilisateur
    battle = session.scalars(
        select(Battle).where(Battle.id_battle == id_battle).with_for_update()
    ).first()
    if (
        battle is None
        or battle.id_groupe is None
        or session.get(AppartenanceGroupe, (battle.id_groupe, uid)) is None
    ):
        raise ErreurConception("Battle introuvable.", 404)
    inscrits = participations(session, battle)
    if any(p.id_apprenant == uid for p in inscrits):
        return battle
    verifier_ouverte(battle)
    equipe = None
    if battle.format is FormatBattle.EQUIPES:  # la moins nombreuse des deux
        equipe = 1 if sum(p.equipe == 1 for p in inscrits) * 2 <= len(inscrits) else 2
    _inscrire(session, battle, uid, equipe)
    return battle


# ---- lecture


def participations(session: Session, battle: Battle) -> list[ParticipationBattle]:
    return list(
        session.scalars(
            select(ParticipationBattle)
            .where(ParticipationBattle.id_battle == battle.id_battle)
            .order_by(ParticipationBattle.date_inscription)
            .execution_options(populate_existing=True)
        )
    )


def questions(session: Session, battle: Battle) -> list[Question]:
    return list(
        session.scalars(
            select(Question)
            .join(QuestionBattle, QuestionBattle.id_question == Question.id_question)
            .where(QuestionBattle.id_battle == battle.id_battle)
            .order_by(QuestionBattle.ordre)
        )
    )


def reponses(session: Session, p: ParticipationBattle) -> dict[UUID, ReponseBattle]:
    return {
        r.id_question: r
        for r in session.scalars(
            select(ReponseBattle).where(ReponseBattle.id_participation == p.id_participation)
        )
    }


def mes_battles(
    session: Session, id_apprenant: UUID, terminees: bool
) -> list[tuple[Battle, ParticipationBattle]]:
    requete = (
        select(Battle, ParticipationBattle)
        .join(ParticipationBattle, ParticipationBattle.id_battle == Battle.id_battle)
        .where(ParticipationBattle.id_apprenant == id_apprenant)
    )
    if terminees:
        requete = (
            requete.where(Battle.date_cloture.is_not(None))
            .order_by(Battle.date_cloture.desc())
            .limit(RECENTES)
        )
    else:
        requete = requete.where(Battle.date_cloture.is_(None)).order_by(Battle.date_limite)
    return list(session.execute(requete).tuples())


def a_rejoindre(session: Session, id_apprenant: UUID) -> list[tuple[Battle, Groupe]]:
    """Battles ouvertes de mes classes, où je ne suis pas encore inscrit."""
    return list(
        session.execute(
            select(Battle, Groupe)
            .join(Groupe, Groupe.id_groupe == Battle.id_groupe)
            .join(AppartenanceGroupe, AppartenanceGroupe.id_groupe == Groupe.id_groupe)
            .where(
                AppartenanceGroupe.id_apprenant == id_apprenant,
                Battle.date_cloture.is_(None),
                Battle.id_battle.not_in(
                    select(ParticipationBattle.id_battle).where(
                        ParticipationBattle.id_apprenant == id_apprenant
                    )
                ),
            )
            .order_by(Battle.date_limite)
        ).tuples()
    )


def ma_participation(
    session: Session, apprenant: Utilisateur, id_battle: UUID, verrou: bool = False
) -> tuple[Battle, ParticipationBattle]:
    requete = select(ParticipationBattle).where(
        ParticipationBattle.id_battle == id_battle,
        ParticipationBattle.id_apprenant == apprenant.id_utilisateur,
    )
    p = session.scalars(requete.with_for_update() if verrou else requete).first()
    if p is None:
        raise ErreurConception("Battle introuvable.", 404)
    return session.get(Battle, id_battle), p


# ---- jeu


def points(juste: bool, duree_ms: int) -> int:
    if not juste:
        return 0
    restant = max(0, LIMITE_MS - duree_ms)
    return POINTS_JUSTE + round(BONUS_RAPIDITE * restant / LIMITE_MS)


def est_ouverte(battle: Battle) -> bool:
    return battle.date_cloture is None and battle.date_limite > maintenant()


def verifier_ouverte(battle: Battle) -> None:
    if not est_ouverte(battle):
        raise ErreurConception("Cette Battle est terminée.", 409)


def _courante(session: Session, battle: Battle, p: ParticipationBattle) -> Question | None:
    deja = reponses(session, p)
    return next((q for q in questions(session, battle) if q.id_question not in deja), None)


def _enregistrer(
    session: Session,
    battle: Battle,
    p: ParticipationBattle,
    question: Question,
    juste: bool,
    duree_ms: int,
) -> ReponseBattle:
    duree_ms = min(duree_ms, LIMITE_MS)
    reponse = ReponseBattle(
        id_participation=p.id_participation,
        id_question=question.id_question,
        est_correcte=juste,
        points=points(juste, duree_ms),
        duree_ms=duree_ms,
    )
    session.add(reponse)
    p.points += reponse.points
    p.justes += juste
    p.duree_ms += duree_ms
    p.question_debut = None
    session.flush()
    _finir_si_complet(session, battle, p)
    return reponse


def _finir_si_complet(session: Session, battle: Battle, p: ParticipationBattle) -> None:
    if _courante(session, battle, p) is not None:
        return
    p.date_fin = maintenant()
    session.flush()
    if battle.format is FormatBattle.DUEL:
        session.refresh(battle, with_for_update=True)  # l'adversaire finit peut-être aussi
        joueurs = participations(session, battle)
        if len(joueurs) == 2 and all(j.date_fin is not None for j in joueurs):
            cloturer(session, battle)


def _ecoule_ms(p: ParticipationBattle) -> int:
    return int((maintenant() - p.question_debut).total_seconds() * 1000)


@dataclass(frozen=True)
class QuestionEnJeu:
    question: Question | None  # None : j'ai fini, ou la Battle est terminée
    ordre: int
    total: int
    restant_ms: int


def question_en_jeu(session: Session, apprenant: Utilisateur, id_battle: UUID) -> QuestionEnJeu:
    """Affiche la question en cours. Le temps part au premier affichage : recharger la page ne
    le remet pas à zéro. Une question dont le temps est écoulé compte comme fausse."""
    battle, p = ma_participation(session, apprenant, id_battle, verrou=True)
    total = len(questions(session, battle))
    while p.date_fin is None and est_ouverte(battle):
        question = _courante(session, battle, p)
        if question is None:  # question retirée du quiz entre-temps
            p.date_debut = p.date_debut or maintenant()
            _finir_si_complet(session, battle, p)
            break
        if p.question_debut is None:
            p.question_debut = maintenant()
            p.date_debut = p.date_debut or p.question_debut
            session.flush()
        ecoule = _ecoule_ms(p)
        if ecoule <= LIMITE_MS + MARGE_MS:
            ordre = len(reponses(session, p)) + 1
            return QuestionEnJeu(question, ordre, total, max(0, LIMITE_MS - ecoule))
        _enregistrer(session, battle, p, question, False, ecoule)
    return QuestionEnJeu(None, total, total, 0)


def repondre(session: Session, apprenant: Utilisateur, id_battle: UUID, donnees) -> ReponseBattle:
    """Sans choix ni valeur : la question est passée."""
    battle, p = ma_participation(session, apprenant, id_battle, verrou=True)
    verifier_ouverte(battle)
    question = _courante(session, battle, p) if p.date_fin is None else None
    if question is None or question.id_question != donnees.id_question or p.question_debut is None:
        raise ErreurConception("Répondez à la question affichée.", 409)
    ecoule = _ecoule_ms(p)
    juste = False
    if ecoule <= LIMITE_MS + MARGE_MS and (donnees.choix or donnees.valeur):
        juste = bool(lire_reponse(question, donnees).correction.est_correcte)
    return _enregistrer(session, battle, p, question, juste, ecoule)


def en_jeu(session: Session, id_apprenant: UUID) -> bool:
    """BT-05 : l'assistant IA est coupé pendant qu'il joue."""
    return (
        session.scalar(
            select(ParticipationBattle.id_participation)
            .join(Battle, Battle.id_battle == ParticipationBattle.id_battle)
            .where(
                ParticipationBattle.id_apprenant == id_apprenant,
                ParticipationBattle.date_debut > maintenant() - EN_JEU,
                ParticipationBattle.date_fin.is_(None),
                Battle.date_cloture.is_(None),
            )
            .limit(1)
        )
        is not None
    )


# ---- fin et classements


def ordre(p: ParticipationBattle) -> tuple[int, int]:
    """Exactitude et vitesse d'abord dans les points ; à égalité, le plus rapide."""
    return -p.points, p.duree_ms


def classer(joueurs: list[ParticipationBattle]) -> list[tuple[int | None, ParticipationBattle]]:
    """(rang, joueur) ; même rang à égalité parfaite ; None : n'a pas commencé."""
    partis = sorted((p for p in joueurs if p.date_debut is not None), key=ordre)
    rangs: list[tuple[int | None, ParticipationBattle]] = []
    for i, p in enumerate(partis, start=1):
        egal = i > 1 and ordre(p) == ordre(partis[i - 2])
        rangs.append((rangs[-1][0] if egal else i, p))
    return rangs + [(None, p) for p in joueurs if p.date_debut is None]


def moyennes_equipes(joueurs: list[ParticipationBattle]) -> dict[int, int]:
    """Points moyens : une équipe plus nombreuse n'est pas avantagée."""
    resultat = {}
    for equipe in (1, 2):
        scores = [p.points for p in joueurs if p.equipe == equipe and p.date_debut is not None]
        if scores:
            resultat[equipe] = round(sum(scores) / len(scores))
    return resultat


def vainqueurs(battle: Battle, joueurs: list[ParticipationBattle]) -> list[ParticipationBattle]:
    """Personne sans adversaire, ou si le meilleur n'a aucun point."""
    partis = [p for p in joueurs if p.date_debut is not None]
    if battle.format is FormatBattle.EQUIPES:
        moyennes = moyennes_equipes(joueurs)
        if len(moyennes) < 2 or moyennes[1] == moyennes[2]:
            return []
        gagnante = max(moyennes, key=moyennes.get)
        return [p for p in partis if p.equipe == gagnante]
    if len(partis) < 2:
        return []
    return [p for rang, p in classer(partis) if rang == 1 and p.points > 0]


def cloturer(session: Session, battle: Battle) -> None:
    if battle.date_cloture is not None:
        return
    battle.date_cloture = maintenant()
    for p in vainqueurs(battle, participations(session, battle)):
        p.victoire = True
    session.flush()


def cloturer_echues(session: Session) -> int:
    """Battles dont la date limite est passée (à chaque visite, et une fois par jour)."""
    echues = session.scalars(
        select(Battle)
        .where(Battle.date_cloture.is_(None), Battle.date_limite <= maintenant())
        .with_for_update(skip_locked=True)
    ).all()
    for battle in echues:
        cloturer(session, battle)
    return len(echues)


def debut_du_mois() -> datetime:
    return maintenant().astimezone(PARIS).replace(day=1, hour=0, minute=0, second=0, microsecond=0)


@dataclass(frozen=True)
class LigneClassement:
    rang: int
    id_apprenant: UUID
    pseudonyme: str
    points: int
    victoires: int


def classement_du_niveau(session: Session, niveau: Niveau) -> list[LigneClassement]:
    """Duels publics terminés ce mois-ci, joués par les deux adversaires. Les duels privés et
    les Battles de classe ne comptent pas : on y choisit son adversaire ou ses questions."""
    adversaire = aliased(ParticipationBattle)
    p = ParticipationBattle
    joue: ColumnElement[bool] = (
        select(adversaire.id_participation)
        .where(
            adversaire.id_battle == p.id_battle,
            adversaire.id_apprenant != p.id_apprenant,
            adversaire.date_debut.is_not(None),
        )
        .exists()
    )
    total = func.sum(p.points)
    victoires = func.count().filter(p.victoire)
    rang = func.rank().over(order_by=(total.desc(), victoires.desc()))
    return [
        LigneClassement(*ligne)
        for ligne in session.execute(
            select(rang, p.id_apprenant, JoueurBattle.pseudonyme, total, victoires)
            .join(Battle, Battle.id_battle == p.id_battle)
            .join(JoueurBattle, JoueurBattle.id_apprenant == p.id_apprenant)
            .join(Utilisateur, Utilisateur.id_utilisateur == p.id_apprenant)
            .where(
                Battle.format == FormatBattle.DUEL,
                Battle.code.is_(None),
                Battle.id_niveau == niveau.id_niveau,
                Battle.date_cloture >= debut_du_mois(),
                p.date_debut.is_not(None),
                Utilisateur.statut_compte == StatutCompte.ACTIF,
                joue,
            )
            .group_by(p.id_apprenant, JoueurBattle.pseudonyme)
            .order_by(rang, JoueurBattle.pseudonyme)
        )
    ]


# ---- progression et récompenses (BT-04)


@dataclass(frozen=True)
class Bilan:
    jouees: int
    victoires: int
    reussite: int | None  # % de réponses justes
    sans_faute: int
    eclair: int


def bilan(session: Session, id_apprenant: UUID) -> Bilan:
    """Battles terminées auxquelles il a joué."""
    nombre = (
        select(func.count())
        .where(QuestionBattle.id_battle == ParticipationBattle.id_battle)
        .correlate(ParticipationBattle)
        .scalar_subquery()
    )
    lignes = session.execute(
        select(ParticipationBattle, nombre)
        .join(Battle, Battle.id_battle == ParticipationBattle.id_battle)
        .where(
            ParticipationBattle.id_apprenant == id_apprenant,
            ParticipationBattle.date_debut.is_not(None),
            Battle.date_cloture.is_not(None),
        )
    ).all()
    parfaites = [(p, n) for p, n in lignes if n and p.justes == n]
    total = sum(n for _, n in lignes)
    return Bilan(
        jouees=len(lignes),
        victoires=sum(p.victoire for p, _ in lignes),
        reussite=round(100 * sum(p.justes for p, _ in lignes) / total) if total else None,
        sans_faute=len(parfaites),
        eclair=sum(p.duree_ms < 15_000 * n for p, n in parfaites),
    )


@dataclass(frozen=True)
class Badge:
    code: str
    titre: str
    description: str
    valeur: int
    objectif: int

    @property
    def obtenu(self) -> bool:
        return self.valeur >= self.objectif


def badges(b: Bilan) -> list[Badge]:
    return [
        Badge("PREMIERE", "Premier pas", "Terminer une Battle", min(b.jouees, 1), 1),
        Badge("SANS_FAUTE", "Sans faute", "Toutes les réponses justes", min(b.sans_faute, 1), 1),
        Badge("ECLAIR", "Éclair", "Sans faute, en moins de 15 s par question", min(b.eclair, 1), 1),
        Badge("VICTOIRES_5", "Cinq victoires", "Gagner 5 Battles", min(b.victoires, 5), 5),
        Badge("ASSIDU", "Assidu", "Jouer 20 Battles", min(b.jouees, 20), 20),
    ]


def purger(session: Session, instant: datetime) -> int:
    """Battles de plus d'un an, avec leurs participations."""
    return session.execute(
        delete(Battle).where(Battle.date_limite < instant - CONSERVATION)
    ).rowcount
