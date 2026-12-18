"""Facture PDF (Sprint 14, T-S14-07, ADR-23) : une page A4, sans dépendance externe.

Le PDF est recalculé à chaque demande depuis les colonnes figées de `facture` (immuables en
base) : le même octet pour octet, sans date de génération. Polices standard Helvetica en
WinAnsiEncoding (accents, « € »).
"""

from __future__ import annotations

from zoneinfo import ZoneInfo

from app.models import Avoir, Facture
from app.services.abonnements import euros
from app.services.pdf import Page, assembler

PARIS = ZoneInfo("Europe/Paris")


def taux(valeur) -> str:
    """20.00 → « 20 » ; 5.50 → « 5,5 »."""
    return f"{valeur.normalize():f}".replace(".", ",")


def contenu(facture: Facture | Avoir, titre: str = "FACTURE") -> bytes:
    page = Page()
    page.ligne(f"{titre} {facture.numero}", taille=16, gras=True)
    page.ligne(f"Date d'émission : {facture.date_emission.astimezone(PARIS):%d/%m/%Y}")
    page.ligne()
    haut = page.y
    page.ligne("Émetteur", gras=True)
    page.bloc(facture.emetteur, largeur=45)
    bas = page.y
    page.y = haut
    page.ligne("Client", x=320, gras=True)
    for morceau in facture.client.splitlines():
        page.ligne(morceau, x=320)
    page.y = min(bas, page.y)
    page.ligne()
    page.ligne("Désignation", gras=True)
    page.bloc(facture.designation)
    if getattr(facture, "quantite", None) is not None:
        page.ligne(f"Quantité : {facture.quantite}")
    page.ligne()
    for libelle, montant, gras in (
        ("Total hors taxes", facture.montant_ht_centimes, False),
        (f"TVA à {taux(facture.taux_tva)} %", facture.montant_tva_centimes, False),
        ("Total TTC", facture.montant_ttc_centimes, True),
    ):
        page.ecrire(libelle, gras=gras)
        page.ligne(euros(montant), x=400, gras=gras)
    page.ligne()
    page.bloc(facture.mentions, taille=9, largeur=105)
    return b"\n".join(page.flux)


def pdf_facture(facture: Facture | Avoir, titre: str = "FACTURE") -> bytes:
    """Aussi pour les avoirs (Sprint 15) : `pdf_facture(avoir, "AVOIR")`."""
    return assembler([contenu(facture, titre)], f"{titre.capitalize()} {facture.numero}")
