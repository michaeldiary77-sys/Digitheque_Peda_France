"""Groupes de l'enseignant, affectations et suivi de classe (Sprint 11, ADR-20).

Réservé au rôle ENSEIGNANT_FORMATEUR, compte ACTIF ; chaque enseignant ne voit que ses
propres groupes (403 sinon). 0019 : l'élève est invité et choisit de rejoindre la classe ; un
mineur sans accord parental confirmé n'y entre pas (C23).
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.dependances import Courrier, SessionBD, exiger_roles
from app.models import (
    Affectation,
    AppartenanceGroupe,
    Groupe,
    RoleUtilisateur,
    Utilisateur,
)
from app.schemas.classe import InvitationResultat, InvitationsEnvoyees, NouvellesInvitations
from app.schemas.criteres import RepartitionCritereVue
from app.schemas.erreurs import ErreursClasseVue
from app.schemas.groupes import (
    AffectationVue,
    EtatAffectation,
    GroupeDetail,
    GroupeResume,
    InvitationVue,
    MembreVue,
    ModificationAffectation,
    NotionGroupe,
    NotionProgression,
    NouveauGroupe,
    NouvelleAffectation,
    SemaineSuivi,
    SuiviApprenant,
    SuiviGroupe,
)
from app.services import criteres, erreurs, invitations, places, suivi_eleve
from app.services import groupes as service
from app.services.authentification import maintenant
from app.services.conception import ErreurConception

routeur = APIRouter(prefix="/groupes", tags=["groupes"])

Enseignant = Annotated[
    Utilisateur, Depends(exiger_roles(RoleUtilisateur.ENSEIGNANT_FORMATEUR, actif=True))
]


def http(erreur: ErreurConception) -> HTTPException:
    entetes = (
        {"X-Code-Acces": "CONSENTEMENT_PARENTAL_REQUIS"}
        if isinstance(erreur, service.RefusMineur)
        else None
    )
    return HTTPException(status_code=erreur.code, detail=erreur.message, headers=entetes)


def mon_groupe(session: Session, id_groupe: UUID, moi: Utilisateur) -> Groupe:
    try:
        return service.mon_groupe(session, id_groupe, moi)
    except ErreurConception as erreur:
        raise http(erreur) from None


def resume(session: Session, groupe: Groupe) -> GroupeResume:
    def compter(modele):
        return session.scalar(
            select(func.count()).select_from(modele).where(modele.id_groupe == groupe.id_groupe)
        )

    return GroupeResume(
        id_groupe=groupe.id_groupe,
        nom=groupe.nom,
        niveau=groupe.niveau,
        date_creation=groupe.date_creation,
        nombre_apprenants=compter(AppartenanceGroupe),
        nombre_affectations=compter(Affectation),
        rattache_abonnement=groupe.id_abonnement is not None,
    )


def vues_invitations(session: Session, groupe: Groupe) -> list[InvitationVue]:
    return [
        InvitationVue(
            id_invitation=i.id_invitation,
            email=i.email,
            date_envoi=i.date_envoi,
            refusee=i.date_refus is not None,
            expiree=not invitations.en_vigueur(i),
        )
        for i in invitations.de_la_classe(session, groupe)
    ]


def detail(session: Session, groupe: Groupe) -> GroupeDetail:
    liste = service.membres(session, groupe)
    ajouts = dict(
        session.execute(
            select(AppartenanceGroupe.id_apprenant, AppartenanceGroupe.date_ajout).where(
                AppartenanceGroupe.id_groupe == groupe.id_groupe
            )
        ).all()
    )
    visibles = [m.id_utilisateur for m in liste if service.donnees_visibles(session, m)]
    vues = []
    for affectation, cible in service.affectations(session, groupe):
        vues.append(
            AffectationVue(
                id_affectation=affectation.id_affectation,
                id_ressource=cible.id_ressource,
                id_parcours=cible.id_parcours,
                titre=cible.titre,
                type_ressource=cible.type_ressource,
                consigne=affectation.consigne,
                date_affectation=affectation.date_affectation,
                date_echeance=affectation.date_echeance,
                faits=(
                    len(service.faits(session, affectation, visibles, cible))
                    if cible.suivie
                    else None
                ),
                destinataires=len(liste),
            )
        )
    return GroupeDetail(
        **resume(session, groupe).model_dump(),
        apprenants=[
            MembreVue(
                id_apprenant=m.id_utilisateur,
                nom=m.nom,
                prenom=m.prenom,
                date_ajout=ajouts[m.id_utilisateur],
            )
            for m in liste
        ],
        invitations=vues_invitations(session, groupe),
        affectations=vues,
    )


@routeur.post("", response_model=GroupeDetail, status_code=status.HTTP_201_CREATED, summary="Créer")
def creer(donnees: NouveauGroupe, moi: Enseignant, session: SessionBD) -> GroupeDetail:
    existe = session.scalar(
        select(Groupe.id_groupe).where(
            Groupe.id_enseignant == moi.id_utilisateur, Groupe.nom == donnees.nom
        )
    )
    if existe:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Vous avez déjà un groupe de ce nom."
        )
    groupe = Groupe(id_enseignant=moi.id_utilisateur, nom=donnees.nom, niveau=donnees.niveau)
    session.add(groupe)
    session.commit()
    session.refresh(groupe)
    return detail(session, groupe)


@routeur.get("", response_model=list[GroupeResume], summary="Mes groupes")
def lister(moi: Enseignant, session: SessionBD) -> list[GroupeResume]:
    groupes = session.scalars(
        select(Groupe).where(Groupe.id_enseignant == moi.id_utilisateur).order_by(Groupe.nom)
    )
    return [resume(session, g) for g in groupes]


@routeur.get("/{id_groupe}", response_model=GroupeDetail, summary="Apprenants et affectations")
def lire(id_groupe: UUID, moi: Enseignant, session: SessionBD) -> GroupeDetail:
    return detail(session, mon_groupe(session, id_groupe, moi))


@routeur.put("/{id_groupe}", response_model=GroupeDetail, summary="Renommer, changer de niveau")
def modifier(
    id_groupe: UUID, donnees: NouveauGroupe, moi: Enseignant, session: SessionBD
) -> GroupeDetail:
    groupe = mon_groupe(session, id_groupe, moi)
    if session.scalar(
        select(Groupe.id_groupe).where(
            Groupe.id_enseignant == moi.id_utilisateur,
            Groupe.nom == donnees.nom,
            Groupe.id_groupe != groupe.id_groupe,
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Vous avez déjà une classe de ce nom."
        )
    groupe.nom, groupe.niveau = donnees.nom, donnees.niveau
    session.commit()
    return detail(session, groupe)


@routeur.delete("/{id_groupe}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer")
def supprimer(id_groupe: UUID, moi: Enseignant, session: SessionBD) -> Response:
    groupe = mon_groupe(session, id_groupe, moi)
    places.detacher_groupe(session, groupe)  # Sprint 15 : les places du groupe sont libérées
    session.delete(groupe)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routeur.post(
    "/{id_groupe}/invitations",
    response_model=InvitationsEnvoyees,
    summary="Inviter des élèves par leur adresse (avec ou sans compte)",
)
def inviter(
    id_groupe: UUID,
    donnees: NouvellesInvitations,
    moi: Enseignant,
    session: SessionBD,
    courrier: Courrier,
) -> InvitationsEnvoyees:
    """L'élève rejoint la classe quand il accepte (`/invitations`). Un résultat par adresse ;
    429 au-delà de la limite quotidienne de l'enseignant."""
    groupe = mon_groupe(session, id_groupe, moi)
    try:
        resultats, a_envoyer = invitations.preparer(session, groupe, moi, donnees.emails)
    except ErreurConception as erreur:
        session.rollback()
        raise http(erreur) from None
    courriels = [invitations.courriel_invitation(i.email, moi, groupe) for i in a_envoyer]
    session.commit()  # aucune transaction ouverte pendant les envois
    echecs = invitations.envoyer(courrier, courriels)
    if echecs:
        invitations.marquer_non_envoyees(session, [i for i in a_envoyer if i.email in echecs])
        session.commit()
        resultats |= dict.fromkeys(echecs, invitations.ResultatInvitation.EMAIL_NON_ENVOYE)
    return InvitationsEnvoyees(
        resultats=[InvitationResultat(email=e, resultat=r) for e, r in resultats.items()],
        invitations=vues_invitations(session, groupe),
    )


