"""Droits RGPD (Sprint 5, S5-1, C4, H2, ADR-14).

- Accès : l'export de toutes les données du compte est produit immédiatement ; la demande
  est enregistrée directement comme traitée.
- Effacement, rectification, autre droit : la demande est enregistrée, puis traitée par un
  administrateur (périmètre DROITS_RGPD) dans le délai de 30 jours (H2).
- Effacement = **anonymisation partielle** (C4, Q-06) : les liens RESTRICT empêchent la
  suppression physique ; les preuves (consentements, demandes, audit) restent, rattachées à
  un compte qui ne contient plus aucune donnée identifiante.
"""

from __future__ import annotations

import secrets
from base64 import b64encode
from datetime import datetime, timedelta
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import delete, inspect, or_, select, update
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import (
    PROFIL_PAR_ROLE,
    Abonnement,
    AcceptationCGV,
    AppartenanceGroupe,
    Avoir,
    ConsentementParental,
    ConsentementRGPD,
    Copie,
    DemandeDroitRGPD,
    EvenementAudit,
    Facture,
    Groupe,
    InvitationClasse,
    JetonReinitialisation,
    JoueurBattle,
    LienParentEnfant,
    MembreEtablissement,
    MoyenPaiement,
    Orientation,
    PageCopie,
    Paiement,
    Parcours,
    ParticipationBattle,
    Place,
    ProfilTuteur,
    RattachementTuteurApprenant,
    Remboursement,
    Ressource,
    SessionUtilisateur,
    StatutCompte,
    StatutDemandeRGPD,
    StatutRessource,
    TentativeQuiz,
    TypeDroit,
    TypeEvenementAudit,
    Utilisateur,
)
from app.security import hacher_mot_de_passe
from app.services.authentification import journaliser, maintenant

DOMAINE_ANONYME = "anonyme.invalid"  # domaine réservé : aucune adresse réelle (ADR-10)
NOM_ANONYME = "Anonyme"


def echeance(demande: DemandeDroitRGPD) -> datetime:
    """H2 : date limite de traitement, calculée et non stockée (dictionnaire v2)."""
    return demande.date_demande + timedelta(days=parametres.droits_rgpd_delai_jours)


def demandes_du_compte(session: Session, utilisateur: Utilisateur) -> list[DemandeDroitRGPD]:
    return list(
        session.scalars(
            select(DemandeDroitRGPD)
            .where(DemandeDroitRGPD.id_utilisateur == utilisateur.id_utilisateur)
            .order_by(DemandeDroitRGPD.date_demande.desc())
        )
    )


def demande_en_cours(
    session: Session, utilisateur: Utilisateur, type_droit: TypeDroit
) -> DemandeDroitRGPD | None:
    return session.scalar(
        select(DemandeDroitRGPD).where(
            DemandeDroitRGPD.id_utilisateur == utilisateur.id_utilisateur,
            DemandeDroitRGPD.type_droit == type_droit,
            DemandeDroitRGPD.statut == StatutDemandeRGPD.ENREGISTREE,
        )
    )


def enregistrer_demande(
    session: Session, utilisateur: Utilisateur, type_droit: TypeDroit
) -> DemandeDroitRGPD:
    demande = DemandeDroitRGPD(
        id_utilisateur=utilisateur.id_utilisateur, type_droit=type_droit, date_demande=maintenant()
    )
    session.add(demande)
    journaliser(session, TypeEvenementAudit.DROIT_RGPD, f"DEMANDE_{type_droit.value}", utilisateur)
    return demande


def marquer_traitee(
    session: Session, demande: DemandeDroitRGPD, auteur: Utilisateur | None
) -> None:
    demande.statut = StatutDemandeRGPD.TRAITEE
    demande.date_traitement = max(maintenant(), demande.date_demande)
    journaliser(
        session,
        TypeEvenementAudit.DROIT_RGPD,
        f"TRAITEMENT_{demande.type_droit.value}",
        session.get(Utilisateur, demande.id_utilisateur),
        auteur=auteur,
    )


# ---- droit d'accès : export


def _ligne(objet: Any, exclues: frozenset[str] = frozenset()) -> dict[str, Any]:
    return {
        colonne.key: getattr(objet, colonne.key)
        for colonne in inspect(objet).mapper.column_attrs
        if colonne.key not in exclues
    }


