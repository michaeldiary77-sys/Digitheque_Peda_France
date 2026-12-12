"""Soumission, relecture, droits d'auteur et publication (Sprint 8, T-S8-05 à T-S8-08).

Règles (ADR-17) :

- soumettre exige le statut COMPILE : la dernière version compile sans erreur (C33) ;
- tout relecteur actif peut décider ; il ne relit pas une ressource dont il est l'auteur ;
- un refus porte un motif d'au moins 10 caractères (C29), transmis au concepteur ;
- publier exige le statut VALIDE et des droits d'auteur vérifiés par un administrateur ;
  la ressource devient visible au catalogue et, si elle est publique, indexable ;
- décisions, droits et publication sont tracés au journal d'audit (type CONTENU).
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import (
    DecisionRelecture,
    DroitsAuteur,
    NatureDroits,
    NiveauAcces,
    ProfilRelecteur,
    Relecture,
    Ressource,
    RoleUtilisateur,
    StatutCompte,
    TypeEvenementAudit,
    TypeRessource,
    Utilisateur,
)
from app.services import conception
from app.services.authentification import journaliser, maintenant
from app.services.conception import ErreurConception, appliquer
from app.services.courriel import Courriel
from app.services.cycle_ressource import Evenement


def relecture_en_attente(session: Session, ressource: Ressource) -> Relecture | None:
    return session.scalar(
        select(Relecture).where(
            Relecture.id_ressource == ressource.id_ressource, Relecture.decision.is_(None)
        )
    )


def historique(session: Session, ressource: Ressource) -> list[Relecture]:
    return list(
        session.scalars(
            select(Relecture)
            .where(Relecture.id_ressource == ressource.id_ressource)
            .order_by(Relecture.date_soumission)
        )
    )


# ---- soumission (T-S8-05)


def soumettre(session: Session, ressource: Ressource) -> Relecture:
    appliquer(ressource, Evenement.SOUMISSION)  # 409 si la dernière version n'a pas compilé
    version = conception.derniere_version(session, ressource)  # None pour un quiz
    relecture = Relecture(
        id_ressource=ressource.id_ressource,
        id_version_document=version.id_version_document if version else None,
    )
    session.add(relecture)
    session.flush()
    return relecture


def relecteurs_a_prevenir(session: Session, ressource: Ressource) -> list[Utilisateur]:
    """Relecteurs actifs qui relisent ce niveau ; à défaut, tous les relecteurs actifs."""
    actifs = list(
        session.scalars(
            select(Utilisateur)
            .join(ProfilRelecteur, ProfilRelecteur.id_utilisateur == Utilisateur.id_utilisateur)
            .where(
                Utilisateur.role == RoleUtilisateur.RELECTEUR,
                Utilisateur.statut_compte == StatutCompte.ACTIF,
                Utilisateur.id_utilisateur != ressource.id_auteur,
            )
        )
    )
    niveau = ressource.niveau.code
    du_niveau = [
        u for u in actifs if niveau in session.get(ProfilRelecteur, u.id_utilisateur).niveaux_relus
    ]
    return du_niveau or actifs


def courriel_soumission(relecteur: Utilisateur, ressource: Ressource) -> Courriel:
    return Courriel(
        destinataire=relecteur.email,
        sujet=f"AutoPed : « {ressource.titre} » attend une relecture",
        corps=(
            f"Bonjour {relecteur.prenom},\n\nUne ressource ({ressource.type_ressource.value}, "
            f"niveau {ressource.niveau.libelle}) a été soumise à la relecture : "
            f"« {ressource.titre} ».\n\n"
            f"Pour la relire : {parametres.url_frontend}/relecture"
        ),
    )


# ---- décision (T-S8-06)


def decider(
    session: Session,
    ressource: Ressource,
    relecteur: Utilisateur,
    decision: DecisionRelecture,
    motif: str | None,
) -> Relecture:
    if ressource.id_auteur == relecteur.id_utilisateur:
        raise ErreurConception(
            "Vous ne pouvez pas relire une ressource dont vous êtes l'auteur.", 403
        )
    refus = decision is DecisionRelecture.REFUSE
    if refus and (motif is None or len(motif.strip()) < 10):
        raise ErreurConception("Un refus doit être motivé (10 caractères au moins).", 422)
    relecture = relecture_en_attente(session, ressource)
    appliquer(ressource, Evenement.REFUS if refus else Evenement.VALIDATION)
    if not refus and ressource.type_ressource is TypeRessource.QUIZ:
        from app.services.quiz import valider_corrections  # import local : pas de cycle

        valider_corrections(session, ressource, relecteur)
    relecture.id_relecteur = relecteur.id_utilisateur
    relecture.decision = decision
    relecture.motif = motif.strip() if motif else None
    relecture.date_decision = maintenant()
    details = f"ressource {ressource.id_ressource}"
    if relecture.version is not None:
        details += f" ; version {relecture.version.numero}"
    if relecture.motif:
        details += f" ; motif : {relecture.motif}"
    journaliser(
        session,
        TypeEvenementAudit.CONTENU,
        "RELECTURE_REFUSEE" if refus else "RELECTURE_VALIDEE",
        auteur_de(session, ressource),
        details,
        auteur=relecteur,
    )
    session.flush()
    return relecture


def auteur_de(session: Session, ressource: Ressource) -> Utilisateur | None:
    return session.get(Utilisateur, ressource.id_auteur) if ressource.id_auteur else None


def courriel_decision(
    concepteur: Utilisateur, ressource: Ressource, relecture: Relecture
) -> Courriel:
    if relecture.decision is DecisionRelecture.VALIDE:
        corps = (
            f"Bonjour {concepteur.prenom},\n\nVotre ressource « {ressource.titre} » a été "
            "validée par un relecteur. Elle sera publiée une fois ses droits d'auteur vérifiés."
        )
    else:
        corps = (
            f"Bonjour {concepteur.prenom},\n\nVotre ressource « {ressource.titre} » n'a pas été "
            f"validée. Motif du relecteur :\n\n{relecture.motif}\n\n"
            "Vous pouvez la corriger, la recompiler et la soumettre à nouveau : "
            f"{parametres.url_frontend}/atelier"
        )
    return Courriel(
        destinataire=concepteur.email,
        sujet=f"AutoPed : relecture de « {ressource.titre} »",
        corps=corps,
    )


# ---- droits d'auteur (T-S8-07) et publication (T-S8-08)


def enregistrer_droits(
    session: Session,
    ressource: Ressource,
    administrateur: Utilisateur,
    nature: NatureDroits,
    titulaire: str,
    licence: str,
    justificatif: str | None,
) -> DroitsAuteur:
    droits = session.get(DroitsAuteur, ressource.id_ressource) or DroitsAuteur(
        id_ressource=ressource.id_ressource
    )
    droits.nature = nature
    droits.titulaire = titulaire
    droits.licence = licence
    droits.justificatif = justificatif
    droits.id_administrateur = administrateur.id_utilisateur
    droits.date_verification = maintenant()
    session.add(droits)
    ressource.licence = licence  # licence affichée au catalogue
    journaliser(
        session,
        TypeEvenementAudit.CONTENU,
        "DROITS_AUTEUR_RENSEIGNES",
        auteur_de(session, ressource),
        f"ressource {ressource.id_ressource} ; {nature.value} ; titulaire : {titulaire} ; "
        f"licence : {licence}",
        auteur=administrateur,
    )
    session.flush()
    return droits


def publier(session: Session, ressource: Ressource, administrateur: Utilisateur) -> None:
    if session.get(DroitsAuteur, ressource.id_ressource) is None:
        raise ErreurConception("Renseignez les droits d'auteur avant de publier.", 409)
    appliquer(ressource, Evenement.PUBLICATION)
    ressource.date_publication = maintenant()
    ressource.indexable = ressource.acces is NiveauAcces.PUBLIC
    journaliser(
        session,
        TypeEvenementAudit.CONTENU,
        "PUBLICATION",
        auteur_de(session, ressource),
        f"ressource {ressource.id_ressource} ; accès {ressource.acces.value} ; "
        f"indexable : {'oui' if ressource.indexable else 'non'}",
        auteur=administrateur,
    )
    session.flush()


def courriel_publication(concepteur: Utilisateur, ressource: Ressource) -> Courriel:
    return Courriel(
        destinataire=concepteur.email,
        sujet=f"AutoPed : « {ressource.titre} » est publiée",
        corps=(
            f"Bonjour {concepteur.prenom},\n\nVotre ressource « {ressource.titre} » est "
            "publiée : elle apparaît désormais au catalogue."
        ),
    )
