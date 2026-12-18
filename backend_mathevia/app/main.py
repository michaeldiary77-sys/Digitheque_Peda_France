"""Point d'entrée de l'API AutoPed.

C'est ce fichier que Uvicorn lance : ``uvicorn app.main:app --reload``.
La documentation interactive est disponible sur ``/docs``.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from threading import Thread
from time import monotonic

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.config import parametres
from app.routers import (
    abonnements,
    administration,
    assistant,
    auth,
    battles,
    conception,
    conception_quiz,
    consentements,
    contenus,
    droits,
    enseignant,
    equipe,
    famille,
    gestion,
    groupes,
    invitations,
    paiements,
    parcours,
    profil,
    progression,
    quiz,
    rapport,
    relecture,
    ressources,
    sante,
    suivi,
    tuteur,
)
from app.securite import EntetesSecurite, LimitationRequetes
from app.services.courriel import CourrielEchec

DOCS_FERMEES = parametres.environnement == "production" and not parametres.docs_en_production

journal = logging.getLogger("uvicorn.error")  # visible dans les journaux du serveur


def charger_contenus() -> None:
    """Charge les chapitres de `contenus/` (ADR-30). Un échec est journalisé, sans arrêter l'API."""
    try:
        from scripts.charger_contenus import charger_base

        debut = monotonic()
        bilan = charger_base(parametres.url_base_donnees)
        journal.info("Contenus : %s (%d s)", bilan, monotonic() - debut)
    except Exception:
        journal.exception("Contenus non chargés")


@asynccontextmanager
async def demarrage(_app: FastAPI) -> AsyncIterator[None]:
    """En production, charge les contenus quel que soit le réglage de l'hébergeur, en arrière-plan :
    des centaines de ressources à comparer retiendraient l'API plusieurs minutes. Le chargement
    tient dans une transaction : d'ici là, les élèves voient les contenus précédents."""
    if parametres.environnement == "production":
        Thread(target=charger_contenus, name="contenus", daemon=True).start()
    yield


