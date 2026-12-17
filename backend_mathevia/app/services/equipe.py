"""Équipe d'un établissement et indicateurs de ses classes (ET-01 à ET-03 ; 0021, ADR-29).

L'établissement invite un enseignant par son adresse ; l'enseignant accepte ou refuse dans son
espace, et peut partir à tout moment. La réponse à une invitation ne dit jamais si l'adresse
est inscrite. Tant qu'il est membre, l'établissement voit ses classes et leurs résultats
**moyens**, à partir de `EFFECTIF_MIN` élèves ayant des résultats : jamais ceux d'un élève.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import (
    Abonnement,
    Affectation,
    AppartenanceGroupe,
    Etablissement,
    Groupe,
    MembreEtablissement,
    ProfilAdministrateurEtablissement,
    Ressource,
    StatutRessource,
    Utilisateur,
)
from app.services import groupes, places, suivi_eleve
from app.services.authentification import maintenant
from app.services.conception import ErreurConception
from app.services.courriel import Courriel
from app.services.invitations import DELAI_RENVOI, DUREE, ResultatInvitation

EFFECTIF_MIN = 3


class StatutMembre(StrEnum):
    MEMBRE = "MEMBRE"
    INVITE = "INVITE"
    REFUSE = "REFUSE"
    EXPIRE = "EXPIRE"


def statut(membre: MembreEtablissement) -> StatutMembre:
    if membre.date_acceptation is not None:
        return StatutMembre.MEMBRE
    if membre.date_refus is not None:
        return StatutMembre.REFUSE
    if membre.date_envoi <= maintenant() - DUREE:
        return StatutMembre.EXPIRE
    return StatutMembre.INVITE


def etablissement_de(session: Session, administrateur: Utilisateur) -> Etablissement:
    profil = session.get(ProfilAdministrateurEtablissement, administrateur.id_utilisateur)
    if profil is None:
        raise ErreurConception("Complétez d'abord le profil de votre établissement.", 404)
    return session.get(Etablissement, profil.id_etablissement)


def equipe(session: Session, etablissement: Etablissement) -> list[MembreEtablissement]:
    return list(
        session.scalars(
            select(MembreEtablissement)
            .where(
                MembreEtablissement.id_etablissement == etablissement.id_etablissement,
                MembreEtablissement.date_retrait.is_(None),
            )
            .order_by(MembreEtablissement.email)
        )
    )


# ---- invitations


def preparer(
    session: Session, etablissement: Etablissement, emails: list[str]
) -> tuple[dict[str, ResultatInvitation], list[MembreEtablissement]]:
    """Enregistre les invitations ; rend le résultat par adresse et celles à envoyer."""
    ident = etablissement.id_etablissement
    # Verrou : deux demandes simultanées ne dépassent pas la limite quotidienne.
    session.execute(
        select(Etablissement.id_etablissement)
        .where(Etablissement.id_etablissement == ident)
        .with_for_update()
    )
    lignes = {
        m.email: m
        for m in session.scalars(
            select(MembreEtablissement).where(MembreEtablissement.id_etablissement == ident)
        )
    }
    hier = maintenant() - DELAI_RENVOI
    resultats: dict[str, ResultatInvitation] = {}
    a_envoyer: list[MembreEtablissement] = []
    for email in dict.fromkeys(emails):
        ligne = lignes.get(email)
        presente = ligne is not None and ligne.date_retrait is None
        if presente and ligne.date_acceptation is not None:
            resultats[email] = ResultatInvitation.DEJA_MEMBRE
        elif presente and ligne.date_refus is not None:
            resultats[email] = ResultatInvitation.REFUSEE
        elif ligne is not None and ligne.date_envoi > hier:
            resultats[email] = ResultatInvitation.DEJA_INVITEE
        else:
            resultats[email] = ResultatInvitation.ENVOYEE
            a_envoyer.append(ligne or MembreEtablissement(id_etablissement=ident, email=email))
    deja = sum(m.date_envoi > hier for m in lignes.values())
    maximum = parametres.invitations_max_par_jour
    if deja + len(a_envoyer) > maximum:
        raise ErreurConception(
            f"Vous pouvez envoyer {maximum} invitations par jour : "
            f"il vous en reste {max(0, maximum - deja)} aujourd'hui.",
            429,
        )
    for membre in a_envoyer:
        membre.date_envoi = maintenant()
        membre.id_enseignant = membre.date_acceptation = None
        membre.date_refus = membre.date_retrait = None
        session.add(membre)
    session.flush()
    return resultats, a_envoyer


def courriel_invitation(email: str, etablissement: Etablissement) -> Courriel:
    return Courriel(
        destinataire=email,
        sujet="AutoPed : invitation de votre établissement",
        corps=(
            "Bonjour,\n\n"
            f"« {etablissement.nom} » ({etablissement.ville}) vous invite à rejoindre son équipe "
            "d'enseignants sur AutoPed.\n\n"
            "Vous avez déjà un compte : connectez-vous, l'invitation est sur « Mes classes ».\n"
            f"{parametres.url_frontend}/connexion\n\n"
            "Vous n'avez pas de compte : créez-en un avec cette adresse e-mail, en choisissant "
            f"« Enseignant ».\n{parametres.url_frontend}/inscription\n\n"
            "En acceptant, l'établissement voit vos classes et leurs résultats moyens, jamais "
            "ceux d'un élève. Si vous ne connaissez pas cet établissement, ignorez ce message."
        ),
    )


def detacher_classes(session: Session, membre: MembreEtablissement) -> None:
    """Fin de l'appartenance : les places prises par ses classes redeviennent libres."""
    for groupe in session.scalars(
        select(Groupe)
        .join(Abonnement, Abonnement.id_abonnement == Groupe.id_abonnement)
        .where(
            Groupe.id_enseignant == membre.id_enseignant,
            Abonnement.id_etablissement == membre.id_etablissement,
        )
    ).all():
        places.detacher_groupe(session, groupe)


def retirer(session: Session, etablissement: Etablissement, id_membre: UUID) -> None:
    membre = session.get(MembreEtablissement, id_membre)
    if (
        membre is None
        or membre.id_etablissement != etablissement.id_etablissement
        or membre.date_retrait is not None
    ):
        raise ErreurConception("Cet enseignant n'est pas dans votre équipe.", 404)
    terminer(session, membre)


def terminer(session: Session, membre: MembreEtablissement) -> None:
    if membre.date_acceptation is not None:
        detacher_classes(session, membre)
    membre.date_retrait = maintenant()
    session.flush()


# ---- enseignant


def appartenances(
    session: Session, enseignant: Utilisateur
) -> list[tuple[MembreEtablissement, Etablissement]]:
    """Établissements dont il est membre, et invitations en cours."""
    m = MembreEtablissement
    return list(
        session.execute(
            select(m, Etablissement)
            .join(Etablissement, Etablissement.id_etablissement == m.id_etablissement)
            .where(
                m.date_retrait.is_(None),
                or_(
                    and_(
                        m.id_enseignant == enseignant.id_utilisateur,
                        m.date_acceptation.is_not(None),
                    ),
                    and_(
                        m.email == enseignant.email,
                        m.date_acceptation.is_(None),
                        m.date_refus.is_(None),
                        m.date_envoi > maintenant() - DUREE,
                    ),
                ),
            )
            .order_by(Etablissement.nom)
        ).tuples()
    )


def la_mienne(
    session: Session, enseignant: Utilisateur, id_membre: UUID, acceptee: bool
) -> MembreEtablissement:
    for membre, _ in appartenances(session, enseignant):
        if membre.id_membre == id_membre and (membre.date_acceptation is not None) is acceptee:
            return membre
    raise ErreurConception("Cette invitation n'existe plus.", 404)


def accepter(session: Session, enseignant: Utilisateur, id_membre: UUID) -> None:
    membre = la_mienne(session, enseignant, id_membre, acceptee=False)
    membre.id_enseignant = enseignant.id_utilisateur
    membre.date_acceptation = maintenant()
    session.flush()


def refuser(session: Session, enseignant: Utilisateur, id_membre: UUID) -> None:
    la_mienne(session, enseignant, id_membre, acceptee=False).date_refus = maintenant()
    session.flush()


def quitter(session: Session, enseignant: Utilisateur, id_membre: UUID) -> None:
    terminer(session, la_mienne(session, enseignant, id_membre, acceptee=True))


def purger(session: Session, instant: datetime) -> int:
    """Invitations sans suite et membres partis : pas gardés au-delà de 30 jours."""
    m = MembreEtablissement
    limite = instant - DUREE
    return session.execute(
        delete(m).where(
            m.date_envoi < limite,
            or_(m.date_acceptation.is_(None), m.date_retrait < instant - timedelta(days=1)),
        )
    ).rowcount


# ---- classes et indicateurs


def classes(session: Session, etablissement: Etablissement) -> list[tuple[Groupe, Utilisateur]]:
    """Classes des enseignants membres."""
    m = MembreEtablissement
    return list(
        session.execute(
            select(Groupe, Utilisateur)
            .join(Utilisateur, Utilisateur.id_utilisateur == Groupe.id_enseignant)
            .join(m, m.id_enseignant == Groupe.id_enseignant)
            .where(
                m.id_etablissement == etablissement.id_etablissement,
                m.date_acceptation.is_not(None),
                m.date_retrait.is_(None),
            )
            .order_by(Utilisateur.nom, Utilisateur.prenom, Groupe.nom)
        ).tuples()
    )


def ma_classe(session: Session, etablissement: Etablissement, id_groupe: UUID) -> Groupe:
    for groupe, _ in classes(session, etablissement):
        if groupe.id_groupe == id_groupe:
            return groupe
    raise ErreurConception("Cette classe n'est pas celle d'un enseignant de votre équipe.", 404)


@dataclass(frozen=True)
class Indicateurs:
    """None : moins de `EFFECTIF_MIN` élèves ont des résultats (aucun élève reconnaissable)."""

    eleves: int
    travaux_donnes: int
    travail_fait: int | None  # % des travaux attendus
    reussite: int | None  # % aux quiz
    a_renforcer: list[str]  # libellés, trois au plus


def indicateurs(session: Session, groupe: Groupe) -> Indicateurs:
    membres = groupes.membres(session, groupe)
    visibles = [m.id_utilisateur for m in membres if groupes.donnees_visibles(session, m)]
    travaux = groupes.affectations(session, groupe)
    suivis = [(a, c) for a, c in travaux if c.suivie]
    fait = None
    if suivis and len(visibles) >= EFFECTIF_MIN:
        faits = sum(len(groupes.faits(session, a, visibles, c)) for a, c in suivis)
        fait = groupes.pourcentage(Decimal(faits), Decimal(len(suivis) * len(visibles)))
    bilans = [b for b in groupes.bilans(session, visibles).values() if b.quiz_termines]
    reussite, faibles = None, []
    if len(bilans) >= EFFECTIF_MIN:
        reussite = groupes.pourcentage(
            sum((b.score for b in bilans), Decimal(0)),
            sum((b.score_max for b in bilans), Decimal(0)),
        )
        communes = groupes.progression_du_groupe(groupes.progression_par_notion(session, visibles))
        faibles = [
            n.libelle
            for n in suivi_eleve.a_renforcer([n for n, nb in communes if nb >= EFFECTIF_MIN])
        ]
    return Indicateurs(len(membres), len(travaux), fait, reussite, faibles[:3])


# ---- activités (ET-02)


def affecter(
    session: Session,
    etablissement: Etablissement,
    id_groupe: UUID,
    id_ressource: UUID,
    date_echeance: datetime | None,
    consigne: str | None,
) -> Affectation:
    """Quiz ou exercice du catalogue, donné au nom de l'établissement ; l'enseignant peut le
    modifier ou le retirer comme ses propres travaux."""
    groupe = ma_classe(session, etablissement, id_groupe)
    ressource = session.get(Ressource, id_ressource)
    if ressource is None or ressource.statut is not StatutRessource.PUBLIE:
        raise ErreurConception("Ressource publiée introuvable.", 404)
    texte = f"Donné par {etablissement.nom}." + (f" {consigne}" if consigne else "")
    return groupes.affecter(session, groupe, id_ressource, date_echeance, texte[:500])


def nombre_eleves(session: Session, ids_groupes: list[UUID]) -> int:
    """Élèves distincts : un élève de deux classes ne compte qu'une fois."""
    return session.scalar(
        select(func.count(AppartenanceGroupe.id_apprenant.distinct())).where(
            AppartenanceGroupe.id_groupe.in_(ids_groupes)
        )
    )
