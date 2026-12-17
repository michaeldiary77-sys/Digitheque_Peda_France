"""Espace concepteur : brouillons LaTeX, versions, alignement et compilation (Sprint 7).

US-S7-02, T-S7-05 à T-S7-08, ADR-16 ; soumission à la relecture (Sprint 8, T-S8-05).
Réservé au rôle CONCEPTEUR, compte ACTIF (profil complété par `PUT /profil/concepteur`).
Un concepteur ne voit que ses propres ressources.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import parametres
from app.dependances import Courrier, SessionBD, exiger_roles
from app.models import (
    Compilation,
    Discipline,
    FicheMethode,
    Livre,
    Ressource,
    RoleUtilisateur,
    StatutCompilation,
    StatutRessource,
    TypeRessource,
    Utilisateur,
    VersionDocument,
)
from app.schemas.conception import (
    Alignement,
    BrouillonDetail,
    BrouillonResume,
    CompilationVue,
    NouveauBrouillon,
    NouvelleVersion,
    RelectureVue,
    VersionDetail,
    VersionResume,
)
from app.schemas.ressources import CodeLibelle, DetailFicheMethode, NiveauVue
from app.services import conception, relecture
from app.services.conception import ErreurConception
from app.services.cycle_ressource import Evenement, possible
from app.services.latex import CompilateurDesactive, CompilateurLocal, compiler, creer_compilateur

routeur = APIRouter(prefix="/conception", tags=["conception"])

Concepteur = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.CONCEPTEUR, actif=True))]
DISCIPLINE = "MATHEMATIQUES"
INTROUVABLE = "Ressource introuvable."


def compilateur_latex() -> CompilateurLocal | CompilateurDesactive:
    """Remplaçable dans les tests (`app.dependency_overrides`)."""
    return creer_compilateur(parametres)


Compilateur = Annotated[CompilateurLocal | CompilateurDesactive, Depends(compilateur_latex)]


def http(erreur: ErreurConception) -> HTTPException:
    return HTTPException(status_code=erreur.code, detail=erreur.message)


def ma_ressource(session: Session, id_ressource: UUID, moi: Utilisateur) -> Ressource:
    """404 si elle n'existe pas ou n'est pas un document LaTeX, 403 si elle est à un autre."""
    ressource = session.get(Ressource, id_ressource)
    if ressource is None or ressource.type_ressource not in (
        TypeRessource.LIVRE,
        TypeRessource.FICHE_METHODE,
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=INTROUVABLE)
    if ressource.id_auteur != moi.id_utilisateur:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cette ressource appartient à un autre concepteur.",
        )
    return ressource


def ma_version(
    session: Session, id_ressource: UUID, numero: int, moi: Utilisateur
) -> tuple[Ressource, VersionDocument]:
    ressource = ma_ressource(session, id_ressource, moi)
    trouvee = conception.version(session, ressource, numero)
    if trouvee is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version introuvable.")
    return ressource, trouvee


# ---- vues


def vue_compilation(
    compilation: Compilation, numero: int, statut_ressource: StatutRessource | None = None
) -> CompilationVue:
    return CompilationVue(
        id_compilation=compilation.id_compilation,
        statut_ressource=statut_ressource,
        numero_version=numero,
        statut=compilation.statut,
        date_compilation=compilation.date_compilation,
        duree_ms=compilation.duree_ms,
        erreurs=list(compilation.erreurs),
        url_pdf=(
            f"/conception/compilations/{compilation.id_compilation}/pdf"
            if compilation.pdf is not None
            else None
        ),
    )


def vue_version(version: VersionDocument, detail: bool = False) -> VersionResume:
    derniere = version.compilations[0] if version.compilations else None
    champs = {
        "numero": version.numero,
        "commentaire": version.commentaire,
        "date_creation": version.date_creation,
        "derniere_compilation": derniere and vue_compilation(derniere, version.numero),
    }
    if detail:
        return VersionDetail(**champs, contenu_latex=version.contenu_latex)
    return VersionResume(**champs)


def champs_resume(ressource: Ressource, nombre_versions: int) -> dict:
    return {
        "id_ressource": ressource.id_ressource,
        "type_ressource": ressource.type_ressource.value,
        "titre": ressource.titre,
        "statut": ressource.statut,
        "niveau": NiveauVue.model_validate(ressource.niveau),
        "notions": [CodeLibelle.model_validate(n) for n in ressource.notions],
        "nombre_versions": nombre_versions,
        "date_creation": ressource.date_creation,
    }


def vue_detail(session: Session, ressource: Ressource) -> BrouillonDetail:
    liste = conception.versions(session, ressource)
    fiche = session.get(FicheMethode, ressource.id_ressource)
    return BrouillonDetail(
        **champs_resume(ressource, len(liste)),
        resume=ressource.resume,
        acces=ressource.acces,
        licence=ressource.licence,
        source=ressource.source,
        detail=fiche and DetailFicheMethode(objectif=fiche.objectif, etapes=list(fiche.etapes)),
        versions=[vue_version(v) for v in liste],
        relectures=vues_relectures(session, ressource),
    )


def vues_relectures(session: Session, ressource: Ressource) -> list[RelectureVue]:
    return [
        RelectureVue(
            numero_version=r.version.numero if r.version else None,
            date_soumission=r.date_soumission,
            decision=r.decision,
            motif=r.motif,
            date_decision=r.date_decision,
        )
        for r in relecture.historique(session, ressource)
    ]


def reponse_pdf(compilation: Compilation, ressource: Ressource) -> Response:
    nom = f"autoped-{ressource.id_ressource}-v{compilation.version.numero}.pdf"
    return Response(
        content=compilation.pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{nom}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


# ---- routes


@routeur.post(
    "/ressources",
    response_model=BrouillonDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un brouillon LaTeX (version 1)",
)
def creer_brouillon(
    donnees: NouveauBrouillon, moi: Concepteur, session: SessionBD
) -> BrouillonDetail:
    try:
        conception.verifier_taille(donnees.contenu_latex, parametres.latex_source_max_ko)
        niveau, notions = conception.resoudre_alignement(session, donnees.niveau, donnees.notions)
    except ErreurConception as erreur:
        raise http(erreur) from None
    discipline = session.scalar(select(Discipline).where(Discipline.code == DISCIPLINE))
    type_ressource = TypeRessource(donnees.type_ressource.value)
    ressource = Ressource(
        type_ressource=type_ressource,
        titre=donnees.titre,
        resume=donnees.resume,
        id_discipline=discipline.id_discipline,
        id_niveau=niveau.id_niveau,
        acces=donnees.acces,
        statut=StatutRessource.BROUILLON,
        licence=donnees.licence,
        source=donnees.source,
        id_auteur=moi.id_utilisateur,
    )
    session.add(ressource)
    session.flush()
    if type_ressource is TypeRessource.FICHE_METHODE:
        session.add(
            FicheMethode(
                id_ressource=ressource.id_ressource,
                objectif=donnees.objectif,
                etapes=list(donnees.etapes),
            )
        )
    else:
        session.add(Livre(id_ressource=ressource.id_ressource))
    conception.aligner(session, ressource, niveau, notions)
    conception.ajouter_version(session, ressource, donnees.contenu_latex, donnees.commentaire, moi)
    session.commit()
    return vue_detail(session, ressource)


@routeur.get("/ressources", response_model=list[BrouillonResume], summary="Mes ressources")
def lister_mes_ressources(moi: Concepteur, session: SessionBD) -> list[BrouillonResume]:
    nombres = (
        select(VersionDocument.id_ressource, func.count().label("n"))
        .group_by(VersionDocument.id_ressource)
        .subquery()
    )
    lignes = session.execute(
        select(Ressource, func.coalesce(nombres.c.n, 0))
        .outerjoin(nombres, nombres.c.id_ressource == Ressource.id_ressource)
        .where(
            Ressource.id_auteur == moi.id_utilisateur,
            Ressource.statut != StatutRessource.CLASSE,
        )
        .order_by(Ressource.date_creation.desc())
    ).all()
    return [BrouillonResume(**champs_resume(r, n)) for r, n in lignes]


@routeur.get(
    "/ressources/{id_ressource}", response_model=BrouillonDetail, summary="Brouillon et versions"
)
def lire_ma_ressource(id_ressource: UUID, moi: Concepteur, session: SessionBD) -> BrouillonDetail:
    return vue_detail(session, ma_ressource(session, id_ressource, moi))


@routeur.post(
    "/ressources/{id_ressource}/versions",
    response_model=VersionDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Enregistrer : nouvelle version",
)
def enregistrer_version(
    id_ressource: UUID, donnees: NouvelleVersion, moi: Concepteur, session: SessionBD
) -> VersionResume:
    ressource = ma_ressource(session, id_ressource, moi)
    try:
        conception.verifier_taille(donnees.contenu_latex, parametres.latex_source_max_ko)
        nouvelle = conception.ajouter_version(
            session, ressource, donnees.contenu_latex, donnees.commentaire, moi
        )
    except ErreurConception as erreur:
        raise http(erreur) from None
    session.commit()
    return vue_version(nouvelle, detail=True)


@routeur.get(
    "/ressources/{id_ressource}/versions/{numero}",
    response_model=VersionDetail,
    summary="Lire une version",
)
def lire_version(
    id_ressource: UUID, numero: int, moi: Concepteur, session: SessionBD
) -> VersionResume:
    _, trouvee = ma_version(session, id_ressource, numero, moi)
    return vue_version(trouvee, detail=True)


@routeur.put(
    "/ressources/{id_ressource}/alignement",
    response_model=BrouillonDetail,
    summary="Aligner sur le référentiel (1 niveau, au moins 1 notion)",
)
def modifier_alignement(
    id_ressource: UUID, donnees: Alignement, moi: Concepteur, session: SessionBD
) -> BrouillonDetail:
    ressource = ma_ressource(session, id_ressource, moi)
    try:
        niveau, notions = conception.resoudre_alignement(session, donnees.niveau, donnees.notions)
        conception.aligner(session, ressource, niveau, notions)
    except ErreurConception as erreur:
        raise http(erreur) from None
    session.commit()
    return vue_detail(session, ressource)


@routeur.post(
    "/ressources/{id_ressource}/versions/{numero}/compilation",
    response_model=CompilationVue,
    status_code=status.HTTP_201_CREATED,
    summary="Compiler une version (PDF ou erreurs)",
)
def compiler_version(
    id_ressource: UUID,
    numero: int,
    moi: Concepteur,
    session: SessionBD,
    compilateur: Compilateur,
) -> CompilationVue:
    ressource, trouvee = ma_version(session, id_ressource, numero, moi)
    if not compilateur.actif:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="La compilation LaTeX n'est pas activée sur ce serveur.",
        )
    resultat = compiler(
        compilateur,
        ressource.type_ressource,
        ressource.titre,
        ressource.niveau.libelle,
        trouvee.contenu_latex,
    )
    compilation = Compilation(
        id_version_document=trouvee.id_version_document,
        statut=resultat.statut,
        duree_ms=resultat.duree_ms,
        pdf=resultat.pdf,
        erreurs=list(resultat.erreurs),
        journal=resultat.journal,
    )
    session.add(compilation)
    # C31 : seule une compilation réussie de la dernière version rend la ressource COMPILE.
    derniere = conception.derniere_version(session, ressource)
    if (
        resultat.statut is StatutCompilation.COMPILE
        and derniere.numero == trouvee.numero
        and possible(ressource.statut, Evenement.COMPILATION_REUSSIE)
    ):
        conception.appliquer(ressource, Evenement.COMPILATION_REUSSIE)
    session.commit()
    return vue_compilation(compilation, trouvee.numero, ressource.statut)


@routeur.get(
    "/compilations/{id_compilation}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    summary="Télécharger le PDF compilé",
)
def telecharger_pdf(id_compilation: UUID, moi: Concepteur, session: SessionBD) -> Response:
    compilation = session.get(Compilation, id_compilation)
    if compilation is None or compilation.pdf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF introuvable.")
    ressource = ma_ressource(session, compilation.version.id_ressource, moi)
    return reponse_pdf(compilation, ressource)


@routeur.post(
    "/ressources/{id_ressource}/soumission",
    response_model=BrouillonDetail,
    summary="Soumettre à la relecture (dernière version compilée sans erreur)",
)
def soumettre(
    id_ressource: UUID, moi: Concepteur, session: SessionBD, courrier: Courrier
) -> BrouillonDetail:
    ressource = ma_ressource(session, id_ressource, moi)
    try:
        relecture.soumettre(session, ressource)
    except ErreurConception as erreur:
        raise http(erreur) from None
    destinataires = relecture.relecteurs_a_prevenir(session, ressource)
    session.commit()
    for relecteur in destinataires:
        courrier.envoyer(relecture.courriel_soumission(relecteur, ressource))
    return vue_detail(session, ressource)