def exporter_donnees(session: Session, utilisateur: Utilisateur) -> dict[str, Any]:
    """Toutes les données rattachées au compte, sans secret (empreintes exclues, C68).

    Les autres personnes (parent, enfant, tuteur) ne sont désignées que par leur identifiant.
    """
    uid = utilisateur.id_utilisateur

    def lignes(modele, *conditions, exclues=frozenset()):
        return [_ligne(o, exclues) for o in session.scalars(select(modele).where(*conditions))]

    profil = session.get(PROFIL_PAR_ROLE[utilisateur.role.value], uid)
    souscrits = select(Abonnement.id_abonnement).where(Abonnement.id_souscripteur == uid)
    export = {
        "genere_le": maintenant(),
        "compte": _ligne(utilisateur, frozenset({"mot_de_passe_hash"})),
        "profil": _ligne(profil) if profil else None,
        "liens_parent_enfant": lignes(
            LienParentEnfant,
            or_(LienParentEnfant.id_parent == uid, LienParentEnfant.id_enfant == uid),
        ),
        "rattachements_tuteur": lignes(
            RattachementTuteurApprenant,
            or_(
                RattachementTuteurApprenant.id_tuteur == uid,
                RattachementTuteurApprenant.id_apprenant == uid,
            ),
        ),
        "consentements_rgpd": lignes(ConsentementRGPD, ConsentementRGPD.id_utilisateur == uid),
        "consentements_parentaux": lignes(
            ConsentementParental,
            ConsentementParental.id_utilisateur == uid,
            exclues=frozenset({"jeton_hash"}),
        ),
        "sessions": lignes(
            SessionUtilisateur,
            SessionUtilisateur.id_utilisateur == uid,
            exclues=frozenset({"jeton_hash"}),
        ),
        "demandes_droits_rgpd": lignes(DemandeDroitRGPD, DemandeDroitRGPD.id_utilisateur == uid),
        # Sprint 11 : groupes (enseignant ou apprenant) et tentatives de quiz.
        "groupes_geres": lignes(Groupe, Groupe.id_enseignant == uid),
        "appartenances_groupe": lignes(AppartenanceGroupe, AppartenanceGroupe.id_apprenant == uid),
        # 0019 : copies rendues, invitations envoyées ou reçues, contenus de classe rédigés.
        "copies": lignes(Copie, Copie.id_apprenant == uid),
        "photos_de_copies": [  # images JPEG, en base64
            {
                "id_affectation": p.id_affectation,
                "date_ajout": p.date_ajout,
                "image_jpeg_base64": b64encode(p.image).decode(),
            }
            for p in session.scalars(
                select(PageCopie)
                .where(PageCopie.id_apprenant == uid)
                .order_by(PageCopie.date_ajout)
            )
        ],
        "invitations_classe": lignes(
            InvitationClasse,
            or_(
                InvitationClasse.id_enseignant == uid,
                InvitationClasse.email == utilisateur.email,
            ),
        ),
        "appartenances_etablissement": lignes(
            MembreEtablissement,
            or_(
                MembreEtablissement.id_enseignant == uid,
                MembreEtablissement.email == utilisateur.email,
            ),
        ),
        "contenus_classe": lignes(
            Ressource,
            Ressource.id_auteur == uid,
            Ressource.statut == StatutRessource.CLASSE,
            exclues=frozenset({"recherche"}),
        ),
        "tentatives_quiz": lignes(TentativeQuiz, TentativeQuiz.id_apprenant == uid),
        # 0023 : Battles (pseudonyme, points et temps).
        "joueur_battle": lignes(JoueurBattle, JoueurBattle.id_apprenant == uid),
        "participations_battle": lignes(
            ParticipationBattle, ParticipationBattle.id_apprenant == uid
        ),
        # Sprint 12 : parcours construits et orientations (données ou reçues).
        "parcours": lignes(Parcours, Parcours.id_auteur == uid),
        # Sprint 13 : abonnements souscrits ou reçus, acceptations des CGV (conservés à
        # l'effacement : preuves du contrat, comme les consentements).
        "abonnements": lignes(
            Abonnement,
            or_(Abonnement.id_souscripteur == uid, Abonnement.id_beneficiaire == uid),
        ),
        "acceptations_cgv": lignes(AcceptationCGV, AcceptationCGV.id_utilisateur == uid),
        # Sprint 14 : cartes (sans le jeton du prestataire), paiements et factures des
        # abonnements souscrits.
        "moyens_paiement": lignes(
            MoyenPaiement,
            MoyenPaiement.id_utilisateur == uid,
            exclues=frozenset({"jeton_prestataire"}),
        ),
        "paiements": lignes(Paiement, Paiement.id_abonnement.in_(souscrits)),
        "factures": lignes(Facture, Facture.id_abonnement.in_(souscrits)),
        # Sprint 15 : remboursements et avoirs des abonnements souscrits, places tenues.
        "remboursements": lignes(
            Remboursement,
            Remboursement.id_paiement.in_(
                select(Paiement.id_paiement).where(Paiement.id_abonnement.in_(souscrits))
            ),
        ),
        "avoirs": lignes(
            Avoir,
            Avoir.id_facture.in_(
                select(Facture.id_facture).where(Facture.id_abonnement.in_(souscrits))
            ),
        ),
        "places": lignes(Place, Place.id_utilisateur == uid),
        "orientations": lignes(
            Orientation, or_(Orientation.id_tuteur == uid, Orientation.id_apprenant == uid)
        ),
        "journal_audit": lignes(EvenementAudit, EvenementAudit.id_utilisateur == uid),
    }
    return jsonable_encoder(export)


