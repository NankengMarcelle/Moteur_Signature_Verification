"""Provisionnement des certificats agents (simule le connecteur PKI ANTIC).

Cycle pour un nouvel utilisateur :
  1. génération de la paire de clés (clé privée reste dans le coffre) ;
  2. création d'une CSR (Certificate Signing Request) ;
  3. émission du certificat par l'autorité intermédiaire de démonstration ;
  4. stockage dans le coffre : cle.pem (600) + cert.pem.

En production, l'étape 3 serait remplacée par un appel à la PKI ANTIC ;
l'interface `provisionner_agent()` resterait identique.
"""

import os
import subprocess
from pathlib import Path
from typing import Optional

import config
from domaines import EmailDomaineInvalide, normaliser_email_cm


class ErreurProvisionnement(Exception):
    pass


def _executer(commande: list, message: str) -> None:
    resultat = subprocess.run(commande, capture_output=True, text=True)
    if resultat.returncode != 0:
        raise ErreurProvisionnement(
            f"{message} : {resultat.stderr.strip() or resultat.stdout.strip()}")


def provisionner_agent(email: str, nom_complet: str) -> Path:
    """Crée clé + CSR + certificat pour un nouvel agent. Retourne le dossier coffre."""
    try:
        email = normaliser_email_cm(email)
    except EmailDomaineInvalide as exc:
        raise ErreurProvisionnement(str(exc)) from exc
    if not config.CONFIG_CA.is_file():
        raise ErreurProvisionnement(
            "PKI absente — exécutez d'abord : ./pki/creer_pki_demo.sh")

    dossier = config.COFFRE_DIR / email
    if (dossier / "cert.pem").is_file():
        raise ErreurProvisionnement(f"un certificat existe déjà pour {email}")

    dossier.mkdir(parents=True, exist_ok=True)
    cle = dossier / "cle.pem"
    csr = dossier / "demande.csr"
    cert = dossier / "cert.pem"

    _executer([
        config.OPENSSL_BIN, "req", "-newkey", "rsa:2048", "-nodes",
        "-keyout", str(cle), "-out", str(csr),
        "-subj", f"/C=CM/O=Administration Demo/CN={nom_complet}/emailAddress={email}",
    ], "génération de la paire de clés / CSR")

    _executer([
        config.OPENSSL_BIN, "ca", "-batch",
        "-config", str(config.CONFIG_CA),
        "-in", str(csr), "-out", str(cert),
    ], "émission du certificat par la CA intermédiaire")

    os.chmod(dossier, 0o700)
    os.chmod(cle, 0o600)
    csr.unlink(missing_ok=True)

    try:
        import utilisateurs
        utilisateurs.upsert_utilisateur(email, nom_complet or email)
    except Exception:
        pass  # la persistance UI ne doit pas bloquer l'émission PKI

    return dossier


def generer_cle_seule(email: str, nom_complet: str) -> Path:
    """Génère UNIQUEMENT la paire de clés RSA (et CSR) dans le coffre sans émettre de certificat X.509.
    Règle de sécurité PFS : La régénération de clé est autorisée UNIQUEMENT lorsque le certificat actuel est expiré (ou absent).
    """
    try:
        email = normaliser_email_cm(email)
    except EmailDomaineInvalide as exc:
        raise ErreurProvisionnement(str(exc)) from exc

    import certificats
    etat = certificats.analyser_certificat(email)

    if etat.statut == "valide":
        raise ErreurProvisionnement(
            f"La régénération d'une nouvelle paire de clés est interdite tant que le certificat actuel est VALIDE. "
            f"La génération d'une nouvelle clé est autorisée uniquement lorsque le certificat actuel est expiré (ou absent)."
        )

    dossier = config.COFFRE_DIR / email
    dossier.mkdir(parents=True, exist_ok=True)
    cle = dossier / "cle.pem"
    csr = dossier / "demande.csr"

    # Si le certificat est expiré et qu'une clé existe déjà, on l'archive (PFS)
    if cle.is_file():
        cle_old = dossier / "cle.pem.old"
        cle.rename(cle_old)

    _executer([
        config.OPENSSL_BIN, "req", "-newkey", "rsa:2048", "-nodes",
        "-keyout", str(cle), "-out", str(csr),
        "-subj", f"/C=CM/O=Administration Demo/CN={nom_complet}/emailAddress={email}",
    ], "génération de la paire de clés RSA")

    os.chmod(dossier, 0o700)
    os.chmod(cle, 0o600)

    try:
        import utilisateurs
        utilisateurs.upsert_utilisateur(email, nom_complet or email)
    except Exception:
        pass

    return dossier


