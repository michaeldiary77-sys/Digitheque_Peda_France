"""Paiement, délai de grâce, factures et renouvellement (Sprint 14, ADR-23, conditionnel).

Transitions de l'abonnement (`TRANSITIONS`, fonction pure `etat_suivant`) :

| Statut     | Réussi | Échoué                  | Fin de grâce | Sans renouvellement |
|------------|--------|-------------------------|--------------|---------------------|
| EN_ATTENTE | ACTIF  | EN_ATTENTE              | —            | —                   |
| ACTIF      | ACTIF  | ACTIF (délai de grâce)  | SUSPENDU     | RESILIE             |
| SUSPENDU   | ACTIF  | SUSPENDU                | —            | RESILIE             |

EN_ATTENTE : EN_ATTENTE_PAIEMENT, qui devient ANNULE par annulation. RESILIE et ANNULE
sont terminaux. Sprint 15 (ADR-24) : SUSPENDU → RESILIE par résiliation, ACTIF → RESILIE par
rétractation, ACTIF → SUSPENDU par litige perdu.

Pas de double débit (T-S14-05) :
1. le paiement est enregistré EN_COURS **et validé en base** avant d'appeler le prestataire,
   avec une référence unique ; un seul paiement EN_COURS par abonnement ;
2. le prestataire est idempotent par référence ;
3. si la réponse se perd (prestataire injoignable), le paiement reste EN_COURS. La tentative
   suivante **consulte d'abord** le prestataire sur cette référence : débit trouvé, il est
   confirmé sans nouveau débit ; rien trouvé, le paiement devient NON_ABOUTI ;
4. un seul paiement REUSSI par période (index unique partiel).
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import (
    Abonnement,
    Etablissement,
    Facture,
    MotifPaiement,
    MoyenPaiement,
    Offre,
    Paiement,
    StatutAbonnement,
    StatutPaiement,
    TypeEvenementAudit,
    Utilisateur,
)
from app.services.abonnements import PERIODES, euros
from app.services.authentification import journaliser, maintenant
from app.services.conception import ErreurConception
from app.services.facture_pdf import taux
from app.services.prestataire import (
    PrestataireAucun,
    PrestataireInjoignable,
    PrestatairePaiement,
    ResultatDebit,
    StatutDebit,
)

PARIS = ZoneInfo("Europe/Paris")
VERROU_FACTURES = 140_000_016  # pg_advisory_xact_lock : numérotation sans trou
INJOIGNABLE = (
    "Le prestataire de paiement ne répond pas. Rien ne sera débité deux fois : réessayez "
    "dans quelques minutes."
)


class Evenement(StrEnum):
    PAIEMENT_REUSSI = "PAIEMENT_REUSSI"
    PAIEMENT_ECHOUE = "PAIEMENT_ECHOUE"
    FIN_DE_GRACE = "FIN_DE_GRACE"
    ECHEANCE_SANS_RENOUVELLEMENT = "ECHEANCE_SANS_RENOUVELLEMENT"
    ANNULATION = "ANNULATION"
    # Sprint 15 (ADR-24)
    RESILIATION = "RESILIATION"  # demandée alors que l'abonnement est suspendu : immédiate
    RETRACTATION = "RETRACTATION"  # remboursement intégral dans le délai légal
    LITIGE_PERDU = "LITIGE_PERDU"  # la banque a rendu l'argent de la période en cours


_E, _A, _S = (
    StatutAbonnement.EN_ATTENTE_PAIEMENT,
    StatutAbonnement.ACTIF,
    StatutAbonnement.SUSPENDU,
)
TRANSITIONS: dict[tuple[StatutAbonnement, Evenement], StatutAbonnement] = {
    (_E, Evenement.PAIEMENT_REUSSI): _A,
    (_E, Evenement.PAIEMENT_ECHOUE): _E,
    (_E, Evenement.ANNULATION): StatutAbonnement.ANNULE,
    (_A, Evenement.PAIEMENT_REUSSI): _A,
    (_A, Evenement.PAIEMENT_ECHOUE): _A,
    (_A, Evenement.FIN_DE_GRACE): _S,
    (_A, Evenement.ECHEANCE_SANS_RENOUVELLEMENT): StatutAbonnement.RESILIE,
    (_S, Evenement.PAIEMENT_REUSSI): _A,
    (_S, Evenement.PAIEMENT_ECHOUE): _S,
    (_S, Evenement.ECHEANCE_SANS_RENOUVELLEMENT): StatutAbonnement.RESILIE,
    (_S, Evenement.RESILIATION): StatutAbonnement.RESILIE,
    (_A, Evenement.RETRACTATION): StatutAbonnement.RESILIE,
    (_A, Evenement.LITIGE_PERDU): _S,
}


class TransitionInterdite(ErreurConception):
    def __init__(self, statut: StatutAbonnement, evenement: Evenement) -> None:
        super().__init__(f"Transition interdite : {statut.value} → {evenement.value}.", 409)


# ---- règles pures


def etat_suivant(statut: StatutAbonnement, evenement: Evenement) -> StatutAbonnement:
    try:
        return TRANSITIONS[(statut, evenement)]
    except KeyError:
        raise TransitionInterdite(statut, evenement) from None


def ajouter_periode(debut: datetime, periodicite) -> datetime:
    """+1 mois ou +1 an, au même jour (31 janvier + 1 mois → 28 ou 29 février)."""
    mois = 1 if periodicite.value == "MENSUELLE" else 12
    total = debut.month - 1 + mois
    annee, mois_cible = debut.year + total // 12, total % 12 + 1
    jour = min(debut.day, calendar.monthrange(annee, mois_cible)[1])
    return debut.replace(year=annee, month=mois_cible, day=jour)


def periode_a_payer(
    abonnement: Abonnement, instant: datetime
) -> tuple[datetime, MotifPaiement] | None:
    """Début de la période due et motif ; None : rien à payer."""
    if abonnement.statut is StatutAbonnement.EN_ATTENTE_PAIEMENT:
        return instant, MotifPaiement.PREMIERE_PERIODE
    if abonnement.statut is StatutAbonnement.SUSPENDU:
        return instant, MotifPaiement.REPRISE
    if (
        abonnement.statut is StatutAbonnement.ACTIF
        and abonnement.renouvellement_auto
        and abonnement.fin_periode is not None
        and abonnement.fin_periode <= instant
    ):
        return abonnement.fin_periode, MotifPaiement.RENOUVELLEMENT
    return None


def moyen_utilisable(moyen: MoyenPaiement, instant: datetime) -> bool:
    return moyen.actif and (moyen.annee_expiration, moyen.mois_expiration) >= (
        instant.year,
        instant.month,
    )


def fin_de_grace(abonnement: Abonnement, instant: datetime) -> datetime:
    depart = abonnement.fin_periode or instant
    return depart + timedelta(days=parametres.delai_grace_jours)


# ---- paiement


def _journal(session, abonnement, type_evenement, action, details, auteur) -> None:
    journaliser(
        session,
        type_evenement,
        action,
        session.get(Utilisateur, abonnement.id_souscripteur),
        details=f"abonnement {abonnement.id_abonnement} : {details}",
        auteur=auteur,
    )


def payer(
    session: Session,
    prestataire: PrestatairePaiement,
    abonnement: Abonnement,
    moyen: MoyenPaiement,
    auteur: Utilisateur | None,
    instant: datetime | None = None,
) -> Paiement:
    """Rend le paiement traité (REUSSI ou REFUSE). 503 si le prestataire est injoignable,
    409 s'il n'y a rien à payer. Valide la transaction avant d'appeler le prestataire."""
    instant = instant or maintenant()
    if isinstance(prestataire, PrestataireAucun):
        raise ErreurConception("Le paiement n'est pas encore disponible.", 503)

    en_suspens = session.scalar(
        select(Paiement).where(
            Paiement.id_abonnement == abonnement.id_abonnement,
            Paiement.statut == StatutPaiement.EN_COURS,
        )
    )
    if en_suspens is not None:
        lever_le_doute(session, prestataire, abonnement, en_suspens, auteur)
        if en_suspens.statut is not StatutPaiement.NON_ABOUTI:
            return en_suspens

    due = periode_a_payer(abonnement, instant)
    if due is None:
        raise ErreurConception("Rien à payer pour cet abonnement.", 409)
    if not moyen_utilisable(moyen, instant):
        raise ErreurConception("Ce moyen de paiement est désactivé ou expiré.", 422)
    debut, motif = due
    paiement = Paiement(
        id_abonnement=abonnement.id_abonnement,
        id_moyen_paiement=moyen.id_moyen_paiement,
        reference=f"PAI-{uuid4().hex}",
        motif=motif,
        statut=StatutPaiement.EN_COURS,
        montant_ttc_centimes=abonnement.prix_ttc_centimes,
        periode_debut=debut,
        periode_fin=ajouter_periode(debut, abonnement.periodicite),
    )
    session.add(paiement)
    session.commit()  # trace durable AVANT l'appel : jamais de débit sans trace

    try:
        resultat = prestataire.debiter(
            paiement.reference, paiement.montant_ttc_centimes, moyen.jeton_prestataire
        )
    except PrestataireInjoignable:
        _journal(
            session,
            abonnement,
            TypeEvenementAudit.ECHEC_PAIEMENT,
            "PRESTATAIRE_INJOIGNABLE",
            f"paiement {paiement.reference} en suspens",
            auteur,
        )
        session.commit()
        raise ErreurConception(INJOIGNABLE, 503) from None
    appliquer(session, abonnement, paiement, moyen, resultat, auteur)
    return paiement