# ---- droit à l'effacement : anonymisation


def anonymiser(session: Session, utilisateur: Utilisateur) -> None:
    """C4 : efface les données identifiantes et les données de profil ; garde les preuves.

    Le compte devient inutilisable : adresse et nom remplacés, mot de passe aléatoire
    inconnu de tous, statut SUSPENDU, sessions et liens de réinitialisation supprimés.
    """
    uid = utilisateur.id_utilisateur
    ancienne_adresse = utilisateur.email

    for modele in {*PROFIL_PAR_ROLE.values(), ProfilTuteur}:
        session.execute(delete(modele).where(modele.id_utilisateur == uid))
    session.execute(
        delete(LienParentEnfant).where(
            or_(LienParentEnfant.id_parent == uid, LienParentEnfant.id_enfant == uid)
        )
    )
    session.execute(
        delete(RattachementTuteurApprenant).where(
            or_(
                RattachementTuteurApprenant.id_tuteur == uid,
                RattachementTuteurApprenant.id_apprenant == uid,
            )
        )
    )
    # Sprint 11 (ADR-20) : l'apprenant quitte ses groupes et ses résultats sont effacés
    # (les réponses suivent par ON DELETE CASCADE) ; les groupes d'un enseignant sont
    # supprimés avec leurs appartenances et affectations.
    session.execute(delete(AppartenanceGroupe).where(AppartenanceGroupe.id_apprenant == uid))
    session.execute(delete(TentativeQuiz).where(TentativeQuiz.id_apprenant == uid))
    session.execute(delete(Groupe).where(Groupe.id_enseignant == uid))
    session.execute(delete(JoueurBattle).where(JoueurBattle.id_apprenant == uid))  # 0023
    # 0019 : copies de l'élève, invitations envoyées ou reçues, et contenus de classe de
    # l'enseignant, sauf les quiz auxquels des élèves ont répondu (leurs résultats restent).
    session.execute(delete(PageCopie).where(PageCopie.id_apprenant == uid))
    session.execute(delete(Copie).where(Copie.id_apprenant == uid))
    session.execute(
        delete(MembreEtablissement).where(
            or_(
                MembreEtablissement.id_enseignant == uid,
                MembreEtablissement.email == ancienne_adresse,
            )
        )
    )
    session.execute(
        delete(InvitationClasse).where(
            or_(InvitationClasse.id_enseignant == uid, InvitationClasse.email == ancienne_adresse)
        )
    )
    session.execute(
        delete(Ressource).where(
            Ressource.id_auteur == uid,
            Ressource.statut == StatutRessource.CLASSE,
            Ressource.id_ressource.not_in(select(TentativeQuiz.id_ressource)),
        )
    )
    # Sprint 12 (ADR-21) : parcours de l'enseignant, orientations données ou reçues.
    session.execute(delete(Parcours).where(Parcours.id_auteur == uid))
    session.execute(
        delete(Orientation).where(
            or_(Orientation.id_tuteur == uid, Orientation.id_apprenant == uid)
        )
    )
    # Sprint 14 (ADR-23) : plus aucun débit après l'effacement. Les cartes sont désactivées,
    # les abonnements souscrits ne se renouvellent plus ; paiements et factures restent
    # (obligation de conservation comptable de 10 ans).
    session.execute(
        update(MoyenPaiement)
        .where(MoyenPaiement.id_utilisateur == uid, MoyenPaiement.actif.is_(True))
        .values(actif=False, date_desactivation=maintenant())
    )
    session.execute(
        update(Abonnement)
        .where(Abonnement.id_souscripteur == uid)
        .values(renouvellement_auto=False)
    )
    # Sprint 15 : les places tenues sont libérées.
    session.execute(
        update(Place)
        .where(Place.id_utilisateur == uid)
        .values(id_utilisateur=None, date_attribution=None, id_groupe=None)
    )
    session.execute(delete(SessionUtilisateur).where(SessionUtilisateur.id_utilisateur == uid))
    session.execute(
        delete(JetonReinitialisation).where(JetonReinitialisation.id_utilisateur == uid)
    )
    # Adresse du parent : celle saisie par l'enfant, ou celle du compte parent effacé.
    session.execute(
        update(ConsentementParental)
        .where(
            or_(
                ConsentementParental.id_utilisateur == uid,
                ConsentementParental.id_parent == uid,
                ConsentementParental.email_parent == ancienne_adresse,
            )
        )
        .values(email_parent=f"parent@{DOMAINE_ANONYME}", jeton_hash=None)
    )

    utilisateur.email = f"{uid}@{DOMAINE_ANONYME}"
    utilisateur.nom = NOM_ANONYME
    utilisateur.prenom = NOM_ANONYME
    utilisateur.date_naissance = None
    utilisateur.mot_de_passe_hash = hacher_mot_de_passe(secrets.token_urlsafe(32))
    utilisateur.statut_compte = StatutCompte.SUSPENDU
