"""Compilation LaTeX isolée (Sprint 7, T-S7-07, T-S7-08, ADR-16).

Défense en profondeur, chaque couche suffisant à bloquer l'attaque visée :

1. **Analyse du source** (`analyser_source`) : le concepteur n'écrit que le corps du
   document ; les commandes qui lisent ou écrivent des fichiers, lancent un programme ou
   permettent de les reconstruire (`\\write18`, `\\input`, `\\catcode`, `\\csname`, `^^`…)
   sont refusées avant toute exécution, avec le numéro de ligne.
2. **TeX bridé** : `-no-shell-escape` (aucun programme lancé) et `openout_any=p` (aucune
   écriture hors du dossier de travail), mode non interactif, arrêt à la première erreur.
   Attention : pdfTeX lit un chemin absolu (`\\input{/etc/passwd}`) malgré `openin_any=p` ;
   la lecture hors du dossier n'est bloquée que par les couches 1 et 3.
3. **Bac à sable bubblewrap** : aucun réseau, système en lecture seule, seuls TeX et le
   dossier temporaire de la compilation sont visibles (pas de `/etc`, `/home`, `/var`),
   processus tués avec le parent. `LATEX_BAC_A_SABLE=aucun` (poste de développement sans
   bubblewrap) ne garde que les couches 1, 2 et 4 : il est refusé en production.
4. **Limites** : délai (20 s), mémoire (1 Go), taille des fichiers écrits, aucun cœur.

Le compilateur est désactivé par défaut (`LATEX_COMPILATEUR=aucun`) : la route répond 503.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from app.config import Parametres, parametres
from app.models import StatutCompilation, TypeRessource
from app.models.document import PDF_MAX_OCTETS

# `resource` n'existe que sur POSIX : sous Windows, le poste de développement peut tout de
# même compiler avec TeX Live/MiKTeX, mais sans les limites de ressources du système.
if sys.platform != "win32":
    import resource
else:  # pragma: no cover - dépend du système d'exploitation
    resource = None  # type: ignore[assignment]

journal_app = logging.getLogger(__name__)

DOSSIER_MODELES = Path(__file__).resolve().parents[1] / "latex"
MODELES = {
    TypeRessource.LIVRE: "livre.tex",
    TypeRessource.FICHE_METHODE: "fiche_methode.tex",
}
DOSSIER_SANDBOX = "/travail"
NOM_DOCUMENT = "document"
JOURNAL_MAX = 20_000
ERREURS_MAX = 20
TAILLE_FICHIER_MAX = 50 * 1024 * 1024

# ---- 1. analyse du source

COMMANDES_INTERDITES = (
    # exécution de programmes et écriture de fichiers
    "write18", "immediate", "openout", "newwrite", "ShellEscape", "directlua", "latelua",
    "luaexec", "special", "primitive",
    # lecture de fichiers
    "openin", "newread", "read", "readline", "input", "include", "includeonly", "endinput",
    "InputIfFileExists", "IfFileExists", "includegraphics", "lstinputlisting",
    "verbatiminput", "filedump", "filesize", "filemoddate",
    # préambule : réservé au modèle
    "documentclass", "documentstyle", "usepackage", "RequirePackage", "LoadClass",
    # reconstruction d'une commande interdite
    "catcode", "csname", "scantokens", "makeatletter", "ExplSyntaxOn",
)  # fmt: skip
# Toutes les primitives pdfTeX (`\\pdfobj file`, `\\pdfximage`, `\\pdffiledump`…) : certaines
# lisent un fichier et l'incluent dans le PDF ; aucune n'est utile au corps d'un document.
PREFIXE_INTERDIT = r"pdf[A-Za-z]*"
MOTIF_INTERDIT = re.compile(
    r"\\(" + "|".join((*COMMANDES_INTERDITES, PREFIXE_INTERDIT)) + r")(?![A-Za-z@])"
)
MOTIF_ENVIRONNEMENT = re.compile(r"\\(begin|end)\s*\{\s*document\s*\}")
MOTIF_COMMENTAIRE = re.compile(r"(?<!\\)%.*$")


def analyser_source(contenu: str) -> list[str]:
    """Erreurs de sécurité du corps du document, avec leur numéro de ligne (1 = 1re ligne)."""
    erreurs = []
    for numero, ligne in enumerate(contenu.splitlines(), start=1):
        if "^^" in ligne:  # notation ^^5c = « \\ » : contournerait l'analyse
            erreurs.append(f"Ligne {numero} : la notation « ^^ » est interdite.")
        code = MOTIF_COMMENTAIRE.sub("", ligne)
        for trouve in MOTIF_INTERDIT.finditer(code):
            erreurs.append(f"Ligne {numero} : commande interdite \\{trouve.group(1)}.")
        if MOTIF_ENVIRONNEMENT.search(code):
            erreurs.append(
                f"Ligne {numero} : \\begin{{document}} et \\end{{document}} sont fournis "
                "par le modèle."
            )
    return erreurs


# ---- 2. assemblage avec le modèle


def echapper(texte: str) -> str:
    """Texte brut (titre, niveau) inséré dans le modèle : aucun caractère actif."""
    remplacements = {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "$": r"\$",
        "&": r"\&",
        "#": r"\#",
        "_": r"\_",
        "%": r"\%",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(remplacements.get(c, c) for c in texte)


@dataclass(frozen=True)
class Document:
    source: str
    decalage: int  # lignes du modèle avant le contenu du concepteur
    lignes_contenu: int
    passes: int


def assembler(type_ressource: TypeRessource, titre: str, niveau: str, contenu: str) -> Document:
    modele = (DOSSIER_MODELES / MODELES[type_ressource]).read_text(encoding="utf-8")
    avant, apres = modele.split("@@CONTENU@@")
    avant = avant.replace("@@TITRE@@", echapper(titre)).replace("@@NIVEAU@@", echapper(niveau))
    return Document(
        source=avant + contenu + "\n" + apres,
        decalage=avant.count("\n"),
        lignes_contenu=contenu.count("\n") + 1,
        passes=2 if type_ressource is TypeRessource.LIVRE else 1,  # table des matières
    )


# ---- 3. exécution


@dataclass
class Execution:
    pdf: bytes | None
    journal: str
    delai_depasse: bool = False
    erreurs_systeme: list[str] = field(default_factory=list)


def racine_tex(commande: str) -> Path | None:
    """Dossier d'installation de TeX Live (…/texlive/2026), à rendre lisible dans le bac."""
    chemin = shutil.which(commande)
    if chemin is None:
        return None
    reel = Path(chemin).resolve()  # …/texlive/2026/bin/x86_64-linux/pdftex
    return reel.parents[2] if reel.parent.parent.name == "bin" else None


