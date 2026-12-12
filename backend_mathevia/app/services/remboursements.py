"""Remboursements, avoirs, rétractation et litiges (Sprint 15, T-S15-05, ADR-24).

Un remboursement suit les règles du paiement (ADR-23), à l'envers :
- il est enregistré EN_COURS, avec une référence unique, **avant** l'appel au prestataire ;
  un seul EN_COURS par paiement ; si la réponse se perd, la demande suivante consulte
  d'abord le prestataire (jamais deux remboursements) ;
- le total remboursé ne dépasse jamais le montant payé (vérifié sous verrou du paiement) ;
- réussi, il donne un **avoir** qui référence la facture d'origine : celle-ci **ne change
  pas** (immuable depuis le Sprint 14).

Rétractation (proposition H24, à valider par le juriste) : un particulier dont l'abonnement
n'a connu que son premier paiement peut se rétracter dans `DELAI_RETRACTATION_JOURS`
(14 jours) ; il est remboursé en entier et l'abonnement est résilié tout de suite.

Litige : signalé par le prestataire et saisi par un administrateur. Perdu, l'argent est déjà
rendu par la banque : un remboursement REUSSI (motif LITIGE) et un avoir sont enregistrés
sans appel au prestataire, et un abonnement ACTIF est suspendu.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import (
    Abonnement,
    Avoir,
    Facture,
    Litige,
    MotifPaiement,
    MotifRemboursement,
    Paiement,
    Remboursement,
    StatutAbonnement,
    StatutLitige,
    StatutPaiement,
    StatutRemboursement,
    TypeEvenementAudit,
    Utilisateur,
)
from app.services.abonnements import euros
from app.services.authentification import journaliser, maintenant
from app.services.conception import ErreurConception
from app.services.paiements import INJOIGNABLE, PARIS, Evenement, _date, emetteur, etat_suivant
from app.services.prestataire import (
    PrestataireAucun,
    PrestataireInjoignable,
    PrestatairePaiement,
    ResultatDebit,
    StatutDebit,
)

VERROU_AVOIRS = 140_000_017
LIBELLES = {
    MotifRemboursement.RETRACTATION: "rétractation",
    MotifRemboursement.GESTE_COMMERCIAL: "geste commercial",
    MotifRemboursement.ERREUR: "erreur de facturation",
    MotifRemboursement.LITIGE: "contestation bancaire",
}


def _journal(session, paiement, action, details, auteur) -> None:
    abonnement = session.get(Abonnement, paiement.id_abonnement)
    journaliser(
        session,
        TypeEvenementAudit.REMBOURSEMENT,
        action,
        session.get(Utilisateur, abonnement.id_souscripteur),
        details=f"paiement {paiement.reference} : {details}",
        auteur=auteur,
    )


# ---- règles pures


def part_ht(ttc: int, facture_ht: int, facture_ttc: int) -> int:
    """HT d'un montant TTC au prorata de la facture d'origine (demi vers le haut)."""
    valeur = Decimal(ttc) * Decimal(facture_ht) / Decimal(facture_ttc)
    return int(valeur.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def retractation_possible(
    paiements_reussis: list[Paiement], instant: datetime, delai_jours: int
) -> bool:
    """Seulement le premier paiement, réglé il y a moins de `delai_jours` jours."""
    if len(paiements_reussis) != 1:
        return False
    (premier,) = paiements_reussis
    return (
        premier.motif is MotifPaiement.PREMIERE_PERIODE
        and premier.date_reglement is not None
        and instant - premier.date_reglement <= timedelta(days=delai_jours)
    )


# ---- remboursement


def deja_engage(session: Session, paiement: Paiement) -> int:
    return session.scalar(
        select(func.coalesce(func.sum(Remboursement.montant_centimes), 0)).where(
            Remboursement.id_paiement == paiement.id_paiement,
            Remboursement.statut.in_((StatutRemboursement.REUSSI, StatutRemboursement.EN_COURS)),
        )
    )


def remboursable(session: Session, paiement: Paiement) -> int:
    return paiement.montant_ttc_centimes - deja_engage(session, paiement)


def rembourser(
    session: Session,
    prestataire: PrestatairePaiement,
    paiement: Paiement,
    montant: int | None,
    motif: MotifRemboursement,
    auteur: Utilisateur | None,
    commentaire: str | None = None,
) -> Remboursement:
    """`montant` None : tout ce qui reste remboursable. Rend le remboursement traité
    (REUSSI ou REFUSE) ; 503 si le prestataire est injoignable ; valide la transaction avant
    d'appeler le prestataire."""
    if isinstance(prestataire, PrestataireAucun):
        raise ErreurConception("Le paiement n'est pas encore disponible.", 503)
    en_suspens = session.scalar(
        select(Remboursement).where(
            Remboursement.id_paiement == paiement.id_paiement,
            Remboursement.statut == StatutRemboursement.EN_COURS,
        )
    )
    if en_suspens is not None:
        try:
            resultat = prestataire.consulter(en_suspens.reference)
        except PrestataireInjoignable:
            raise ErreurConception(INJOIGNABLE, 503) from None
        if resultat is None:
            en_suspens.statut = StatutRemboursement.NON_ABOUTI
            session.flush()
        else:
            appliquer(session, paiement, en_suspens, resultat, auteur)
            return en_suspens

    paiement = session.get(Paiement, paiement.id_paiement, with_for_update=True)
    if paiement.statut is not StatutPaiement.REUSSI:
        raise ErreurConception("Seul un paiement réussi se rembourse.", 409)
    reste = remboursable(session, paiement)
    montant = reste if montant is None else montant
    if montant <= 0 or montant > reste:
        raise ErreurConception(
            f"Montant impossible : il reste {euros(reste)} remboursables sur ce paiement.", 422
        )
    remboursement = Remboursement(
        id_paiement=paiement.id_paiement,
        reference=f"REM-{uuid4().hex}",
        motif=motif,
        statut=StatutRemboursement.EN_COURS,
        montant_centimes=montant,
        commentaire=commentaire,
        id_auteur=auteur.id_utilisateur if auteur else None,
    )
    session.add(remboursement)
    session.commit()  # trace durable AVANT l'appel

    try:
        resultat = prestataire.rembourser(
            remboursement.reference, paiement.reference_prestataire, montant
        )
    except PrestataireInjoignable:
        _journal(
            session,
            paiement,
            "PRESTATAIRE_INJOIGNABLE",
            f"remboursement {remboursement.reference} en suspens",
            auteur,
        )
        session.commit()
        raise ErreurConception(INJOIGNABLE, 503) from None
    appliquer(session, paiement, remboursement, resultat, auteur)
    return remboursement


