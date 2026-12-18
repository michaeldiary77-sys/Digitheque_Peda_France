# ADR-32 — Battles de mathématiques

- **Statut** : Accepté (18/12/2026), à la demande du porteur du projet.
- **Source** : « École Virtuelle » v0.1 : BT-01 à BT-05 ; ADR-18, ADR-26.

## Décision
- Trois formats : **duel** (élèves d'un même niveau, adversaire tiré au sort ou camarade invité par
  un code), **Battle de classe** et **deux équipes**, lancées par l'enseignant sur un quiz.
- Chacun joue **quand il veut** avant la date limite (24 h pour un duel, 1 à 14 jours en classe), sur
  les mêmes questions. Pas de connexion simultanée : le jeu reste possible avec un réseau lent.
- **Justesse d'abord** : 100 points par bonne réponse, 50 de bonus au plus pour la rapidité. Une
  erreur ne rapporte rien. Le temps (60 s par question, 3 s de marge) est mesuré par le serveur.
- Seules les questions à choix et à réponse numérique sont posées : elles se corrigent sans IA. La
  **rigueur de la rédaction** n'est donc pas notée ; elle attend l'IA ou un relecteur.
- Équipes comparées par la **moyenne** de leurs joueurs : le nombre de joueurs n'avantage pas.
- Classement du mois, par niveau, sur les seuls duels contre un adversaire tiré au sort : deux
  camarades ne peuvent pas se donner des points.
- **Élèves protégés** : participation volontaire, pseudonyme tiré au hasard, dix duels par jour au
  plus, aucun message entre joueurs. Les autres ne voient jamais le nom ; l'enseignant de la classe
  le voit, si les données de l'élève sont partagées.
- **Pas d'aide pendant le jeu** : l'assistant répond 409 tant qu'une partie commencée n'est pas finie
  (15 minutes au plus). Les corrections n'apparaissent qu'à la fin de la Battle, les scores des
  autres qu'après avoir fini.
- Les points ne comptent ni dans la progression scolaire ni dans les notes.

## Conséquences
- Un duel demande cinq questions publiées au niveau de l'élève, sans abonnement.
- Quitter les Battles efface le pseudonyme, les participations et les points. Une Battle est effacée
  un an après sa date limite (`scripts/purge.py`), qui termine aussi celles dont la date est passée.
- Rien n'empêche un élève d'utiliser une autre aide hors du site : une Battle n'est pas une évaluation.
- À confirmer par le porteur du projet : le barème, la durée et la règle du classement.