def lectures_autorisees(commande: str) -> list[str]:
    """Chemins montés en lecture seule, en plus de /usr (configuration TeX de Debian)."""
    chemins = ["/etc/texmf", "/var/lib/texmf"]
    racine = racine_tex(commande)
    if racine is not None:
        chemins.append(str(racine))
    return [c for c in chemins if Path(c).exists() and not c.startswith("/usr/")]


def commande_bac_a_sable(dossier: str, executable: str, lectures: list[str]) -> list[str]:
    commande = [
        "bwrap",
        "--unshare-all",  # réseau, processus, utilisateurs, IPC, nom d'hôte
        "--die-with-parent",
        "--new-session",
        "--ro-bind", "/usr", "/usr",
        "--symlink", "usr/bin", "/bin",
        "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib64", "/lib64",
        "--symlink", "usr/sbin", "/sbin",
        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",
    ]  # fmt: skip
    for chemin in lectures:
        commande += ["--ro-bind", chemin, chemin]
    commande += ["--bind", dossier, DOSSIER_SANDBOX, "--chdir", DOSSIER_SANDBOX, executable]
    return commande


def environnement_tex(dossier: str, executable: str) -> dict[str, str]:
    """Environnement minimal : rien du serveur (mots de passe, URL de base) n'est transmis."""
    return {
        "PATH": f"{Path(executable).parent}:/usr/bin:/bin",
        "HOME": dossier,
        "TEXMFVAR": f"{dossier}/.texmf-var",
        "TEXMFCONFIG": f"{dossier}/.texmf-config",
        "openin_any": "p",
        "openout_any": "p",
        "shell_escape": "f",
        "LANG": "C.UTF-8",
    }