def appliquer(
    session: Session,
    paiement: Paiement,
    remboursement: Remboursement,
    resultat: ResultatDebit,
    auteur: Utilisateur | None,
) -> None:
    remboursement.reference_prestataire = resultat.reference_prestataire
    if resultat.statut is StatutDebit.REUSSI:
        remboursement.statut = StatutRemboursement.REUSSI
        remboursement.date_reglement = maintenant()
        session.flush()
        avoir = emettre_avoir(session, paiement, remboursement)
        _journal(
            session,
            paiement,
            "REMBOURSEMENT_REUSSI",
            f"{LIBELLES[remboursement.motif]}, {euros(remboursement.montant_centimes)}, "
            f"avoir {avoir.numero}",
            auteur,
        )
    else:
        remboursement.statut = StatutRemboursement.REFUSE
        remboursement.code_refus = resultat.code_refus or "REFUS"
        _journal(
            session, paiement, "REMBOURSEMENT_REFUSE", f"code {remboursement.code_refus}", auteur
        )
    session.flush()


def emettre_avoir(session: Session, paiement: Paiement, remboursement: Remboursement) -> Avoir:
    session.execute(select(func.pg_advisory_xact_lock(VERROU_AVOIRS)))
    instant = remboursement.date_reglement
    annee = instant.astimezone(PARIS).year
    rang = (session.scalar(select(func.max(Avoir.rang)).where(Avoir.annee == annee)) or 0) + 1
    facture = session.scalar(select(Facture).where(Facture.id_paiement == paiement.id_paiement))
    ttc = remboursement.montant_centimes
    ht = part_ht(ttc, facture.montant_ht_centimes, facture.montant_ttc_centimes)
    totale = ttc == facture.montant_ttc_centimes
    avoir = Avoir(
        numero=f"A-{annee}-{rang:06d}",
        annee=annee,
        rang=rang,
        id_facture=facture.id_facture,
        id_remboursement=remboursement.id_remboursement,
        date_emission=instant,
        emetteur=emetteur(),
        client=facture.client,
        designation=(
            f"Avoir {'total' if totale else 'partiel'} sur la facture {facture.numero} "
            f"({LIBELLES[remboursement.motif]})"
        ),
        montant_ht_centimes=ht,
        taux_tva=facture.taux_tva,
        montant_tva_centimes=ttc - ht,
        montant_ttc_centimes=ttc,
        mentions="\n".join(
            (
                f"Remboursement de {euros(ttc)} TTC le {_date(instant)}, sur le moyen de "
                "paiement d'origine.",
                f"La facture {facture.numero} du {_date(facture.date_emission)} reste "
                "inchangée ; cet avoir la corrige.",
                f"Référence du remboursement : {remboursement.reference}.",
            )
        ),
    )
    session.add(avoir)
    session.flush()
    return avoir


