"""Catalogue des ressources (Sprint 6, T-S6-08, T-S6-09).

Seules les ressources `PUBLIE` y figurent. Un visiteur ne voit que les ressources
`PUBLIC` ; un utilisateur connecté les voit toutes, avec la mention gratuit ou abonnés.
Recherche plein texte : `websearch_to_tsquery('french', q)` sur la colonne générée
`recherche` (titre et résumé), classée par pertinence (`ts_rank`).
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Cycle,
    Discipline,
    Niveau,
    NiveauAcces,
    NiveauScolaire,
    Notion,
    Ressource,
    RessourceNotion,
    StatutRessource,
    TypeRessource,
)
from app.services.acces import Mention


@dataclass(frozen=True)
class Filtres:
    q: str | None = None
    type_ressource: TypeRessource | None = None
    niveau: NiveauScolaire | None = None
    cycle: str | None = None
    notion: str | None = None
    discipline: str | None = None
    mention: Mention | None = None


def _chargements():
    return (
        selectinload(Ressource.niveau).selectinload(Niveau.cycle),
        selectinload(Ressource.discipline),
        selectinload(Ressource.notions),
    )


def rechercher(
    session: Session, filtres: Filtres, visiteur: bool, limite: int, decalage: int
) -> tuple[int, list[Ressource]]:
    requete: Select = select(Ressource).where(Ressource.statut == StatutRessource.PUBLIE)
    if visiteur:
        requete = requete.where(Ressource.acces == NiveauAcces.PUBLIC)
    if filtres.type_ressource:
        requete = requete.where(Ressource.type_ressource == filtres.type_ressource)
    if filtres.niveau or filtres.cycle:
        requete = requete.join(Niveau, Niveau.id_niveau == Ressource.id_niveau)
        if filtres.niveau:
            requete = requete.where(Niveau.code == filtres.niveau)
        if filtres.cycle:
            requete = requete.join(Cycle, Cycle.id_cycle == Niveau.id_cycle).where(
                Cycle.code == filtres.cycle.strip().upper()
            )
    if filtres.discipline:
        requete = requete.join(
            Discipline, Discipline.id_discipline == Ressource.id_discipline
        ).where(Discipline.code == filtres.discipline.strip().upper())
    if filtres.notion:
        avec_notion = (
            select(RessourceNotion.id_ressource)
            .join(Notion, Notion.id_notion == RessourceNotion.id_notion)
            .where(Notion.code == filtres.notion.strip().upper())
        )
        requete = requete.where(Ressource.id_ressource.in_(avec_notion))
    if filtres.mention is Mention.ABONNES:
        requete = requete.where(Ressource.acces == NiveauAcces.ABONNE)
    elif filtres.mention is Mention.GRATUIT:
        requete = requete.where(Ressource.acces != NiveauAcces.ABONNE)

    ordre = [Ressource.date_publication.desc(), Ressource.id_ressource]
    texte = (filtres.q or "").strip()
    if texte:
        requete_texte = func.websearch_to_tsquery("french", texte)
        requete = requete.where(Ressource.recherche.op("@@")(requete_texte))
        ordre.insert(0, func.ts_rank(Ressource.recherche, requete_texte).desc())

    total = session.scalar(select(func.count()).select_from(requete.subquery()))
    ressources = session.scalars(
        requete.options(*_chargements()).order_by(*ordre).limit(limite).offset(decalage)
    )
    return total, list(ressources)


def ressource_publiee(session: Session, id_ressource: UUID) -> Ressource | None:
    return session.scalar(
        select(Ressource)
        .where(
            Ressource.id_ressource == id_ressource,
            Ressource.statut == StatutRessource.PUBLIE,
        )
        .options(*_chargements())
    )