def lever_le_doute(
    session: Session,
    prestataire: PrestatairePaiement,
    abonnement: Abonnement,
    paiement: Paiement,
    auteur: Utilisateur | None,
) -> None:
    """Paiement EN_COURS : le prestataire dit s'il a débité. Injoignable : 503, rien ne bouge."""
    try:
        resultat = prestataire.consulter(paiement.reference)
    except PrestataireInjoignable:
        raise ErreurConception(INJOIGNABLE, 503) from None
    if resultat is None:
        paiement.statut = StatutPaiement.NON_ABOUTI
        session.flush()
        return
    moyen = session.get(MoyenPaiement, paiement.id_moyen_paiement)
    appliquer(session, abonnement, paiement, moyen, resultat, auteur)


def appliquer(
    session: Session,
    abonnement: Abonnement,
    paiement: Paiement,
    moyen: MoyenPaiement,
    resultat: ResultatDebit,
    auteur: Utilisateur | None,
) -> None:
    instant = maintenant()
    paiement.reference_prestataire = resultat.reference_prestataire
    if resultat.statut is StatutDebit.REUSSI:
        paiement.statut = StatutPaiement.REUSSI
        paiement.date_reglement = instant
        abonnement.statut = etat_suivant(abonnement.statut, Evenement.PAIEMENT_REUSSI)
        abonnement.date_debut = abonnement.date_debut or paiement.periode_debut
        abonnement.fin_periode = paiement.periode_fin
        abonnement.date_fin_grace = None
        abonnement.id_moyen_paiement = moyen.id_moyen_paiement
        session.flush()
        facture = emettre_facture(session, abonnement, paiement, moyen, instant)
        _journal(
            session,
            abonnement,
            TypeEvenementAudit.PAIEMENT,
            "PAIEMENT_REUSSI",
            f"{paiement.motif.value}, {euros(paiement.montant_ttc_centimes)}, "
            f"facture {facture.numero}",
            auteur,
        )
    else:
        paiement.statut = StatutPaiement.REFUSE
        paiement.code_refus = resultat.code_refus or "REFUS"
        echec(abonnement, instant)
        _journal(
            session,
            abonnement,
            TypeEvenementAudit.ECHEC_PAIEMENT,
            "PAIEMENT_REFUSE",
            f"{paiement.motif.value}, code {paiement.code_refus}",
            auteur,
        )
    session.flush()


