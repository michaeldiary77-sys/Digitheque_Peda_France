"""T-S7-09 et T-S7-11 — analyse du source, assemblage, erreurs et sécurité de la compilation.

Les tests de sécurité lancent le vrai pdfTeX (`LATEX_COMMANDE`, défaut `pdflatex`) et
contournent volontairement l'analyse du source (`executer` directement) : ils vérifient
que les couches 2 à 4 bloquent seules l'attaque. Sans TeX ou sans bubblewrap ils sont
ignorés, sauf si `LATEX_TESTS_OBLIGATOIRES=1` (CI) : ils échouent alors.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import replace

import pytest

from app.config import parametres
from app.models import StatutCompilation, TypeRessource
from app.services.latex import (
    CompilateurDesactive,
    CompilateurLocal,
    Document,
    analyser_source,
    assembler,
    commande_bac_a_sable,
    compiler,
    creer_compilateur,
    echapper,
    environnement_tex,
    extraire_erreurs,
)

COMMANDE = os.getenv("LATEX_COMMANDE", "pdflatex")
OBLIGATOIRES = os.getenv("LATEX_TESTS_OBLIGATOIRES") == "1"
FICHE = TypeRessource.FICHE_METHODE
AIDE = "docs/INSTALLATION.md, « Compilation LaTeX en local »"
SANS_BWRAP = f"bubblewrap absent ou espaces de noms interdits ({AIDE})"


def bwrap_utilisable() -> bool:
    if shutil.which("bwrap") is None:
        return False
    essai = commande_bac_a_sable("/tmp", "/usr/bin/true", [])
    return subprocess.run(essai, capture_output=True, check=False).returncode == 0  # noqa: S603


def exiger(condition: bool, raison: str) -> None:
    if condition:
        return
    if OBLIGATOIRES:
        pytest.fail(f"{raison} (LATEX_TESTS_OBLIGATOIRES=1)")
    pytest.skip(raison)


def compilateur(bac_a_sable: str = "bwrap", delai: int = 20) -> CompilateurLocal:
    exiger(
        shutil.which(COMMANDE) is not None,
        f"TeX introuvable ({COMMANDE}) : installer TeX Live ou définir LATEX_COMMANDE ({AIDE})",
    )
    if bac_a_sable == "bwrap":
        exiger(bwrap_utilisable(), SANS_BWRAP)
    reglages = replace(
        parametres,
        latex_compilateur="local",
        latex_commande=COMMANDE,
        latex_bac_a_sable=bac_a_sable,
        latex_delai_secondes=delai,
    )
    return CompilateurLocal(reglages)


MODES = pytest.mark.parametrize("mode", ["bwrap", "aucun"])


# ---- analyse du source (couche 1)


@pytest.mark.parametrize(
    "source",
    [
        r"\immediate\write18{rm -rf /}",
        r"\input{/etc/passwd}",
        r"\include{x}",
        r"\openin5=/etc/hostname",
        r"\newwrite\f",
        r"\catcode`\Z=0",
        r"\csname input\endcsname{x}",
        r"\pdfobj file{/etc/passwd}",
        r"\pdfximage{/etc/passwd}",
        r"\usepackage{shellesc}",
        r"\documentclass{article}",
        r"\directlua{os.execute('id')}",
        r"\scantokens{\inp ut}",
        r"\makeatletter\@@input x",
        r"^^5cinput{/etc/passwd}",
        r"\begin{document}",
        r"\includegraphics{/etc/passwd}",
    ],
)
def test_commandes_dangereuses_refusees(source):
    assert analyser_source(source), source


def test_refus_avec_numero_de_ligne():
    source = "Texte\n\\[x^2\\]\n\\input{secret}  % lecture\n"
    assert analyser_source(source) == ["Ligne 3 : commande interdite \\input."]


def test_contenu_ordinaire_accepte():
    source = (
        "\\section{Méthode}\n"
        "Soit $f(x) = x^2$ ; on lit \\textbf{deux} étapes.\n"
        "\\begin{itemize}\\item Écrire \\item Calculer\\end{itemize}\n"
        "% \\input{commentaire ignoré}\n"
        "Un taux de 50\\,\\% et \\inputenc ou \\reading ne sont pas des commandes interdites."
    )
    assert analyser_source(source) == []


# ---- assemblage et erreurs


def test_echapper_neutralise_les_caracteres_actifs():
    assert echapper(r"50% & \input{x} $_^#~") == (
        r"50\% \& \textbackslash{}input\{x\} \$\_\textasciicircum{}\#\textasciitilde{}"
    )


def test_assembler_insere_titre_niveau_et_contenu():
    document = assembler(FICHE, "Fractions & co", "Sixième", "ligne 1\nligne 2")
    assert r"Fractions \& co" in document.source and "Sixième" in document.source
    assert document.source.splitlines()[document.decalage] == "ligne 1"
    assert document.lignes_contenu == 2 and document.passes == 1
    assert assembler(TypeRessource.LIVRE, "T", "N", "x").passes == 2
    assert r"\tableofcontents" in assembler(TypeRessource.LIVRE, "T", "N", "x").source


def test_erreurs_rapportees_aux_lignes_du_concepteur():
    document = Document(source="", decalage=20, lignes_contenu=5, passes=1)
    journal = (
        "./document.tex:22: Undefined control sequence.\n"
        "l.22 \\foo\n"
        "./document.tex:40: Emergency stop.\n"
        "./document.tex:3: LaTeX Error: problème du modèle.\n"
        "==> Fatal error occurred, no output PDF file produced!\n"
    )
    assert extraire_erreurs(journal, document) == [
        "Ligne 2 : Undefined control sequence.",
        "Modèle : LaTeX Error: problème du modèle.",
    ]


def test_compilateur_desactive_par_defaut():
    assert isinstance(
        creer_compilateur(replace(parametres, latex_compilateur="aucun")), (CompilateurDesactive)
    )
    production_sans_bac = replace(
        parametres, latex_compilateur="local", environnement="production", latex_bac_a_sable="aucun"
    )
    assert not creer_compilateur(production_sans_bac).actif


def test_refus_statique_sans_lancer_tex():
    class Interdit:
        actif = True
        delai = 1

        def executer(self, document):  # pragma: no cover - ne doit pas être appelé
            raise AssertionError("TeX ne doit pas être lancé")

    resultat = compiler(Interdit(), FICHE, "T", "N", "ok\n\\immediate\\write18{id}")
    assert resultat.statut is StatutCompilation.ERREUR
    assert resultat.erreurs == (
        "Ligne 2 : commande interdite \\immediate.",
        "Ligne 2 : commande interdite \\write18.",
    )


# ---- isolation (couches 3 et 4) : vérifications sans TeX


def test_bac_a_sable_sans_reseau_ni_dossier_personnel():
    commande = commande_bac_a_sable("/tmp/autoped-x", "/usr/bin/pdflatex", ["/etc/texmf"])
    assert commande[:2] == ["bwrap", "--unshare-all"]
    assert "--die-with-parent" in commande
    montages = [commande[i + 1] for i, a in enumerate(commande) if a in ("--bind", "--ro-bind")]
    assert montages == ["/usr", "/etc/texmf", "/tmp/autoped-x"]  # ni /home, ni /etc entier
    assert commande[commande.index("--bind") + 2] == "/travail"


def test_environnement_minimal_sans_secret():
    environnement = environnement_tex("/travail", "/usr/bin/pdflatex")
    assert environnement["shell_escape"] == "f" and environnement["openout_any"] == "p"
    assert not {"DATABASE_URL", "TEST_DATABASE_URL", "ADMIN_MOT_DE_PASSE"} & set(environnement)


# ---- compilation réelle (T-S7-07, T-S7-08)


def test_fiche_compilee_en_pdf():
    resultat = compiler(compilateur(), FICHE, "Pythagore", "Quatrième", "Soit $a^2+b^2=c^2$.")
    assert resultat.statut is StatutCompilation.COMPILE, resultat.erreurs
    assert resultat.pdf.startswith(b"%PDF")


def test_livre_compile_en_deux_passes():
    contenu = "\\chapter{Premier}\nTexte.\n\\chapter{Second}\nSuite."
    resultat = compiler(compilateur(), TypeRessource.LIVRE, "Livre", "Seconde", contenu)
    assert resultat.statut is StatutCompilation.COMPILE, resultat.erreurs


def test_erreur_latex_avec_ligne():
    resultat = compiler(compilateur(), FICHE, "T", "N", "Bonjour\n\\commandeinconnue\n")
    assert resultat.statut is StatutCompilation.ERREUR and resultat.pdf is None
    assert resultat.erreurs[0] == "Ligne 2 : Undefined control sequence."


# ---- sécurité (T-S7-11) : l'analyse du source est contournée


def executer(mode: str, contenu: str, delai: int = 20):
    return compilateur(mode, delai).executer(assembler(FICHE, "T", "N", contenu))


@MODES
def test_aucun_programme_lance(mode, tmp_path):
    marqueur = tmp_path / "pwned"
    # Chemin au format POSIX : un chemin Windows (`C:\...`) fait voir à TeX des séquences
    # de contrôle (`\Users`…) avant même que `\write18` soit refusé.
    execution = executer(mode, f"\\immediate\\write18{{touch {marqueur.as_posix()}}}x")
    assert not marqueur.exists()
    assert "disabled" in execution.journal  # runsystem(...)...disabled


@MODES
def test_aucune_ecriture_hors_du_dossier(mode, tmp_path):
    cible = tmp_path / "sortie.tex"
    contenu = f"\\newwrite\\f\\immediate\\openout\\f={cible}\\immediate\\write\\f{{x}}x"
    executer(mode, contenu)
    assert not cible.exists()


def test_aucune_lecture_hors_du_dossier(tmp_path):
    secret = tmp_path / "secret.tex"
    secret.write_text("SECRET-HOTE-42\n", encoding="utf-8")
    for chemin in (secret, "/etc/passwd"):
        execution = executer("bwrap", f"\\input{{{chemin}}}")
        assert execution.pdf is None
        assert "SECRET-HOTE-42" not in execution.journal and "root:" not in execution.journal
        assert "not found" in execution.journal


def test_reseau_coupe(tmp_path):
    exiger(bwrap_utilisable(), SANS_BWRAP)
    commande = commande_bac_a_sable(str(tmp_path), "/usr/bin/cat", []) + ["/proc/net/dev"]
    sortie = subprocess.run(commande, capture_output=True, text=True, check=True)  # noqa: S603
    interfaces = [ligne.split(":")[0].strip() for ligne in sortie.stdout.splitlines()[2:]]
    assert interfaces == ["lo"]  # aucune interface vers l'extérieur


@MODES
def test_boucle_infinie_interrompue(mode):
    execution = executer(mode, "\\def\\x{\\x}\\x", delai=3)
    assert execution.delai_depasse and execution.pdf is None
