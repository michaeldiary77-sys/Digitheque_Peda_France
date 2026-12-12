"""Facture PDF (Sprint 14, T-S14-07, ADR-23) : une page A4, sans dépendance externe.

Le PDF est recalculé à chaque demande depuis les colonnes figées de `facture` (immuables en
base) : le même octet pour octet, sans date de génération. Polices standard Helvetica en
WinAnsiEncoding (accents, « € »).
"""

from __future__ import annotations

import textwrap
from zoneinfo import ZoneInfo

from app.models import Avoir, Facture
from app.services.abonnements import euros

PARIS = ZoneInfo("Europe/Paris")
LARGEUR, HAUTEUR = 595, 842  # A4 en points


def _chaine(texte: str) -> bytes:
    brut = texte.replace(" ", " ").encode("cp1252", errors="replace")
    return b"(" + brut.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def taux(valeur) -> str:
    """20.00 → « 20 » ; 5.50 → « 5,5 »."""
    return f"{valeur.normalize():f}".replace(".", ",")


class Page:
    def __init__(self) -> None:
        self.y = HAUTEUR - 60
        self.flux: list[bytes] = []

    def ecrire(self, texte: str, x: int = 50, taille: int = 10, gras: bool = False) -> None:
        police = b"/F2" if gras else b"/F1"
        self.flux.append(
            b"BT %s %d Tf %d %d Td %s Tj ET" % (police, taille, x, self.y, _chaine(texte))
        )

    def ligne(self, texte: str = "", **options) -> None:
        if texte:
            self.ecrire(texte, **options)
        self.y -= int(options.get("taille", 10) * 1.5)

    def bloc(self, texte: str, largeur: int = 95, **options) -> None:
        for paragraphe in texte.splitlines():
            for morceau in textwrap.wrap(paragraphe, largeur) or [""]:
                self.ligne(morceau, **options)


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
    flux = contenu(facture, titre)
    objets = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] "
        b"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>" % (LARGEUR, HAUTEUR),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(flux), flux),
        b"<< /Title %s /Producer (AutoPed) >>" % _chaine(f"{titre.capitalize()} {facture.numero}"),
    ]
    sortie = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    positions = []
    for numero, objet in enumerate(objets, start=1):
        positions.append(len(sortie))
        sortie += b"%d 0 obj\n%s\nendobj\n" % (numero, objet)
    xref = len(sortie)
    sortie += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objets) + 1)
    for position in positions:
        sortie += b"%010d 00000 n \n" % position
    sortie += b"trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objets) + 1,
        len(objets),
        xref,
    )
    return bytes(sortie)
