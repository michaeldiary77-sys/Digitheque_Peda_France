"""Correction automatique des quiz (Sprint 9, T-S9-05, ADR-18). Fonctions pures.

- **QCM** : juste si l'ensemble des cases cochées est exactement celui des bonnes
  réponses (pas de point partiel ; une question à plusieurs réponses l'annonce).
- **NUMERIQUE** : juste si |réponse − valeur attendue| ≤ tolérance (absolue, bornes
  incluses). La réponse accepte la virgule (« 3,5 »), le point et une fraction (« 3/4 »).
  Tout se calcule en `Decimal` : aucune erreur d'arrondi binaire (0,1 + 0,2).
- **TEXTE_LIBRE** : jamais corrigé automatiquement (C61) ; `est_correcte` reste NULL et
  la question ne compte pas encore dans le score (correction au Sprint 10).

Score : somme des points des réponses justes ; le maximum est la somme des points de
toutes les questions (barème par question, 1 point par défaut).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from app.models import TypeQuestion

MOTIF_DECIMAL = re.compile(r"^[+-]?(\d+([.,]\d*)?|[.,]\d+)$")
MOTIF_FRACTION = re.compile(r"^([+-]?\d+)\s*/\s*(\d+)$")
CHIFFRES_MAX = 30


class ReponseIllisible(ValueError):
    pass


def lire_nombre(saisie: str) -> Decimal:
    """« 3,5 », « -2 », « .5 », « 3/4 » → Decimal ; espaces (milliers) ignorés."""
    texte = saisie.strip().replace(" ", "").replace(" ", "").replace(" ", "")
    if not texte or len(texte) > CHIFFRES_MAX:
        raise ReponseIllisible("Écrivez un nombre, par exemple 3,5 ou 3/4.")
    fraction = MOTIF_FRACTION.match(texte)
    try:
        if fraction:
            denominateur = Decimal(fraction.group(2))
            if denominateur == 0:
                raise ReponseIllisible("Le dénominateur d'une fraction ne peut pas être nul.")
            return Decimal(fraction.group(1)) / denominateur
        if MOTIF_DECIMAL.match(texte):
            return Decimal(texte.replace(",", "."))
    except InvalidOperation:
        pass
    raise ReponseIllisible("Écrivez un nombre, par exemple 3,5 ou 3/4.")


def qcm_juste(bonnes_reponses: list[int], choix: list[int]) -> bool:
    return set(choix) == set(bonnes_reponses)


def numerique_juste(attendue: Decimal, tolerance: Decimal, valeur: Decimal) -> bool:
    return abs(valeur - attendue) <= tolerance


@dataclass(frozen=True)
class Correction:
    est_correcte: bool | None  # None : à corriger par un enseignant (texte libre)
    points_obtenus: Decimal | None


def corriger(
    type_question: TypeQuestion,
    points: Decimal,
    *,
    bonnes_reponses: list[int] | None = None,
    valeur_attendue: Decimal | None = None,
    tolerance: Decimal | None = None,
    choix: list[int] | None = None,
    valeur: Decimal | None = None,
) -> Correction:
    if type_question is TypeQuestion.TEXTE_LIBRE:
        return Correction(None, None)
    if type_question is TypeQuestion.QCM:
        juste = qcm_juste(bonnes_reponses or [], choix or [])
    else:
        juste = valeur is not None and numerique_juste(
            valeur_attendue, tolerance or Decimal(0), valeur
        )
    return Correction(juste, points if juste else Decimal(0))


def score(points_obtenus: list[Decimal | None]) -> Decimal:
    return sum((p for p in points_obtenus if p is not None), Decimal(0))
