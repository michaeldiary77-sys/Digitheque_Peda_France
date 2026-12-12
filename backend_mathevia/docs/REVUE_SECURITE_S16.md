# Revue de sécurité — Sprint 16 (T-S16-05)

Revue du backend au 12/12/2026, branche `sprint16/durcissement-recette`. Grille : OWASP API
Security Top 10 (2023), complétée des points propres au projet.

Gravités :
- **Critique** : exploitable à distance sans compte, ou fuite de données ;
- **Élevée** : exploitable avec un compte ou en masse ;
- **Moyenne** : défense en profondeur ;
- **Faible** : hygiène.

## Points corrigés pendant le sprint

| # | Constat | Gravité | Correction | Test |
|---|---|---|---|---|
| 1 | Aucune limite de débit : devinette de mots de passe en masse, essais de cartes, inscriptions automatisées | Critique | Limitation par IP et par famille (10, 20, 300 requêtes par minute), 429 et `Retry-After` | `test_securite.py::test_trop_de_tentatives_de_connexion`, `test_fenetre_glissante` |
| 2 | Devinette répartie sur plusieurs IP contre un même compte | Élevée | Verrou de 15 minutes après 10 échecs, même avec le bon mot de passe | `test_verrou_du_compte_apres_echecs_repetes` |
| 3 | Le verrou distinguait les adresses inscrites des autres (énumération) | Élevée | Verrou identique pour une adresse inconnue (compteur en mémoire sur l'empreinte, rien en base) | `test_verrou_identique_pour_une_adresse_inconnue` |
| 4 | Pas d'en-têtes de sécurité (type MIME deviné, affichage en cadre, référent, cache des données personnelles) | Moyenne | `nosniff`, `DENY`, `no-referrer`, CSP `default-src 'none'`, `no-store`, HSTS en production, y compris sur les réponses 429 et 413 | `test_entetes_de_securite`, `test_trop_de_tentatives_de_connexion` |
| 5 | Corps de requête de taille illimitée | Moyenne | 413 au-delà de 1 024 Ko annoncés | `test_requete_trop_volumineuse` |
| 6 | `/docs` et `/openapi.json` ouverts en production : cartographie de l'API offerte | Faible | Fermés en production sauf `DOCS_EN_PRODUCTION=oui` ; contrat publié dans le dépôt | `test_contrat_api.py` |
| 7 | Sessions et jetons expirés conservés sans limite | Faible | `scripts/purge.py` quotidien | `test_purge.py` |

## Points vérifiés sans écart

| Thème | Constat |
|---|---|
| Authentification (API2) | Argon2id (ADR-06). Cookie de session `HttpOnly` et `SameSite=Lax`, `Secure` en production (ADR-12). Jetons stockés en empreinte SHA-256 (ADR-05). La réinitialisation ne révèle pas si l'adresse existe |
| Autorisation par objet (API1) | Chaque route lit l'objet à travers une requête « visible par » (abonnements, factures, avoirs, groupes, tentatives). Un objet d'un autre compte renvoie 404, pas 403 |
| Autorisation par fonction (API5) | Dépendances de rôle (`AdminOffres`, administrateur d'établissement, concepteur, relecteur) ; les tests de chaque sprint vérifient le refus |
| Affectation de masse (API3) | Schémas pydantic d'entrée séparés des modèles, champs explicites |
| Injection SQL | SQLAlchemy paramétré partout ; aucune requête SQL concaténée |
| Injection LaTeX | Compilation isolée par bubblewrap, sans réseau, avec délai et commandes dangereuses refusées (ADR-16), testée en CI |
| Paiement | Aucun numéro de carte ne transite par l'API (jeton du prestataire). Pas de double débit (index uniques partiels, levée du doute). Simulateur refusé en production (ADR-23) |
| Intégrité comptable | Factures, avoirs et audit protégés par déclencheurs ; déclencheurs conservés à la restauration (`test_sauvegarde.py`) |
| Secrets | `.env` ignoré par Git ; aucun secret dans le code ni dans les journaux. Le mot de passe de base passe par `PGPASSWORD` dans les sauvegardes |
| Journalisation (API10) | Connexions, échecs, verrous, droits RGPD, paiements et remboursements dans le journal d'audit immuable |

## Risques restants (acceptés ou à traiter avant la production)

| # | Risque | Gravité | Décision |
|---|---|---|---|
| R1 | Compteurs de limitation en mémoire, par processus : avec N processus, la limite vaut N fois la valeur configurée, et un redémarrage la remet à zéro | Moyenne | Doubler par `limit_req` sur nginx en production (`INSTALLATION.md`). Le verrou de compte, lui, est en base pour les comptes existants |
| R2 | Corps envoyés en `Transfer-Encoding: chunked` : la taille n'est pas contrôlée par l'API | Moyenne | `client_max_body_size 1m` sur le proxy |
| R3 | CSRF : pas de jeton dédié | Faible | Couvert par `SameSite=Lax` et des routes d'écriture en JSON (requête « simple » impossible). À revoir si un domaine tiers doit appeler l'API |
| R4 | Verrou de compte détournable (blocage d'un tiers pendant 15 minutes) | Faible | Accepté ; la réinitialisation du mot de passe reste possible |
| R5 | `X-Forwarded-For` mal configuré : avec `PROXY_DE_CONFIANCE=oui` sans proxy, un client choisit son adresse | Moyenne | `PROXY_DE_CONFIANCE=oui` seulement derrière le proxy, qui doit écraser l'en-tête |
| R6 | Dépendances : pas d'analyse automatique des vulnérabilités | Moyenne | Ajouter `pip-audit` à la CI au prochain sprint |
| R7 | Sauvegardes non chiffrées | Élevée en production | Chiffrer (`age` ou `gpg`) avant le transfert hors site ; hébergeur à choisir (T-S16-01) |

Aucun point critique ne reste ouvert.
