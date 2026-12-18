"""PDF simples sans dépendance externe : texte sur pages A4, polices standard Helvetica en
WinAnsiEncoding (accents, « € »). Utilisé par les factures (ADR-23) et les rapports (ADR-31)."""

from __future__ import annotations

import textwrap

LARGEUR, HAUTEUR = 595, 842  # A4 en points
MARGE = 60


def _chaine(texte: str) -> bytes:
    brut = texte.replace(" ", " ").encode("cp1252", errors="replace")
    return b"(" + brut.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


class Page:
    def __init__(self) -> None:
        self.y = HAUTEUR - MARGE
        self.flux: list[bytes] = []
        self.precedentes: list[bytes] = []

    def reserver(self, hauteur: int) -> None:
        """Passe à une nouvelle page s'il reste moins que cette hauteur."""
        if self.y - hauteur < MARGE:
            self.precedentes.append(b"\n".join(self.flux))
            self.flux, self.y = [], HAUTEUR - MARGE

    def pages(self) -> list[bytes]:
        return [*self.precedentes, b"\n".join(self.flux)]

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


def assembler(pages: list[bytes], titre: str) -> bytes:
    """Le même contenu donne le même fichier, octet pour octet (pas de date de génération)."""
    numeros = [5 + 2 * i for i in range(len(pages))]  # une page et son contenu par paire
    objets = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [%s] /Count %d >>"
        % (b" ".join(b"%d 0 R" % n for n in numeros), len(pages)),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    ]
    for numero, flux in zip(numeros, pages, strict=True):
        objets += [
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] "
            b"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents %d 0 R >>"
            % (LARGEUR, HAUTEUR, numero + 1),
            b"<< /Length %d >>\nstream\n%s\nendstream" % (len(flux), flux),
        ]
    objets.append(b"<< /Title %s /Producer (AutoPed) >>" % _chaine(titre))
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
