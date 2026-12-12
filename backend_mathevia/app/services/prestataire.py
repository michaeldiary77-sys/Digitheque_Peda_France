"""Prestataire de paiement : interface remplaçable (Sprint 14, T-S14-04, ADR-23).

Le reste du backend ne dépend que de `PrestatairePaiement`. Le prestataire réel n'est pas
choisi (atelier T-S14-01, H22) : le jour venu, on ajoute une classe qui implémente les trois
méthodes (en pointant d'abord sur son bac à sable) et on l'enregistre dans `PRESTATAIRES`.

Règles de l'interface :
- **aucun numéro de carte** ne transite par le backend : le frontend confie la carte au
  prestataire, qui rend un jeton ; `enregistrer_moyen` échange ce jeton contre un jeton
  réutilisable et les seules informations affichables (marque, 4 derniers chiffres) ;
- `debiter` est **idempotent par référence** : rejouer la même référence rend le même
  résultat sans débiter une seconde fois ;
- `consulter` dit ce que le prestataire sait d'une référence (None : jamais reçue). C'est
  ainsi qu'on lève le doute après une réponse perdue ;
- un prestataire injoignable lève `PrestataireInjoignable` : rien n'est supposé débité.
- Sprint 15 : `rembourser` rend tout ou partie d'un débit réussi, idempotent par référence
  lui aussi ; `consulter` répond aussi pour les références de remboursement.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol
from uuid import uuid4


class StatutDebit(StrEnum):
    REUSSI = "REUSSI"
    REFUSE = "REFUSE"


@dataclass(frozen=True)
class ResultatDebit:
    statut: StatutDebit
    reference_prestataire: str | None = None
    code_refus: str | None = None


@dataclass(frozen=True)
class MoyenEnregistre:
    jeton: str  # réutilisable, propre au prestataire ; jamais un numéro de carte
    marque: str
    derniers_chiffres: str
    mois_expiration: int
    annee_expiration: int


class PrestataireInjoignable(Exception):
    """Pas de réponse (panne, délai dépassé) : le résultat est inconnu."""


class PaiementIndisponible(Exception):
    """Aucun prestataire n'est configuré."""


class MoyenRefuse(Exception):
    """Le prestataire refuse le jeton (inconnu, carte expirée…)."""


class PrestatairePaiement(Protocol):
    nom: str

    def enregistrer_moyen(self, jeton_client: str) -> MoyenEnregistre: ...

    def debiter(self, reference: str, montant_centimes: int, jeton: str) -> ResultatDebit: ...

    def consulter(self, reference: str) -> ResultatDebit | None: ...

    def rembourser(
        self, reference: str, reference_debit: str, montant_centimes: int
    ) -> ResultatDebit: ...


class PrestataireAucun:
    """Défaut : aucun paiement possible, avec un message clair (503)."""

    nom = "aucun"

    def enregistrer_moyen(self, jeton_client: str) -> MoyenEnregistre:
        raise PaiementIndisponible

    def debiter(self, reference: str, montant_centimes: int, jeton: str) -> ResultatDebit:
        raise PaiementIndisponible

    def consulter(self, reference: str) -> ResultatDebit | None:
        raise PaiementIndisponible

    def rembourser(
        self, reference: str, reference_debit: str, montant_centimes: int
    ) -> ResultatDebit:
        raise PaiementIndisponible


# Jeton client du simulateur : « sim_<comportement>_<4 chiffres> », par exemple sim_ok_4242.
JETON_SIMULE = re.compile(r"^sim_(ok|refus|fonds|injoignable|perdu)_([0-9]{4})$")
REFUS = {"refus": "CARTE_REFUSEE", "fonds": "FONDS_INSUFFISANTS"}


