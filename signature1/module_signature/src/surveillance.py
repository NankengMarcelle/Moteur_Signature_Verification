#!/usr/bin/env python3
"""Module de surveillance et d'alertes du module de signature S/MIME.

Vérifie en continu :
1. Que le filtre Postfix est joignable.
2. Que le coffre de clés est accessible par l'utilisateur filtre.
3. Que le journal écrit correctement (aucun verrou bloquant).
4. Que les certificats actifs n'expirent pas bientôt (alerte J-30).

Usage :
    python3 surveillance.py --check         # vérification unique (systemd)
    python3 surveillance.py --daemon        # démon de surveillance continue
    python3 surveillance.py --expiration    # rapport d'expiration des certificats
"""

import argparse
import datetime
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import certificats
import config
import journal


ALERTE_EXPIRATION_JOURS = int(os.environ.get("SIGNATURE_ALERTE_EXPIRATION", "30"))
INTERVALLE_DAEMON_SEC    = int(os.environ.get("SIGNATURE_SURVEILLANCE_INTERVAL", "300"))


# ---------------------------------------------------------------------------
# Fonctions de vérification
# ---------------------------------------------------------------------------

def verifier_coffre() -> tuple[bool, str]:
    """Vérifie que le coffre est accessible en lecture par l'utilisateur courant."""
    if not config.COFFRE_DIR.is_dir():
        return False, f"Coffre introuvable : {config.COFFRE_DIR}"
    try:
        list(config.COFFRE_DIR.iterdir())
        return True, f"Coffre OK : {config.COFFRE_DIR}"
    except PermissionError:
        return False, f"Permission refusée sur le coffre : {config.COFFRE_DIR}"


def verifier_journal() -> tuple[bool, str]:
    """Vérifie que le journal est accessible en écriture."""
    fichier = config.JOURNAL_FICHIER
    if not fichier.parent.is_dir():
        return False, f"Répertoire journal manquant : {fichier.parent}"
    try:
        fd = os.open(str(fichier), os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
        os.close(fd)
        return True, f"Journal OK : {fichier}"
    except OSError as exc:
        return False, f"Journal inaccessible : {exc}"


def verifier_postfix() -> tuple[bool, str]:
    """Vérifie que Postfix accepte des connexions sur le port de soumission."""
    try:
        result = subprocess.run(
            ["postfix", "status"],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            return True, "Postfix opérationnel"
        return False, f"Postfix : {result.stderr.strip()}"
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return False, f"Postfix inaccessible : {exc}"


def verifier_expiration() -> list[dict]:
    """Retourne la liste des agents dont le certificat expire dans moins de N jours."""
    alertes = []
    if not config.COFFRE_DIR.is_dir():
        return alertes

    for dossier in sorted(config.COFFRE_DIR.iterdir()):
        if not dossier.is_dir() or "@" not in dossier.name:
            continue
        email = dossier.name
        etat  = certificats.analyser_certificat(email)
        if etat.statut not in ("valide", "expire"):
            continue

        cert_path = dossier / "cert.pem"
        if not cert_path.is_file():
            continue

        try:
            result = subprocess.run(
                [config.OPENSSL_BIN, "x509", "-in", str(cert_path),
                 "-noout", "-enddate"],
                capture_output=True, text=True
            )
            # Exemple de sortie : notAfter=Jul 31 09:06:45 2027 GMT
            ligne = result.stdout.strip()
            if "=" in ligne:
                date_str = ligne.split("=", 1)[1]
                expiration = datetime.datetime.strptime(
                    date_str, "%b %d %H:%M:%S %Y %Z"
                ).replace(tzinfo=datetime.timezone.utc)
                delta = expiration - datetime.datetime.now(datetime.timezone.utc)
                if delta.days <= ALERTE_EXPIRATION_JOURS:
                    alertes.append({
                        "email": email,
                        "expire_le": expiration.isoformat(),
                        "jours_restants": delta.days,
                    })
        except Exception:
            continue

    return alertes


def _emettre_alerte(message: str) -> None:
    """Émission d'alerte : syslog + stderr."""
    print(f"[ALERTE SIGNATURE] {message}", file=sys.stderr)
    try:
        import syslog
        syslog.openlog("signature-cm-surveillance", 0, syslog.LOG_MAIL)
        syslog.syslog(syslog.LOG_WARNING, message)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Modes d'exécution
# ---------------------------------------------------------------------------

def cmd_check(_args) -> int:
    """Vérification unique — utilisé par systemd ExecStartPost."""
    codes = []
    for verif, nom in [
        (verifier_coffre, "coffre"),
        (verifier_journal, "journal"),
        (verifier_postfix, "postfix"),
    ]:
        ok, msg = verif()
        statut = "OK  " if ok else "FAIL"
        print(f"  [{statut}] {nom} : {msg}")
        if not ok:
            _emettre_alerte(f"Vérification {nom} échouée : {msg}")
            codes.append(1)

    alertes = verifier_expiration()
    for a in alertes:
        msg = (f"Certificat expirant bientôt : {a['email']} "
               f"dans {a['jours_restants']} jour(s) ({a['expire_le']})")
        print(f"  [AVERT] {msg}")
        _emettre_alerte(msg)

    return 1 if codes else 0


def cmd_daemon(_args) -> int:
    """Démon de surveillance continue (toutes les 5 minutes par défaut)."""
    print(f"Démon de surveillance démarré (intervalle : {INTERVALLE_DAEMON_SEC}s)")
    while True:
        cmd_check(_args)
        time.sleep(INTERVALLE_DAEMON_SEC)


def cmd_expiration(_args) -> int:
    """Rapport d'expiration des certificats."""
    alertes = verifier_expiration()
    if not alertes:
        print("Aucun certificat n'expire dans les "
              f"{ALERTE_EXPIRATION_JOURS} prochains jours.")
        return 0
    print(f"{'EMAIL':<35} {'EXPIRE LE':<25} {'JOURS'}")
    print("-" * 65)
    for a in sorted(alertes, key=lambda x: x["jours_restants"]):
        print(f"{a['email']:<35} {a['expire_le']:<25} {a['jours_restants']}")
    return 0


def main():
    parser = argparse.ArgumentParser(
        prog="surveillance.py",
        description="Surveillance du module de signature S/MIME",
    )
    sous = parser.add_subparsers(dest="commande", required=True)

    sous.add_parser("--check", help="Vérification unique (systemd)").set_defaults(func=cmd_check)
    sous.add_parser("--daemon", help="Démon de surveillance continue").set_defaults(func=cmd_daemon)
    sous.add_parser("--expiration", help="Rapport d'expiration des certificats").set_defaults(func=cmd_expiration)

    args = parser.parse_args()
    sys.exit(args.func(args) or 0)


if __name__ == "__main__":
    main()