# ---- rétractation


def retracter(
    session: Session,
    prestataire: PrestatairePaiement,
    abonnement: Abonnement,
    auteur: Utilisateur,
) -> Remboursement:
    if abonnement.id_beneficiaire is None:
        raise ErreurConception("La rétractation concerne les particuliers.", 409)
    if abonnement.statut is not StatutAbonnement.ACTIF:
        raise ErreurConception("Seul un abonnement actif se rétracte.", 409)
    reussis = list(
        session.scalars(
            select(Paiement).where(
                Paiement.id_abonnement == abonnement.id_abonnement,
                Paiement.statut == StatutPaiement.REUSSI,
            )
        )
    )
    if not retractation_possible(reussis, maintenant(), parametres.delai_retractation_jours):
        raise ErreurConception(
            f"Le délai de rétractation ({parametres.delai_retractation_jours} jours après le "
            "premier paiement) est dépassé.",
            409,
        )
    remboursement = rembourser(
        session, prestataire, reussis[0], None, MotifRemboursement.RETRACTATION, auteur
    )
    if remboursement.statut is StatutRemboursement.REUSSI:
        abonnement.statut = etat_suivant(abonnement.statut, Evenement.RETRACTATION)
        abonnement.date_fin = maintenant()
        abonnement.renouvellement_auto = False
        abonnement.id_offre_suivante = None
        abonnement.date_fin_grace = None
        journaliser(
            session,
            TypeEvenementAudit.RESILIATION,
            "RETRACTATION",
            session.get(Utilisateur, abonnement.id_souscripteur),
            details=f"abonnement {abonnement.id_abonnement} : remboursé en entier",
            auteur=auteur,
        )
        session.flush()
    return remboursement


# ---- litiges


def ouvrir_litige(
    session: Session,
    paiement: Paiement,
    reference: str,
    motif: str,
    montant: int,
    auteur: Utilisateur,
) -> Litige:
    if paiement.statut is not StatutPaiement.REUSSI:
        raise ErreurConception("Seul un paiement réussi peut être contesté.", 409)
    if montant > paiement.montant_ttc_centimes:
        raise ErreurConception("Le montant contesté dépasse le paiement.", 422)
    if session.scalar(select(Litige.id_litige).where(Litige.reference_prestataire == reference)):
        raise ErreurConception("Ce litige est déjà enregistré.", 409)
    litige = Litige(
        id_paiement=paiement.id_paiement,
        reference_prestataire=reference,
        motif=motif,
        montant_centimes=montant,
        id_auteur=auteur.id_utilisateur,
    )
    session.add(litige)
    session.flush()
    _journal(session, paiement, "LITIGE_OUVERT", f"{reference}, {euros(montant)}", auteur)
    return litige


def cloturer_litige(
    session: Session, litige: Litige, issue: StatutLitige, auteur: Utilisateur
) -> Remboursement | None:
    if litige.statut is not StatutLitige.OUVERT:
        raise ErreurConception("Ce litige est déjà clos.", 409)
    if issue is StatutLitige.OUVERT:
        raise ErreurConception("Issue attendue : GAGNE ou PERDU.", 422)
    paiement = session.get(Paiement, litige.id_paiement, with_for_update=True)
    litige.statut = issue
    litige.date_cloture = maintenant()
    remboursement = None
    if issue is StatutLitige.PERDU:
        montant = min(litige.montant_centimes, remboursable(session, paiement))
        if montant > 0:
            remboursement = Remboursement(
                id_paiement=paiement.id_paiement,
                reference=f"LIT-{uuid4().hex}",
                motif=MotifRemboursement.LITIGE,
                statut=StatutRemboursement.REUSSI,
                montant_centimes=montant,
                commentaire=f"litige {litige.reference_prestataire}",
                id_auteur=auteur.id_utilisateur,
                date_reglement=litige.date_cloture,
            )
            session.add(remboursement)
            session.flush()
            emettre_avoir(session, paiement, remboursement)
        abonnement = session.get(Abonnement, paiement.id_abonnement)
        if abonnement.statut is StatutAbonnement.ACTIF:
            abonnement.statut = etat_suivant(abonnement.statut, Evenement.LITIGE_PERDU)
            abonnement.date_fin_grace = None
    _journal(
        session,
        paiement,
        f"LITIGE_{issue.value}",
        litige.reference_prestataire,
        auteur,
    )
    session.flush()
    return remboursement
