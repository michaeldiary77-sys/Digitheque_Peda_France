"""Brouillons, versions et alignement des ressources LaTeX (Sprint 7, US-S7-02, ADR-16).

Règles :

- un brouillon (statut BROUILLON) appartient au concepteur qui l'a créé (`id_auteur`) ;
- chaque enregistrement crée une version numérotée (1, 2, …) ; aucune n'est modifiée ;
- les changements de statut suivent la machine à états C31 (`cycle_ressource`, S8) ;
- l'alignement exige exactement 1 niveau et au moins 1 notion du référentiel (T-S7-06).
"""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    Niveau,
    NiveauScolaire,
    Notion,
    Ressource,
    RessourceNotion,
    Utilisateur,
    VersionDocument,
)
from app.services.cycle_ressource import Evenement, TransitionInterdite, suivant


class ErreurConception(Exception):
    """Règle métier non respectée ; `code` = statut HTTP à renvoyer."""

    def __init__(self, message: str, code: int = 422) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def verifier_taille(contenu: str, maximum_ko: int) -> None:
    if len(contenu.encode("utf-8")) > maximum_ko * 1024:
        raise ErreurConception(f"Le contenu LaTeX dépasse {maximum_ko} Ko.", 413)


def resoudre_alignement(
    session: Session, niveau: NiveauScolaire, codes_notions: list[str]
) -> tuple[Niveau, list[Notion]]:
    """1 niveau existant et au moins 1 notion existante, sans doublon (T-S7-06)."""
    codes = list(dict.fromkeys(code.strip().upper() for code in codes_notions))
    if not codes:
        raise ErreurConception("Indiquez au moins une notion du référentiel.")
    trouve = session.scalar(select(Niveau).where(Niveau.code == niveau))
    if trouve is None:
        raise ErreurConception(f"Niveau inconnu du référentiel : {niveau.value}.")
    notions = list(session.scalars(select(Notion).where(Notion.code.in_(codes))))
    inconnues = sorted(set(codes) - {notion.code for notion in notions})
    if inconnues:
        raise ErreurConception("Notions inconnues du référentiel : " + ", ".join(inconnues) + ".")
    return trouve, notions


def aligner(session: Session, ressource: Ressource, niveau: Niveau, notions: list[Notion]) -> None:
    """Le niveau figure dans le PDF : un nouvel alignement demande de recompiler."""
    appliquer(ressource, Evenement.ALIGNEMENT)
    ressource.id_niveau = niveau.id_niveau
    session.execute(
        delete(RessourceNotion).where(RessourceNotion.id_ressource == ressource.id_ressource)
    )
    session.add_all(
        RessourceNotion(id_ressource=ressource.id_ressource, id_notion=notion.id_notion)
        for notion in notions
    )
    session.flush()
    session.expire(ressource, ["notions", "niveau"])


def appliquer(ressource: Ressource, evenement: Evenement) -> None:
    """Change le statut selon C31 ; 409 si la transition est interdite."""
    try:
        ressource.statut = suivant(ressource.statut, evenement)
    except TransitionInterdite as erreur:
        raise ErreurConception(erreur.message, 409) from None


def ajouter_version(
    session: Session,
    ressource: Ressource,
    contenu_latex: str,
    commentaire: str | None,
    auteur: Utilisateur,
) -> VersionDocument:
    """Nouvelle version n+1 ; la ligne de la ressource est verrouillée pour la numérotation."""
    appliquer(ressource, Evenement.NOUVELLE_VERSION)
    session.execute(
        select(Ressource.id_ressource)
        .where(Ressource.id_ressource == ressource.id_ressource)
        .with_for_update()
    )
    dernier = session.scalar(
        select(func.max(VersionDocument.numero)).where(
            VersionDocument.id_ressource == ressource.id_ressource
        )
    )
    version = VersionDocument(
        id_ressource=ressource.id_ressource,
        numero=(dernier or 0) + 1,
        contenu_latex=contenu_latex,
        commentaire=commentaire,
        id_auteur=auteur.id_utilisateur,
    )
    session.add(version)
    session.flush()
    return version


def versions(session: Session, ressource: Ressource) -> list[VersionDocument]:
    return list(
        session.scalars(
            select(VersionDocument)
            .where(VersionDocument.id_ressource == ressource.id_ressource)
            .order_by(VersionDocument.numero)
        )
    )


def derniere_version(session: Session, ressource: Ressource) -> VersionDocument | None:
    return session.scalar(
        select(VersionDocument)
        .where(VersionDocument.id_ressource == ressource.id_ressource)
        .order_by(VersionDocument.numero.desc())
        .limit(1)
    )


def version(session: Session, ressource: Ressource, numero: int) -> VersionDocument | None:
    return session.scalar(
        select(VersionDocument).where(
            VersionDocument.id_ressource == ressource.id_ressource,
            VersionDocument.numero == numero,
        )
    )