app = FastAPI(
    lifespan=demarrage,
    title=f"{parametres.nom_application} API",
    description=(
        "API de la plateforme pédagogique AutoPed. "
        "Sprint 2 : inscription (`/auth/inscription`) et profils par rôle (`/profil`). "
        "Sprint 3 : connexion par cookie de session HttpOnly (`/auth/connexion`), "
        "déconnexion et mot de passe oublié ; routes protégées (401/403, ADR-12). "
        "Sprint 4 : consentement RGPD à l'inscription, historique et retrait "
        "(`/consentements`), accord parental par lien e-mail pour les moins de 15 ans (ADR-13). "
        "Sprint 5 : droits RGPD (`/droits-rgpd`), administration des comptes et journal "
        "d'audit non modifiable (`/admin`, ADR-14). "
        "Sprint 6 : référentiel pédagogique (`/referentiel`) et catalogue des ressources "
        "avec recherche plein texte (`/ressources`, ADR-15). "
        "Sprint 7 : espace concepteur, brouillons LaTeX versionnés, alignement au "
        "référentiel et compilation isolée en PDF (`/conception`, ADR-16). "
        "Sprint 8 : soumission, relecture (`/relecture`), droits d'auteur et publication "
        "(`/admin/ressources`), cycle C31 de la ressource (ADR-17). "
        "Sprint 9 : quiz (QCM, numérique avec tolérance, texte libre), conception "
        "(`/conception/quiz`), passation question par question et score (`/quiz`, ADR-18). "
        "Sprint 10 : modes entraînement et évaluation, reprise d'une tentative, correction "
        "détaillée après la fin et auto-évaluation du texte libre (`/quiz`, ADR-19). "
        "Sprint 11 : groupes de l'enseignant, affectations avec échéance facultative et suivi "
        "de classe (`/groupes`), progression par notion (`/progression`, `/affectations`, "
        "ADR-20). "
        "Sprint 12 : parcours ordonnés (`/parcours`), liens parent-enfant vérifiés et "
        "progression d'un enfant (`/parent`, `/liens`), tuteur : suivi minimal et "
        "orientations (`/tuteur`, `/orientations`, ADR-21). "
        "Sprint 13 (conditionnel) : offres aux prix TTC et CGV versionnées (`/offres`, "
        "`/cgv`), souscription EN_ATTENTE_PAIEMENT (`/souscriptions`), administration "
        "auditée (`/admin/offres`, `/admin/cgv`, ADR-22). "
        "Sprint 14 (conditionnel) : paiement par jeton du prestataire (`/moyens-paiement`, "
        "`/souscriptions/{id}/paiement`), sans double débit, délai de grâce, factures PDF "
        "(`/factures`) et renouvellement (`/admin/echeances`, ADR-23). "
        "Sprint 15 (conditionnel) : résiliation, changement d'offre, rétractation, places "
        "par apprenant ou par groupe (`/etablissement`), remboursements, avoirs, litiges, "
        "tableau de bord (`/admin/tableau-de-bord`) et accès « abonnés » (ADR-24). "
        "Sprint 16 : durcissement (limitation des requêtes, en-têtes de sécurité, verrou de "
        "connexion), sauvegarde et recette (ADR-25). "
        "Assistant IA : routes prêtes, désactivé par défaut (ADR-11). "
        "Inscription : adresse e-mail prouvée au préalable par un code à 6 chiffres "
        "(`/auth/verification-email`). "
        "Espace enseignant : invitations dans une classe (`/groupes/{id}/invitations`, "
        "`/invitations`), cours, exercices et quiz pour ses classes (`/enseignant/contenus`), "
        "copies rendues et corrigées (`/affectations/{id}/copie`, `/enseignant/copies`) ; "
        "l'enseignant est aussi le tuteur de ses élèves (`/tuteur`)."
    ),
    version="0.1.0",
    # Sprint 16 (ADR-25) : documentation interactive fermée en production par défaut.
    docs_url=None if DOCS_FERMEES else "/docs",
    redoc_url=None if DOCS_FERMEES else "/redoc",
    openapi_url=None if DOCS_FERMEES else "/openapi.json",
)
# Le dernier ajouté s'exécute en premier : la limitation passe avant les routes, et les
# en-têtes de sécurité habillent toutes les réponses, 429 et 413 compris.
app.add_middleware(LimitationRequetes)
app.add_middleware(EntetesSecurite)


@app.exception_handler(CourrielEchec)
def courriel_en_echec(requete: Request, erreur: CourrielEchec) -> JSONResponse:
    """Prestataire d'e-mails indisponible : 503 explicite plutôt qu'une erreur 500."""
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "L'e-mail n'a pas pu être envoyé. Réessayez dans quelques minutes."},
    )


app.include_router(sante.routeur)
app.include_router(auth.routeur)
app.include_router(profil.routeur)
app.include_router(consentements.routeur)
app.include_router(droits.routeur)
app.include_router(administration.routeur)
app.include_router(ressources.routeur)
app.include_router(conception.routeur)
app.include_router(relecture.routeur)
app.include_router(conception_quiz.routeur)
app.include_router(quiz.routeur)
app.include_router(groupes.routeur)
app.include_router(invitations.routeur)
app.include_router(enseignant.routeur)
app.include_router(progression.routeur)
app.include_router(suivi.routeur)
app.include_router(parcours.routeur)
app.include_router(famille.routeur_parent)
app.include_router(famille.routeur_liens)
app.include_router(tuteur.routeur_tuteur)
app.include_router(tuteur.routeur_orientations)
app.include_router(abonnements.routeur)
app.include_router(abonnements.routeur_admin)
app.include_router(paiements.routeur)
app.include_router(paiements.routeur_admin)
app.include_router(gestion.routeur)
app.include_router(gestion.routeur_etablissement)
app.include_router(equipe.routeur)
app.include_router(rapport.routeur)
app.include_router(battles.routeur)
app.include_router(battles.routeur_classe)
app.include_router(equipe.routeur_enseignant)
app.include_router(gestion.routeur_admin)
app.include_router(contenus.routeur)
app.include_router(assistant.routeur)


@app.get("/", include_in_schema=False)
def accueil() -> dict[str, str]:
    """Petit message d'accueil ; la documentation reste sur /docs."""
    return {"message": f"{parametres.nom_application} API — voir /docs"}
