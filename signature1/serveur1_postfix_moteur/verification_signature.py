#!/usr/bin/env python3
"""Module de vérification des signatures S/MIME à la réception.

Ce module implémente la vérification des messages signés S/MIME sur le flux
entrant de la passerelle Postfix. Il est conçu pour être invoqué par le
filtre_reception_postfix.py sur les messages entrants.

Résultat de la vérification (4 statuts possibles) :
  - VERIFIED     : signature valide, certificat ANTIC OK, contenu intègre
  - TAMPERED     : signature présente mais contenu altéré en transit
  - UNSIGNED     : message sans signature S/MIME (courrier ordinaire)
  - UNKNOWN_CA   : signature valide mais émetteur d'une CA non reconnue

En-têtes SMTP injectés dans le message (RFC 8601) :
  Authentication-Results: mail.cm; smime=pass|fail|none
  X-SMIME-Status: VERIFIED|TAMPERED|UNSIGNED|UNKNOWN_CA
  X-SMIME-Signer: email@expediteur.cm
  X-SMIME-Cert-Subject: CN=..., O=..., emailAddress=...
  X-SMIME-Verified-At: 2026-08-05T19:00:00+01:00

Ces en-têtes permettent à Roundcube et SOGo d'afficher un badge
visuel de statut dans la liste de messages AVANT ouverture du courrier.
"""

import datetime
import email
import email.policy
import re
import subprocess
import sys
import tempfile
import os
from pathlib import Path
from email import message_from_bytes
from email.parser import BytesParser

import config
import journal

# Statuts de vérification
VERIFIED     = "VERIFIED"
TAMPERED     = "TAMPERED"
UNSIGNED     = "UNSIGNED"
UNKNOWN_CA   = "UNKNOWN_CA"

# En-têtes SMTP standardisés
HEADER_SMIME_STATUS  = "X-SMIME-Status"
HEADER_SMIME_SIGNER  = "X-SMIME-Signer"
HEADER_SMIME_SUBJECT = "X-SMIME-Cert-Subject"
HEADER_SMIME_DATE    = "X-SMIME-Verified-At"
HEADER_AUTH_RESULTS  = "Authentication-Results"

OPENSSL = config.OPENSSL_BIN
CA_CHAIN = config.CHAINE_PEM
CRL_FILE = config.CRL_PEM


class ResultatVerification:
    """Résultat complet de la vérification d'un message entrant."""

    def __init__(self, statut: str, expediteur: str = "",
                 sujet_cert: str = "", detail: str = ""):
        self.statut       = statut        # VERIFIED / TAMPERED / UNSIGNED / UNKNOWN_CA
        self.expediteur   = expediteur    # email de l'expéditeur
        self.sujet_cert   = sujet_cert    # DN du certificat
        self.detail       = detail        # description lisible
        self.horodatage   = datetime.datetime.now(datetime.timezone.utc).isoformat()

    @property
    def auth_result_value(self) -> str:
        mapping = {
            VERIFIED:   "pass",
            TAMPERED:   "fail (message altéré)",
            UNSIGNED:   "none (non signé)",
            UNKNOWN_CA: "fail (CA inconnue)",
        }
        return mapping.get(self.statut, "none")

    @property
    def badge_label(self) -> str:
        mapping = {
            VERIFIED:   "Signé & Vérifié ANTIC",
            TAMPERED:   "Signature Invalide — Message Altéré",
            UNSIGNED:   "Non signé",
            UNKNOWN_CA: "Signé — CA Non Reconnue",
        }
        return mapping.get(self.statut, "Statut inconnu")


def _est_message_signe(msg) -> bool:
    """Retourne True si le message contient une signature S/MIME."""
    ct = msg.get_content_type().lower()
    if ct == "multipart/signed":
        return True
    # Vérifier les pièces jointes smime.p7s
    if msg.is_multipart():
        for partie in msg.walk():
            nom = partie.get_filename("").lower()
            ct_partie = partie.get_content_type().lower()
            if "smime.p7s" in nom or ct_partie in (
                "application/pkcs7-signature",
                "application/x-pkcs7-signature",
            ):
                return True
    return False


def _extraire_expediteur(msg) -> str:
    """Extrait l'adresse email de l'expéditeur depuis l'en-tête From."""
    from_hdr = msg.get("From", "")
    match = re.search(r"[\w.\-+]+@[\w.\-]+", from_hdr)
    return match.group(0).lower() if match else ""


def _extraire_p7s(msg) -> bytes | None:
    """Extrait le contenu brut du fichier smime.p7s (signature PKCS#7)."""
    for partie in msg.walk():
        nom = partie.get_filename("").lower()
        ct = partie.get_content_type().lower()
        if "smime.p7s" in nom or ct in (
            "application/pkcs7-signature",
            "application/x-pkcs7-signature",
        ):
            return partie.get_payload(decode=True)
    return None


