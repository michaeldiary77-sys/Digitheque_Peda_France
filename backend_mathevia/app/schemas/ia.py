"""Formats d'échange de l'assistant IA (ADR-11)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.services.ia import MotifSignalement, StatutQuestionIA


class StatutAssistant(BaseModel):
    actif: bool = Field(description="Vrai si l'assistant peut répondre.")
    fournisseur: str = Field(description="« aucun » tant que l'IA n'est pas intégrée.")
    quota_journalier: int = Field(description="Provisoire : le quota par offre arrive en S13.")
    motifs_signalement: list[MotifSignalement]
    message: str


class QuestionAssistant(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    niveau: str | None = Field(default=None, max_length=40)


class Source(BaseModel):
    titre: str
    extrait: str


class ReponseAssistant(BaseModel):
    statut: StatutQuestionIA
    reponse: str
    sources: list[Source]
