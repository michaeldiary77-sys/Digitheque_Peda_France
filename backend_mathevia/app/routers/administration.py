"""Administration (Sprint 5 : S5-1 côté traitement, S5-2, S5-3).

Chaque route exige le rôle ADMINISTRATEUR, un compte actif et le périmètre correspondant
dans `profil_administrateur.perimetre` :

| Périmètre | Routes |
|---|---|
| `COMPTES_ROLES` | `/admin/comptes…` (recherche, rôle, suspension) |
| `JOURNAL_AUDIT` | `/admin/journal` |
| `DROITS_RGPD` | `/admin/droits-rgpd…` |

Un administrateur ne modifie pas un autre compte administrateur par l'API (ni le sien) :
ces comptes se gèrent avec `scripts/creer_admin.py`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select

from app.dependances import Courrier, SessionBD, exiger_perimetre
from app.models import (
    DemandeDroitRGPD,
    PerimetreAdministration,
    RoleUtilisateur,
    StatutCompte,
    StatutDemandeRGPD,
    TypeDroit,
    TypeEvenementAudit,
    Utilisateur,
)
from app.schemas.administration import (
    ActionStatut,
    ChangementRole,
    ChangementStatut,
    CompteVue,
    DemandeDroitAdmin,
    EvenementVue,
    PageComptes,
    PageJournal,
)
from app.services.administration import (
    changer_role,
    lire_journal,
    reactiver,
    rechercher_comptes,
    suspendre,
)
from app.services.authentification import maintenant
from app.services.courriel import Courriel
from app.services.droits import anonymiser, echeance, marquer_traitee

routeur = APIRouter(prefix="/admin", tags=["administration"])

AdminComptes = Annotated[
    Utilisateur, Depends(exiger_perimetre(PerimetreAdministration.COMPTES_ROLES))
]
AdminJournal = Annotated[
    Utilisateur, Depends(exiger_perimetre(PerimetreAdministration.JOURNAL_AUDIT))
]
AdminDroits = Annotated[Utilisateur, Depends(exiger_perimetre(PerimetreAdministration.DROITS_RGPD))]

Limite = Annotated[int, Query(ge=1, le=200)]
Decalage = Annotated[int, Query(ge=0)]


def compte_modifiable(session, id_utilisateur: UUID) -> Utilisateur:
    compte = session.get(Utilisateur, id_utilisateur)
    if compte is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Compte introuvable.")
    if compte.role is RoleUtilisateur.ADMINISTRATEUR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Un compte administrateur ne se modifie pas par l'API.",
        )
    return compte


# ---- comptes (S5-3, C70)


@routeur.get("/comptes", response_model=PageComptes, summary="Rechercher des comptes")
def lister_comptes(
    _admin: AdminComptes,
    session: SessionBD,
    email: Annotated[str | None, Query(max_length=120)] = None,
    role: RoleUtilisateur | None = None,
    statut: StatutCompte | None = None,
    limite: Limite = 50,
    decalage: Decalage = 0,
) -> PageComptes:
    total, comptes = rechercher_comptes(session, email, role, statut, limite, decalage)
    return PageComptes(total=total, comptes=[CompteVue.model_validate(c) for c in comptes])


@routeur.get("/comptes/{id_utilisateur}", response_model=CompteVue, summary="Lire un compte")
def lire_compte(id_utilisateur: UUID, _admin: AdminComptes, session: SessionBD) -> CompteVue:
    compte = session.get(Utilisateur, id_utilisateur)
    if compte is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Compte introuvable.")
    return CompteVue.model_validate(compte)


@routeur.put(
    "/comptes/{id_utilisateur}/role",
    response_model=CompteVue,
    summary="Modifier le rôle d'un compte (C36)",
    responses={
        403: {"description": "Compte administrateur : non modifiable par l'API."},
        404: {"description": "Compte introuvable."},
        409: {"description": "Le compte a déjà ce rôle."},
    },
)
def modifier_role(
    id_utilisateur: UUID, donnees: ChangementRole, admin: AdminComptes, session: SessionBD
) -> CompteVue:
    """Trace « ancien -> nouveau » dans le journal (C71), ferme les sessions du compte ;
    le profil du nouveau rôle est à compléter à la prochaine connexion."""
    compte = compte_modifiable(session, id_utilisateur)
    nouveau = RoleUtilisateur(donnees.role.value)
    if compte.role is nouveau:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Le compte a déjà ce rôle."
        )
    changer_role(session, compte, nouveau, admin, donnees.motif)
    session.commit()
    return CompteVue.model_validate(compte)


@routeur.post(
    "/comptes/{id_utilisateur}/statut",
    response_model=CompteVue,
    summary="Suspendre ou réactiver un compte (C70)",
    responses={409: {"description": "Le compte est déjà dans cet état."}},
)
def modifier_statut(
    id_utilisateur: UUID, donnees: ChangementStatut, admin: AdminComptes, session: SessionBD
) -> CompteVue:
    compte = compte_modifiable(session, id_utilisateur)
    suspendu = compte.statut_compte is StatutCompte.SUSPENDU
    if donnees.action is ActionStatut.SUSPENDRE:
        if suspendu:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Compte déjà suspendu."
            )
        suspendre(session, compte, admin, donnees.motif)
    else:
        if not suspendu:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Le compte n'est pas suspendu."
            )
        reactiver(session, compte, admin, donnees.motif)
    session.commit()
    return CompteVue.model_validate(compte)


# ---- journal d'audit (S5-2, C35, H16)


@routeur.get("/journal", response_model=PageJournal, summary="Consulter le journal d'audit")
def consulter_journal(
    _admin: AdminJournal,
    session: SessionBD,
    type_evenement: TypeEvenementAudit | None = None,
    action: Annotated[str | None, Query(max_length=80)] = None,
    id_utilisateur: UUID | None = None,
    id_auteur: UUID | None = None,
    depuis: datetime | None = None,
    jusqu_a: datetime | None = None,
    limite: Limite = 50,
    decalage: Decalage = 0,
) -> PageJournal:
    """Du plus récent au plus ancien. Le journal est en lecture seule, y compris en base
    (déclencheur de la migration 0007)."""
    total, evenements = lire_journal(
        session,
        type_evenement=type_evenement,
        action=action,
        id_utilisateur=id_utilisateur,
        id_auteur=id_auteur,
        depuis=depuis,
        jusqu_a=jusqu_a,
        limite=limite,
        decalage=decalage,
    )
    return PageJournal(total=total, evenements=[EvenementVue.model_validate(e) for e in evenements])


# ---- traitement des droits RGPD (S5-1, C4, H2)


def vue_admin(session, demande: DemandeDroitRGPD) -> DemandeDroitAdmin:
    compte = session.get(Utilisateur, demande.id_utilisateur)
    limite = echeance(demande)
    return DemandeDroitAdmin(
        id_demande_droit_rgpd=demande.id_demande_droit_rgpd,
        type_droit=demande.type_droit,
        statut=demande.statut,
        date_demande=demande.date_demande,
        date_traitement=demande.date_traitement,
        echeance=limite,
        id_utilisateur=demande.id_utilisateur,
        email=compte.email,
        en_retard=demande.statut is StatutDemandeRGPD.ENREGISTREE and limite < maintenant(),
    )


@routeur.get(
    "/droits-rgpd",
    response_model=list[DemandeDroitAdmin],
    summary="Demandes de droits RGPD (les plus anciennes d'abord)",
)
def lister_demandes(
    _admin: AdminDroits,
    session: SessionBD,
    statut: StatutDemandeRGPD | None = StatutDemandeRGPD.ENREGISTREE,
    limite: Limite = 50,
    decalage: Decalage = 0,
) -> list[DemandeDroitAdmin]:
    requete = select(DemandeDroitRGPD)
    if statut:
        requete = requete.where(DemandeDroitRGPD.statut == statut)
    demandes = session.scalars(
        requete.order_by(DemandeDroitRGPD.date_demande).limit(limite).offset(decalage)
    )
    return [vue_admin(session, d) for d in demandes]


@routeur.post(
    "/droits-rgpd/{id_demande}/traiter",
    response_model=DemandeDroitAdmin,
    summary="Traiter une demande (l'effacement anonymise le compte)",
    responses={404: {"description": "Demande introuvable."}, 409: {"description": "Déjà traitée."}},
)
def traiter_demande(
    id_demande: UUID, admin: AdminDroits, session: SessionBD, courrier: Courrier
) -> DemandeDroitAdmin:
    """Effacement : anonymisation partielle immédiate et irréversible (C4, ADR-14).
    Rectification et autre droit : l'administrateur a fait le nécessaire, la demande est
    close. L'utilisateur est prévenu par e-mail (avant l'anonymisation de son adresse)."""
    demande = session.get(DemandeDroitRGPD, id_demande)
    if demande is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Demande introuvable.")
    if demande.statut is StatutDemandeRGPD.TRAITEE:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Demande déjà traitée.")

    compte = session.get(Utilisateur, demande.id_utilisateur)
    courriel = Courriel(
        destinataire=compte.email,
        sujet="AutoPed : votre demande RGPD a été traitée",
        corps=(
            f"Bonjour {compte.prenom},\n\n"
            + (
                "Votre compte et vos données personnelles ont été effacés, comme vous l'avez "
                "demandé. Ce message est le dernier que vous recevrez."
                if demande.type_droit is TypeDroit.EFFACEMENT
                else "Votre demande relative à vos données personnelles a été traitée."
            )
        ),
    )
    marquer_traitee(session, demande, auteur=admin)
    if demande.type_droit is TypeDroit.EFFACEMENT:
        anonymiser(session, compte)
    session.commit()
    courrier.envoyer(courriel)
    return vue_admin(session, demande)
