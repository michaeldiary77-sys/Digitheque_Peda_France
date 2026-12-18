"""Battles de mathématiques (BT-01 à BT-05, ADR-32).

- `/battles` (APPRENANT actif) : participer sous pseudonyme, duel, Battle de classe, classement.
- `/groupes/{id}/battles` (enseignant de la classe) : lancer, suivre, terminer.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependances import SessionBD, exiger_roles
from app.models import (
    Battle,
    Groupe,
    JoueurBattle,
    Niveau,
    ParticipationBattle,
    RoleUtilisateur,
    Utilisateur,
)
from app.routers.famille import appliquer
from app.routers.groupes import Enseignant
from app.routers.quiz import posee
from app.schemas.battles import (
    BadgeVue,
    BattleVue,
    BilanBattles,
    ClassementNiveau,
    CodeDuel,
    CorrectionBattle,
    EquipeBattle,
    EspaceBattles,
    JoueurBattleVue,
    LigneClassementVue,
    NouveauDuel,
    NouvelleBattleClasse,
    ParticipantBattle,
    QuestionBattleVue,
    ReponseBattleFormulaire,
    RetourBattle,
)
from app.services import battles as service
from app.services import groupes
from app.services.conception import ErreurConception
from app.services.quiz import bonne_reponse

routeur = APIRouter(prefix="/battles", tags=["battles"])
routeur_classe = APIRouter(prefix="/groupes/{id_groupe}/battles", tags=["battles"])

Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT, actif=True))]
SANS_CONTENU = status.HTTP_204_NO_CONTENT


def vue(
    session: Session, battle: Battle, moi: Utilisateur | None, enseignant: bool = False
) -> BattleVue:
    """`enseignant` : classement complet, avec le nom des élèves dont les données sont
    partagées ; sinon, vue de l'élève `moi`."""
    joueurs = service.participations(session, battle)
    mienne = next((p for p in joueurs if moi and p.id_apprenant == moi.id_utilisateur), None)
    terminee = battle.date_cloture is not None
    montrer = enseignant or terminee or (mienne is not None and mienne.date_fin is not None)
    questions = service.questions(session, battle)
    pseudos = dict(
        session.execute(
            select(JoueurBattle.id_apprenant, JoueurBattle.pseudonyme).where(
                JoueurBattle.id_apprenant.in_([p.id_apprenant for p in joueurs])
            )
        )
        .tuples()
        .all()
    )

    def nom(p: ParticipationBattle) -> str | None:
        eleve = session.get(Utilisateur, p.id_apprenant) if enseignant else None
        if eleve is None or not groupes.donnees_visibles(session, eleve):
            return None
        return f"{eleve.prenom} {eleve.nom}"

    moyennes = service.moyennes_equipes(joueurs) if montrer else {}
    corrections = []
    if terminee:
        faites = service.reponses(session, mienne) if mienne else {}
        corrections = [
            CorrectionBattle(
                enonce=q.enonce,
                bonne_reponse=bonne_reponse(q),
                explication=q.explication,
                est_correcte=faites[q.id_question].est_correcte
                if q.id_question in faites
                else None,
            )
            for q in questions
        ]
    gagnee = terminee and any(p.victoire for p in joueurs)
    groupe = session.get(Groupe, battle.id_groupe) if battle.id_groupe else None
    return BattleVue(
        id_battle=battle.id_battle,
        format=battle.format,
        titre=battle.titre,
        niveau=session.get(Niveau, battle.id_niveau).code,
        classe=groupe.nom if groupe else None,
        code=battle.code if mienne else None,
        date_limite=battle.date_limite,
        terminee=terminee,
        questions=len(questions),
        joueurs=len(joueurs),
        etat=service.etat(mienne) if mienne else None,
        mon_equipe=mienne.equipe if mienne else None,
        victoire=mienne.victoire if gagnee and mienne else None,
        classement=[
            ParticipantBattle(
                rang=rang,
                pseudonyme=pseudos[p.id_apprenant],
                nom=nom(p),
                moi=p is mienne,
                equipe=p.equipe,
                points=p.points,
                justes=p.justes,
                duree_ms=p.duree_ms,
                fini=p.date_fin is not None,
            )
            for rang, p in service.classer(joueurs)
        ]
        if montrer
        else [],
        equipes=[
            EquipeBattle(
                equipe=equipe,
                joueurs=sum(p.equipe == equipe for p in joueurs),
                points_moyens=moyenne,
            )
            for equipe, moyenne in moyennes.items()
        ],
        corrections=corrections,
    )