@routeur.delete(
    "/{id_groupe}/invitations/{id_invitation}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Annuler une invitation",
)
def annuler_invitation(
    id_groupe: UUID, id_invitation: UUID, moi: Enseignant, session: SessionBD
) -> Response:
    groupe = mon_groupe(session, id_groupe, moi)
    try:
        invitations.annuler(session, groupe, id_invitation)
    except ErreurConception as erreur:
        raise http(erreur) from None
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routeur.delete(
    "/{id_groupe}/apprenants/{id_apprenant}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer un apprenant",
)
def retirer(id_groupe: UUID, id_apprenant: UUID, moi: Enseignant, session: SessionBD) -> Response:
    groupe = mon_groupe(session, id_groupe, moi)
    appartenance = session.get(AppartenanceGroupe, (groupe.id_groupe, id_apprenant))
    if appartenance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Cet apprenant n'est pas dans le groupe."
        )
    session.delete(appartenance)
    places.apres_retrait_membre(session, groupe, id_apprenant)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routeur.post(
    "/{id_groupe}/affectations",
    response_model=GroupeDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Affecter un quiz, un exercice publié ou un parcours (échéance facultative)",
)
def affecter(
    id_groupe: UUID, donnees: NouvelleAffectation, moi: Enseignant, session: SessionBD
) -> GroupeDetail:
    """409 si le groupe n'a aucun apprenant : sans destinataire, rien n'est affecté."""
    groupe = mon_groupe(session, id_groupe, moi)
    try:
        service.affecter(
            session,
            groupe,
            donnees.id_ressource,
            donnees.date_echeance,
            donnees.consigne,
            id_parcours=donnees.id_parcours,
        )
    except ErreurConception as erreur:
        session.rollback()
        raise http(erreur) from None
    session.commit()
    return detail(session, groupe)


