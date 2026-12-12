# ADR-16 — Documents LaTeX versionnés et compilation isolée

- **Statut** : Proposé (12/12/2026). Il tient lieu de compte rendu provisoire de l'atelier
  T-S7-01 (TeX Live ou MiKTeX, isolation, modèles), qui reste à tenir avec l'équipe.
- **Source** : backlog S7 (T-S7-01 à T-S7-14) ; ADR-01, ADR-04, ADR-07, ADR-08, ADR-15.

## Contexte
Le concepteur rédige des livres et des fiches méthode en LaTeX. Chaque enregistrement doit
être conservé, la ressource alignée sur le référentiel du Sprint 6, et le source compilé en
PDF sur le serveur. Compiler du LaTeX fourni par un utilisateur est dangereux : TeX peut
lancer des programmes (`\write18`), lire des fichiers (`\input{/etc/passwd}`), en écrire, ou
boucler sans fin.

## Décision
**Distribution TeX** : TeX Live, et non MiKTeX. TeX Live est empaqueté par Debian et
Ubuntu (serveur, CI), fonctionne sans réseau et sans installation de paquets à la volée.
MiKTeX télécharge les paquets manquants pendant la compilation, ce qui est incompatible avec
une compilation sans réseau. Les modèles n'utilisent que des paquets de
`texlive-latex-base`, `texlive-latex-recommended` et `texlive-lang-french` (pas de
`tcolorbox`, absent de l'installation minimale).

**Modèles** (`app/latex/`) : `livre.tex` (classe `book`, table des matières, deux passes)
et `fiche_methode.tex` (classe `article`). Le concepteur n'écrit que le **corps** : le
préambule, `\begin{document}` et `\end{document}` viennent du modèle. Le titre et le niveau
sont échappés avant insertion.

**Défense en profondeur** (`app/services/latex.py`) : chaque couche suffit à bloquer
l'attaque visée.

1. **Analyse du source** avant toute exécution : refus, avec le numéro de ligne, des
   commandes qui lisent ou écrivent des fichiers, lancent un programme ou permettent de les
   reconstruire (`\write18`, `\input`, `\openout`, `\catcode`, `\csname`, `\scantokens`,
   `^^`, toutes les primitives `\pdf…` dont `\pdfobj file`, `\usepackage`…).
2. **TeX bridé** : `-no-shell-escape`, `openout_any=p`, `-interaction=nonstopmode`,
   `-halt-on-error`, environnement minimal (aucune variable du serveur n'est transmise).
   Vérifié : pdfTeX **lit** un chemin absolu malgré `openin_any=p` ; la lecture n'est donc
   bloquée que par les couches 1 et 3.
3. **Bac à sable bubblewrap** : `--unshare-all` (aucun réseau : seule l'interface `lo`
   existe), `/usr` et la configuration TeX en lecture seule, ni `/etc`, ni `/home`, ni
   `/var` ; seul le dossier temporaire de la compilation est accessible en écriture ;
   processus tués avec le parent.
4. **Limites** : délai total (20 s, le groupe de processus est tué), mémoire (1 Go),
   taille des fichiers écrits (50 Mo), aucun fichier core ; source de 200 Ko au plus, PDF de
   20 Mo au plus.

`LATEX_BAC_A_SABLE=aucun` (poste sans bubblewrap) ne garde que les couches 1, 2 et 4 : il
est **refusé en production**. Le compilateur est désactivé par défaut
(`LATEX_COMPILATEUR=aucun`, la route répond 503).

**Données** (migration `0009`)
- `version_document` : une ligne par enregistrement, numérotée 1, 2, … par ressource
  (`uq_version_document_ressource_numero`) ; aucune version n'est modifiée. La numérotation
  verrouille la ligne de la ressource (`SELECT … FOR UPDATE`).
- `compilation` : statut `COMPILE` (PDF obligatoire) ou `ERREUR` (au moins une erreur),
  durée, erreurs, extrait du journal. Le PDF est stocké en `BYTEA` : un stockage objet
  pourra le remplacer sans changer l'API.
- `ressource.id_auteur` : le concepteur propriétaire du brouillon (NULL pour le catalogue
  de départ, SET NULL si le compte disparaît).
- **Alignement** : il réutilise `ressource.id_niveau` et `ressource_notion` (S6). Le
  backlog prévoyait une table `alignement_referentiel` ; elle dupliquerait ces liens et le
  catalogue devrait choisir lequel croire. Écart assumé, à confirmer à l'atelier.

**Règles**
- Le rôle CONCEPTEUR est attribué par un administrateur ; le compte devient actif après
  `PUT /profil/concepteur`, qui exige l'engagement sur les droits d'auteur.
- Un concepteur ne voit que ses ressources (403 sinon). Une nouvelle version ou un nouvel
  alignement ne sont acceptés qu'en `BROUILLON` ou `REFUSE` (409 sinon).
- L'alignement exige exactement 1 niveau et au moins 1 notion existante (422 sinon).
- La compilation est synchrone. L'API renvoie les erreurs utiles, jamais le journal brut
  de TeX (il peut contenir des chemins du serveur) ; le journal est gardé en base pour le
  support.

## Alternatives écartées
- **MiKTeX** : installation de paquets à la volée, donc réseau pendant la compilation.
- **Conteneur Docker par compilation** : isolation plus forte, mais il faut le démon Docker
  sur le serveur d'API (droits proches de root) et environ 1 s de plus par compilation.
  À reconsidérer si la compilation passe dans un service séparé.
- **Se fier à `openin_any=p`** : insuffisant, vérifié (lecture de `/etc/passwd`).
- **File d'attente asynchrone** : inutile tant que la compilation tient en quelques
  secondes ; à prévoir si la charge augmente.

## Conséquences
- Le serveur doit installer TeX Live et bubblewrap, avec les espaces de noms utilisateur
  autorisés (sur Ubuntu 24.04 : `kernel.apparmor_restrict_unprivileged_userns=0` ou un
  profil AppArmor pour `bwrap`). La CI le fait.
- Les tests de sécurité (`tests/test_latex.py`) lancent le vrai pdfTeX ; ils sont ignorés
  sans TeX ou sans bubblewrap, sauf avec `LATEX_TESTS_OBLIGATOIRES=1` (CI).
- Quiz et exercices ne passent pas par LaTeX au Sprint 7 (422).