def emettre_certificat_seul(email: str, nom_complet: str) -> Path:
    """Émet le certificat X.509 S/MIME à partir d'une clé RSA / CSR existante."""
    try:
        email = normaliser_email_cm(email)
    except EmailDomaineInvalide as exc:
        raise ErreurProvisionnement(str(exc)) from exc

    if not config.CONFIG_CA.is_file():
        raise ErreurProvisionnement("PKI absente — exécutez d'abord : ./pki/creer_pki_demo.sh")

    dossier = config.COFFRE_DIR / email
    cle = dossier / "cle.pem"
    csr = dossier / "demande.csr"
    cert = dossier / "cert.pem"

    if not cle.is_file():
        raise ErreurProvisionnement(f"Aucune clé privée trouvée pour {email}. Générez d'abord la clé privée.")

    if cert.is_file():
        raise ErreurProvisionnement(f"Un certificat X.509 existe déjà pour {email}.")

    if not csr.is_file():
        _executer([
            config.OPENSSL_BIN, "req", "-new", "-key", str(cle), "-out", str(csr),
            "-subj", f"/C=CM/O=Administration Demo/CN={nom_complet}/emailAddress={email}",
        ], "génération de la CSR")

    _executer([
        config.OPENSSL_BIN, "ca", "-batch",
        "-config", str(config.CONFIG_CA),
        "-in", str(csr), "-out", str(cert),
    ], "émission du certificat par la CA")

    os.chmod(cert, 0o644)
    csr.unlink(missing_ok=True)

    try:
        import utilisateurs
        utilisateurs.upsert_utilisateur(email, nom_complet or email)
    except Exception:
        pass

    return dossier


def revoquer_agent(email: str) -> None:
    """Révoque le certificat d'un agent et régénère la CRL."""
    email = email.strip().lower()
    cert = config.COFFRE_DIR / email / "cert.pem"
    if not cert.is_file():
        raise ErreurProvisionnement(f"aucun certificat pour {email}")

    _executer([
        config.OPENSSL_BIN, "ca", "-batch",
        "-config", str(config.CONFIG_CA),
        "-revoke", str(cert),
    ], "révocation du certificat")

    _executer([
        config.OPENSSL_BIN, "ca", "-batch",
        "-config", str(config.CONFIG_CA),
        "-gencrl", "-out", str(config.CRL_PEM),
    ], "régénération de la CRL")


def emettre_certificat_expire(email: str, nom_complet: str) -> Path:
    """Émet un certificat déjà expiré (scénario de test négatif)."""
    try:
        email = normaliser_email_cm(email)
    except EmailDomaineInvalide as exc:
        raise ErreurProvisionnement(str(exc)) from exc
    dossier = config.COFFRE_DIR / email
    if dossier.exists():
        raise ErreurProvisionnement(f"supprimez d'abord le dossier {dossier}")

    dossier.mkdir(parents=True)
    cle = dossier / "cle.pem"
    csr = dossier / "demande.csr"
    cert = dossier / "cert.pem"

    _executer([
        config.OPENSSL_BIN, "req", "-newkey", "rsa:2048", "-nodes",
        "-keyout", str(cle), "-out", str(csr),
        "-subj", f"/C=CM/O=Administration Demo/CN={nom_complet}/emailAddress={email}",
    ], "génération clé / CSR")

    _executer([
        config.OPENSSL_BIN, "ca", "-batch",
        "-config", str(config.CONFIG_CA),
        "-in", str(csr), "-out", str(cert),
        "-startdate", "20240101000000Z",
        "-enddate", "20250101000000Z",
    ], "émission certificat expiré")

    os.chmod(dossier, 0o700)
    os.chmod(cle, 0o600)
    csr.unlink(missing_ok=True)
    return dossier


def renouveler_agent(email: str, nom_complet: Optional[str] = None) -> Path:
    """Régénère OBLIGATOIREMENT une nouvelle paire de clés RSA et émet un nouveau certificat (PFS)."""
    try:
        email = normaliser_email_cm(email)
    except EmailDomaineInvalide as exc:
        raise ErreurProvisionnement(str(exc)) from exc

    dossier = config.COFFRE_DIR / email
    cle_ancienne = dossier / "cle.pem.old"
    cert_ancien = dossier / "cert.pem.old"

    cle = dossier / "cle.pem"
    csr = dossier / "demande.csr"
    cert = dossier / "cert.pem"

    if not nom_complet:
        nom_complet = email.split("@")[0].replace(".", " ").title()

    dossier.mkdir(parents=True, exist_ok=True)

    # Archivage sécurisé de l'ancienne paire si elle existe
    if cle.is_file():
        cle.rename(cle_ancienne)
    if cert.is_file():
        cert.rename(cert_ancien)

    # Génération OBLIGATOIRE d'une NOUVELLE paire de clés RSA + nouvelle CSR
    _executer([
        config.OPENSSL_BIN, "req", "-newkey", "rsa:2048", "-nodes",
        "-keyout", str(cle), "-out", str(csr),
        "-subj", f"/C=CM/O=Administration Demo/CN={nom_complet}/emailAddress={email}",
    ], "régénération obligatoire de la paire de clés RSA / CSR")

    # Émission du nouveau certificat X.509 par la CA ANTIC
    _executer([
        config.OPENSSL_BIN, "ca", "-batch",
        "-config", str(config.CONFIG_CA),
        "-in", str(csr), "-out", str(cert),
    ], "émission du nouveau certificat par la CA")

    os.chmod(dossier, 0o700)
    os.chmod(cle, 0o600)
    csr.unlink(missing_ok=True)
    return dossier