def echec(abonnement: Abonnement, instant: datetime) -> None:
    """ACTIF : le délai de grâce commence à l'échéance (une seule fois)."""
    abonnement.statut = etat_suivant(abonnement.statut, Evenement.PAIEMENT_ECHOUE)
    if abonnement.statut is StatutAbonnement.ACTIF and abonnement.date_fin_grace is None:
        abonnement.date_fin_grace = fin_de_grace(abonnement, instant)


# ---- factures


def _date(instant: datetime) -> str:
    return f"{instant.astimezone(PARIS):%d/%m/%Y}"


def emetteur() -> str:
    return "\n".join(
        (
            parametres.facture_raison_sociale,
            parametres.facture_adresse,
            f"SIREN : {parametres.facture_siren}",
            f"TVA intracommunautaire : {parametres.facture_tva_intracommunautaire}",
        )
    )


def client(session: Session, abonnement: Abonnement) -> str:
    if abonnement.id_etablissement is not None:
        etablissement = session.get(Etablissement, abonnement.id_etablissement)
        lignes = [
            etablissement.nom,
            etablissement.adresse,
            f"{etablissement.code_postal or ''} {etablissement.ville}".strip(),
            etablissement.pays,
        ]
        if etablissement.identifiant_officiel:
            lignes.append(f"Identifiant : {etablissement.identifiant_officiel}")
        return "\n".join(lignes)
    souscripteur = session.get(Utilisateur, abonnement.id_souscripteur)
    lignes = [f"{souscripteur.prenom} {souscripteur.nom}"]
    if abonnement.id_beneficiaire != abonnement.id_souscripteur:
        beneficiaire = session.get(Utilisateur, abonnement.id_beneficiaire)
        lignes.append(f"Bénéficiaire : {beneficiaire.prenom} {beneficiaire.nom}")
    return "\n".join(lignes)