# ---- élève


@routeur.get("", response_model=EspaceBattles, summary="Mes Battles, mon bilan et mes badges")
def espace(moi: Apprenant, session: SessionBD) -> EspaceBattles:
    appliquer(session, service.cloturer_echues)
    uid = moi.id_utilisateur
    niveau = appliquer(session, service.mon_niveau, moi)
    joueur = session.get(JoueurBattle, uid)
    bilan = service.bilan(session, uid)
    return EspaceBattles(
        pseudonyme=joueur.pseudonyme if joueur else None,
        niveau=niveau.code,
        duel_possible=service.duel_possible(session, niveau),
        bilan=BilanBattles(jouees=bilan.jouees, victoires=bilan.victoires, reussite=bilan.reussite),
        badges=[
            BadgeVue(
                code=b.code,
                titre=b.titre,
                description=b.description,
                valeur=b.valeur,
                objectif=b.objectif,
                obtenu=b.obtenu,
            )
            for b in service.badges(bilan)
        ],
        a_rejoindre=[vue(session, b, moi) for b, _ in service.a_rejoindre(session, uid)],
        en_cours=[vue(session, b, moi) for b, _ in service.mes_battles(session, uid, False)],
        terminees=[vue(session, b, moi) for b, _ in service.mes_battles(session, uid, True)],
    )


@routeur.post(
    "/joueur",
    response_model=JoueurBattleVue,
    summary="Participer aux Battles, ou changer de pseudonyme (tiré au hasard)",
)
def participer(moi: Apprenant, session: SessionBD) -> JoueurBattleVue:
    return JoueurBattleVue(pseudonyme=appliquer(session, service.participer, moi).pseudonyme)


@routeur.delete(
    "/joueur",
    status_code=SANS_CONTENU,
    summary="Ne plus participer : pseudonyme, participations et points effacés",
)
def quitter(moi: Apprenant, session: SessionBD) -> Response:
    appliquer(session, service.quitter, moi.id_utilisateur)
    return Response(status_code=SANS_CONTENU)


@routeur.get(
    "/classement", response_model=ClassementNiveau, summary="Classement du mois de mon niveau"
)
def classement(moi: Apprenant, session: SessionBD) -> ClassementNiveau:
    appliquer(session, service.cloturer_echues)
    niveau = appliquer(session, service.mon_niveau, moi)
    toutes = service.classement_du_niveau(session, niveau)
    lignes = [
        ligne
        for i, ligne in enumerate(toutes)
        if i < service.CLASSEMENT_TAILLE or ligne.id_apprenant == moi.id_utilisateur
    ]
    return ClassementNiveau(
        niveau=niveau.code,
        depuis=service.debut_du_mois(),
        joueurs=len(toutes),
        lignes=[
            LigneClassementVue(
                rang=ligne.rang,
                pseudonyme=ligne.pseudonyme,
                points=ligne.points,
                victoires=ligne.victoires,
                moi=ligne.id_apprenant == moi.id_utilisateur,
            )
            for ligne in lignes
        ],
    )


@routeur.post(
    "/duels",
    response_model=BattleVue,
    status_code=status.HTTP_201_CREATED,
    summary="Lancer un duel : adversaire de mon niveau, ou code pour un camarade",
)
def lancer(donnees: NouveauDuel, moi: Apprenant, session: SessionBD) -> BattleVue:
    appliquer(session, service.cloturer_echues)
    return vue(session, appliquer(session, service.lancer_duel, moi, donnees.prive), moi)


@routeur.post("/code", response_model=BattleVue, summary="Rejoindre le duel d'un camarade")
def rejoindre_par_code(donnees: CodeDuel, moi: Apprenant, session: SessionBD) -> BattleVue:
    return vue(session, appliquer(session, service.rejoindre_par_code, moi, donnees.code), moi)


