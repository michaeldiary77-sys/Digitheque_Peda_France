# ADR-28 — Copies manuscrites en photo

- **Statut** : Accepté (17/12/2026), à la demande du porteur du projet.
- **Source** : « École Virtuelle » v0.1 : EV-03, EN-05 (réception), IA-07 (original), NF-04,
  NF-05, NF-08 ; ADR-26. Migration `0020_copies_photo`.

## Contexte
Un élève rédige ses mathématiques à la main. Il ne pouvait rendre qu'un texte tapé.

## Décision
- L'élève photographie sa feuille ou choisit une image : 8 pages au plus, texte facultatif.
- Le navigateur réduit l'image et la convertit en JPEG ; chaque page part seule, sous la limite
  de 1 024 Ko par requête. Le serveur contrôle le format et retire les métadonnées (position
  GPS, modèle d'appareil), même si l'envoi ne vient pas du site.
- Les photos sont dans PostgreSQL (`page_copie`) : mêmes droits, sauvegardes et effacement que
  le reste, sans service supplémentaire.
- Avant la remise, seul l'élève voit ses photos. Ensuite, l'enseignant de la classe les voit
  tant que l'élève est membre et partage ses données (C23). Le parent voit la note et le
  commentaire, pas la copie.
- Après la remise, ajouter ou retirer une page met à jour la date de remise : un changement
  après l'échéance est signalé en retard. Une copie corrigée ne change plus.
- Aucune IA : la photo n'est envoyée à aucun service extérieur. La transcription et la
  pré-correction (IA-01 à IA-08) demandent le choix d'un fournisseur et une analyse d'impact.

## Conséquences
- La base grossit d'environ 0,3 Mo par page. Au-delà de quelques dizaines de Go, déplacer les
  images vers un stockage de fichiers européen.
- Les PDF ne sont pas acceptés.