def emettre_facture(
    session: Session,
    abonnement: Abonnement,
    paiement: Paiement,
    moyen: MoyenPaiement,
    instant: datetime,
) -> Facture:
    """Numéro F-AAAA-NNNNNN sans trou : verrou de transaction, puis rang suivant."""
    session.execute(select(func.pg_advisory_xact_lock(VERROU_FACTURES)))
    annee = instant.astimezone(PARIS).year
    rang = (session.scalar(select(func.max(Facture.rang)).where(Facture.annee == annee)) or 0) + 1
    offre = session.get(Offre, abonnement.id_offre)
    designation = (
        f"Abonnement « {offre.libelle} » ({PERIODES[abonnement.periodicite]}), "
        f"du {_date(paiement.periode_debut)} au {_date(paiement.periode_fin)}"
    )
    if abonnement.nombre_places > 1:
        designation += f", {abonnement.nombre_places} places"
    mentions = [
        f"Facture acquittée le {_date(instant)} par carte {moyen.marque} se terminant par "
        f"{moyen.derniers_chiffres}.",
        f"TVA au taux de {taux(abonnement.taux_tva)} % incluse.",
        "Pas d'escompte pour paiement anticipé.",
    ]
    if abonnement.id_etablissement is not None:
        mentions.append(
            "En cas de retard de paiement : pénalités au taux d'intérêt légal majoré de "
            "10 points et indemnité forfaitaire de 40 € pour frais de recouvrement "
            "(articles L441-10 et D441-5 du Code de commerce)."
        )
    mentions.append(f"Référence du paiement : {paiement.reference}.")
    ttc = paiement.montant_ttc_centimes
    facture = Facture(
        numero=f"F-{annee}-{rang:06d}",
        annee=annee,
        rang=rang,
        id_paiement=paiement.id_paiement,
        id_abonnement=abonnement.id_abonnement,
        date_emission=instant,
        emetteur=emetteur(),
        client=client(session, abonnement),
        designation=designation,
        quantite=1,
        montant_ht_centimes=abonnement.prix_ht_centimes,
        taux_tva=abonnement.taux_tva,
        montant_tva_centimes=ttc - abonnement.prix_ht_centimes,
        montant_ttc_centimes=ttc,
        mentions="\n".join(mentions),
    )
    session.add(facture)
    session.flush()
    return facture


