"""Offres, CGV et souscription (Sprint 13, ADR-22, conditionnel).

- Prix : centimes hors taxes et taux de TVA ; TTC = HT × (1 + taux / 100), arrondi au
  centime (demi vers le haut). Le prix est figé dans l'abonnement à la souscription.
- CGV : la version en vigueur est la plus récente publiée ; elle a été validée par un
  juriste. La souscription exige de l'accepter, dans sa version exacte. En cas de refus
  ou de version périmée, **rien n'est créé**.
- Éligibilité (proposition) :
  - offre PARTICULIER : un apprenant **majeur** (18 ans) pour lui-même, ou un parent au
    lien vérifié (Sprint 12) pour son enfant. Un **mineur seul est refusé** ;
  - offre ETABLISSEMENT : l'administrateur d'établissement au profil complet ;
  - compte actif, et un seul abonnement en cours par titulaire.
- La souscription crée l'abonnement EN_ATTENTE_PAIEMENT, l'acceptation des CGV et les
  places. Le paiement (Sprint 14, `app.services.paiements`) le rend ACTIF.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import (
    CGV,
    Abonnement,
    AcceptationCGV,
    Offre,
    Paiement,
    Periodicite,
    Place,
    ProfilAdministrateurEtablissement,
    RoleUtilisateur,
    StatutAbonnement,
    StatutCompte,
    StatutPaiement,
    TypeEvenementAudit,
    TypeTitulaire,
    Utilisateur,
)
from app.services.authentification import journaliser, maintenant
from app.services.comptes import calculer_age
from app.services.conception import ErreurConception
from app.services.liens import lien_verifie

MAJORITE = 18  # capacité à contracter (distincte du seuil RGPD de 15 ans, H4)
EN_COURS = (
    StatutAbonnement.EN_ATTENTE_PAIEMENT,
    StatutAbonnement.ACTIF,
    StatutAbonnement.SUSPENDU,
)
PERIODES = {Periodicite.MENSUELLE: "mois", Periodicite.ANNUELLE: "an"}


class CodeEligibilite(StrEnum):
    COMPTE_INACTIF = "COMPTE_INACTIF"
    MINEUR_SEUL = "MINEUR_SEUL"
    ROLE_NON_ELIGIBLE = "ROLE_NON_ELIGIBLE"
    LIEN_NON_VERIFIE = "LIEN_NON_VERIFIE"
    BENEFICIAIRE_INVALIDE = "BENEFICIAIRE_INVALIDE"


MESSAGES = {
    CodeEligibilite.COMPTE_INACTIF: "Votre compte doit être actif pour souscrire.",
    CodeEligibilite.MINEUR_SEUL: (
        "Vous devez avoir 18 ans pour souscrire seul : demandez à votre parent de souscrire "
        "pour vous."
    ),
    CodeEligibilite.ROLE_NON_ELIGIBLE: "Cette offre n'est pas proposée à votre rôle.",
    CodeEligibilite.LIEN_NON_VERIFIE: (
        "Vous ne pouvez souscrire que pour un enfant dont le lien avec vous est vérifié."
    ),
    CodeEligibilite.BENEFICIAIRE_INVALIDE: (
        "Le bénéficiaire indiqué ne convient pas à cette offre."
    ),
}


class RefusEligibilite(ErreurConception):
    def __init__(self, code: CodeEligibilite) -> None:
        super().__init__(MESSAGES[code], 403)
        self.code_eligibilite = code


# ---- prix (fonctions pures)


def prix_ttc(prix_ht_centimes: int, taux_tva: Decimal) -> int:
    ttc = Decimal(prix_ht_centimes) * (Decimal(100) + Decimal(taux_tva)) / Decimal(100)
    return int(ttc.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def euros(centimes: int) -> str:
    """1199 → « 11,99 € » ; 123456 → « 1 234,56 € » (espace insécable)."""
    entier, reste = divmod(centimes, 100)
    milliers = f"{entier:,}".replace(",", " ")
    return f"{milliers},{reste:02d} €"


def libelle_prix(offre: Offre) -> str:
    ttc = prix_ttc(offre.prix_ht_centimes, offre.taux_tva)
    return f"{euros(ttc)} TTC / {PERIODES[offre.periodicite]}"


# ---- éligibilité (règle pure, puis vérifications en base)


def decision_particulier(
    role: RoleUtilisateur, age: int | None, pour_soi: bool, lien_verifie: bool
) -> CodeEligibilite | None:
    """None : éligible. `age` None (inconnu) est traité comme un mineur."""
    if role is RoleUtilisateur.APPRENANT:
        if not pour_soi:
            return CodeEligibilite.BENEFICIAIRE_INVALIDE
        if age is None or age < MAJORITE:
            return CodeEligibilite.MINEUR_SEUL
        return None
    if role is RoleUtilisateur.PARENT:
        if pour_soi:
            return CodeEligibilite.BENEFICIAIRE_INVALIDE
        return None if lien_verifie else CodeEligibilite.LIEN_NON_VERIFIE
    return CodeEligibilite.ROLE_NON_ELIGIBLE


@dataclass(frozen=True)
class Titulaire:
    id_beneficiaire: UUID | None = None
    id_etablissement: UUID | None = None


def titulaire(
    session: Session,
    offre: Offre,
    souscripteur: Utilisateur,
    id_beneficiaire: UUID | None,
    aujourd_hui: date | None = None,
) -> Titulaire:
    if souscripteur.statut_compte is not StatutCompte.ACTIF:
        raise RefusEligibilite(CodeEligibilite.COMPTE_INACTIF)
    if offre.type_titulaire is TypeTitulaire.ETABLISSEMENT:
        profil = session.get(ProfilAdministrateurEtablissement, souscripteur.id_utilisateur)
        if souscripteur.role is not RoleUtilisateur.ADMINISTRATEUR_ETABLISSEMENT or profil is None:
            raise RefusEligibilite(CodeEligibilite.ROLE_NON_ELIGIBLE)
        if id_beneficiaire is not None:
            raise RefusEligibilite(CodeEligibilite.BENEFICIAIRE_INVALIDE)
        return Titulaire(id_etablissement=profil.id_etablissement)

    pour_soi = id_beneficiaire in (None, souscripteur.id_utilisateur)
    verifie = False
    if souscripteur.role is RoleUtilisateur.PARENT and not pour_soi:
        beneficiaire = session.get(Utilisateur, id_beneficiaire)
        if beneficiaire is None or beneficiaire.role is not RoleUtilisateur.APPRENANT:
            raise RefusEligibilite(CodeEligibilite.BENEFICIAIRE_INVALIDE)
        try:
            lien_verifie(session, souscripteur, id_beneficiaire)
            verifie = True
        except ErreurConception:
            verifie = False
    age = (
        calculer_age(souscripteur.date_naissance, aujourd_hui)
        if souscripteur.date_naissance
        else None
    )
    code = decision_particulier(souscripteur.role, age, pour_soi, verifie)
    if code is not None:
        raise RefusEligibilite(code)
    return Titulaire(id_beneficiaire=souscripteur.id_utilisateur if pour_soi else id_beneficiaire)


# ---- CGV


def cgv_en_vigueur(session: Session) -> CGV | None:
    return session.scalar(
        select(CGV)
        .where(CGV.date_publication <= maintenant())
        .order_by(CGV.date_publication.desc(), CGV.version.desc())
        .limit(1)
    )


def verifier_cgv(session: Session, acceptees: bool, version: str | None) -> CGV:
    """Avant toute écriture : refus ou version périmée, rien n'est créé (T-S13-05)."""
    cgv = cgv_en_vigueur(session)
    if cgv is None:
        raise ErreurConception("Les conditions générales de vente ne sont pas publiées.", 503)
    if not acceptees:
        raise ErreurConception(
            "Sans acceptation des conditions générales de vente, rien n'est souscrit.", 422
        )
    if version != cgv.version:
        raise ErreurConception(
            f"Les conditions générales de vente ont changé (version {cgv.version}) : relisez-les.",
            409,
        )
    return cgv


