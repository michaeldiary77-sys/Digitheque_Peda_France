# Décisions et points ouverts (frontend)

Journal à tenir à jour par l'équipe. Une ligne par décision : date, décision, raison.

## Décisions
- Session par cookie HttpOnly posé par FastAPI, aucun jeton dans le stockage du navigateur (C68).
- Types d'API générés depuis l'OpenAPI de FastAPI ; types écrits à la main uniquement en attendant.
- Un dossier par fonctionnalité ; chaque fonctionnalité exporte ses routes.
- Les 8 formulaires de profil sont décrits une seule fois (`features/profil/config.ts`) ; l'affichage et la validation en sont déduits.
- Charte visuelle : couleurs du logo Mathévia (bleu `#0B3A9E`, rouge `#D7141A`), thème clair uniquement, police Plus Jakarta Sans.

## Points ouverts qui touchent le frontend
| Point | Réf. | Impact |
|---|---|---|
| Périmètre du paiement en v1 ou v2 | H17 à H25 | Zone 7 entière (flag `VITE_FLAG_ABONNEMENT`) |
| Périmètre de suivi du Tuteur | H12 | Écrans du tuteur |
| Correction du texte libre | C61 | Écran de correction des quiz |
| Remise à zéro du quota IA | H8 | Affichage du quota restant |
| Échelle de la note et statuts de signalement | H7 | Formulaire de signalement |
| Statut d'acteur du Relecteur ; relecture des quiz d'enseignants | H13 | Circuit de relecture |
| Durées provisoires (session 12 h, jeton 30 min, lien parental 7 jours, profil 30 jours) | H29 | Messages d'expiration |
| Listes de niveaux et de notions | H14, Q-22 | Formulaires de profil (listes à charger depuis l'API) |