@routeur.post(
    "/{id_battle}/participation",
    response_model=BattleVue,
    summary="Rejoindre une Battle de ma classe",
)
def rejoindre_classe(id_battle: UUID, moi: Apprenant, session: SessionBD) -> BattleVue:
    return vue(session, appliquer(session, service.rejoindre_classe, moi, id_battle), moi)


@routeur.get("/{id_battle}", response_model=BattleVue, summary="Une de mes Battles")
def lire(id_battle: UUID, moi: Apprenant, session: SessionBD) -> BattleVue:
    appliquer(session, service.cloturer_echues)
    battle, _ = appliquer(session, service.ma_participation, moi, id_battle)
    return vue(session, battle, moi)


@routeur.post(
    "/{id_battle}/question",
    response_model=QuestionBattleVue,
    summary="Afficher la question en cours (le temps part au premier affichage)",
)
def question(id_battle: UUID, moi: Apprenant, session: SessionBD) -> QuestionBattleVue:
    q = appliquer(session, service.question_en_jeu, moi, id_battle)
    return QuestionBattleVue(
        question=q.question and posee(q.question),
        ordre=q.ordre,
        total=q.total,
        restant_ms=q.restant_ms,
    )


@routeur.post(
    "/{id_battle}/reponses", response_model=RetourBattle, summary="Répondre, ou passer la question"
)
def repondre(
    id_battle: UUID, donnees: ReponseBattleFormulaire, moi: Apprenant, session: SessionBD
) -> RetourBattle:
    reponse = appliquer(session, service.repondre, moi, id_battle, donnees)
    p = session.get(ParticipationBattle, reponse.id_participation)
    return RetourBattle(
        est_correcte=reponse.est_correcte,
        points=reponse.points,
        total_points=p.points,
        fini=p.date_fin is not None,
    )


# ---- enseignant


def ma_battle(session: Session, moi: Utilisateur, id_groupe: UUID, id_battle: UUID) -> Battle:
    groupes.mon_groupe(session, id_groupe, moi)
    battle = session.scalars(
        select(Battle)
        .where(Battle.id_battle == id_battle, Battle.id_groupe == id_groupe)
        .with_for_update()
    ).first()
    if battle is None:
        raise ErreurConception("Battle introuvable.", 404)
    return battle


@routeur_classe.get("", response_model=list[BattleVue], summary="Battles de ma classe")
def battles_de_classe(id_groupe: UUID, moi: Enseignant, session: SessionBD) -> list[BattleVue]:
    groupe = appliquer(session, groupes.mon_groupe, id_groupe, moi)
    appliquer(session, service.cloturer_echues)
    return [
        vue(session, battle, None, enseignant=True)
        for battle in session.scalars(
            select(Battle)
            .where(Battle.id_groupe == groupe.id_groupe)
            .order_by(Battle.date_creation.desc())
            .limit(20)
        ).all()
    ]


@routeur_classe.post(
    "",
    response_model=BattleVue,
    status_code=status.HTTP_201_CREATED,
    summary="Lancer une Battle dans ma classe, sur un quiz",
)
def lancer_en_classe(
    id_groupe: UUID, donnees: NouvelleBattleClasse, moi: Enseignant, session: SessionBD
) -> BattleVue:
    groupe = appliquer(session, groupes.mon_groupe, id_groupe, moi)
    battle = appliquer(
        session,
        service.creer_pour_classe,
        groupe,
        donnees.id_ressource,
        donnees.equipes,
        donnees.jours,
    )
    return vue(session, battle, None, enseignant=True)


@routeur_classe.post(
    "/{id_battle}/cloture", response_model=BattleVue, summary="Terminer la Battle maintenant"
)
def terminer(id_groupe: UUID, id_battle: UUID, moi: Enseignant, session: SessionBD) -> BattleVue:
    def action(s: Session) -> Battle:
        battle = ma_battle(s, moi, id_groupe, id_battle)
        service.cloturer(s, battle)
        return battle

    return vue(session, appliquer(session, action), None, enseignant=True)