# ---- souscription


def en_cours(session: Session, cible: Titulaire) -> Abonnement | None:
    condition = (
        Abonnement.id_beneficiaire == cible.id_beneficiaire
        if cible.id_beneficiaire
        else Abonnement.id_etablissement == cible.id_etablissement
    )
    return session.scalar(select(Abonnement).where(condition, Abonnement.statut.in_(EN_COURS)))


def souscrire(
    session: Session,
    souscripteur: Utilisateur,
    id_offre: UUID,
    id_beneficiaire: UUID | None,
    cgv_acceptees: bool,
    version_cgv: str | None,
) -> Abonnement:
    if not parametres.abonnements_ouverts:
        raise ErreurConception("Les abonnements ne sont pas encore ouverts.", 503)
    offre = session.get(Offre, id_offre)
    if offre is None or not offre.active:
        raise ErreurConception("Offre introuvable.", 404)
    cgv = verifier_cgv(session, cgv_acceptees, version_cgv)
    cible = titulaire(session, offre, souscripteur, id_beneficiaire)
    if en_cours(session, cible) is not None:
        raise ErreurConception("Un abonnement est déjà en cours pour ce titulaire.", 409)

    abonnement = Abonnement(
        id_offre=offre.id_offre,
        id_souscripteur=souscripteur.id_utilisateur,
        id_beneficiaire=cible.id_beneficiaire,
        id_etablissement=cible.id_etablissement,
        statut=StatutAbonnement.EN_ATTENTE_PAIEMENT,
        periodicite=offre.periodicite,
        prix_ht_centimes=offre.prix_ht_centimes,
        taux_tva=offre.taux_tva,
        prix_ttc_centimes=prix_ttc(offre.prix_ht_centimes, offre.taux_tva),
        nombre_places=offre.nombre_places,
    )
    session.add(abonnement)
    session.flush()
    session.add(
        AcceptationCGV(
            id_abonnement=abonnement.id_abonnement,
            id_cgv=cgv.id_cgv,
            id_utilisateur=souscripteur.id_utilisateur,
        )
    )
    instant = maintenant()
    for numero in range(1, offre.nombre_places + 1):
        attribuee = cible.id_beneficiaire if numero == 1 else None
        session.add(
            Place(
                id_abonnement=abonnement.id_abonnement,
                numero=numero,
                id_utilisateur=attribuee,
                date_attribution=instant if attribuee else None,
            )
        )
    journaliser(
        session,
        TypeEvenementAudit.SOUSCRIPTION,
        "SOUSCRIPTION_EN_ATTENTE_PAIEMENT",
        souscripteur,
        details=f"offre {offre.code}, CGV {cgv.version}, abonnement {abonnement.id_abonnement}",
    )
    session.flush()
    session.refresh(abonnement)
    return abonnement


