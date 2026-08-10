"""Charge les variables d'environnement depuis un fichier « env »."""

import os
from pathlib import Path


def charger_fichier_env(*chemins: Path) -> None:
    """Charge les variables (sans écraser celles déjà définies dans l'environnement)."""
    for chemin in chemins:
        if not chemin.is_file():
            continue
        for ligne in chemin.read_text(encoding="utf-8").splitlines():
            ligne = ligne.strip()
            if not ligne or ligne.startswith("#"):
                continue
            if "=" not in ligne:
                continue
            cle, valeur = ligne.split("=", 1)
            os.environ.setdefault(cle.strip(), valeur.strip())
