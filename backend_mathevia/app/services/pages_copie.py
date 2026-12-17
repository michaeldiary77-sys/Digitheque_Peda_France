"""Pages photographiées d'une copie (EV-03, IA-07, NF-05 ; migration 0020, ADR-28).

L'élève photographie sa feuille : chaque page est une image JPEG, réduite par le navigateur et
envoyée seule. Les métadonnées de l'appareil (position GPS, modèle, date) sont retirées ici
aussi, quel que soit l'expéditeur. Les pages ajoutées avant la remise sont un brouillon que
seul l'élève voit ; ensuite, toute modification compte comme une nouvelle remise.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, exists, func, select
from sqlalchemy.orm import Session

from app.models import Affectation, Copie, PageCopie, Utilisateur
from app.services import copies
from app.services.authentification import maintenant
from app.services.conception import ErreurConception

PAGES_MAX = 8
OCTETS_MAX = 900 * 1024
BROUILLON_JOURS = 30


class FormatRefuse(ErreurConception):
    def __init__(self) -> None:
        super().__init__("Ce fichier n'est pas une photo lisible (JPEG attendu).", 422)


def sans_metadonnees(image: bytes) -> bytes:
    """JPEG sans ses segments d'application ni ses commentaires (EXIF, GPS, XMP…).

    Gardés : APP0 (JFIF) et APP14 (Adobe), nécessaires aux couleurs. Lève si ce n'est pas un
    JPEG complet."""
    if not image.startswith(b"\xff\xd8\xff"):
        raise FormatRefuse()
    fin = image.rfind(b"\xff\xd9")
    sortie, i = bytearray(b"\xff\xd8"), 2
    while True:
        if i + 4 > len(image) or image[i] != 0xFF:
            raise FormatRefuse()
        marqueur = image[i + 1]
        if marqueur == 0xFF:  # octet de remplissage
            i += 1
            continue
        suivant = i + 2 + int.from_bytes(image[i + 2 : i + 4])
        if suivant < i + 4 or suivant > len(image):
            raise FormatRefuse()
        if marqueur == 0xDA:  # début de l'image : le reste est gardé jusqu'à la fin du JPEG
            if fin < suivant:
                raise FormatRefuse()
            return bytes(sortie + image[i : fin + 2])
        if marqueur not in (*range(0xE1, 0xEE), 0xEF, 0xFE):
            sortie += image[i:suivant]
        i = suivant


def condition(id_affectation: UUID, id_apprenant: UUID):
    return (PageCopie.id_affectation == id_affectation) & (PageCopie.id_apprenant == id_apprenant)


def identifiants(session: Session, id_affectation: UUID, id_apprenant: UUID) -> list[UUID]:
    """Pages dans l'ordre d'ajout, sans charger les images."""
    return list(
        session.scalars(
            select(PageCopie.id_page)
            .where(condition(id_affectation, id_apprenant))
            .order_by(PageCopie.date_ajout, PageCopie.id_page)
        )
    )


def image_de(session: Session, id_affectation: UUID, id_apprenant: UUID, id_page: UUID) -> bytes:
    image = session.scalar(
        select(PageCopie.image).where(
            PageCopie.id_page == id_page, condition(id_affectation, id_apprenant)
        )
    )
    if image is None:
        raise ErreurConception("Page introuvable.", 404)
    return image


def ajouter(
    session: Session, affectation: Affectation, apprenant: Utilisateur, image: bytes
) -> None:
    image = sans_metadonnees(image)
    copie = copies.copie_modifiable(session, affectation, apprenant)
    nombre = session.scalar(
        select(func.count())
        .select_from(PageCopie)
        .where(condition(affectation.id_affectation, apprenant.id_utilisateur))
    )
    if nombre >= PAGES_MAX:
        raise ErreurConception(f"Une copie a {PAGES_MAX} pages au plus.", 409)
    session.add(
        PageCopie(
            id_affectation=affectation.id_affectation,
            id_apprenant=apprenant.id_utilisateur,
            image=image,
            date_ajout=maintenant(),
        )
    )
    if copie is not None:
        copie.date_rendu = maintenant()
    session.flush()


def retirer(
    session: Session, affectation: Affectation, apprenant: Utilisateur, id_page: UUID
) -> None:
    copie = copies.copie_modifiable(session, affectation, apprenant)
    pages = identifiants(session, affectation.id_affectation, apprenant.id_utilisateur)
    if id_page not in pages:
        raise ErreurConception("Page introuvable.", 404)
    if copie is not None:
        if not copie.texte and len(pages) == 1:
            raise ErreurConception(
                "C'est la seule page de votre copie : ajoutez-en une autre avant de la retirer.",
                409,
            )
        copie.date_rendu = maintenant()
    session.execute(delete(PageCopie).where(PageCopie.id_page == id_page))


def purger(session: Session, maintenant: datetime) -> int:
    """Brouillons jamais rendus : effacés après 30 jours."""
    rendue = exists().where(
        Copie.id_affectation == PageCopie.id_affectation,
        Copie.id_apprenant == PageCopie.id_apprenant,
    )
    return session.execute(
        delete(PageCopie).where(
            PageCopie.date_ajout < maintenant - timedelta(days=BROUILLON_JOURS), ~rendue
        )
    ).rowcount