def limiter(memoire_octets: int, delai: int):
    def appliquer() -> None:
        if resource is not None:
            resource.setrlimit(resource.RLIMIT_AS, (memoire_octets, memoire_octets))
            resource.setrlimit(resource.RLIMIT_FSIZE, (TAILLE_FICHIER_MAX, TAILLE_FICHIER_MAX))
            resource.setrlimit(resource.RLIMIT_CPU, (delai + 5, delai + 5))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    return appliquer


class CompilateurDesactive:
    actif = False


class CompilateurLocal:
    """TeX Live du serveur, lancé dans bubblewrap (ou sans bac à sable hors production)."""

    actif = True

    def __init__(self, reglages: Parametres = parametres) -> None:
        self.commande = reglages.latex_commande
        self.bac_a_sable = reglages.latex_bac_a_sable != "aucun"
        self.delai = reglages.latex_delai_secondes
        self.memoire = reglages.latex_memoire_mo * 1024 * 1024

    def executer(self, document: Document) -> Execution:
        executable = shutil.which(self.commande)
        if executable is None:
            return Execution(None, "", erreurs_systeme=["TeX Live est introuvable sur le serveur."])
        executable = str(Path(executable).resolve().parent / Path(self.commande).name)
        if self.bac_a_sable and shutil.which("bwrap") is None:
            return Execution(None, "", erreurs_systeme=["Le bac à sable bubblewrap est absent."])
        with tempfile.TemporaryDirectory(prefix="autoped-latex-") as dossier:
            Path(dossier, f"{NOM_DOCUMENT}.tex").write_text(document.source, encoding="utf-8")
            interieur = DOSSIER_SANDBOX if self.bac_a_sable else dossier
            arguments = [
                "-no-shell-escape",
                "-interaction=nonstopmode",
                "-halt-on-error",
                "-file-line-error",
                f"{NOM_DOCUMENT}.tex",
            ]
            if self.bac_a_sable:
                lancement = (
                    commande_bac_a_sable(dossier, executable, lectures_autorisees(self.commande))
                    + arguments
                )
            else:
                lancement = [executable, *arguments]
            debut = time.monotonic()
            for _ in range(document.passes):
                restant = self.delai - (time.monotonic() - debut)
                termine = restant > 0 and self._lancer(
                    lancement, environnement_tex(interieur, executable), dossier, restant
                )
                if not termine:
                    return Execution(None, self._journal(dossier, interieur), delai_depasse=True)
            pdf_chemin = Path(dossier, f"{NOM_DOCUMENT}.pdf")
            pdf = pdf_chemin.read_bytes() if pdf_chemin.exists() else None
            return Execution(pdf, self._journal(dossier, interieur))

    def _lancer(
        self, lancement: list[str], environnement: dict[str, str], dossier: str, delai: float
    ) -> bool:
        """Vrai si le processus s'est terminé dans le délai (avec ou sans erreur TeX)."""
        # `preexec_fn` et le groupe de processus ne sont disponibles que sous POSIX ; sous
        # Windows on se contente de tuer le processus (pas de limite mémoire/CPU système).
        posix = resource is not None
        processus = subprocess.Popen(  # noqa: S603 : arguments fixes, aucun shell
            lancement,
            cwd=dossier,
            env=environnement,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=posix,
            preexec_fn=limiter(self.memoire, self.delai) if posix else None,  # noqa: PLW1509
        )
        try:
            processus.wait(timeout=delai)
            return True
        except subprocess.TimeoutExpired:
            if posix:
                os.killpg(processus.pid, signal.SIGKILL)
            else:
                processus.kill()
            processus.wait()
            return False

    @staticmethod
    def _journal(dossier: str, interieur: str) -> str:
        chemin = Path(dossier, f"{NOM_DOCUMENT}.log")
        if not chemin.exists():
            return ""
        texte = chemin.read_text(encoding="utf-8", errors="replace")
        texte = texte.replace(dossier, ".").replace(interieur, ".")
        return texte[-JOURNAL_MAX:]


