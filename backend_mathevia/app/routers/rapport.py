"""Rapport d'activité d'un établissement, à l'écran et en PDF (ET-04, ADR-31)."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response
from sqlalchemy.orm import Session

from app.dependances import SessionBD
from app.models import Utilisateur
from app.routers.famille import appliquer
from app.routers.gestion import AdminEtablissement
from app.schemas.rapport import ClasseRapport, MesuresRapport, RapportVue
from app.services import equipe
from app.services import rapport_etablissement as service

routeur = APIRouter(prefix="/etablissement/rapport", tags=["équipe de l'établissement"])

Debut = Annotated[date | None, Query(description="Premier jour ; 30 jours avant la fin sinon.")]
Fin = Annotated[date | None, Query(description="Dernier jour compris ; aujourd'hui sinon.")]


def calculer(
    session: Session, moi: Utilisateur, debut: date | None, fin: date | None
) -> service.Rapport:
    periode = appliquer(session, lambda _: service.periode(debut, fin))
    etablissement = appliquer(session, equipe.etablissement_de, moi)
    return service.rapport(session, etablissement, periode)


@routeur.get("", response_model=RapportVue, summary="Rapport d'activité sur une période")
def voir(
    moi: AdminEtablissement, session: SessionBD, debut: Debut = None, fin: Fin = None
) -> RapportVue:
    r = calculer(session, moi, debut, fin)
    return RapportVue(
        etablissement=r.etablissement.nom,
        debut=r.periode.debut,
        fin=r.periode.fin,
        effectif_min=service.EFFECTIF_MIN,
        enseignants=r.enseignants,
        eleves=r.eleves,
        places=r.places,
        places_attribuees=r.places_attribuees,
        travaux_donnes=r.travaux_donnes,
        mesures=MesuresRapport.model_validate(r.mesures),
        classes=[
            ClasseRapport(
                id_groupe=c.groupe.id_groupe,
                nom=c.groupe.nom,
                niveau=c.groupe.niveau,
                enseignant=c.enseignant,
                eleves=c.eleves,
                travaux_donnes=c.travaux_donnes,
                mesures=MesuresRapport.model_validate(c.mesures),
                a_renforcer=c.a_renforcer,
            )
            for c in r.classes
        ],
    )


@routeur.get(
    "/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    summary="Rapport d'activité au format PDF",
)
def telecharger(
    moi: AdminEtablissement, session: SessionBD, debut: Debut = None, fin: Fin = None
) -> Response:
    r = calculer(session, moi, debut, fin)
    nom = f"rapport-{r.periode.debut}-{r.periode.fin}.pdf"
    return Response(
        content=service.pdf(r),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )
