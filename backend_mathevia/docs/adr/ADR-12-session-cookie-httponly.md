# ADR-12 — Session par cookie HttpOnly et jeton opaque

- **Statut** : Proposé (11/12/2026), à valider par l'équipe
- **Source** : plan de sprints S3 ; DS_04, DS_06 ; C2, C3, C68, C70, C72 ; Q-10 ; ADR-05

## Contexte
Le Sprint 3 ouvre la connexion. Il faut choisir comment le navigateur prouve l'identité de
l'utilisateur à chaque requête, sans exposer de secret au JavaScript (C68) et en pouvant
fermer une session à tout moment (déconnexion, réinitialisation du mot de passe, suspension).

## Décision
- À la connexion, le serveur crée un **jeton opaque** de 256 bits (`secrets.token_urlsafe(32)`).
- Le jeton est posé dans le cookie `autoped_session` : `HttpOnly`, `SameSite=Lax`, `Path=/`,
  `Secure` en production, durée 12 h (Q-10, `SESSION_DUREE_HEURES`).
- La base ne stocke que l'**empreinte SHA-256** du jeton (`session.jeton_hash`, ADR-05).
  Le jeton n'apparaît jamais dans le corps des réponses ni dans les journaux.
- Chaque requête protégée relit la session en base : non fermée, non expirée, compte non
  suspendu. Sinon **401** (non connecté) ou **403** (compte suspendu ou rôle non autorisé).
- Déconnexion : `date_fermeture` est renseignée et le cookie supprimé.
- Mot de passe oublié : lien à usage unique valable 30 min, empreinte SHA-256 en base,
  5 demandes par heure au plus, une nouvelle demande invalide les précédentes ; la
  réinitialisation ferme **toutes** les sessions du compte (C72) et envoie une notification.
- Réponses identiques quand le compte existe ou non (connexion et mot de passe oublié) ;
  une adresse inconnue coûte le même calcul Argon2id qu'un compte réel.

## Alternatives écartées
- **JWT dans le stockage du navigateur** : lisible par JavaScript (risque XSS) et impossible
  à révoquer avant expiration sans liste de révocation.
- **JWT en cookie** : révocation toujours difficile ; aucun gain, puisque la base est déjà
  interrogée à chaque requête pour vérifier le statut du compte.

## Conséquences
- Le frontend doit envoyer les requêtes avec `credentials: "include"` et ne plus lire de
  jeton. En production, frontend et API doivent partager le même site (ou CORS avec
  `allow_credentials`), à régler au déploiement.
- `SameSite=Lax` protège les formulaires POST inter-sites ; un jeton anti-CSRF sera ajouté si
  l'API est servie sur un autre site que le frontend.
- L'envoi réel des e-mails n'est pas branché : en développement le message s'affiche dans la
  console, en production un avertissement est journalisé (prestataire à choisir).