# ---- échéances : renouvellement, fin de grâce, fin d'abonnement (T-S14-06, T-S14-08)


@dataclass
class BilanEcheances:
    renouveles: int = 0
    echecs: int = 0
    suspendus: int = 0
    resilies: int = 0
    injoignables: int = 0


def echeance(
    session: Session, prestataire: PrestatairePaiement, abonnement: Abonnement, instant: datetime
) -> str:
    """Traite un abonnement arrivé à échéance ; rend le compteur du bilan à incrémenter."""
    if not abonnement.renouvellement_auto:  # résilié : pas de renouvellement
        abonnement.statut = etat_suivant(abonnement.statut, Evenement.ECHEANCE_SANS_RENOUVELLEMENT)
        abonnement.date_fin = abonnement.fin_periode or instant
        abonnement.date_fin_grace = None
        _journal(
            session, abonnement, TypeEvenementAudit.RESILIATION, "ABONNEMENT_TERMINE", "", None
        )
        return "resilies"
    if abonnement.date_fin_grace is not None and abonnement.date_fin_grace <= instant:
        abonnement.statut = etat_suivant(abonnement.statut, Evenement.FIN_DE_GRACE)
        abonnement.date_fin_grace = None
        _journal(
            session,
            abonnement,
            TypeEvenementAudit.ECHEC_PAIEMENT,
            "ABONNEMENT_SUSPENDU",
            "délai de grâce écoulé",
            None,
        )
        return "suspendus"
    from app.services.gestion_abonnements import appliquer_changement_offre

    appliquer_changement_offre(session, abonnement)  # Sprint 15 : effet à l'échéance
    moyen = (
        session.get(MoyenPaiement, abonnement.id_moyen_paiement)
        if abonnement.id_moyen_paiement
        else None
    )
    if moyen is None or not moyen_utilisable(moyen, instant):
        echec(abonnement, instant)
        _journal(
            session,
            abonnement,
            TypeEvenementAudit.ECHEC_PAIEMENT,
            "RENOUVELLEMENT_SANS_MOYEN",
            "moyen de paiement absent, désactivé ou expiré",
            None,
        )
        return "echecs"
    paiement = payer(session, prestataire, abonnement, moyen, None, instant)
    return "renouveles" if paiement.statut is StatutPaiement.REUSSI else "echecs"


def traiter_echeances(
    session: Session, prestataire: PrestatairePaiement, instant: datetime | None = None
) -> BilanEcheances:
    """À lancer chaque jour (`scripts/echeances.py`). Idempotent : un abonnement renouvelé
    n'est plus à échéance. Prestataire injoignable : rien ne change, on réessaie au passage
    suivant (le délai de grâce ne commence pas, l'abonné n'y est pour rien)."""
    instant = instant or maintenant()
    a_echeance = (
        (Abonnement.statut == StatutAbonnement.ACTIF) & (Abonnement.fin_periode <= instant)
    ) | (
        (Abonnement.statut == StatutAbonnement.SUSPENDU) & Abonnement.renouvellement_auto.is_(False)
    )
    ids = list(
        session.scalars(
            select(Abonnement.id_abonnement).where(a_echeance).order_by(Abonnement.fin_periode)
        )
    )
    bilan = BilanEcheances()
    for id_abonnement in ids:
        abonnement = session.get(Abonnement, id_abonnement)
        try:
            compteur = echeance(session, prestataire, abonnement, instant)
        except ErreurConception as erreur:
            session.rollback()
            if erreur.code == 503:
                bilan.injoignables += 1
            continue
        setattr(bilan, compteur, getattr(bilan, compteur) + 1)
        session.commit()
    return bilan
