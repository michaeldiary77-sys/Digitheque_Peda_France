"""Crée le jalon « Sprint 1 », les étiquettes, les tickets (stories et tâches) et le tableau GitHub Projects.

À lancer APRÈS la création du dépôt (B2), depuis le dossier du dépôt cloné :
    gh auth login
    gh auth refresh -s project
    python creer_tableau_github.py sprint1_backlog_taches.csv
Option : python creer_tableau_github.py fichier.csv --simuler   (affiche sans rien créer)
Non testé sur GitHub : lisez la sortie et corrigez si une commande échoue.
"""

import csv
import json
import subprocess
import sys

fichier = sys.argv[1]
SIMULER = "--simuler" in sys.argv


def gh(*args, check=True):
    print("gh", *args[:4], "...")
    if SIMULER:
        return ""
    r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode != 0:
        sys.exit(f"Erreur gh : {r.stderr.strip()}")
    return r.stdout.strip()


for nom, couleur in [
    ("story", "0E8A16"),
    ("tâche", "1D76DB"),
    ("Must", "B60205"),
    ("Should", "FBCA04"),
    ("Could", "C2E0C6"),
    ("Sprint 1", "5319E7"),
]:
    gh("label", "create", nom, "--color", couleur, "--force")
gh(
    "api",
    "repos/{owner}/{repo}/milestones",
    "-f",
    "title=Sprint 1",
    "-f",
    "description=Socle de données de la zone 1 (24/11 au 03/12/2026)",
    check=False,
)
sortie = gh("project", "create", "--owner", "@me", "--title", "Sprint 1", "--format", "json")
numero = json.loads(sortie)["number"] if sortie else "0"
print("Tableau n°", numero)

with open(fichier, newline="", encoding="utf-8-sig") as f:
    for ligne in csv.DictReader(f, delimiter=";"):
        titre = f"{ligne['ID']} : {ligne['Titre']}"
        corps = "\n".join(f"**{k}** : {v}" for k, v in ligne.items() if v and k != "Titre")
        etiquettes = ["Sprint 1", "story" if ligne["Type"] == "Story" else "tâche"]
        if ligne["MoSCoW"]:
            etiquettes.append(ligne["MoSCoW"])
        args = ["issue", "create", "--title", titre, "--body", corps, "--milestone", "Sprint 1"]
        for e in etiquettes:
            args += ["--label", e]
        url = gh(*args)
        gh("project", "item-add", str(numero), "--owner", "@me", "--url", url)
print(
    "Terminé. Dans le tableau (interface web), renommez les colonnes du champ Status :"
    " À faire, En cours, En revue, Terminé."
)