def _verifier_avec_openssl(message_brut: bytes) -> tuple[str, str, str]:
    """
    Appelle openssl cms -verify pour valider la signature S/MIME.

    Retourne (statut, sujet_cert, email_signataire) :
      - statut          : VERIFIED | TAMPERED | UNKNOWN_CA
      - sujet_cert      : Distinguished Name du certificat signataire
      - email_signataire : email extrait du certificat (SAN ou emailAddress)
    """
    import os as _os
    import tempfile as _tmp

    with _tmp.TemporaryDirectory() as tmpdir:
        fichier_msg  = _os.path.join(tmpdir, "message.eml")
        fichier_cert = _os.path.join(tmpdir, "cert_signataire.pem")

        with open(fichier_msg, "wb") as f:
            f.write(message_brut)

        # --- Tentative 1 : vérification complète (CA ANTIC + CRL)
        cmd = [
            OPENSSL, "cms", "-verify",
            "-in", fichier_msg,
            "-inform", "SMIME",
            "-CAfile", str(CA_CHAIN),
            "-out", "/dev/null",
            "-signer", fichier_cert,
        ]
        if CRL_FILE.is_file():
            # Fusionner la chaîne CA et la CRL dans un seul fichier pour openssl
            import pathlib as _pl
            crl_bundle = _os.path.join(tmpdir, "ca_crl_bundle.pem")
            with open(crl_bundle, "wb") as fb:
                fb.write(_pl.Path(str(CA_CHAIN)).read_bytes())
                fb.write(b"\n")
                fb.write(_pl.Path(str(CRL_FILE)).read_bytes())
            cmd = [
                OPENSSL, "cms", "-verify",
                "-in", fichier_msg, "-inform", "SMIME",
                "-CAfile", crl_bundle,
                "-crl_check",
                "-out", "/dev/null", "-signer", fichier_cert,
            ]

        proc = subprocess.run(cmd, capture_output=True, timeout=15)

        if proc.returncode == 0:
            sujet_cert, email_cert = _extraire_infos_cert(fichier_cert)
            return VERIFIED, sujet_cert, email_cert

        # --- Tentative 2 : vérifier sans CA (signature valide mais CA inconnue ?)
        cmd_noCA = [
            OPENSSL, "cms", "-verify",
            "-in", fichier_msg,
            "-inform", "SMIME",
            "-noverify",
            "-out", "/dev/null",
            "-signer", fichier_cert,
        ]
        proc2 = subprocess.run(cmd_noCA, capture_output=True, timeout=15)

        if proc2.returncode == 0:
            sujet_cert, email_cert = _extraire_infos_cert(fichier_cert)
            return UNKNOWN_CA, sujet_cert, email_cert

        # Signature invalide / contenu altéré
        stderr = proc.stderr.decode("utf-8", errors="replace")
        return TAMPERED, f"Erreur OpenSSL : {stderr[:200]}", ""


def _extraire_infos_cert(fichier_cert: str) -> tuple[str, str]:
    """Extrait le sujet DN et l'adresse email depuis un certificat PEM."""
    sujet_cert = ""
    email_cert = ""
    if not os.path.isfile(fichier_cert):
        return sujet_cert, email_cert

    proc_subj = subprocess.run(
        [OPENSSL, "x509", "-in", fichier_cert, "-noout", "-subject"],
        capture_output=True, text=True, timeout=10,
    )
    if proc_subj.returncode == 0:
        sujet_cert = proc_subj.stdout.strip().removeprefix("subject=").strip()
        # Extraire l'email du sujet DN (emailAddress=xxx)
        import re as _re
        m = _re.search(r"emailAddress\s*=\s*([^\s,/]+)", sujet_cert, _re.IGNORECASE)
        if m:
            email_cert = m.group(1).strip()

    # Tentative via SAN (Subject Alternative Name)
    if not email_cert:
        proc_san = subprocess.run(
            [OPENSSL, "x509", "-in", fichier_cert, "-noout", "-ext", "subjectAltName"],
            capture_output=True, text=True, timeout=10,
        )
        if proc_san.returncode == 0:
            m = _re.search(r"email:([^\s,]+)", proc_san.stdout, _re.IGNORECASE)
            if m:
                email_cert = m.group(1).strip()

    return sujet_cert, email_cert


