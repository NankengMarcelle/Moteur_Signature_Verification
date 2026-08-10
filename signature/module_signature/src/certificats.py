"""État des certificats S/MIME des agents (vue admin + contrôles avant signature).

Statuts possibles :
    absent    — pas de dossier ou pas de cert.pem dans le coffre
    valide    — présent, dans sa période de validité, non révoqué
    expire    — notAfter dépassé
    revoque   — présent dans la CRL de la PKI de démonstration
"""

import datetime
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import config


@dataclass
class EtatCertificat:
    email: str
    statut: str  # absent | valide | expire | revoque
    sujet: str = ""
    serie: str = ""
    valide_de: str = ""
    valide_jusqua: str = ""
    detail: str = ""


def _openssl_x509(cert: Path, option: str) -> str:
    resultat = subprocess.run(
        [config.OPENSSL_BIN, "x509", "-in", str(cert), "-noout", option],
        capture_output=True, text=True,
    )
    return resultat.stdout.strip() if resultat.returncode == 0 else ""


def _est_revoque(cert: Path) -> bool:
    if not config.CRL_PEM.is_file():
        return False
    resultat = subprocess.run(
        [
            config.OPENSSL_BIN, "verify",
            "-crl_check", "-CRLfile", str(config.CRL_PEM),
            "-CAfile", str(config.CHAINE_PEM),
            str(cert),
        ],
        capture_output=True, text=True,
    )
    return "revoked" in (resultat.stderr + resultat.stdout).lower()


def _est_expire(cert: Path) -> bool:
    fin = _openssl_x509(cert, "-enddate")  # notAfter=...
    if not fin.startswith("notAfter="):
        return False
    try:
        date_fin = datetime.datetime.strptime(
            fin.replace("notAfter=", "").strip(),
            "%b %d %H:%M:%S %Y %Z",
        )
        return date_fin < datetime.datetime.utcnow()
    except ValueError:
        return False


def analyser_certificat(email: str) -> EtatCertificat:
    """Retourne l'état du certificat d'un agent."""
    dossier = config.COFFRE_DIR / email.strip().lower()
    cert = dossier / "cert.pem"
    if not cert.is_file():
        return EtatCertificat(email=email, statut="absent",
                              detail="aucun certificat dans le coffre")

    sujet = _openssl_x509(cert, "-subject").replace("subject=", "")
    serie = _openssl_x509(cert, "-serial").replace("serial=", "")
    debut = _openssl_x509(cert, "-startdate").replace("notBefore=", "")
    fin = _openssl_x509(cert, "-enddate").replace("notAfter=", "")

    if _est_revoque(cert):
        return EtatCertificat(email=email, statut="revoque", sujet=sujet,
                              serie=serie, valide_de=debut, valide_jusqua=fin,
                              detail="certificat révoqué (CRL)")
    if _est_expire(cert):
        return EtatCertificat(email=email, statut="expire", sujet=sujet,
                              serie=serie, valide_de=debut, valide_jusqua=fin,
                              detail="certificat expiré")
    return EtatCertificat(email=email, statut="valide", sujet=sujet,
                          serie=serie, valide_de=debut, valide_jusqua=fin)


def lister_agents() -> List[EtatCertificat]:
    """Liste tous les agents présents dans le coffre avec leur état."""
    if not config.COFFRE_DIR.is_dir():
        return []
    agents = []
    for dossier in sorted(config.COFFRE_DIR.iterdir()):
        if dossier.is_dir():
            agents.append(analyser_certificat(dossier.name))
    return agents
