# Contenus pédagogiques

Un fichier `.toml` par chapitre, rangé par classe (`4e/`, `2nde/`). Chaque fichier contient un cours, des exercices corrigés et un quiz. `python scripts/charger_contenus.py` les met dans PostgreSQL et les publie au catalogue.

## Ajouter ou corriger un chapitre

1. Copiez un fichier existant, ou modifiez celui du chapitre.
2. Contrôlez les fichiers : `python scripts/charger_contenus.py --verifier`.
3. Chargez-les : `python scripts/charger_contenus.py`. La commande peut être relancée sans créer de doublon.

Une ressource est reconnue à son type, son niveau et son **titre**. Changer un titre crée donc une nouvelle ressource et laisse l'ancienne en place. Les questions d'un quiz déjà commencé par un élève ne changent plus, sauf pour ajouter ou retirer une figure : donnez un nouveau titre au quiz pour en publier une nouvelle version.

## Champs

| Champ | Valeur |
|---|---|
| `niveau` | `4E` ou `2NDE` (codes de la table `niveau`) |
| `notions` | Codes de la table `notion` : ils servent à la progression et aux exercices proposés |
| `acces` | `CONNECTE` par défaut (gratuit avec un compte), `PUBLIC` ou `ABONNE` |
| `difficulte` | De 1 à 5 |
| `raisonnement` | Facultatif, code de la table `type_raisonnement` |
| `bonnes_reponses` | Numéros des options justes, à partir de 1 |
| `valeur_attendue`, `tolerance` | Réponse numérique, entre guillemets et avec un point : `"0.01"` ; tolérance `0` par défaut |

## Écrire le texte

- Formule dans une phrase : `$x^2$`. Formule centrée, sur une seule ligne : `$$x^2$$`.
- Dans un cours : `## Titre`, `- élément de liste`, `**mot important**`.
- Mettez les textes entre apostrophes (`'…'` ou `'''…'''`) : les `\` de LaTeX s'écrivent alors normalement.
- Nombres : `4\,507` pour l'espace des milliers, `3{,}2` pour la virgule.
- Figure, seule sur sa ligne : `![description pour qui ne voit pas l'image](nom-de-la-figure)`, sans `$`, `*` ni crochets dans la description. Les figures se dessinent dans `scripts/dessiner_figures.py` (une fonction par figure, avec les coordonnées du texte) ; relancez ce script après un changement. Dans un quiz, la figure va dans `correction` si elle donne la réponse.
- Rédigez un texte original : aucun extrait de manuel.