def verifier_message(message_brut: bytes) -> ResultatVerification:
    """
    Point d'entrée principal de la vérification.

    Analyse le message entrant et retourne un ResultatVerification
    contenant le statut et les métadonnées pour l'injection des en-têtes.
    """
    try:
        msg = BytesParser(policy=email.policy.compat32).parsebytes(message_brut)
    except Exception as exc:
        return ResultatVerification(UNSIGNED, detail=f"Parsing MIME impossible : {exc}")

    expediteur = _extraire_expediteur(msg)

    # Détection de la présence d'une signature S/MIME
    if not _est_message_signe(msg):
        return ResultatVerification(
            UNSIGNED,
            expediteur=expediteur,
            detail="Aucune signature S/MIME détectée dans ce message.",
        )

    # Vérification cryptographique
    try:
        statut, sujet_cert, email_cert = _verifier_avec_openssl(message_brut)
        # Si l'expéditeur n'est pas dans les en-têtes RFC 5322, on le prend du certificat
        if not expediteur and email_cert:
            expediteur = email_cert
    except subprocess.TimeoutExpired:
        return ResultatVerification(
            TAMPERED, expediteur=expediteur,
            detail="Délai de vérification dépassé — OpenSSL timeout.",
        )
    except Exception as exc:
        return ResultatVerification(
            UNSIGNED, expediteur=expediteur,
            detail=f"Erreur inattendue lors de la vérification : {exc}",
        )

    return ResultatVerification(
        statut=statut,
        expediteur=expediteur,
        sujet_cert=sujet_cert,
        detail=f"Vérification S/MIME effectuée : {statut}",
    )


def injecter_entetes(message_brut: bytes, resultat: ResultatVerification) -> bytes:
    """
    Injecte les en-têtes de statut S/MIME dans le message.

    Les en-têtes injectés permettent à Roundcube et SOGo d'afficher
    un badge visuel dans la boîte de réception AVANT ouverture du mail.
    """
    try:
        msg = BytesParser(policy=email.policy.compat32).parsebytes(message_brut)
    except Exception:
        return message_brut

    # Nettoyage des anciens en-têtes de vérification si présents
    for hdr in [HEADER_SMIME_STATUS, HEADER_SMIME_SIGNER,
                HEADER_SMIME_SUBJECT, HEADER_SMIME_DATE, HEADER_AUTH_RESULTS]:
        if hdr in msg:
            del msg[hdr]

    # Injection des nouveaux en-têtes
    domaine_local = config.INTERFACE_HOTE if hasattr(config, "INTERFACE_HOTE") else "mail.cm"
    msg[HEADER_AUTH_RESULTS] = f"mail.cm; smime={resultat.auth_result_value}"
    msg[HEADER_SMIME_STATUS]  = resultat.statut
    msg[HEADER_SMIME_DATE]    = resultat.horodatage

    if resultat.expediteur:
        msg[HEADER_SMIME_SIGNER] = resultat.expediteur
    if resultat.sujet_cert:
        msg[HEADER_SMIME_SUBJECT] = resultat.sujet_cert

    return msg.as_bytes()


def traiter_message_entrant(message_brut: bytes) -> bytes:
    """
    Fonction principale : vérifie et annote le message entrant.

    Appelée par le filtre Postfix de réception. Retourne le message
    avec les en-têtes X-SMIME-* injectés.
    """
    resultat = verifier_message(message_brut)

    # Journalisation dans le journal d'audit cryptographique
    statut_journal = {
        VERIFIED:   journal.VERIFIE,
        TAMPERED:   journal.ALTERE,
        UNSIGNED:   journal.NON_SIGNE,
        UNKNOWN_CA: journal.CA_INCONNUE,
    }.get(resultat.statut, journal.ERREUR)

    journal.consigner(
        statut=statut_journal,
        expediteur=resultat.expediteur or "(inconnu)",
        message_id="(entrant)",
        detail=f"[VERIFICATION] {resultat.statut} — {resultat.badge_label}",
    )

    return injecter_entetes(message_brut, resultat)


if __name__ == "__main__":
    # Mode ligne de commande : vérification d'un fichier .eml
    if len(sys.argv) >= 2:
        chemin = Path(sys.argv[1])
        if not chemin.is_file():
            print(f"Erreur : fichier introuvable : {chemin}", file=sys.stderr)
            sys.exit(1)
        brut = chemin.read_bytes()
        res  = verifier_message(brut)
        print(f"Statut      : {res.statut}")
        print(f"Badge       : {res.badge_label}")
        print(f"Expéditeur  : {res.expediteur}")
        print(f"Certificat  : {res.sujet_cert}")
        print(f"Horodatage  : {res.horodatage}")
        sys.exit(0 if res.statut == VERIFIED else 1)
    else:
        # Lecture depuis stdin (invoqué par Postfix)
        brut = sys.stdin.buffer.read()
        sys.stdout.buffer.write(traiter_message_entrant(brut))
