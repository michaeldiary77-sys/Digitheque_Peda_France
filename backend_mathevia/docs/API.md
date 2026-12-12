# API AutoPed — guide du développeur (Sprint 16, T-S16-10)

Le contrat de référence est **[`openapi.json`](openapi.json)** (OpenAPI 3). L'index des
147 opérations par thème est dans **[`API_ROUTES.md`](API_ROUTES.md)**. Ces deux fichiers
sont générés par `python -m scripts.export_openapi` ; `tests/test_contrat_api.py` échoue
s'ils ne suivent plus le code. Le détail des règles de chaque sprint est dans
`README_S1.md` à `README_S16.md`.

En développement, la documentation interactive est sur `/docs` (Swagger) et `/redoc`. En
production, elle est fermée (`DOCS_EN_PRODUCTION=non`).

## Conventions
- **Format** : JSON en UTF-8. Les factures et avoirs sont aussi servis en PDF
  (`application/pdf`).
- **Identifiants** : UUID.
- **Dates** : ISO 8601 avec fuseau (UTC).
- **Montants** : en centimes (entiers), avec un champ TTC explicite.
- **Langue** : noms des champs, valeurs d'énumération et messages en français.
- **Pagination** : `limite` (1 à 100, 20 par défaut) et `decalage`. La réponse porte
  `total`.

## Authentification
1. `POST /auth/inscription`, puis `POST /auth/connexion` avec `{"email", "mot_de_passe"}`.
2. La réponse pose le cookie de session `autoped_session` : `HttpOnly`, `SameSite=Lax`,
   `Secure` en production, valable 12 h. Aucun jeton n'est exposé au JavaScript.
3. `POST /auth/deconnexion` ferme la session.

Un compte n'est **actif** qu'une fois son profil complété, et son consentement parental
obtenu s'il a moins de 15 ans. Les routes réservées aux comptes actifs répondent 403
avant.

## Codes de réponse

| Code | Sens |
|---|---|
| 200, 201, 202, 204 | Succès (202 : demande enregistrée, traitée plus tard) |
| 401 | Non connecté, ou identifiants invalides |
| 402 | Paiement refusé (en-tête `X-Code-Refus`) |
| 403 | Connecté mais non autorisé. L'en-tête `X-Code-Acces` précise le motif quand c'est utile : `CONNEXION_REQUISE`, `ABONNEMENT_REQUIS`, `ABONNEMENT_SUSPENDU`, `CONSENTEMENT_PARENTAL_REQUIS`… `X-Code-Eligibilite` est utilisé pour la souscription |
| 404 | Introuvable, **ou appartenant à un autre compte** (on ne révèle pas son existence) |
| 409 | Conflit d'état (déjà fait, mauvais statut, paiement en cours) |
| 413 | Requête de plus de 1 024 Ko |
| 422 | Données invalides (détail pydantic, ou message métier) |
| 429 | Trop de requêtes, ou compte verrouillé : respecter `Retry-After` (secondes). `X-Limite` donne la famille |
| 503 | Service désactivé ou prestataire injoignable (`Retry-After`) : abonnements fermés, prestataire de paiement absent, compilateur LaTeX désactivé |

Corps d'erreur : `{"detail": "message lisible en français"}`, ou la liste d'erreurs de
validation pour un 422 de pydantic.

## Limites de débit
Par adresse IP et par minute :
- 10 requêtes d'écriture sur `/auth/…` (connexion, inscription, mot de passe) ;
- 20 sur les paiements et cartes ;
- 300 au total.

Après 10 échecs de connexion en 15 minutes, le compte est verrouillé 15 minutes. Les
clients doivent attendre `Retry-After` au lieu de réessayer en boucle.

## Fonctions conditionnelles
- Les abonnements (S13 à S15) ne répondent que si `ABONNEMENTS_OUVERTS=oui`.
- Les paiements ne répondent que si `PAIEMENT_PRESTATAIRE` désigne un prestataire.
- Sinon : 503.
- L'assistant IA est désactivé (ADR-11).

## Exemple : du compte à la facture

```http
POST /auth/inscription            {"email": "...", "mot_de_passe": "...", "role": "PARENT", ...}
POST /auth/connexion              → cookie autoped_session
PUT  /profil/parent               → compte ACTIF
GET  /offres                      → id_offre
POST /souscriptions               {"id_offre": "...", "cgv_acceptees": true}    → 201, EN_ATTENTE_PAIEMENT
POST /moyens-paiement             {"jeton": "<jeton du prestataire>"}          → 201
POST /souscriptions/{id}/paiement {"id_moyen_paiement": "..."}                 → 201, ACTIF, facture
GET  /factures/{id}/pdf           → application/pdf
```

Le parcours complet, de la visite à l'effacement RGPD, est exécuté par
`tests/test_systeme.py`.