class SimulateurHorsLigne:
    """Prestataire fictif, en mémoire, pour le développement, les tests et la démonstration.

    Comportement choisi par le jeton client :
    - `ok` : débit accepté ; `refus`, `fonds` : débit refusé (code de refus) ;
    - `injoignable` : aucune réponse, rien n'est débité ;
    - `perdu` : le débit est fait mais la réponse se perd (cas du double débit à éviter).
    `panne = True` rend tout le prestataire injoignable. `debits` compte les débits réels.
    """

    nom = "simulateur"

    def __init__(self) -> None:
        self.panne = False
        self.registre: dict[str, ResultatDebit] = {}
        self.debits: dict[str, int] = {}  # jeton → nombre de débits réellement effectués
        self.montants: dict[str, int] = {}  # référence prestataire du débit → montant débité
        self.rembourse: dict[str, int] = {}  # référence prestataire du débit → total rendu

    def _joignable(self) -> None:
        if self.panne:
            raise PrestataireInjoignable

    def enregistrer_moyen(self, jeton_client: str) -> MoyenEnregistre:
        self._joignable()
        correspondance = JETON_SIMULE.match(jeton_client)
        if correspondance is None:
            raise MoyenRefuse
        comportement, chiffres = correspondance.groups()
        return MoyenEnregistre(  # un jeton neuf à chaque enregistrement, comme en vrai
            jeton=f"simpm_{comportement}_{uuid4().hex[:16]}",
            marque="VISA",
            derniers_chiffres=chiffres,
            mois_expiration=12,
            annee_expiration=2099,
        )

    def debiter(self, reference: str, montant_centimes: int, jeton: str) -> ResultatDebit:
        self._joignable()
        if reference in self.registre:  # idempotence : jamais deux débits
            return self.registre[reference]
        comportement = jeton.split("_")[1] if jeton.startswith("simpm_") else "refus"
        if comportement == "injoignable":
            raise PrestataireInjoignable
        if comportement in REFUS:
            resultat = ResultatDebit(StatutDebit.REFUSE, f"sim-{reference}", REFUS[comportement])
        else:
            resultat = ResultatDebit(StatutDebit.REUSSI, f"sim-{reference}")
            self.debits[jeton] = self.debits.get(jeton, 0) + 1
            self.montants[resultat.reference_prestataire] = montant_centimes
        self.registre[reference] = resultat
        if comportement == "perdu":
            raise PrestataireInjoignable  # débité, mais la réponse n'arrive pas
        return resultat

    def consulter(self, reference: str) -> ResultatDebit | None:
        self._joignable()
        return self.registre.get(reference)

    def rembourser(
        self, reference: str, reference_debit: str, montant_centimes: int
    ) -> ResultatDebit:
        self._joignable()
        if reference in self.registre:  # idempotence : jamais deux remboursements
            return self.registre[reference]
        deja = self.rembourse.get(reference_debit, 0)
        if reference_debit not in self.montants:
            resultat = ResultatDebit(StatutDebit.REFUSE, f"simr-{reference}", "DEBIT_INCONNU")
        elif deja + montant_centimes > self.montants[reference_debit]:
            resultat = ResultatDebit(StatutDebit.REFUSE, f"simr-{reference}", "MONTANT_EXCESSIF")
        else:
            resultat = ResultatDebit(StatutDebit.REUSSI, f"simr-{reference}")
            self.rembourse[reference_debit] = deja + montant_centimes
        self.registre[reference] = resultat
        return resultat


# Une seule instance : le registre survit d'une requête à l'autre, comme chez un vrai
# prestataire.
SIMULATEUR = SimulateurHorsLigne()
PRESTATAIRES: dict[str, PrestatairePaiement] = {SIMULATEUR.nom: SIMULATEUR}


def creer_prestataire(nom: str, environnement: str) -> PrestatairePaiement:
    """Un nom inconnu, ou le simulateur en production, désactive le paiement."""
    if nom == SimulateurHorsLigne.nom and environnement == "production":
        return PrestataireAucun()
    return PRESTATAIRES.get(nom) or PrestataireAucun()
