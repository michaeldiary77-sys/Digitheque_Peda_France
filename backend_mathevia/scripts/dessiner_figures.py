"""Dessine les figures des chapitres de géométrie (ADR-30), en SVG.

Les coordonnées sont celles du texte des chapitres : une figure ne peut donc pas le contredire.
Un chapitre place une figure avec une ligne `![description](nom)`.

Usage, depuis backend_mathevia :
    python scripts/dessiner_figures.py     # écrit ../frontend_mathevia/public/figures/*.svg
"""

from __future__ import annotations

from collections.abc import Callable
from html import escape
from math import atan2, cos, degrees, hypot, pi, radians, sin, sqrt
from pathlib import Path

DOSSIER = Path(__file__).resolve().parents[2] / "frontend_mathevia" / "public" / "figures"

ENCRE, BLEU, ROUGE, GRIS, VERT = "#0f1b3d", "#0b3a9e", "#d7141a", "#4a5878", "#1c6b3c"
QUADRILLAGE = "#d5dff2"
COTES = {
    "E": (1, 0),
    "N": (0, 1),
    "O": (-1, 0),
    "S": (0, -1),
    "NE": (0.8, 0.8),
    "NO": (-0.8, 0.8),
    "SO": (-0.8, -0.8),
    "SE": (0.8, -0.8),
    "C": (0, 0),
}
Point = tuple[float, float]


def n(valeur: float) -> str:
    return f"{round(valeur, 1) + 0:g}"


def milieu(a: Point, b: Point) -> Point:
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def vers(a: Point, b: Point, t: float) -> Point:
    """Le point de la droite (AB) tel que AM = t × AB."""
    return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))


def polaire(r: float, angle: float, o: Point = (0, 0)) -> Point:
    return (o[0] + r * cos(radians(angle)), o[1] + r * sin(radians(angle)))


def projete(p: Point, a: Point, b: Point) -> Point:
    dx, dy = b[0] - a[0], b[1] - a[1]
    return vers(a, b, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy))


def sym_axe(p: Point, a: Point, b: Point) -> Point:
    return vers(p, projete(p, a, b), 2)


def sym_centre(p: Point, o: Point) -> Point:
    return vers(p, o, 2)


def intersection(o1: Point, r1: float, o2: Point, r2: float) -> Point:
    """Point commun de deux cercles, à gauche quand on va de o1 vers o2."""
    d = hypot(o2[0] - o1[0], o2[1] - o1[1])
    a = (d * d + r1 * r1 - r2 * r2) / (2 * d)
    h = sqrt(r1 * r1 - a * a)
    m = vers(o1, o2, a / d)
    return (m[0] - h * (o2[1] - o1[1]) / d, m[1] + h * (o2[0] - o1[0]) / d)