def visibles_par(session: Session, utilisateur: Utilisateur) -> list[Abonnement]:
    """Souscripteur, bénéficiaire, ou administrateur de l'établissement titulaire."""
    conditions = [
        Abonnement.id_souscripteur == utilisateur.id_utilisateur,
        Abonnement.id_beneficiaire == utilisateur.id_utilisateur,
    ]
    profil = session.get(ProfilAdministrateurEtablissement, utilisateur.id_utilisateur)
    if profil is not None:
        conditions.append(Abonnement.id_etablissement == profil.id_etablissement)
    return list(
        session.scalars(
            select(Abonnement).where(or_(*conditions)).order_by(Abonnement.date_souscription.desc())
        )
    )


def annuler(session: Session, abonnement: Abonnement, utilisateur: Utilisateur) -> None:
    if abonnement.id_souscripteur != utilisateur.id_utilisateur:
        raise ErreurConception("Seul le souscripteur peut annuler.", 403)
    if abonnement.statut is not StatutAbonnement.EN_ATTENTE_PAIEMENT:
        raise ErreurConception("Seule une souscription en attente de paiement s'annule.", 409)
    en_suspens = select(Paiement.id_paiement).where(
        Paiement.id_abonnement == abonnement.id_abonnement,
        Paiement.statut == StatutPaiement.EN_COURS,
    )
    if session.scalar(en_suspens) is not None:  # Sprint 14 : réponse du prestataire attendue
        raise ErreurConception(
            "Un paiement est en cours de vérification : réessayez plus tard.", 409
        )
    abonnement.statut = StatutAbonnement.ANNULE
    journaliser(
        session,
        TypeEvenementAudit.SOUSCRIPTION,
        "SOUSCRIPTION_ANNULEE",
        utilisateur,
        details=f"abonnement {abonnement.id_abonnement}",
    )
    session.flush()
