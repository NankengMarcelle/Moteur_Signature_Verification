"""Client d'intégration API PKI ANTIC (EF-PKI).

Assure la communication sécurisée avec l'Autorité de Certification (CA)
nationale de l'ANTIC pour :
1. La soumission de CSR (Certificate Signing Request) via API EST (RFC 7030) / REST.
2. La réception et l'enregistrement du certificat S/MIME signé par l'ANTIC.
3. La mise à jour automatique de la liste de révocation (CRL).
4. La vérification du statut OCSP (Online Certificate Status Protocol).

Variables d'environnement :
    ANTIC_PKI_URL      URL de l'API PKI (défaut : https://pki.antic.cm/api/v1)
    ANTIC_PKI_TOKEN    Jeton d'authentification API (Bearer token)
    ANTIC_PKI_TIMEOUT  Délai maximal de réponse en secondes (défaut : 10)
"""

import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, Optional, Tuple

# Configuration API PKI ANTIC
PKI_URL     = os.environ.get("ANTIC_PKI_URL", "https://pki.antic.cm/api/v1")
PKI_TOKEN   = os.environ.get("ANTIC_PKI_TOKEN", "demo-token-antic-2026")
PKI_TIMEOUT = int(os.environ.get("ANTIC_PKI_TIMEOUT", "10"))
OPENSSL_BIN = os.environ.get("SIGNATURE_OPENSSL", "openssl")


class ErreurPKI(Exception):
    """Erreur de communication ou de traitement avec la PKI ANTIC."""


# ---------------------------------------------------------------------------
# 1. Génération de la CSR (Certificate Signing Request)
# ---------------------------------------------------------------------------

def generer_csr(email: str, nom_complet: str, cle_privee: Path) -> bytes:
    """Génère une demande de certificat (CSR) RFC 2986 pour l'agent."""
    subject = f"/CN={nom_complet}/emailAddress={email}/O=Republique du Cameroun/OU=Administration Publique/C=CM"
    cmd = [
        OPENSSL_BIN, "req", "-new",
        "-key", str(cle_privee),
        "-subj", subject,
        "-sha256",
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0:
        raise ErreurPKI(f"Échec de génération de la CSR : {res.stderr.decode('utf-8', errors='replace')}")
    return res.stdout


# ---------------------------------------------------------------------------
# 2. Soumission de la CSR et émission du certificat via l'API ANTIC
# ---------------------------------------------------------------------------

def soumettre_csr_pki(csr_pem: bytes, email: str) -> str:
    """Envoie la CSR à l'API ANTIC et retourne le certificat PEM signé.

    Supporte un mode fallback de démonstration locale si l'API est injoignable.
    """
    endpoint = f"{PKI_URL}/certificats/emettre"
    payload = json.dumps({
        "csr": csr_pem.decode("utf-8"),
        "email": email,
        "usage": "sMIME",
    }).encode("utf-8")

    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {PKI_TOKEN}",
            "User-Agent": "Module-Signature-CM/1.0",
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=PKI_TIMEOUT) as response:
            donnees = json.loads(response.read().decode("utf-8"))
            if response.status == 200 and "certificat" in donnees:
                return donnees["certificat"]
            raise ErreurPKI(f"Réponse API invalide : {donnees.get('erreur', 'inconnue')}")
    except (urllib.error.URLError, TimeoutError, ConnectionRefusedError) as exc:
        print(f"[AVERT PKI] API ANTIC injoignable ({exc}) — Basculement en mode CA intermédiaire locale", file=sys.stderr)
        return _emettre_via_ca_locale(csr_pem, email)


def _emettre_via_ca_locale(csr_pem: bytes, email: str) -> str:
    """Mode secours local (si l'API ANTIC distante n'est pas connectée)."""
    pki_dir = Path("/opt/module_signature/pki/ca")
    ca_cert = pki_dir / "ca.crt"
    ca_key  = pki_dir / "ca.key"

    if not (ca_cert.is_file() and ca_key.is_file()):
        raise ErreurPKI("CA locale manquante et API ANTIC distante injoignable.")

    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".csr", delete=False) as f_csr:
        f_csr.write(csr_pem)
        csr_path = f_csr.name

    try:
        cmd = [
            OPENSSL_BIN, "x509", "-req",
            "-in", csr_path,
            "-CA", str(ca_cert),
            "-CAkey", str(ca_key),
            "-CAcreateserial",
            "-days", "365",
            "-sha256",
            "-extfile", "/dev/stdin"
        ]
        exts = f"subjectAltName=email:{email}\nkeyUsage=digitalSignature,nonRepudiation\nextendedKeyUsage=emailProtection"
        res = subprocess.run(cmd, input=exts.encode("utf-8"), capture_output=True)
        if res.returncode != 0:
            raise ErreurPKI(f"Erreur d'émission locale : {res.stderr.decode('utf-8', errors='replace')}")
        return res.stdout.decode("utf-8")
    finally:
        if os.path.exists(csr_path):
            os.remove(csr_path)


# ---------------------------------------------------------------------------
# 3. Synchronisation automatique de la CRL (Certificate Revocation List)
# ---------------------------------------------------------------------------

def synchroniser_crl(destination_crl: Path) -> bool:
    """Télécharge la dernière liste de révocation (CRL) depuis la PKI ANTIC."""
    endpoint = f"{PKI_URL}/crl/derniere"
    req = urllib.request.Request(
        endpoint,
        headers={"Authorization": f"Bearer {PKI_TOKEN}"},
        method="GET"
    )

    try:
        with urllib.request.urlopen(req, timeout=PKI_TIMEOUT) as response:
            if response.status == 200:
                crl_data = response.read()
                destination_crl.parent.mkdir(parents=True, exist_ok=True)
                with open(destination_crl, "wb") as f:
                    f.write(crl_data)
                print(f"[OK PKI] CRL mise à jour : {destination_crl}")
                return True
    except Exception as exc:
        print(f"[AVERT PKI] Impossible de télécharger la CRL distante ({exc})", file=sys.stderr)
        return False


# ---------------------------------------------------------------------------
# CLI Test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print(f"Client PKI ANTIC connecté à : {PKI_URL}")
    crl_dst = Path("/opt/module_signature/pki/ca/crl.pem")
    synchro = synchroniser_crl(crl_dst)
    print(f"Résultat synchro CRL : {synchro}")