class Figure:
    """Un dessin dont les points sont donnés en unités du repère ; `u` pixels par unité."""

    def __init__(self, x0: float, y0: float, x1: float, y1: float, u: float = 40) -> None:
        self.bornes, self.u, self.corps = (x0, y0, x1, y1), u, []

    def px(self, p: Point) -> Point:
        return ((p[0] - self.bornes[0]) * self.u, (self.bornes[3] - p[1]) * self.u)

    def _chemin(self, points: list[Point]) -> str:
        return " ".join(f"{n(x)},{n(y)}" for x, y in map(self.px, points))

    def _trait(self, couleur: str, tirets: bool = False, epais: float = 2) -> str:
        return f'stroke="{couleur}" stroke-width="{epais}"' + (
            ' stroke-dasharray="6 5"' if tirets else ""
        )

    def ligne(self, points, couleur=ENCRE, tirets=False, epais: float = 2) -> Figure:
        self.corps.append(
            f'<polyline points="{self._chemin(points)}" {self._trait(couleur, tirets, epais)}/>'
        )
        return self

    def seg(self, a: Point, b: Point, couleur=ENCRE, tirets=False, epais: float = 2) -> Figure:
        return self.ligne([a, b], couleur, tirets, epais)

    def droite(self, a: Point, b: Point, couleur=ENCRE, tirets=False, epais: float = 2) -> Figure:
        x0, y0, x1, y1 = self.bornes
        dx, dy = b[0] - a[0], b[1] - a[1]
        bas, haut = -1e9, 1e9  # partie de la droite qui est dans le cadre
        for depart, pas, mini, maxi in ((a[0], dx, x0, x1), (a[1], dy, y0, y1)):
            if abs(pas) > 1e-9:
                t = sorted(((mini - depart) / pas, (maxi - depart) / pas))
                bas, haut = max(bas, t[0]), min(haut, t[1])
        return self.seg(vers(a, b, bas), vers(a, b, haut), couleur, tirets, epais)

    def poly(self, points, couleur=BLEU, fond: float = 0.1, tirets=False) -> Figure:
        self.corps.append(
            f'<polygon points="{self._chemin(points)}" {self._trait(couleur, tirets)} '
            f'fill="{couleur}" fill-opacity="{fond}"/>'
        )
        return self

    def cercle(self, o: Point, r: float, couleur=BLEU, fond: float = 0, tirets=False) -> Figure:
        x, y = self.px(o)
        self.corps.append(
            f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r * self.u)}" {self._trait(couleur, tirets)} '
            f'fill="{couleur}" fill-opacity="{fond}"/>'
        )
        return self

    def arc(
        self,
        o: Point,
        r: float,
        debut: float,
        fin: float,
        couleur=GRIS,
        tirets=False,
        ry: float | None = None,
        epais: float = 1.6,
    ) -> Figure:
        """Arc de `debut` à `fin` en degrés ; `ry` pour une ellipse (cercle vu en perspective)."""
        pas = max(8, int(abs(fin - debut) / 4))
        angles = [radians(debut + (fin - debut) * i / pas) for i in range(pas + 1)]
        haut = r if ry is None else ry
        points = [(o[0] + r * cos(t), o[1] + haut * sin(t)) for t in angles]
        return self.ligne(points, couleur, tirets, epais)

    def fleche(self, a: Point, b: Point, couleur=ENCRE, tirets=False, epais=2.4) -> Figure:
        (xa, ya), (xb, yb) = self.px(a), self.px(b)
        d = hypot(xb - xa, yb - ya)
        ux, uy = (xb - xa) / d, (yb - ya) / d
        cx, cy = xb - 11 * ux, yb - 11 * uy
        self.corps.append(
            f'<line x1="{n(xa)}" y1="{n(ya)}" x2="{n(cx)}" y2="{n(cy)}" '
            f"{self._trait(couleur, tirets, epais)}/>"
            f'<polygon points="{n(xb)},{n(yb)} {n(cx - 5 * uy)},{n(cy + 5 * ux)} '
            f'{n(cx + 5 * uy)},{n(cy - 5 * ux)}" fill="{couleur}"/>'
        )
        return self

    def texte(
        self,
        p: Point,
        mot: str,
        cote: str = "C",
        couleur=ENCRE,
        taille=17,
        droit=False,
        ecart: float = 14,
    ) -> Figure:
        """`A'` donne A′, `A_1` met 1 en indice, `>AB` met une flèche de vecteur au-dessus."""
        vecteur, mot = mot.startswith(">"), mot.removeprefix(">").replace("'", "′")
        x, y = self.px(p)
        dx, dy = COTES[cote]
        nu = mot.replace("_", "")
        large = len(nu) * taille * 0.56
        x += dx * (ecart + large / 2 - taille * 0.28)
        y += -dy * ecart + taille * 0.33
        nom, _, indice = mot.partition("_")
        contenu = escape(nom) + (
            f'<tspan font-size="{n(taille * 0.7)}" dy="4">{escape(indice)}</tspan>'
            if indice
            else ""
        )
        style = "" if droit else ' font-style="italic"'
        self.corps.append(
            f'<text x="{n(x)}" y="{n(y)}" font-size="{taille}" fill="{couleur}" '
            f'stroke="#fff" stroke-width="4" paint-order="stroke" stroke-linejoin="round" '
            f'text-anchor="middle"{style}>{contenu}</text>'
        )
        if vecteur:
            h, d = y - taille * 0.82, max(large, 12) / 2 + 1
            self.corps.append(
                f'<path d="M{n(x - d)} {n(h)}H{n(x + d)}M{n(x + d - 4)} {n(h - 3)}'
                f'L{n(x + d)} {n(h)}L{n(x + d - 4)} {n(h + 3)}" {self._trait(couleur, epais=1.3)}/>'
            )
        return self

    def pt(self, p: Point, nom: str = "", cote: str = "NE", couleur=ENCRE) -> Figure:
        x, y = self.px(p)
        self.corps.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="3.5" fill="{couleur}"/>')
        return self.texte(p, nom, cote, couleur) if nom else self

    def pts(self, *points: tuple, couleur=ENCRE) -> Figure:
        for p, nom, cote in points:
            self.pt(p, nom, cote, couleur)
        return self

    def droit(self, o: Point, a: Point, b: Point, couleur=ROUGE, c: float = 11) -> Figure:
        """Code l'angle droit aOb."""
        c /= self.u
        ta, tb = (vers(o, p, c / hypot(p[0] - o[0], p[1] - o[1])) for p in (a, b))
        coin = (ta[0] + tb[0] - o[0], ta[1] + tb[1] - o[1])
        return self.ligne([ta, coin, tb], couleur, epais=1.6)

    def angle(self, o: Point, a: Point, b: Point, r: float, couleur=VERT) -> Figure:
        """Arc de l'angle aOb, dans le sens direct de a vers b."""
        debut, fin = (degrees(atan2(p[1] - o[1], p[0] - o[0])) for p in (a, b))
        return self.arc(o, r, debut, fin + 360 if fin < debut else fin, couleur, epais=2)

    def code(self, a: Point, b: Point, nombre: int = 1, couleur=ROUGE) -> Figure:
        """Petits traits qui codent des longueurs égales."""
        (xa, ya), (xb, yb) = self.px(a), self.px(b)
        d = hypot(xb - xa, yb - ya)
        ux, uy = (xb - xa) / d, (yb - ya) / d
        for i in range(nombre):
            e = (i - (nombre - 1) / 2) * 5
            x, y = (xa + xb) / 2 + e * ux, (ya + yb) / 2 + e * uy
            self.corps.append(
                f'<line x1="{n(x - 6 * uy - 2 * ux)}" y1="{n(y + 6 * ux - 2 * uy)}" '
                f'x2="{n(x + 6 * uy + 2 * ux)}" y2="{n(y - 6 * ux + 2 * uy)}" '
                f"{self._trait(couleur, epais=1.8)}/>"
            )
        return self

    def grille(self) -> Figure:
        x0, y0, x1, y1 = self.bornes
        for x in range(int(-(-x0 // 1)), int(x1 // 1) + 1):
            self.seg((x, y0), (x, y1), QUADRILLAGE, epais=1)
        for y in range(int(-(-y0 // 1)), int(y1 // 1) + 1):
            self.seg((x0, y), (x1, y), QUADRILLAGE, epais=1)
        return self

    def repere(self, pas: int = 1, quadrillage=True, unites=True) -> Figure:
        if quadrillage:
            self.grille()
        x0, y0, x1, y1 = self.bornes
        self.fleche((x0, 0), (x1, 0), GRIS, epais=1.5).fleche((0, y0), (0, y1), GRIS, epais=1.5)
        if unites:
            self.texte((0, 0), "0", "SO", GRIS, 12, True, 10)
            for x in range(int(-(-x0 // 1)), int(x1 // 1) + 1):
                if x and x % pas == 0 and x0 + 0.3 < x < x1 - 0.3:
                    self.texte((x, 0), str(x).replace("-", "−"), "S", GRIS, 12, True, 11)
            for y in range(int(-(-y0 // 1)), int(y1 // 1) + 1):
                if y and y % pas == 0 and y0 + 0.3 < y < y1 - 0.3:
                    self.texte((0, y), str(y).replace("-", "−"), "O", GRIS, 12, True, 11)
        return self

    def courbe(self, f: Callable[[float], float], a: float, b: float, couleur=BLEU) -> Figure:
        return self.ligne(
            [(a + (b - a) * i / 120, f(a + (b - a) * i / 120)) for i in range(121)], couleur
        )

    def svg(self) -> str:
        x0, y0, x1, y1 = self.bornes
        large, haut = n((x1 - x0) * self.u), n((y1 - y0) * self.u)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{large}" height="{haut}" '
            f'viewBox="0 0 {large} {haut}" fill="none" stroke-linecap="round" '
            f'stroke-linejoin="round" font-family="\'Times New Roman\',Tinos,serif">\n'
            + "\n".join(self.corps)
            + "\n</svg>\n"
        )


FIGURES: dict[str, Callable[[], Figure]] = {}


def figure(dessin: Callable[[], Figure]) -> Callable[[], Figure]:
    """Le nom de la fonction, avec des tirets, est le nom de la figure."""
    FIGURES[dessin.__name__.replace("_", "-")] = dessin
    return dessin


def images(points, transformation) -> list[Point]:
    return [transformation(p) for p in points]


# ---- 4e : symétries


@figure
def symetrie_axiale_point() -> Figure:
    a, d1, d2 = (1.2, 3.2), (1.5, 0.3), (4.2, 4.6)
    h, a2 = projete(a, d1, d2), sym_axe(a, d1, d2)
    f = Figure(0, 0, 6, 5).droite(d1, d2, VERT).seg(a, a2, GRIS, True)
    f.code(a, h).code(h, a2).droit(h, a, d2)
    f.pt(a, "A", "NO", BLEU).pt(a2, "A'", "SE", ROUGE).pt(h, "H", "S")
    return f.texte((4.2, 4.6), "(d)", "SE", VERT)


@figure
def symetrie_centrale_point() -> Figure:
    a, o = (0.8, 1), (3.2, 2)
    a2 = sym_centre(a, o)
    f = Figure(0, 0, 6.4, 4).droite(a, o, GRIS, True).code(a, o).code(o, a2)
    r = hypot(o[0] - a[0], o[1] - a[1])
    f.arc(o, r, 2, 43)
    return f.pt(a, "A", "S", BLEU).pt(o, "O", "S").pt(a2, "A'", "NO", ROUGE)


@figure
def symetrie_axiale_triangle() -> Figure:
    t, d1, d2 = [(0.6, 1), (2.6, 0.7), (2, 3.2)], (3.5, 0), (3.9, 4)
    i = images(t, lambda p: sym_axe(p, d1, d2))
    f = Figure(0, 0, 7.4, 4).droite(d1, d2, VERT)
    for p, q in zip(t, i, strict=True):
        f.seg(p, q, GRIS, True, 1.2)
    f.poly(t).poly(i, ROUGE)
    f.pts((t[0], "A", "O"), (t[1], "B", "S"), (t[2], "C", "N"), couleur=BLEU)
    f.pts((i[0], "A'", "E"), (i[1], "B'", "S"), (i[2], "C'", "N"), couleur=ROUGE)
    return f.texte((3.9, 3.8), "(d)", "E", VERT)


@figure
def symetrie_centrale_triangle() -> Figure:
    t, o = [(0.7, 0.8), (2.7, 0.6), (2.2, 2.6)], (3.7, 2.1)
    i = images(t, lambda p: sym_centre(p, o))
    f = Figure(0, 0, 7.4, 4.2)
    for p, q in zip(t, i, strict=True):
        f.seg(p, q, GRIS, True, 1.2)
    f.poly(t).poly(i, ROUGE).pt(o, "O", "S")
    f.pts((t[0], "A", "O"), (t[1], "B", "S"), (t[2], "C", "N"), couleur=BLEU)
    return f.pts((i[0], "A'", "E"), (i[1], "B'", "N"), (i[2], "C'", "S"), couleur=ROUGE)


@figure
def symetries_repere() -> Figure:
    f = Figure(-4.6, -3.2, 4.6, 3.2, 38).repere()
    a = (3, 2)
    for p in ((3, -2), (-3, 2), (-3, -2)):
        f.seg(a, p, GRIS, True, 1.4)
    f.pt(a, "A", "NE", BLEU)
    for p, mot, cote in (
        ((3, -2), "(3 ; −2)", "S"),
        ((-3, 2), "(−3 ; 2)", "N"),
        ((-3, -2), "(−3 ; −2)", "S"),
    ):
        f.pt(p, "", "S", ROUGE).texte(p, mot, cote, ROUGE, 14, True)
    return f


@figure
def construire_deux_symetriques() -> Figure:
    a, b = (4.4, 1), (9.4, 1)
    c = intersection(a, 4, b, 3)
    t, o, d1, d2 = [a, b, c], (3.4, 2.4), (10.6, 0), (10.6, 6)
    i, j = images(t, lambda p: sym_centre(p, o)), images(t, lambda p: sym_axe(p, d1, d2))
    f = Figure(-3.4, -0.2, 17.6, 5.2, 24).droite(d1, d2, VERT)
    for p, q, r in zip(t, i, j, strict=True):
        f.seg(p, q, GRIS, True, 1).seg(p, r, GRIS, True, 1)
    f.poly(t).poly(i, ROUGE).poly(j, ROUGE).pt(o, "O", "N")
    f.pts((a, "A", "S"), (b, "B", "S"), (c, "C", "N"), couleur=BLEU)
    f.pts((i[0], "A'", "N"), (i[1], "B'", "N"), (i[2], "C'", "S"), couleur=ROUGE)
    f.pts((j[0], "A''", "S"), (j[1], "B''", "S"), (j[2], "C''", "N"), couleur=ROUGE)
    return f.texte((10.6, 4.6), "(d)", "E", VERT)


@figure
def centre_ou_axe() -> Figure:
    f = Figure(-0.7, -1.8, 8.6, 5.8, 42).repere().droite((4, 0), (4, 1), VERT)
    a, a2, b, b2, i = (1, 2), (7, 2), (2, 5), (6, -1), (4, 2)
    f.seg(a, a2, GRIS, True).seg(b, b2, GRIS, True).droit(i, a2, (4, 5))
    f.code(a, i).code(i, a2).code(b, i, 2).code(i, b2, 2)
    f.pts((a, "A", "N"), (b, "B", "N"), couleur=BLEU).pt(i, "I", "SO")
    f.pts((a2, "A'", "N"), (b2, "B'", "E"), couleur=ROUGE)
    return f.texte((4, 5.3), "(d)", "E", VERT)


@figure
def deux_symetries() -> Figure:
    t = [(2, 1), (5, 1), (5, 3)]
    t1, t2 = [(x, -y) for x, y in t], [(-x, -y) for x, y in t]
    f = Figure(-6.4, -4, 6.4, 4, 34).repere()
    for p, q in zip(t, t2, strict=True):
        f.seg(p, q, VERT, True, 1.2)
    f.poly(t).poly(t1, GRIS).poly(t2, ROUGE)
    f.pts((t[0], "A", "NO"), (t[1], "B", "E"), (t[2], "C", "N"), couleur=BLEU)
    f.pts((t1[0], "A_1", "S"), (t1[1], "B_1", "E"), (t1[2], "C_1", "S"), couleur=GRIS)
    return f.pts((t2[0], "A_2", "SE"), (t2[1], "B_2", "O"), (t2[2], "C_2", "S"), couleur=ROUGE)


# ---- 4e : programmes de construction


@figure
def losange_par_symetrie() -> Figure:
    a, c = (0, 0), (6, 0)
    b, d = (3, 4), (3, -4)  # BA = BC = 5
    f = Figure(-1, -4.8, 7, 4.8, 32).poly([a, b, c, d], fond=0.06).seg(a, c, VERT)
    f.seg(b, d, GRIS, True).droit((3, 0), b, c).code((3, 0), b, 2).code((3, 0), d, 2)
    for p, q in ((a, b), (b, c), (c, d), (d, a)):
        f.code(p, q)
    f.texte(milieu(a, b), "5 cm", "NO", taille=14, droit=True).texte(
        (1.5, 0), "6 cm", "S", taille=14, droit=True
    )
    return f.pts((a, "A", "O"), (b, "B", "N"), (c, "C", "E")).pt(d, "D", "S", ROUGE)


@figure
def parallelogramme_par_symetrie() -> Figure:
    a, b, c = (0.7, 0.8), (4.7, 0.8), (6.2, 3.4)
    o = milieu(a, c)
    d = sym_centre(b, o)
    f = Figure(0, 0, 7, 4.2).poly([a, b, c]).poly([a, c, d], ROUGE, 0.06).seg(b, d, GRIS, True)
    f.code(a, o).code(o, c).code(b, o, 2).code(o, d, 2)
    f.pts((a, "A", "SO"), (b, "B", "S"), (c, "C", "NE")).pt(o, "O", "S")
    return f.pt(d, "D", "NO", ROUGE)


@figure
def rectangle_par_symetrie() -> Figure:
    a, b, c = (0, 0), (4, 0), (4, 3)
    o, d = milieu(a, c), (0, 3)
    f = Figure(-0.8, -0.9, 5.2, 3.8, 44).poly([a, b, c, d]).seg(a, c).seg(b, d, GRIS, True)
    f.droit(b, a, c).code(a, o).code(o, c).code(b, o).code(o, d)
    f.texte((2, 0), "4 cm", "S", taille=14, droit=True)
    f.texte((4, 1.5), "3 cm", "E", taille=14, droit=True)
    f.pts((a, "A", "SO"), (b, "B", "SE"), (c, "C", "NE"), (o, "O", "N"))
    return f.pt(d, "D", "NO", ROUGE)


@figure
def carre_par_symetrie() -> Figure:
    a, b, c, d = (0, 0), (5, 0), (5, 5), (0, 5)
    f = Figure(-0.9, -1, 6.2, 5.9, 34).poly([a, b, c, d]).droite(a, c, VERT)
    f.seg(b, d, GRIS, True).droit(b, a, c).droit((2.5, 2.5), b, c)
    for p, q in ((a, b), (b, c), (c, d), (d, a)):
        f.code(p, q)
    f.texte((2.5, 0), "5 cm", "S", taille=14, droit=True, ecart=17)
    f.pts((a, "A", "SE"), (b, "B", "SE"), (c, "C", "SE"))
    return f.pt(d, "D", "NO", ROUGE)


@figure
def isocele_et_image() -> Figure:
    b, c = (0, 0), (4, 0)
    a = intersection(b, 6, c, 6)
    a2, b2 = sym_centre(a, c), sym_centre(b, c)
    f = Figure(-1.2, -6.6, 9.4, 6.6, 27).poly([a, b, c]).poly([a2, b2, c], ROUGE)
    f.seg(a, a2, GRIS, True, 1.2).code(b, c, 2).code(c, b2, 2)
    f.code(a, b).code(a, c).code(a2, b2).code(a2, c)
    f.texte((2, 0), "4 cm", "S", taille=13, droit=True, ecart=16)
    f.texte(milieu(a, b), "6 cm", "O", taille=13, droit=True, ecart=20)
    f.pts((a, "A", "N"), (b, "B", "O"), couleur=BLEU).pt(c, "C", "SO")
    return f.pts((a2, "A'", "S"), (b2, "B'", "E"), couleur=ROUGE)


@figure
def cerf_volant() -> Figure:
    a, c = (0, 0), (8, 0)
    b = intersection(a, 5, c, 6)
    d = (b[0], -b[1])
    f = Figure(-1, -4.7, 9, 4.7, 30).poly([a, b, c, d]).droite(a, c, VERT)
    f.seg(b, d, GRIS, True).droit((b[0], 0), b, c)
    f.code(a, b).code(a, d).code(b, c, 2).code(c, d, 2)
    f.texte(milieu(a, b), "5 cm", "NO", taille=14, droit=True)
    f.texte(milieu(b, c), "6 cm", "NE", taille=14, droit=True)
    f.texte((5.6, 0), "8 cm", "S", taille=14, droit=True)
    return f.pts((a, "A", "NO"), (b, "B", "N"), (c, "C", "NE")).pt(d, "D", "S", ROUGE)


# ---- 4e : axes et centres


@figure
def axes_figures_usuelles() -> Figure:
    f = Figure(0, -0.1, 12, 9.4, 38)

    def cadre(x: float, y: float, nom: str, points, axes, centre: bool) -> None:
        o = (x + 2, y + 2.3)
        for angle in axes:
            f.seg(polaire(1.75, angle, o), polaire(1.75, angle + 180, o), VERT, True, 1.8)
        f.poly([(o[0] + p[0], o[1] + p[1]) for p in points])
        if centre:
            f.pt(o, "", "N", ROUGE)
        f.texte((x + 2, y + 0.25), nom, taille=15, droit=True)

    cadre(0, 4.7, "Triangle isocèle", [(-0.9, -1.3), (0.9, -1.3), (0, 1.3)], [90], False)
    equilateral = [polaire(1.45, t) for t in (90, 210, 330)]
    cadre(4, 4.7, "Triangle équilatéral", equilateral, [90, 30, 150], False)
    cadre(8, 4.7, "Parallélogramme", [(-1.7, -0.9), (0.8, -0.9), (1.7, 0.9), (-0.8, 0.9)], [], True)
    cadre(0, 0, "Rectangle", [(-1.4, -0.9), (1.4, -0.9), (1.4, 0.9), (-1.4, 0.9)], [0, 90], True)
    cadre(4, 0, "Losange", [(-0.9, 0), (0, -1.4), (0.9, 0), (0, 1.4)], [0, 90], True)
    carre = [(-1.1, -1.1), (1.1, -1.1), (1.1, 1.1), (-1.1, 1.1)]
    cadre(8, 0, "Carré", carre, [0, 45, 90, 135], True)
    return f


@figure
def quelle_symetrie() -> Figure:
    t = [(1, 1), (4, 1), (1, 3)]
    t1, t2, o = [(-x, y) for x, y in t], [(6 - x, 4 - y) for x, y in t], (3, 2)
    f = Figure(-5.2, -0.8, 6.2, 4.2, 40).repere()
    f.poly(t).poly(t1, ROUGE).poly(t2, VERT).pt(o)
    f.pts((t[0], "A", "S"), (t[1], "B", "S"), (t[2], "C", "N"), couleur=BLEU)
    f.pts((t1[0], "A'", "S"), (t1[1], "B'", "S"), (t1[2], "C'", "N"), couleur=ROUGE)
    return f.pts((t2[0], "A''", "N"), (t2[1], "B''", "N"), (t2[2], "C''", "S"), couleur=VERT)


def _motif(noires, axes: bool) -> Figure:
    f = Figure(-0.8, -0.3, 6.5, 6.8, 36)
    for ligne, colonne in noires:
        x, y = colonne - 1, 6 - ligne
        f.poly([(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)], ENCRE, 0.85)
    for i in range(7):
        f.seg((i, 0), (i, 6), GRIS, epais=1).seg((0, i), (6, i), GRIS, epais=1)
    for i in range(1, 7):
        f.texte((i - 0.5, 6), str(i), "N", GRIS, 13, True, 11)
        f.texte((0, 6.5 - i), str(i), "O", GRIS, 13, True, 11)
    f.seg((3, -0.25), (3, 6.25), ROUGE, True, 2.4).seg((-0.25, 3), (6.25, 3), ROUGE, True, 2.4)
    return f.pt((3, 3), "", "N", ROUGE) if axes else f


@figure
def motif_a_completer() -> Figure:
    return _motif([(1, 1), (2, 2), (3, 1)], False)


@figure
def motif_complet() -> Figure:
    quart = [(1, 1), (2, 2), (3, 1)]
    return _motif([(x, y) for a, b in quart for x in (a, 7 - a) for y in (b, 7 - b)], True)


# ---- 4e : conservation


@figure
def image_droite_symetrie_centrale() -> Figure:
    a, b, o = (1.6, 3.2), (4.6, 3.8), (3.6, 2.1)
    a2, b2 = sym_centre(a, o), sym_centre(b, o)
    f = Figure(0, -0.4, 7.2, 4.6).droite(a, b, BLEU).droite(a2, b2, ROUGE)
    f.seg(a, a2, GRIS, True).seg(b, b2, GRIS, True)
    f.code(a, o).code(o, a2).code(b, o, 2).code(o, b2, 2).pt(o, "O", "E")
    f.pts((a, "A", "N"), (b, "B", "N"), couleur=BLEU)
    return f.pts((a2, "A'", "S"), (b2, "B'", "S"), couleur=ROUGE)


@figure
def image_droite_symetrie_axiale() -> Figure:
    a, b, d1, d2 = (1, 3.4), (4, 2.6), (0, 1.7), (1, 1.7)
    a2, b2 = sym_axe(a, d1, d2), sym_axe(b, d1, d2)
    f = Figure(0, -0.5, 8, 4, 40).droite(d1, d2, VERT).droite(a, b, BLEU).droite(a2, b2, ROUGE)
    f.seg(a, a2, GRIS, True).seg(b, b2, GRIS, True)
    f.pts((a, "A", "N"), (b, "B", "N"), couleur=BLEU)
    f.pts((a2, "A'", "S"), (b2, "B'", "S"), couleur=ROUGE)
    return f.texte((0.3, 1.7), "(d)", "N", VERT)


@figure
def triangle_rectangle_et_symetrique() -> Figure:
    t, d1, d2 = [(0, 0), (6, 0), (0, 8)], (7.5, 0), (7.5, 1)
    i = images(t, lambda p: sym_axe(p, d1, d2))
    f = Figure(-1.8, -1.2, 16.4, 9, 25).droite(d1, d2, VERT).poly(t).poly(i, ROUGE)
    f.droit(t[0], t[1], t[2])
    f.texte((3, 0), "6 cm", "S", taille=13, droit=True)
    f.texte((0, 4), "8 cm", "O", taille=13, droit=True)
    f.texte((3, 4), "10 cm", "NE", taille=13, droit=True)
    f.pts((t[0], "A", "SO"), (t[1], "B", "S"), (t[2], "C", "N"), couleur=BLEU)
    f.pts((i[0], "A'", "SE"), (i[1], "B'", "S"), (i[2], "C'", "N"), couleur=ROUGE)
    return f.texte((7.5, 8.3), "(d)", "E", VERT)


@figure
def alignement_conserve() -> Figure:
    a, b, o = (0.8, 0.9), (4.4, 0.6), (3.9, 2)
    m = milieu(a, b)
    a2, b2, m2 = (sym_centre(p, o) for p in (a, b, m))
    f = Figure(0, 0, 7.8, 4)
    for p, q in ((a, a2), (b, b2), (m, m2)):
        f.seg(p, q, GRIS, True, 1.2)
    f.seg(a, b, BLEU).seg(a2, b2, ROUGE).pt(o, "O", "E")
    f.code(a, m).code(m, b).code(a2, m2).code(m2, b2)
    f.pts((a, "A", "O"), (m, "M", "S"), (b, "B", "E"), couleur=BLEU)
    return f.pts((a2, "A'", "E"), (m2, "M'", "N"), (b2, "B'", "O"), couleur=ROUGE)


@figure
def droites_paralleles_milieu() -> Figure:
    a, b, c = (2, 3.5), (0.8, 0.8), (5.4, 1.4)
    o = milieu(b, c)
    d = sym_centre(a, o)
    f = Figure(0, -1.9, 6.4, 4.2).seg(a, d, GRIS, True).poly([a, b, c]).poly([b, d, c], ROUGE, 0.05)
    f.code(b, o).code(o, c).code(a, o, 2).code(o, d, 2)
    f.pts((a, "A", "N"), (b, "B", "O"), (c, "C", "E"), (o, "O", "NE"))
    return f.pt(d, "D", "S", ROUGE)


@figure
def contre_exemple_parallele() -> Figure:
    f = Figure(-1.6, -3, 3.8, 3, 42).repere()
    f.droite((0, 0), (2, 2), BLEU).droite((0, 0), (2, -2), ROUGE).seg((2, 2), (2, -2), GRIS, True)
    return f.pt((0, 0), "O", "O").pt((2, 2), "A", "E", BLEU).pt((2, -2), "A'", "E", ROUGE)


# ---- 4e : translation et homothétie


@figure
def translation_point() -> Figure:
    a, b, m = (0.7, 2.6), (4, 3.5), (1.8, 0.7)
    m2 = (m[0] + b[0] - a[0], m[1] + b[1] - a[1])
    f = Figure(0, 0, 6.2, 4.2).seg(a, m, GRIS, True).seg(b, m2, GRIS, True)
    f.fleche(a, b, VERT).fleche(m, m2, VERT).code(a, b).code(m, m2)
    f.pt(a, "A", "NO").pt(b, "B", "NE").pt(m, "M", "S", BLEU)
    return f.pt(m2, "M'", "E", ROUGE)


@figure
def translation_quadrillage() -> Figure:
    f = Figure(-0.8, -1.9, 7.4, 4.3, 46).repere().fleche((1, 1), (5, 3), VERT)
    f.fleche((2, -1), (6, 1), VERT)
    f.ligne([(1, 1), (5, 1), (5, 3)], GRIS, True, 1.5)
    f.texte((3.5, 1), "+4", "S", GRIS, 14, True).texte((5, 2), "+2", "E", GRIS, 14, True)
    f.pt((1, 1), "A", "N").pt((5, 3), "B", "N").pt((2, -1), "M", "S", BLEU)
    return f.pt((6, 1), "M'", "E", ROUGE)


@figure
def translation_triangle() -> Figure:
    t = [(0.7, 0.7), (2.7, 0.9), (1.4, 2.5)]
    i = [(x + 3.6, y + 1) for x, y in t]
    f = Figure(0, 0, 7.2, 4).poly(t).poly(i, ROUGE)
    for p, q in zip(t, i, strict=True):
        f.fleche(p, q, VERT, epais=1.6)
    f.pts((t[0], "A", "O"), (t[1], "B", "S"), (t[2], "C", "N"), couleur=BLEU)
    return f.pts((i[0], "A'", "S"), (i[1], "B'", "E"), (i[2], "C'", "N"), couleur=ROUGE)


@figure
def translation_triangle_construit() -> Figure:
    a, b = (0, 0), (5, 0)
    c = intersection(a, 4, b, 7)
    b2, c2 = (10, 0), (c[0] + 5, c[1])
    f = Figure(-1.8, -1, 11, 4.9, 38).poly([a, b, c]).poly([b, b2, c2], ROUGE)
    f.fleche(c, c2, VERT, True, 1.8).code(a, b).code(b, b2)
    f.texte((2.5, 0), "5 cm", "S", taille=14, droit=True, ecart=17)
    f.texte(milieu(a, c), "4 cm", "O", taille=14, droit=True)
    f.texte(milieu(b, c), "7 cm", "NE", taille=14, droit=True)
    f.pts((a, "A", "SO"), (b, "B", "S"), (c, "C", "N"), couleur=BLEU)
    return f.pts((b2, "B'", "SE"), (c2, "C'", "N"), couleur=ROUGE)


@figure
def reconnaitre_transformations() -> Figure:
    f = Figure(-4, -3.2, 9, 4.2, 38).repere().poly([(0, 0), (3, 0), (3, 2)])
    f.poly([(5, 1), (8, 1), (8, 3)], VERT).poly([(0, 0), (-3, 0), (-3, -2)], ROUGE)
    f.poly([(0, 0), (3, 0), (3, -2)], GRIS)
    f.texte((2.15, 0.6), "ABC", couleur=BLEU).texte((7.2, 1.6), "1", couleur=VERT, droit=True)
    return f.texte((-2.2, -0.65), "2", couleur=ROUGE, droit=True).texte(
        (2.2, -0.65), "3", couleur=GRIS, droit=True
    )


@figure
def deux_translations() -> Figure:
    f = Figure(-2.8, -2.8, 10.8, 7.8, 32).repere()
    f.cercle((1, 1), 3, BLEU, 0.06).cercle((7, 4), 3, ROUGE, 0.06)
    f.fleche((1, 1), (3, 6), GRIS, True).fleche((3, 6), (7, 4), GRIS, True)
    f.fleche((1, 1), (7, 4), VERT).pt((1, 1), "A", "SO", BLEU).pt((3, 6)).pt(
        (7, 4), "A'", "E", ROUGE
    )
    return f.texte((2, 3.5), "t_1", "O", GRIS).texte((5, 5), "t_2", "NE", GRIS)


def _homothetie(k: float, u: float) -> Figure:
    o, t = (0.5, 0.6), [(2.4, 0.9), (3.6, 1.7), (2, 2.4)]
    if k < 1:
        t = [vers(o, p, 2) for p in t]
    i = images(t, lambda p: vers(o, p, k))
    f = Figure(0, 0, 7.6, 4.8, u)
    for p, q in zip(t, i, strict=True):
        f.seg(o, vers(o, p if k < 1 else q, 1.06), GRIS, True, 1.3)
    f.poly(t).poly(i, ROUGE).pt(o, "O", "S")
    f.pts((t[0], "A", "S"), (t[1], "B", "E"), (t[2], "C", "N"), couleur=BLEU)
    return f.pts((i[0], "A'", "S"), (i[1], "B'", "E"), (i[2], "C'", "N"), couleur=ROUGE)


@figure
def homothetie_agrandissement() -> Figure:
    return _homothetie(2, 46)


@figure
def homothetie_reduction() -> Figure:
    return _homothetie(0.5, 46)


@figure
def homothetie_construction() -> Figure:
    o, m, m2 = (0.6, 0.7), (2.4, 1.2), (6, 2.2)
    f = Figure(0, 0, 7.2, 3).seg(o, vers(o, m, 3.35), GRIS)
    for i in range(3):
        f.code(vers(o, m, i), vers(o, m, i + 1))
    return f.pt(o, "O", "S").pt(m, "M", "S", BLEU).pt(vers(o, m, 2)).pt(m2, "M'", "S", ROUGE)


@figure
def homothetie_trouver_rapport() -> Figure:
    o, a = (0, 0), (4, 0)
    b = intersection(o, 5, a, 6)
    a2, b2 = (10, 0), vers(o, b, 2.5)
    f = Figure(-1.6, -1.6, 11.6, 13.4, 26).seg(o, a2, GRIS).seg(o, b2, GRIS)
    f.seg(a, b, BLEU, epais=2.6).seg(a2, b2, ROUGE, epais=2.6).pt(o, "O", "SO")
    f.texte((2, 0), "4 cm", "S", taille=14, droit=True).texte(
        milieu(a, b), "6 cm", "E", taille=14, droit=True
    )
    f.fleche((5, -1.2), (10, -1.2), GRIS, epais=1.2).fleche((5, -1.2), (0, -1.2), GRIS, epais=1.2)
    f.texte((5, -1.2), "10 cm", taille=14, droit=True)
    f.pts((a, "A", "S"), (b, "B", "O"), couleur=BLEU)
    return f.pts((a2, "A'", "SE"), (b2, "B'", "O"), couleur=ROUGE)


@figure
def homothetie_repere() -> Figure:
    t = [(1, 1), (4, 1), (1, 3)]
    i = [(2 * x, 2 * y) for x, y in t]
    f = Figure(-0.8, -0.8, 9.2, 7, 42).repere()
    for q in i:
        f.seg((0, 0), q, GRIS, True, 1.3)
    f.poly(t).poly(i, ROUGE)
    f.pts((t[0], "A", "S"), (t[1], "B", "S"), (t[2], "C", "O"), couleur=BLEU)
    return f.pts((i[0], "A'", "SE"), (i[1], "B'", "E"), (i[2], "C'", "N"), couleur=ROUGE)


# ---- 4e : solides


def _pyramide(f: Figure, x: float, y: float, c: float, h: float) -> tuple[list[Point], Point]:
    """Pyramide à base carrée en perspective cavalière ; renvoie la base et le sommet."""
    base = [(x, y), (x + c, y), (x + 1.45 * c, y + 0.4 * c), (x + 0.45 * c, y + 0.4 * c)]
    s = (x + 0.725 * c, y + 0.2 * c + h)
    f.poly([base[0], base[1], s], BLEU, 0.1).poly([base[1], base[2], s], BLEU, 0.2)
    for p in (base[0], base[2], s):
        f.seg(base[3], p, BLEU, True, 1.5)
    return base, s


@figure
def pyramide_reguliere() -> Figure:
    f = Figure(0, 0, 7, 6)
    b, s = _pyramide(f, 0.8, 0.8, 3.4, 4)
    o, i = milieu(b[0], b[2]), milieu(b[0], b[1])
    f.seg(b[0], b[2], GRIS, True, 1).seg(b[1], b[3], GRIS, True, 1)
    f.seg(s, o, ROUGE, True).seg(s, i, VERT).droit(o, s, b[2]).droit(i, s, b[1], VERT)
    f.texte(vers(o, s, 0.55), "h", "E", ROUGE).texte(vers(i, s, 0.22), "a", "O", VERT)
    f.pts((b[0], "A", "SO"), (b[1], "B", "S"), (b[2], "C", "E"), (b[3], "D", "NO"), (s, "S", "N"))
    return f.pt(o, "O", "S").pt(i)


def _cone(f: Figure, o: Point, r: float, h: float, aplati: float = 0.28) -> Point:
    s, ry = (o[0], o[1] + h), r * aplati
    t = degrees(atan2(ry, h))  # contour : tangentes à l'ellipse menées du sommet
    p = (r * cos(radians(t)), o[1] + ry * sin(radians(t)))
    f.seg(s, (o[0] - p[0], p[1]), BLEU).seg(s, (o[0] + p[0], p[1]), BLEU)
    f.arc(o, r, t, 180 - t, BLEU, True, ry).arc(o, r, 180 - t, 360 + t, BLEU, False, ry, 2)
    return s


@figure
def cone_revolution() -> Figure:
    o = (3, 1.4)
    f = Figure(0, 0, 6, 6)
    s = _cone(f, o, 2.2, 3.8)
    b = (5.2, 1.4)
    f.poly([s, o, b], VERT, 0.12).seg(s, o, ROUGE).droit(o, s, b)
    f.texte(vers(o, s, 0.45), "h", "O", ROUGE).texte(milieu(o, b), "r", "N")
    f.texte(milieu(s, b), "g", "NE", VERT)
    return f.pts((s, "S", "N"), (o, "O", "SO"))


@figure
def tente_pyramide() -> Figure:
    f = Figure(0, 0, 6, 4.4, 44)
    b, s = _pyramide(f, 0.6, 0.9, 3, 2.4)
    i = milieu(b[0], b[1])
    f.seg(s, i, VERT).droit(i, s, b[1], VERT)
    f.texte(vers(i, s, 0.4), "2,5 m", "E", VERT, 14, True)
    f.texte(i, "3 m", "S", taille=14, droit=True)
    return f.texte(milieu(b[1], b[2]), "3 m", "SE", taille=14, droit=True)


@figure
def cone_tas_de_riz() -> Figure:
    o = (2.5, 0.9)
    f = Figure(0, 0, 5, 3.4, 60)
    s = _cone(f, o, 1.5 * 1.3, 1.2 * 1.3, 0.22)
    f.seg((o[0] - 1.95, o[1]), (o[0] + 1.95, o[1]), GRIS, True).seg(s, o, ROUGE).droit(
        o, s, (4, o[1])
    )
    f.texte(vers(o, s, 0.5), "1,2 m", "E", ROUGE, 14, True)
    return f.texte((o[0] - 0.9, o[1]), "3 m", "S", taille=14, droit=True, ecart=12)


@figure
def section_pyramide() -> Figure:
    f = Figure(0, 0, 8, 7.2, 42)
    b, s = _pyramide(f, 0.7, 0.8, 3.8, 5)
    o = milieu(b[0], b[2])
    petit = [vers(s, p, 1 / 3) for p in b]
    f.poly(petit, ROUGE, 0.25).seg(s, o, GRIS, True, 1.3).pt(s, "S", "N").pt(o).pt(
        vers(s, o, 1 / 3)
    )
    droite = 6.9
    for x, bas, mot, couleur in (
        (droite, o, "9 cm", BLEU),
        (droite - 1.1, vers(s, o, 1 / 3), "3 cm", ROUGE),
    ):
        f.seg((s[0] + 0.2, s[1]), (x + 0.1, s[1]), QUADRILLAGE, epais=1)
        f.seg((bas[0] + 0.1, bas[1]), (x + 0.1, bas[1]), QUADRILLAGE, epais=1)
        m = (x, (s[1] + bas[1]) / 2)
        f.fleche(m, (x, s[1]), couleur, epais=1.3).fleche(m, (x, bas[1]), couleur, epais=1.3)
        f.texte(m, mot, couleur=couleur, taille=14, droit=True)
    return f


@figure
def section_cone() -> Figure:
    k = 0.42
    o = (3, 1.2)
    f = Figure(0, 0, 7.4, 7, 42)
    s = _cone(f, o, 6 * k, 12 * k, 0.25)
    c = vers(s, o, 8 / 12)
    f.arc(c, 4 * k, 0, 180, ROUGE, True, 4 * k * 0.25).arc(
        c, 4 * k, 180, 360, ROUGE, False, 4 * k * 0.25, 2
    )
    f.seg(s, o, GRIS, True).seg(o, (o[0] + 6 * k, o[1]), BLEU)
    f.seg(c, (c[0] + 4 * k, c[1]), ROUGE).pt(s, "S", "N").pt(o).pt(c)
    f.texte((o[0] + 3 * k, o[1]), "6 cm", "S", BLEU, 14, True, 11)
    for x, bas, mot, couleur in ((6.7, o, "12 cm", BLEU), (5.6, c, "8 cm", ROUGE)):
        m = (x, (s[1] + bas[1]) / 2)
        f.fleche(m, (x, s[1]), couleur, epais=1.3).fleche(m, (x, bas[1]), couleur, epais=1.3)
        f.texte(m, mot, couleur=couleur, taille=14, droit=True)
    return f


@figure
def cube_double() -> Figure:
    f = Figure(0, 0, 8.4, 4.6, 46)

    def cube(x: float, y: float, c: float, couleur: str, parts: int) -> None:
        e = 0.4 * c
        f.poly([(x, y), (x + c, y), (x + c, y + c), (x, y + c)], couleur)
        f.poly([(x, y + c), (x + c, y + c), (x + c + e, y + c + e), (x + e, y + c + e)], couleur)
        f.poly(
            [(x + c, y), (x + c + e, y + e), (x + c + e, y + c + e), (x + c, y + c)], couleur, 0.2
        )
        for i in range(1, parts):
            d, p = c * i / parts, e * i / parts
            f.ligne([(x, y + d), (x + c, y + d), (x + c + e, y + d + e)], couleur, epais=1)
            f.ligne([(x + d, y), (x + d, y + c), (x + d + e, y + c + e)], couleur, epais=1)
            f.ligne(
                [(x + p, y + c + p), (x + c + p, y + c + p), (x + c + p, y + p)], couleur, epais=1
            )

    cube(0.8, 0.9, 1.25, BLEU, 1)
    cube(4, 0.9, 2.5, ROUGE, 2)
    f.texte((1.4, 0.9), "a", "S", BLEU).texte((5.25, 0.9), "2a", "S", ROUGE)
    return f


# ---- 2nde : droites


@figure
def vecteurs_directeur_normal() -> Figure:
    # D : 3x − 2y + 4 = 0, u(2 ; 3) et n(3 ; −2)
    f = Figure(-3.4, -1.6, 4.4, 5.6, 42).repere().droite((0, 2), (2, 5), ENCRE)
    f.fleche((0, 2), (2, 5), BLEU).fleche((0, 2), (3, 0), ROUGE).droit((0, 2), (2, 5), (3, 0), GRIS)
    f.texte((1, 3.5), ">u", "NO", BLEU).texte((1.5, 1), ">n", "NE", ROUGE)
    return f.texte((-2, -1), "D", "NO")


@figure
def pente_ordonnee_origine() -> Figure:
    # y = 2x + 1
    f = Figure(-2.4, -2.2, 4.8, 5.6, 42).repere(unites=False).droite((0, 1), (1, 3), BLEU)
    f.fleche((0, 1), (1, 1), GRIS).fleche((1, 1), (1, 3), ROUGE)
    f.texte((0.5, 1), "1", "S", GRIS, 15, True).texte((1, 2), "m", "E", ROUGE)
    return f.pt((0, 1), "p", "NO", VERT).texte((1.85, 4.7), "y = mx + p", "E", BLEU, 15)


@figure
def droite_deux_points() -> Figure:
    f = Figure(-1.6, -1.8, 5, 7, 38).repere().droite((1, 2), (3, 6), BLEU)
    f.ligne([(1, 2), (3, 2), (3, 6)], GRIS, True, 1.6)
    f.texte((2, 2), "2", "S", GRIS, 14, True).texte((3, 4), "4", "E", GRIS, 14, True)
    return f.pt((1, 2), "A", "NO").pt((3, 6), "B", "NO")


@figure
def distance_point_droite() -> Figure:
    # D : y = 3x − 5, A(6 ; 2), H(2,7 ; 3,1)
    a, h = (6, 2), (2.7, 3.1)
    f = Figure(-0.8, -1.8, 8, 5.4, 44).repere()
    f.droite((0, -5), (1, -2), BLEU).droite((0, -16), (1, -13), GRIS, True)
    f.droite((0, 4), (3, 3), VERT).seg(a, h, ROUGE, epais=3).droit(h, a, (3, 4))
    f.pt(a, "A", "NE").pt(h, "H", "O")
    return f.texte((1.5, -0.5), "D", "E", BLEU)


@figure
def mediatrices_triangle() -> Figure:
    a, b, c, w = (0, 0), (6, 0), (2, 4), (3, 1)
    f = Figure(-1.2, -3, 7.4, 5, 42).repere().poly([a, b, c])
    f.droite((3, 0), (3, 1), VERT).droite((1, 2), (3, 1), VERT).cercle(w, sqrt(10), ROUGE)
    f.droit((3, 0), (4, 0), (3, 1)).droit((1, 2), c, w)
    f.code(a, (3, 0)).code((3, 0), b).code(a, (1, 2), 2).code((1, 2), c, 2)
    return f.pts((a, "A", "NO"), (b, "B", "NE"), (c, "C", "N")).pt(w, "Ω", "NE", ROUGE)


# ---- 2nde : cercles


@figure
def cercle_centre_rayon() -> Figure:
    # (x − 2)² + (y + 1)² = 9
    o, m = (2, -1), polaire(3, 40, (2, -1))
    f = Figure(-2, -4.6, 6, 2.8, 42).repere().cercle(o, 3, BLEU, 0.06).seg(o, m, ROUGE)
    f.texte(milieu(o, m), "r = 3", "NO", ROUGE, 15)
    return f.pt(o, "Ω", "S").pt(m, "M", "NE", BLEU)


@figure
def cercle_diametre() -> Figure:
    o, r = (3, 2.3), 2
    a, b, m = (1, 2.3), (5, 2.3), polaire(2, 62, (3, 2.3))
    f = Figure(0, 0, 6, 4.9, 44).cercle(o, r).seg(a, b).fleche(m, a, GRIS).fleche(m, b, GRIS)
    f.droit(m, a, b).code(a, o).code(o, b)
    return f.pts((a, "A", "O"), (b, "B", "E"), (o, "Ω", "S")).pt(m, "M", "N", ROUGE)


@figure
def droite_et_cercle() -> Figure:
    f = Figure(0, -0.2, 15, 5.2, 30)
    for i, (d, mot) in enumerate(((2.1, "d > r"), (1.5, "d = r"), (0.8, "d < r"))):
        o = (2.5 + 5 * i, 2.2)
        y = o[1] + d
        f.cercle(o, 1.5).seg((o[0] - 2.2, y), (o[0] + 2.2, y), VERT)
        f.seg(o, (o[0], y), ROUGE, True).droit((o[0], y), o, (o[0] + 1, y), GRIS, 8)
        f.pt(o, "Ω", "S").texte((o[0], o[1] + d / 2), "d", "E", ROUGE, 15)
        demi = sqrt(max(0, 1.5**2 - d * d))
        if d <= 1.5:
            f.pt((o[0] - demi, y), "", "N", ROUGE).pt((o[0] + demi, y), "", "N", ROUGE)
        f.texte((o[0], 0.25), mot, taille=16)
    return f


@figure
def intersection_droite_cercle() -> Figure:
    f = Figure(-6.4, -5.8, 6.4, 5.8, 32).repere().cercle((0, 0), 5).droite((0, 1), (1, 2), VERT)
    f.pt((3, 4), "", "N", ROUGE).texte((3, 4), "(3 ; 4)", "E", ROUGE, 15, True)
    return f.pt((-4, -3), "", "N", ROUGE).texte((-4, -3), "(−4 ; −3)", "SE", ROUGE, 15, True)


@figure
def trois_droites_cercle() -> Figure:
    f = Figure(-5.2, -3, 4.6, 5.2, 40).repere().cercle((1, 0), sqrt(5))
    f.droite((0, 0), (1, 1), VERT).droite((0, 3), (-1, 1), ROUGE).droite((0, 6), (-1, 5), GRIS)
    f.pt((2, 2), "", "N", VERT).pt((-1, -1), "", "N", VERT).pt((-1, 1), "", "N", ROUGE)
    f.texte((3.4, 3.4), "a", "SE", VERT).texte((0.7, 4.4), "b", "E", ROUGE)
    return f.texte((-3, 3), "c", "NO", GRIS)


@figure
def portee_antenne() -> Figure:
    f = Figure(-2.8, -3.4, 10.2, 9, 32).repere().cercle((4, 3), 5, BLEU, 0.08)
    f.droite((0, 6), (8, 6), GRIS).seg((0, 6), (8, 6), VERT, epais=4)
    f.droite((1, -1), (-3, 2), ROUGE).seg((4, 3), (1, -1), GRIS, True).droit(
        (1, -1), (4, 3), (5, -4)
    )
    f.pt((4, 3), "Ω", "E").pt((0, 0), "O", "NO").pt((1, -1), "", "N", ROUGE)
    f.pt((0, 6), "", "N", VERT).pt((8, 6), "", "N", VERT)
    return f.texte((4, 6), "8 km", "N", VERT, 15, True).texte(
        (2.5, 1), "5 km", "SE", GRIS, 14, True
    )


# ---- 2nde : vecteurs


@figure
def vecteurs_egaux() -> Figure:
    a, b, d = (1, 0.8), (4.6, 1.5), (1.9, 3)
    c = (b[0] + d[0] - a[0], b[1] + d[1] - a[1])
    f = Figure(0, 0, 6.6, 4.5).seg(a, d, GRIS, True).seg(b, c, GRIS, True)
    f.fleche(a, b, BLEU).fleche(d, c, BLEU)
    f.texte(milieu(a, b), ">AB", "S", BLEU, 15, ecart=20)
    f.texte(milieu(d, c), ">DC", "N", BLEU, 15, ecart=14)
    return f.pts((a, "A", "O"), (b, "B", "SE"), (c, "C", "NE"), (d, "D", "NO"))


@figure
def somme_vecteurs() -> Figure:
    a, b, d = (0.8, 0.9), (4.3, 0.9), (1.9, 3.3)
    c = (b[0] + d[0] - a[0], d[1])
    f = Figure(0, 0, 6.4, 4.2).seg(d, c, GRIS, True).fleche(b, c, VERT, True, 1.8)
    f.fleche(a, b, BLEU).fleche(a, d, VERT).fleche(a, c, ROUGE)
    return f.pts((a, "A", "SO"), (b, "B", "SE"), (c, "C", "NE"), (d, "D", "NO"))


@figure
def produit_par_un_reel() -> Figure:
    f = Figure(0, 0, 9, 3.4, 46).grille()
    for depart, v, mot, couleur in (
        ((1, 1), (2, 1), ">u", BLEU),
        ((2, 0.5), (4, 2), "2", VERT),
        ((8, 3), (-2, -1), "-1", ROUGE),
    ):
        fin = (depart[0] + v[0], depart[1] + v[1])
        f.fleche(depart, fin, couleur)
        m = milieu(depart, fin)
        if mot == ">u":
            f.texte(m, mot, "NO", couleur)
        else:
            signe = {"2": "2", "-1": "−"}[mot]
            f.texte((m[0] + 0.25, m[1] - 0.3), signe, "C", couleur, droit=True)
            f.texte((m[0] + 0.47, m[1] - 0.3), ">u", "C", couleur)
    return f


@figure
def parallelogramme_repere() -> Figure:
    a, b, c, d = (-1, 2), (3, 4), (4, 0), (0, -2)
    f = Figure(-2.4, -3, 5.6, 5, 42).repere().poly([a, b, c, d]).seg(a, c, GRIS, True)
    f.seg(b, d, GRIS, True).fleche(a, b, ROUGE).fleche(d, c, ROUGE)
    f.pts((a, "A", "NO"), (b, "B", "N"), (c, "C", "E"), (d, "D", "S"))
    return f.pt((1.5, 1), "", "N", VERT)


@figure
def alignement_parallelisme() -> Figure:
    f = Figure(-3, -5, 11, 10, 30).repere().droite((-2, 1), (1, 3), BLEU)
    f.droite((0, -4), (6, 0), VERT)
    f.pts(((-2, 1), "A", "NO"), ((1, 3), "B", "NO"), ((7, 7), "C", "NO"), couleur=BLEU)
    f.pts(((0, -4), "D", "SE"), ((6, 0), "E", "SE"), couleur=VERT)
    return f.pt((10, 9), "F", "SE", ROUGE)


@figure
def alignement_sans_repere() -> Figure:
    a, b, c = (1.8, 4.6), (0.7, 0.8), (6.4, 1.2)
    m, p = vers(a, b, 1 / 3), vers(a, c, 1 / 3)
    f = Figure(0, 0, 7.2, 5.4).poly([a, b, c]).seg(m, p, ROUGE)
    i, j = milieu(b, c), milieu(m, p)
    f.code(b, i).code(i, c).code(m, j, 2).code(j, p, 2)
    f.pts((a, "A", "N"), (b, "B", "O"), (c, "C", "E"), (m, "M", "O"), (p, "N", "NE"))
    return f.pts((i, "I", "S"), (j, "J", "S"))


# ---- 2nde : produit scalaire


def _projection(f: Figure, a: Point, b: Point, c: Point) -> None:
    h = (c[0], a[1])
    f.seg((min(h[0], a[0]) - 0.4, a[1]), (b[0] + 0.5, a[1]), GRIS, epais=1.3)
    f.seg(c, h, GRIS, True).fleche(a, b, BLEU).fleche(a, c, VERT).seg(a, h, ROUGE, epais=4)
    f.droit(h, c, a if h[0] > a[0] else (h[0] - 1, h[1]))
    f.pts((a, "A", "S"), (b, "B", "S"), (c, "C", "N")).pt(h, "H", "S", ROUGE)


@figure
def projete_orthogonal() -> Figure:
    f = Figure(0, -0.2, 13, 4.2, 36)
    _projection(f, (0.8, 1), (5, 1), (3.2, 3.4))
    _projection(f, (9, 1), (12, 1), (7.4, 3.2))
    f.texte((3, 0.2), "positif", taille=15, droit=True)
    return f.texte((10, 0.2), "négatif", taille=15, droit=True)


@figure
def signe_produit_scalaire() -> Figure:
    f = Figure(0, -0.4, 13.4, 4, 36)
    for i, (angle, mot) in enumerate(((50, "positif"), (90, "nul"), (130, "négatif"))):
        o = ((0.8, 5.4, 10.4)[i], 1)
        b, c = (o[0] + 2.4, 1), polaire(2.3, angle, o)
        f.fleche(o, b, BLEU).fleche(o, c, VERT)
        if angle == 90:
            f.droit(o, b, c)
        else:
            f.angle(o, b, c, 0.6, ROUGE)
        f.texte(vers(o, b, 0.7), ">u", "S", BLEU, ecart=18).texte(
            vers(o, c, 0.75), ">v", "O" if angle != 130 else "NE", VERT
        )
        f.texte((o[0] + 1, 0), mot, taille=15, droit=True)
    return f


@figure
def triangle_rectangle_repere() -> Figure:
    a, b, c = (1, 1), (4, 2), (0, 4)
    f = Figure(-1.2, -0.9, 5.4, 5, 46).repere().poly([a, b, c]).fleche(a, b, BLEU)
    f.fleche(a, c, VERT).droit(a, b, c)
    return f.pts((a, "A", "S"), (b, "B", "E"), (c, "C", "NE"))


@figure
def carre_projete() -> Figure:
    f = Figure(-0.9, -0.9, 5, 4.9, 42).poly([(0, 0), (4, 0), (4, 4), (0, 4)])
    f.fleche((0, 0), (4, 0), BLEU).fleche((0, 0), (4, 4), ROUGE).fleche((0, 0), (0, 4), VERT)
    f.droit((4, 0), (4, 1), (3, 0)).droit((0, 0), (1, 0), (0, 1))
    f.texte((2, 0), "4", "S", taille=15, droit=True)
    return f.pts(((0, 0), "A", "SO"), ((4, 0), "B", "SE"), ((4, 4), "C", "NE"), ((0, 4), "D", "NO"))


@figure
def angle_45_repere() -> Figure:
    a, b, c = (1, 0), (4, 0), (3, 2)
    f = Figure(-0.9, -1, 5.4, 3, 52).repere().poly([a, b, c]).angle(a, b, c, 0.7, ROUGE)
    f.texte(polaire(0.75, 22, a), "45°", "E", ROUGE, 14, True)
    return f.pts((a, "A", "NO"), (b, "B", "NE"), (c, "C", "N"))


@figure
def diagonales_losange() -> Figure:
    a, b, d = (0.8, 0.8), (4.4, 0.8), (2.6, 3.4)
    b = (a[0] + hypot(1.8, 2.6), a[1])  # AB = AD
    c = (b[0] + d[0] - a[0], d[1])
    f = Figure(0, 0, 6.6, 4.2).poly([a, b, c, d], fond=0.06).seg(a, c, GRIS).seg(b, d, GRIS)
    f.fleche(a, b, BLEU).fleche(a, d, VERT).droit(milieu(a, c), c, d)
    for p, q in ((a, b), (b, c), (c, d), (d, a)):
        f.code(p, q)
    f.texte(vers(a, b, 0.75), ">u", "S", BLEU, ecart=18).texte(vers(a, d, 0.75), ">v", "NO", VERT)
    return f.pts((a, "A", "O"), (b, "B", "E"), (c, "C", "NE"), (d, "D", "NO"))


# ---- 2nde : trigonométrie


def _cercle_trigo(u: float = 130) -> Figure:
    f = Figure(-1.45, -1.35, 1.5, 1.35, u)
    return f.repere(quadrillage=False, unites=False).cercle((0, 0), 1)


@figure
def cercle_trigonometrique() -> Figure:
    m = polaire(1, 50)
    f = _cercle_trigo().seg((0, 0), m).seg(m, (m[0], 0), GRIS, True).seg(m, (0, m[1]), GRIS, True)
    f.seg((0, 0), (m[0], 0), ROUGE, epais=4).seg((0, 0), (0, m[1]), VERT, epais=4)
    f.arc((0, 0), 1, 0, 50, ENCRE, epais=3.5).angle((0, 0), (1, 0), m, 0.2, ENCRE)
    f.texte((m[0] / 2, 0), "cos x", "S", ROUGE, 16).texte((0, m[1] / 2), "sin x", "O", VERT, 16)
    f.texte(polaire(1, 25), "x", "E", ENCRE).pt(m, "M", "NE", BLEU)
    f.arc((0, 0), 1.2, 110, 139).fleche(polaire(1.2, 138), polaire(1.2, 144), GRIS)
    return (
        f.pt((1, 0), "I", "SE")
        .pt((0, 1), "J", "NO")
        .pt((0, 0), "O", "SO")
        .texte(polaire(1.2, 125), "+", "NO", GRIS, 20, True, 12)
    )


@figure
def valeurs_remarquables() -> Figure:
    f = Figure(-0.42, -0.25, 1.5, 1.28, 270)
    f.fleche((-0.1, 0), (1.35, 0), GRIS, epais=1.5).fleche((0, -0.1), (0, 1.22), GRIS, epais=1.5)
    f.arc((0, 0), 1, 0, 90, BLEU, epais=2)
    for angle, mot, c, s in (
        (30, "π/6", "√3/2", "1/2"),
        (45, "π/4", "√2/2", "√2/2"),
        (60, "π/3", "1/2", "√3/2"),
    ):
        p = polaire(1, angle)
        f.seg((0, 0), p, GRIS, epais=1.2).seg(p, (p[0], 0), GRIS, True, 1.2)
        f.seg(p, (0, p[1]), GRIS, True, 1.2).pt(p, "", "N", BLEU)
        f.texte(p, mot, "NE", BLEU, 17, True).texte((p[0], 0), c, "S", ROUGE, 15, True, 16)
        f.texte((0, p[1]), s, "O", VERT, 15, True)
    f.pt((1, 0), "", "N", BLEU).texte((1, 0), "0", "NE", BLEU, 17, True)
    f.texte((1, 0), "1", "SE", ROUGE, 15, True, 16).texte((0, 1), "1", "O", VERT, 15, True)
    return f.pt((0, 1), "", "N", BLEU).texte((0, 1), "π/2", "NE", BLEU, 17, True)


@figure
def angles_associes() -> Figure:
    x = 32
    f = _cercle_trigo()
    m = polaire(1, x)
    f.poly([m, (-m[0], m[1]), (-m[0], -m[1]), (m[0], -m[1])], GRIS, 0, True)
    f.seg(m, (-m[0], -m[1]), GRIS, True, 1.2).seg((-m[0], m[1]), (m[0], -m[1]), GRIS, True, 1.2)
    f.droite((0, 0), (1, 1), VERT, True, 1.2).seg(m, (m[1], m[0]), GRIS, True, 1.2)
    f.pt(m, "", "N", ROUGE).texte(m, "x", "E", ROUGE)
    for p, mot, cote in (
        ((-m[0], m[1]), "π − x", "O"),
        ((-m[0], -m[1]), "π + x", "O"),
        ((m[0], -m[1]), "−x", "E"),
        ((m[1], m[0]), "π/2 − x", "NE"),
    ):
        f.pt(p, "", "N", BLEU).texte(p, mot, cote, BLEU, 16)
    return f


@figure
def courbes_sinus_cosinus() -> Figure:
    f = Figure(-7, -1.8, 7.2, 2, 36)
    f.fleche((-7, 0), (7.2, 0), GRIS, epais=1.5).fleche((0, -1.6), (0, 1.9), GRIS, epais=1.5)
    for k, mot in ((-4, "−2π"), (-2, "−π"), (2, "π"), (4, "2π")):
        f.seg((k * pi / 2, -0.07), (k * pi / 2, 0.07), GRIS, epais=1.5)
        f.texte((k * pi / 2, 0), mot, "S", GRIS, 14, True, 16)
    for y, mot in ((1, "1"), (-1, "−1")):
        f.seg((-6.9, y), (6.9, y), QUADRILLAGE, True, 1).texte(
            (0, y), mot, "SO", GRIS, 13, True, 10
        )
    f.courbe(cos, -6.8, 6.8, BLEU).courbe(sin, -6.8, 6.8, ROUGE)
    f.texte((5.2, 0.47), "cos", "NO", BLEU, 16)
    return f.texte((2.1, 0.86), "sin", "NE", ROUGE, 16)


def _solutions(points, axe: str) -> Figure:
    f = _cercle_trigo()
    (p1, mot1, cote1), (p2, mot2, cote2) = points
    a, b = polaire(1, p1), polaire(1, p2)
    f.seg((0, 0), a, GRIS, epais=1.2).seg((0, 0), b, GRIS, epais=1.2)
    if axe == "cos":
        f.seg((a[0], -1.2), (a[0], 1.2), ROUGE, True).texte((a[0], 0), "1/2", "SE", ROUGE, 15, True)
    else:
        f.seg((-1.3, a[1]), (1.3, a[1]), ROUGE, True).texte(
            (0, a[1]), "−√2/2", "SE", ROUGE, 15, True
        )
    for p, mot, cote in ((a, mot1, cote1), (b, mot2, cote2)):
        f.pt(p, "", "N", BLEU).texte(p, mot, cote, BLEU, 17, True)
    return f


@figure
def solutions_cosinus() -> Figure:
    return _solutions([(60, "π/3", "NE"), (300, "5π/3", "SE")], "cos")


@figure
def solutions_sinus() -> Figure:
    return _solutions([(225, "5π/4", "SO"), (315, "7π/4", "SE")], "sin")


# ---- quiz : données de la question, ou réponse montrée dans la correction


def _point_repere(p: Point, borne: int, axe: str = "") -> Figure:
    f = Figure(-borne - 0.6, -borne - 0.6, borne + 0.6, borne + 0.6, 130 / borne).repere()
    if axe == "y":
        f.droite((0, 0), (0, 1), VERT, epais=3)
    f.seg(p, (p[0], 0), GRIS, True, 1.4).seg(p, (0, p[1]), GRIS, True, 1.4)
    return f.pt(p, "", "N", BLEU) if axe else f.pt(p, "", "N", BLEU).pt((0, 0), "O", "SO")


@figure
def quiz_distance_au_centre() -> Figure:
    a, o, a2 = (0.5, 0.8), (3, 1.3), (5.5, 1.8)
    f = Figure(0, 0, 6, 2.6, 46).seg(a, a2, GRIS).texte(milieu(a, o), "3,5 cm", "N", BLEU, 15, True)
    return f.pt(a, "A", "S", BLEU).pt(o, "O", "S").pt(a2, "A'", "S", ROUGE)


@figure
def quiz_point_et_origine() -> Figure:
    return _point_repere((5, -2), 5)


@figure
def quiz_point_et_axe_vertical() -> Figure:
    return _point_repere((-3, 4), 4, "y")


@figure
def quiz_triangle_a_completer() -> Figure:
    a, c = (0.8, 1), (6, 1)
    b = intersection(a, 4, c, 4)
    f = Figure(0, 0, 6.8, 4.6, 42).droite(a, c, VERT).seg(a, b, BLEU).seg(b, c, BLEU)
    f.code(a, b).code(b, c).texte(milieu(a, b), "4 cm", "NO", taille=14, droit=True)
    f.texte(milieu(b, c), "4 cm", "NE", taille=14, droit=True)
    return f.pts((a, "A", "S"), (b, "B", "N"), (c, "C", "S"))


@figure
def quiz_carre() -> Figure:
    a, b, c, d = (0.3, 0.3), (3.3, 0.3), (3.3, 3.3), (0.3, 3.3)
    f = Figure(0, 0, 3.6, 3.6, 44).poly([a, b, c, d]).droit(a, b, d).droit(c, b, d)
    return f.code(a, b).code(b, c).code(c, d).code(d, a)


@figure
def quiz_rectangle() -> Figure:
    a, b, c, d = (0.3, 0.3), (5.1, 0.3), (5.1, 2.9), (0.3, 2.9)
    f = Figure(0, 0, 5.4, 3.2, 44).poly([a, b, c, d])
    for o, p, q in ((a, b, d), (b, a, c), (c, b, d), (d, a, c)):
        f.droit(o, p, q)
    return f


@figure
def quiz_losange() -> Figure:
    t = [(0.3, 1.5), (2.4, 0.3), (4.5, 1.5), (2.4, 2.7)]
    f = Figure(0, 0, 4.8, 3, 46).poly(t)
    for p, q in zip(t, t[1:] + t[:1], strict=True):
        f.code(p, q)
    return f


@figure
def quiz_triangle_equilateral() -> Figure:
    t = [polaire(1.9, angle, (2, 1.3)) for angle in (90, 210, 330)]
    f = Figure(0, 0, 4, 3.5, 46).poly(t)
    return f.code(t[0], t[1]).code(t[1], t[2]).code(t[2], t[0])


@figure
def quiz_angle_et_axe() -> Figure:
    o, d1, d2 = (0.7, 0.7), (4, 0), (4, 1)
    a, b = polaire(2.6, 10, o), polaire(2.6, 45, o)
    o2, a2, b2 = (sym_axe(p, d1, d2) for p in (o, a, b))
    f = Figure(0, 0, 8, 3.1, 42).droite(d1, d2, VERT).seg(o, a, BLEU).seg(o, b, BLEU)
    f.seg(o2, a2, ROUGE).seg(o2, b2, ROUGE).angle(o, a, b, 0.8, BLEU).angle(o2, b2, a2, 0.8, ROUGE)
    f.texte(polaire(1.3, 28, o), "35°", couleur=BLEU, taille=15, droit=True)
    f.texte(sym_axe(polaire(1.3, 28, o), d1, d2), "?", couleur=ROUGE, droit=True)
    return f.texte((4, 2.8), "(d)", "E", VERT)


@figure
def quiz_points_alignes() -> Figure:
    a, b, c = (0.4, 0.8), (3.4, 0.8), (8.4, 0.8)
    f = Figure(0, 0, 8.8, 1.6, 40).seg(a, c, BLEU)
    f.texte(milieu(a, b), "3 cm", "N", taille=15, droit=True)
    f.texte(milieu(b, c), "5 cm", "N", taille=15, droit=True)
    return f.pts((a, "A", "S"), (b, "B", "S"), (c, "C", "S"))


@figure
def quiz_translation_points() -> Figure:
    a, b, m = (0.6, 2.3), (3.9, 3), (1.7, 0.7)
    f = Figure(0, 0, 6, 3.6, 44).fleche(a, b, VERT).pt(a, "A", "NO").pt(b, "B", "NE")
    return f.pt(m, "M", "S", BLEU).pt((m[0] + 3.3, m[1] + 0.7), "M'", "E", ROUGE)


@figure
def quiz_translation_repere() -> Figure:
    f = Figure(-0.8, -0.8, 7, 5, 40).repere().fleche((2, 1), (6, 4), VERT)
    f.texte((2, 1), "(2 ; 1)", "S", taille=14, droit=True)
    return f.texte((6, 4), "(6 ; 4)", "N", taille=14, droit=True).pt((0, 0), "", "N", BLEU)


@figure
def quiz_rapport_homothetie() -> Figure:
    o, m, m2 = (0.5, 1.2), (2.3, 1.2), (7.7, 1.2)
    f = Figure(0, 0, 8.4, 2.1, 40).seg(o, m2, GRIS).texte(milieu(o, m), "5 cm", "N", BLEU, 15, True)
    c = (4.1, 0.35)
    f.fleche(c, (o[0], c[1]), GRIS, epais=1.3).fleche(c, (m2[0], c[1]), GRIS, epais=1.3)
    f.texte(c, "20 cm", taille=15, droit=True)
    return f.pt(o, "O", "N").pt(m, "M", "N", BLEU).pt(m2, "M'", "N", ROUGE)


@figure
def quiz_deux_cercles() -> Figure:
    f = Figure(0, 0, 18, 12.8, 18)
    for o, r, mot, couleur in (((6.4, 6.4), 6, "6 cm", BLEU), ((15.4, 6.4), 2, "2 cm", ROUGE)):
        f.cercle(o, r, couleur, 0.06).seg(o, (o[0] + r, o[1]), couleur).pt(o, "", "N", couleur)
        f.texte((o[0] + r / 2, o[1]), mot, "N", couleur, 14, True, 12)
    return f


@figure
def quiz_point_homothetie() -> Figure:
    f = Figure(-1.2, -5, 7.2, 1.4, 38).repere().seg((0, 0), (6, -4), GRIS, True)
    return f.pt((0, 0), "O", "NO").pt((6, -4), "", "N", BLEU)


@figure
def quiz_pyramide_hexagonale() -> Figure:
    o, s = (3, 1.2), (3, 4.5)
    b = [(o[0] + 2.4 * cos(radians(t)), o[1] + 0.85 * sin(radians(t))) for t in range(10, 370, 60)]
    f = Figure(0, 0, 6, 5, 46)
    f.poly([b[3], b[4], b[5], b[0], s], BLEU, 0.1)
    f.ligne([b[0], b[1], b[2], b[3]], BLEU, True, 1.5)
    for i, p in enumerate(b):
        f.seg(s, p, BLEU, i in (1, 2), 1.5 if i in (1, 2) else 2)
    return f


@figure
def quiz_aire_cone() -> Figure:
    o = (2.4, 0.9)
    f = Figure(0, 0, 4.8, 5, 46)
    s = _cone(f, o, 1.5, sqrt(10**2 - 4**2) * 0.375)
    b = (o[0] + 1.5, o[1])
    f.seg(o, b, ROUGE).seg(s, b, VERT, epais=2.6).pt(o)
    f.texte(milieu(o, b), "4 cm", "S", ROUGE, 14, True, 10)
    return f.texte(milieu(s, b), "10 cm", "NE", VERT, 14, True)


@figure
def quiz_aire_pyramide() -> Figure:
    f = Figure(0, 0, 5.8, 4.8, 44)
    b, s = _pyramide(f, 0.6, 0.8, 3, 3)
    i = milieu(b[0], b[1])
    f.seg(s, i, VERT).droit(i, s, b[1], VERT).texte(vers(i, s, 0.35), "6 cm", "E", VERT, 14, True)
    return f.texte(i, "5 cm", "S", taille=14, droit=True)


@figure
def quiz_section_pyramide() -> Figure:
    f = Figure(0, 0, 7, 5.6, 42)
    b, s = _pyramide(f, 0.5, 0.5, 3, 4)
    o = milieu(b[0], b[2])
    c = milieu(s, o)
    f.poly([milieu(s, p) for p in b], ROUGE, 0.25).seg(s, o, GRIS, True, 1.3).pt(o).pt(c)
    for x, bas, mot, couleur in ((6.3, o, "10 cm", BLEU), (5.2, c, "5 cm", ROUGE)):
        m = (x, (s[1] + bas[1]) / 2)
        f.fleche(m, (x, s[1]), couleur, epais=1.3).fleche(m, (x, bas[1]), couleur, epais=1.3)
        f.texte(m, mot, couleur=couleur, taille=14, droit=True)
    return f


@figure
def quiz_carre_double() -> Figure:
    f = Figure(0, 0, 6.2, 3.7, 46).poly([(0.4, 0.8), (1.7, 0.8), (1.7, 2.1), (0.4, 2.1)], BLEU, 0.2)
    f.poly([(3, 0.8), (5.6, 0.8), (5.6, 3.4), (3, 3.4)], ROUGE)
    f.seg((4.3, 0.8), (4.3, 3.4), ROUGE, True, 1.5).seg((3, 2.1), (5.6, 2.1), ROUGE, True, 1.5)
    return f.texte((1.05, 0.8), "a", "S", BLEU).texte((4.3, 0.8), "2a", "S", ROUGE)


@figure
def quiz_droite_verticale() -> Figure:
    f = Figure(-5, -1.4, 2.4, 9.4, 28).repere(2).droite((-3, 0), (-3, 1), ROUGE)
    f.texte((-3, 2.5), "x = −3", "O", ROUGE, 15)
    return f.pt((-3, 8), "", "N", BLEU).texte((-3, 8), "(−3 ; 8)", "E", BLEU, 14, True)


@figure
def quiz_points_sur_droite() -> Figure:
    f = Figure(-4.4, -4, 4.4, 4, 34).repere().droite((1, 2), (-3, 0), VERT)
    for p, mot, cote, couleur in (
        ((1, 2), "(1 ; 2)", "N", VERT), ((-3, 0), "(−3 ; 0)", "N", VERT),
        ((2, 1), "(2 ; 1)", "E", ROUGE), ((0, -3), "(0 ; −3)", "E", ROUGE),
    ):  # fmt: skip
        f.pt(p, "", "N", couleur).texte(p, mot, cote, couleur, 14, True)
    return f


@figure
def quiz_droites_perpendiculaires() -> Figure:
    # 3x + 2y = 0 et 2x − 3y + 1 = 0
    p = (-2 / 13, 3 / 13)
    f = Figure(-3.6, -3, 3.6, 3, 42).repere(unites=False).droite((0, 0), (2, -3), BLEU)
    f.droite((1, 1), (-2, -1), ROUGE).droit(p, (1, 1), (-2, 3), ENCRE)
    f.texte((1.5, -2.25), "3x + 2y = 0", "E", BLEU, 14)
    return f.texte((-2, -2.2), "2x − 3y + 1 = 0", couleur=ROUGE, taille=14)


def _cercle_repere(o: Point, r: float, bornes: tuple, u: float, nom: str = "Ω") -> Figure:
    f = Figure(*bornes, u).repere().cercle(o, r, BLEU, 0.06)
    return f.pt(o, nom, "N", ROUGE) if nom else f


@figure
def quiz_cercle_centre() -> Figure:
    f = _cercle_repere((-3, 2), 4, (-7.6, -2.8, 2, 6.8), 28)
    return f.seg((-3, 2), (-3, 0), GRIS, True).seg((-3, 2), (0, 2), GRIS, True)


@figure
def quiz_points_et_cercle() -> Figure:
    f = _cercle_repere((0, 0), 5, (-5.8, -5.8, 7, 5.8), 24, "")
    for p, mot, cote, couleur in (
        ((3, -4), "(3 ; −4)", "SE", VERT), ((0, 5), "(0 ; 5)", "NE", VERT),
        ((5, 5), "(5 ; 5)", "S", ROUGE), ((2, 3), "(2 ; 3)", "S", ROUGE),
    ):  # fmt: skip
        f.pt(p, "", "N", couleur).texte(p, mot, cote, couleur, 14, True)
    return f


@figure
def quiz_cercle_diametre() -> Figure:
    a, b, o = (0, 0), (6, 8), (3, 4)
    f = Figure(-2.8, -1.8, 8.8, 9.8, 25).repere(2).cercle(o, 5, BLEU, 0.06).seg(a, b, ROUGE)
    return f.pt(a, "A", "NO").pt(b, "B", "NE")


@figure
def quiz_droite_tangente() -> Figure:
    o, h = (6.5, 6.5), (6.5, 12.5)
    f = Figure(-1.5, 0, 14.5, 13.6, 18).cercle(o, 6).seg((0, 12.5), (13, 12.5), VERT)
    f.seg(o, h, ROUGE).droit(h, o, (8, 12.5), GRIS).pt(o).pt(h, "", "N", ROUGE)
    return f.texte(milieu(o, h), "d = r = 6", "E", ROUGE, 15)


@figure
def quiz_cercle_sur_axe() -> Figure:
    return _cercle_repere((4, 0), 4, (-1.2, -4.8, 9.2, 4.8), 28)


@figure
def quiz_chasles() -> Figure:
    a, b, c = (0.6, 0.7), (3, 2.8), (5.6, 1.3)
    f = Figure(0, 0, 6.2, 3.4, 44).fleche(a, b, BLEU).fleche(b, c, VERT)
    return f.pts((a, "A", "S"), (b, "B", "N"), (c, "C", "S"))


@figure
def quiz_coordonnees_vecteur() -> Figure:
    a, b = (2, 5), (-1, 9)
    f = Figure(-2.6, -0.8, 3.8, 9.8, 30).repere(2).ligne([a, (-1, 5), b], GRIS, True, 1.6)
    f.fleche(a, b, BLEU).texte((0.8, 5), "−3", "S", ROUGE, 15, True)
    return f.texte((-1, 7), "+4", "O", ROUGE, 15, True).pt(a, "A", "E").pt(b, "B", "E")


@figure
def quiz_norme_vecteur() -> Figure:
    f = Figure(-0.8, -0.8, 4.2, 4.6, 46).grille().ligne([(3, 0), (0, 0), (0, 4)], GRIS, True, 1.6)
    f.fleche((3, 0), (0, 4), BLEU).droit((0, 0), (1, 0), (0, 1))
    f.texte((1.5, 0), "3", "S", GRIS, 15, True).texte((0, 2), "4", "O", GRIS, 15, True)
    return f.texte((1.5, 2), ">u", "NE", BLEU)


@figure
def quiz_vecteurs_colineaires() -> Figure:
    f = (
        Figure(0, 0, 9, 6.8, 36)
        .grille()
        .fleche((1, 5), (3, 2), BLEU)
        .fleche((8, 0.3), (4, 6.3), VERT)
    )
    f.fleche((7, 6), (8, 4.5), ROUGE).texte((2, 3.5), ">u", "NE", BLEU)
    f.texte((6, 3.3), "(−4 ; 6)", "SO", VERT, 14, True)
    return f.texte((7.5, 5.25), "(1 ; −1,5)", "SO", ROUGE, 14, True, 6)


@figure
def quiz_vecteur_oppose_double() -> Figure:
    f = (
        Figure(0, 0, 8, 3.6, 42)
        .grille()
        .fleche((1, 1.5), (3, 2.5), BLEU)
        .fleche((7, 3), (3, 1), ROUGE)
    )
    f.texte((2, 2), ">u", "NO", BLEU).texte((5.25, 1.55), "−2", couleur=ROUGE, droit=True)
    return f.texte((5.65, 1.55), ">u", couleur=ROUGE)


@figure
def quiz_angle_60() -> Figure:
    o = (0.6, 0.8)
    b, c = (o[0] + 8, o[1]), polaire(5, 60, o)
    f = Figure(0, 0, 9.2, 5.8, 34).fleche(o, b, BLEU).fleche(o, c, VERT).angle(o, b, c, 1, ROUGE)
    f.texte(polaire(1.2, 30, o), "60°", "E", ROUGE, 15, True, 8)
    f.texte(milieu(o, b), "8", "S", BLEU, 15, True).texte(milieu(o, c), "5", "NO", VERT, 15, True)
    return f.texte(vers(o, b, 0.9), ">v", "N", BLEU).texte(vers(o, c, 0.9), ">u", "NO", VERT)


@figure
def quiz_vecteurs_orthogonaux() -> Figure:
    f = Figure(-0.8, -6.6, 7, 3.8, 32).grille().fleche((0, 0), (3, -6), BLEU)
    f.fleche((0, 0), (6, 3), GRIS).fleche((0, 0), (2, 1), ROUGE).droit((0, 0), (2, 1), (3, -6))
    f.texte((1.5, -3), ">u", "E", BLEU).texte((2, 1), "(2 ; 1)", "S", ROUGE, 14, True)
    return f.texte((6, 3), "(6 ; 3)", "S", GRIS, 14, True, 18)


def _point_trigo(angle: float, mot: str, cote: str) -> Figure:
    p = polaire(1, angle)
    f = _cercle_trigo(100).seg((0, 0), p, GRIS).angle((0, 0), (1, 0), p, 0.22, ROUGE)
    f.arc((0, 0), 1, 0, angle, ENCRE, epais=3.5).pt((1, 0), "I", "SE").pt((0, 0), "O", "SE")
    return f.pt(p, "", "N", BLEU).texte(p, mot, cote, BLEU, 17, True)


@figure
def quiz_trois_pi_sur_quatre() -> Figure:
    return _point_trigo(135, "3π/4", "NO")


@figure
def quiz_sept_pi_sur_six() -> Figure:
    f = _point_trigo(210, "7π/6", "SO").seg(polaire(1, 210), (0, -0.5), ROUGE, True)
    return f.pt((0, -0.5), "", "N", ROUGE).texte((0, -0.5), "−1/2", "E", ROUGE, 15, True)


@figure
def quiz_pi_sur_deux() -> Figure:
    return _point_trigo(90, "(0 ; 1)", "NE").texte(polaire(1, 45), "π/2", "NE", ENCRE, 17, True)


def main() -> None:
    DOSSIER.mkdir(parents=True, exist_ok=True)
    for nom, dessin in FIGURES.items():
        (DOSSIER / f"{nom}.svg").write_text(dessin().svg(), "utf-8")
    print(f"{len(FIGURES)} figures dans {DOSSIER}")


if __name__ == "__main__":
    main()
