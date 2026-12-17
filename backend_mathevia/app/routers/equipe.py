"""Équipe, classes et activités d'un établissement (0021, ET-01 à ET-03, ADR-29).

- `/etablissement` (ADMINISTRATEUR_ETABLISSEMENT actif) : inviter et retirer des enseignants,
  voir leurs classes et les résultats moyens, donner une activité. Sans abonnement requis.
- `/enseignant/etablissements` : accepter, refuser, quitter.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Response, status
from sqlalchemy import select

from app.dependances import Courrier, SessionBD
from app.models import Abonnement, Utilisateur
from app.routers.famille import appliquer
from app.routers.gestion import AdminEtablissement
from app.routers.groupes import Enseignant
from app.schemas.classe import InvitationResultat, NouvellesInvitations
from app.schemas.equipe import (
    ActiviteEtablissement,
    ClasseEtablissement,
    EquipeInvitee,
    EquipeVue,
    EtablissementEnseignant,
    MembreVueEquipe,
)
from app.services import equipe as service
from app.services import invitations

routeur = APIRouter(prefix="/etablissement", tags=["équipe de l'établissement"])
routeur_enseignant = APIRouter(
    prefix="/enseignant/etablissements", tags=["équipe de l'établissement"]
)
SANS_CONTENU = status.HTTP_204_NO_CONTENT


@routeur.get("/equipe", response_model=EquipeVue, summary="Enseignants, classes et indicateurs")
def voir(moi: AdminEtablissement, session: SessionBD) -> EquipeVue:
    etablissement = appliquer(session, service.etablissement_de, moi)
    membres = []
    for membre in service.equipe(session, etablissement):
        enseignant = (
            session.get(Utilisateur, membre.id_enseignant) if membre.id_enseignant else None
        )
        membres.append(
            MembreVueEquipe(
                id_membre=membre.id_membre,
                email=membre.email,
                nom=enseignant.nom if enseignant else None,
                prenom=enseignant.prenom if enseignant else None,
                statut=service.statut(membre),
                date_envoi=membre.date_envoi,
            )
        )
    abonnements = set(
        session.scalars(
            select(Abonnement.id_abonnement).where(
                Abonnement.id_etablissement == etablissement.id_etablissement
            )
        )
    )
    classes = []
    for groupe, enseignant in service.classes(session, etablissement):
        i = service.indicateurs(session, groupe)
        classes.append(
            ClasseEtablissement(
                id_groupe=groupe.id_groupe,
                nom=groupe.nom,
                niveau=groupe.niveau,
                enseignant=f"{enseignant.prenom} {enseignant.nom}",
                rattachee=groupe.id_abonnement in abonnements,
                eleves=i.eleves,
                travaux_donnes=i.travaux_donnes,
                travail_fait=i.travail_fait,
                reussite=i.reussite,
                a_renforcer=i.a_renforcer,
            )
        )
    return EquipeVue(
        etablissement=etablissement.nom,
        effectif_min=service.EFFECTIF_MIN,
        enseignants=sum(m.statut is service.StatutMembre.MEMBRE for m in membres),
        eleves=service.nombre_eleves(session, [c.id_groupe for c in classes]),
        equipe=membres,
        classes=classes,
    )


@routeur.post(
    "/equipe",
    response_model=EquipeInvitee,
    summary="Inviter des enseignants par leur adresse (avec ou sans compte)",
)
def inviter(
    donnees: NouvellesInvitations, moi: AdminEtablissement, session: SessionBD, courrier: Courrier
) -> EquipeInvitee:
    etablissement = appliquer(session, service.etablissement_de, moi)
    resultats, a_envoyer = appliquer(session, service.preparer, etablissement, donnees.emails)
    courriels = [service.courriel_invitation(m.email, etablissement) for m in a_envoyer]
    session.commit()  # aucune transaction ouverte pendant les envois
    echecs = invitations.envoyer(courrier, courriels)
    if echecs:
        invitations.marquer_non_envoyees(session, [m for m in a_envoyer if m.email in echecs])
        session.commit()
        resultats |= dict.fromkeys(echecs, invitations.ResultatInvitation.EMAIL_NON_ENVOYE)
    return EquipeInvitee(
        resultats=[InvitationResultat(email=e, resultat=r) for e, r in resultats.items()]
    )


@routeur.delete(
    "/equipe/{id_membre}",
    status_code=SANS_CONTENU,
    summary="Retirer un enseignant ou annuler son invitation ; ses classes sont détachées",
)
def retirer(id_membre: UUID, moi: AdminEtablissement, session: SessionBD) -> Response:
    etablissement = appliquer(session, service.etablissement_de, moi)
    appliquer(session, service.retirer, etablissement, id_membre)
    return Response(status_code=SANS_CONTENU)


@routeur.post(
    "/classes/{id_groupe}/affectations",
    status_code=SANS_CONTENU,
    summary="Donner un quiz ou un exercice du catalogue à une classe de l'équipe",
)
def donner(
    id_groupe: UUID, donnees: ActiviteEtablissement, moi: AdminEtablissement, session: SessionBD
) -> Response:
    etablissement = appliquer(session, service.etablissement_de, moi)
    appliquer(
        session,
        service.affecter,
        etablissement,
        id_groupe,
        donnees.id_ressource,
        donnees.date_echeance,
        (donnees.consigne or "").strip() or None,
    )
    return Response(status_code=SANS_CONTENU)


# ---- enseignant


@routeur_enseignant.get(
    "", response_model=list[EtablissementEnseignant], summary="Mes établissements et invitations"
)
def mes_etablissements(moi: Enseignant, session: SessionBD) -> list[EtablissementEnseignant]:
    return [
        EtablissementEnseignant(
            id_membre=membre.id_membre,
            etablissement=etablissement.nom,
            ville=etablissement.ville,
            membre=membre.date_acceptation is not None,
            date_envoi=membre.date_envoi,
        )
        for membre, etablissement in service.appartenances(session, moi)
    ]


@routeur_enseignant.post(
    "/{id_membre}/acceptation", status_code=SANS_CONTENU, summary="Rejoindre l'équipe"
)
def accepter(id_membre: UUID, moi: Enseignant, session: SessionBD) -> Response:
    appliquer(session, service.accepter, moi, id_membre)
    return Response(status_code=SANS_CONTENU)


@routeur_enseignant.post("/{id_membre}/refus", status_code=SANS_CONTENU, summary="Refuser")
def refuser(id_membre: UUID, moi: Enseignant, session: SessionBD) -> Response:
    appliquer(session, service.refuser, moi, id_membre)
    return Response(status_code=SANS_CONTENU)


@routeur_enseignant.delete("/{id_membre}", status_code=SANS_CONTENU, summary="Quitter l'équipe")
def quitter(id_membre: UUID, moi: Enseignant, session: SessionBD) -> Response:
    appliquer(session, service.quitter, moi, id_membre)
    return Response(status_code=SANS_CONTENU)