@routeur.put(
    "/{id_groupe}/affectations/{id_affectation}",
    response_model=GroupeDetail,
    summary="Changer l'échéance et la consigne d'un travail",
)
def modifier_affectation(
    id_groupe: UUID,
    id_affectation: UUID,
    donnees: ModificationAffectation,
    moi: Enseignant,
    session: SessionBD,
) -> GroupeDetail:
    groupe = mon_groupe(session, id_groupe, moi)
    affectation = mon_affectation(session, groupe, id_affectation)
    nouvelle = donnees.date_echeance
    if nouvelle is not None and nouvelle != affectation.date_echeance:
        if nouvelle <= maintenant():
            raise http(ErreurConception("L'échéance doit être dans le futur.", 422))
    affectation.date_echeance = nouvelle
    affectation.consigne = donnees.consigne
    session.commit()
    return detail(session, groupe)


@routeur.delete(
    "/{id_groupe}/affectations/{id_affectation}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer une affectation",
)
def desaffecter(
    id_groupe: UUID, id_affectation: UUID, moi: Enseignant, session: SessionBD
) -> Response:
    groupe = mon_groupe(session, id_groupe, moi)
    session.delete(mon_affectation(session, groupe, id_affectation))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def mon_affectation(session: Session, groupe: Groupe, id_affectation: UUID) -> Affectation:
    affectation = session.get(Affectation, id_affectation)
    if affectation is None or affectation.id_groupe != groupe.id_groupe:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Affectation introuvable."
        )
    return affectation


def vues_semaines(session: Session, ids: list) -> list[SemaineSuivi]:
    return [
        SemaineSuivi(debut=s.debut, quiz=s.quiz, pourcentage=s.pourcentage)
        for s in suivi_eleve.evolution(session, ids)
    ]


def vue_notion(ligne: service.LigneNotion) -> dict:
    return {
        "code": ligne.code,
        "notion": ligne.libelle,
        "pourcentage": ligne.pourcentage,
        "score": ligne.score,
        "score_max": ligne.score_max,
        "quiz": ligne.quiz,
        "maitrise": ligne.maitrise,
    }


@routeur.get(
    "/{id_groupe}/suivi",
    response_model=SuiviGroupe,
    summary="Suivi de la classe par apprenant et par notion (C22)",
)
def suivi(id_groupe: UUID, moi: Enseignant, session: SessionBD) -> SuiviGroupe:
    groupe = mon_groupe(session, id_groupe, moi)
    liste = service.membres(session, groupe)
    visibles = [m.id_utilisateur for m in liste if service.donnees_visibles(session, m)]
    par_notion = service.progression_par_notion(session, visibles)
    bilans = service.bilans(session, visibles)
    travaux = [
        (affectation, cible, service.faits(session, affectation, visibles, cible))
        for affectation, cible in service.affectations(session, groupe)
    ]
    apprenants = []
    for membre in liste:
        uid = membre.id_utilisateur
        ligne = SuiviApprenant(
            id_apprenant=uid,
            nom=membre.nom,
            prenom=membre.prenom,
            donnees_visibles=uid in bilans,
        )
        if uid in bilans:
            ligne.quiz_termines = bilans[uid].quiz_termines
            ligne.pourcentage = bilans[uid].pourcentage
            ligne.notions = [NotionProgression(**vue_notion(n)) for n in par_notion[uid]]
            ligne.affectations = [
                EtatAffectation(
                    id_affectation=a.id_affectation,
                    titre=c.titre,
                    statut=service.statut_affectation(a, c, uid in faits),
                )
                for a, c, faits in travaux
            ]
        apprenants.append(ligne)
    communes = service.progression_du_groupe(par_notion)
    return SuiviGroupe(
        id_groupe=groupe.id_groupe,
        nom=groupe.nom,
        apprenants=apprenants,
        notions=[NotionGroupe(**vue_notion(n), apprenants=nombre) for n, nombre in communes],
        a_renforcer=[n.code for n in suivi_eleve.a_renforcer([n for n, _ in communes])],
        evolution=vues_semaines(session, visibles),
        criteres=[
            RepartitionCritereVue.model_validate(c)
            for c in criteres.d_une_classe(session, visibles, groupe)
        ],
        erreurs=ErreursClasseVue.model_validate(
            erreurs.d_une_classe(session, visibles, groupe.id_enseignant)
        ),
    )