def creer_compilateur(reglages: Parametres = parametres):
    if reglages.latex_compilateur != "local":
        return CompilateurDesactive()
    if reglages.environnement == "production" and reglages.latex_bac_a_sable == "aucun":
        journal_app.warning("Compilation LaTeX sans bac à sable refusée en production.")
        return CompilateurDesactive()
    return CompilateurLocal(reglages)


# ---- 4. résultat


BRUIT_TEX = ("==> Fatal error occurred", "Emergency stop")
MOTIF_ERREUR_LIGNE = re.compile(rf"^\./{NOM_DOCUMENT}\.tex:(\d+): (.*)$")
MOTIF_ERREUR_FICHIER = re.compile(r"^\S+:\d+: (.*)$")


def extraire_erreurs(journal: str, document: Document) -> list[str]:
    """Erreurs de TeX rapportées aux lignes du contenu du concepteur."""
    erreurs: list[str] = []
    for ligne in journal.splitlines():
        if any(bruit in ligne for bruit in BRUIT_TEX):
            continue
        trouve = MOTIF_ERREUR_LIGNE.match(ligne)
        autre_fichier = MOTIF_ERREUR_FICHIER.match(ligne)
        if autre_fichier and not trouve:
            erreurs.append(f"Modèle : {autre_fichier.group(1).strip()}")
        elif trouve:
            numero = int(trouve.group(1)) - document.decalage
            message = trouve.group(2).strip()
            if 1 <= numero <= document.lignes_contenu:
                erreurs.append(f"Ligne {numero} : {message}")
            else:
                erreurs.append(f"Modèle : {message}")
        elif ligne.startswith("! ") and not erreurs:
            erreurs.append(ligne[2:].strip())
        if len(erreurs) >= ERREURS_MAX:
            break
    return list(dict.fromkeys(erreurs))


@dataclass(frozen=True)
class Resultat:
    statut: StatutCompilation
    duree_ms: int
    pdf: bytes | None = None
    erreurs: tuple[str, ...] = ()
    journal: str | None = None


def compiler(
    compilateur: CompilateurLocal,
    type_ressource: TypeRessource,
    titre: str,
    niveau: str,
    contenu: str,
) -> Resultat:
    debut = time.monotonic()

    def duree() -> int:
        return int((time.monotonic() - debut) * 1000)

    refus = analyser_source(contenu)
    if refus:
        return Resultat(StatutCompilation.ERREUR, duree(), erreurs=tuple(refus))

    document = assembler(type_ressource, titre, niveau, contenu)
    execution = compilateur.executer(document)
    if execution.erreurs_systeme:
        return Resultat(StatutCompilation.ERREUR, duree(), erreurs=tuple(execution.erreurs_systeme))
    if execution.delai_depasse:
        message = (
            f"Délai de compilation dépassé ({compilateur.delai} s) : le document contient "
            "peut-être une boucle sans fin."
        )
        return Resultat(
            StatutCompilation.ERREUR, duree(), erreurs=(message,), journal=execution.journal
        )
    if execution.pdf is not None and len(execution.pdf) <= PDF_MAX_OCTETS:
        return Resultat(
            StatutCompilation.COMPILE, duree(), pdf=execution.pdf, journal=execution.journal
        )
    erreurs = extraire_erreurs(execution.journal, document)
    if execution.pdf is not None:
        erreurs = ["Le PDF produit dépasse la taille autorisée (20 Mo)."]
    return Resultat(
        StatutCompilation.ERREUR,
        duree(),
        erreurs=tuple(erreurs or ["La compilation a échoué sans message exploitable."]),
        journal=execution.journal,
    )
