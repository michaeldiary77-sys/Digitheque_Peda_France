"""Administration des comptes et lecture du journal (Sprint 5 : S5-2, S5-3, C35, C36, C70, C71).

Chaque modification d'un compte est tracée (`MODIFICATION_COMPTE`) avec l'administrateur
pour auteur et l'ancienne et la nouvelle valeur dans `details` (C71).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import (
    EvenementAudit,
    RoleUtilisateur,
    StatutCompte,
    TypeEvenementAudit,
    Utilisateur,
)
from app.services.authentification import fermer_sessions, journaliser
from app.services.comptes import profil_complet, statut_apres_profil

# ---- recherche


def rechercher_comptes(
    session: Session,
    email: str | None,
    role: RoleUtilisateur | None,
    statut: StatutCompte | None,
    limite: int,
    decalage: int,
) -> tuple[int, list[Utilisateur]]:
    requete: Select = select(Utilisateur)
    if email:
        motif = email.strip().lower().replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
        requete = requete.where(Utilisateur.email.like(f"%{motif}%", escape="\\"))
    if role:
        requete = requete.where(Utilisateur.role == role)
    if statut:
        requete = requete.where(Utilisateur.statut_compte == statut)
    total = session.scalar(select(func.count()).select_from(requete.subquery()))
    comptes = session.scalars(
        requete.order_by(Utilisateur.date_creation.desc(), Utilisateur.id_utilisateur)
        .limit(limite)
        .offset(decalage)
    )
    return total, list(comptes)


def lire_journal(
    session: Session,
    *,
    type_evenement: TypeEvenementAudit | None,
    action: str | None,
    id_utilisateur,
    id_auteur,
    depuis: datetime | None,
    jusqu_a: datetime | None,
    limite: int,
    decalage: int,
) -> tuple[int, list[EvenementAudit]]:
    """S5-2 : événements du plus récent au plus ancien, filtres combinables."""
    requete: Select = select(EvenementAudit)
    if type_evenement:
        requete = requete.where(EvenementAudit.type_evenement == type_evenement)
    if action:
        requete = requete.where(EvenementAudit.action == action.strip().upper())
    if id_utilisateur:
        requete = requete.where(EvenementAudit.id_utilisateur == id_utilisateur)
    if id_auteur:
        requete = requete.where(EvenementAudit.id_utilisateur_auteur == id_auteur)
    if depuis:
        requete = requete.where(EvenementAudit.date_heure >= depuis)
    if jusqu_a:
        requete = requete.where(EvenementAudit.date_heure <= jusqu_a)
    total = session.scalar(select(func.count()).select_from(requete.subquery()))
    evenements = session.scalars(
        requete.order_by(EvenementAudit.date_heure.desc(), EvenementAudit.id_evenement_audit)
        .limit(limite)
        .offset(decalage)
    )
    return total, list(evenements)


# ---- modifications


def changer_role(
    session: Session,
    compte: Utilisateur,
    nouveau: RoleUtilisateur,
    administrateur: Utilisateur,
    motif: str | None,
) -> None:
    """S5-3, C36 : le profil du nouveau rôle est à compléter ; les sessions sont fermées.

    La date de naissance n'existe que pour l'apprenant (CHECK du Sprint 1) : elle est
    effacée quand le compte quitte ce rôle. L'ancien profil est conservé.
    """
    ancien = compte.role
    compte.role = nouveau
    if nouveau is not RoleUtilisateur.APPRENANT:
        compte.date_naissance = None
    if compte.statut_compte in (StatutCompte.ACTIF, StatutCompte.EN_ATTENTE_ACTIVATION):
        compte.statut_compte = (
            statut_apres_profil(session, compte)
            if profil_complet(session, compte)
            else StatutCompte.EN_ATTENTE_ACTIVATION
        )
    fermer_sessions(session, compte)
    details = f"{ancien.value} -> {nouveau.value}"
    if motif:
        details += f" ; motif : {motif}"
    journaliser(
        session,
        TypeEvenementAudit.MODIFICATION_COMPTE,
        "CHANGEMENT_ROLE",
        compte,
        details,
        auteur=administrateur,
    )


def suspendre(
    session: Session, compte: Utilisateur, administrateur: Utilisateur, motif: str | None
) -> None:
    """C70 : la suspension ferme toutes les sessions ; la connexion répond 403."""
    ancien = compte.statut_compte
    compte.statut_compte = StatutCompte.SUSPENDU
    fermer_sessions(session, compte)
    _tracer_statut(session, compte, administrateur, "SUSPENSION_COMPTE", ancien, motif)


def reactiver(
    session: Session, compte: Utilisateur, administrateur: Utilisateur, motif: str | None
) -> None:
    """Le compte retrouve le statut que ses données justifient (profil, accord parental)."""
    ancien = compte.statut_compte
    compte.statut_compte = StatutCompte.EN_ATTENTE_ACTIVATION
    if profil_complet(session, compte):
        compte.statut_compte = statut_apres_profil(session, compte)
    _tracer_statut(session, compte, administrateur, "REACTIVATION_COMPTE", ancien, motif)


def _tracer_statut(session, compte, administrateur, action, ancien, motif) -> None:
    details = f"{ancien.value} -> {compte.statut_compte.value}"
    if motif:
        details += f" ; motif : {motif}"
    journaliser(
        session,
        TypeEvenementAudit.MODIFICATION_COMPTE,
        action,
        compte,
        details,
        auteur=administrateur,
    )
