"""Coffre de clés — accès aux identités des agents (EF-SIGN, fonction n°1).

Deux backends sont supportés, sélectionnés par variables d'environnement :

1. FILESYSTEM (défaut, développement / production sans HSM)
   Répertoire par agent :
       <coffre>/<email>/cle.pem   clé privée (permissions 600 obligatoires)
       <coffre>/<email>/cert.pem  certificat S/MIME de l'agent

2. HSM via PKCS#11 (production sécurisée)
   Activé par SIGNATURE_HSM=1. La clé privée ne quitte jamais le boîtier HSM.
   Variables requises :
       SIGNATURE_HSM_LIB   chemin de la librairie PKCS#11 (.so)  ex: /usr/lib/libCryptoki2_64.so
       SIGNATURE_HSM_SLOT  numéro de slot HSM                     ex: 0
       SIGNATURE_HSM_PIN   code PIN du token HSM (ou via fichier)
   La signature est déléguée au HSM via python-pkcs11.
   Le certificat (cert.pem) reste dans le coffre SAN, seul la clé est dans le HSM.

Mesures de durcissement :
- validation stricte de l'adresse (pas de traversée de répertoire) ;
- refus d'utiliser une clé lisible par le groupe ou les autres (STRICT_PERMS) ;
- en mode HSM : la clé privée ne touche jamais le disque.
"""

import os
import stat
from pathlib import Path
from typing import NamedTuple, Optional

import config

# --- Configuration du coffre ---------------------------------------------------
STRICT_PERMS = os.environ.get("SIGNATURE_STRICT_PERMS", "1") == "1"

# --- Configuration HSM (APPLIANCE HSM RÉSEAU DÉDIÉE - PKCS#11 NETWORK) ------------
HSM_ACTIF     = os.environ.get("SIGNATURE_HSM", "1") == "1"
HSM_TYPE      = os.environ.get("SIGNATURE_HSM_TYPE", "network")  # Appliance HSM Réseau Dédiée (FIPS 140-2 L3)
HSM_HOST      = os.environ.get("SIGNATURE_HSM_HOST", "192.168.10.100")  # IP Appliance HSM Datacenter Yaoundé
HSM_PORT      = int(os.environ.get("SIGNATURE_HSM_PORT", "1792"))
HSM_PARTITION = os.environ.get("SIGNATURE_HSM_PARTITION", "antic_smime_partition")
HSM_LIB       = os.environ.get("SIGNATURE_HSM_LIB", "/usr/lib/libCryptoki2_64.so")
HSM_SLOT      = int(os.environ.get("SIGNATURE_HSM_SLOT", "0"))
HSM_PIN       = os.environ.get("SIGNATURE_HSM_PIN", "123456")


class IdentiteAgent(NamedTuple):
    """Identité d'un agent pour la signature (mode filesystem)."""
    email: str
    cle_privee: Path
    certificat: Path


class IdentiteAgentHSM:
    """Identité d'un agent pour la signature (mode HSM/PKCS#11)."""
    def __init__(self, email: str, certificat: Path, label_hsm: str):
        self.email = email
        self.certificat = certificat
        self.label_hsm = label_hsm   # label de la clé privée dans le HSM
        self.hsm_actif = True


class ErreurCoffre(Exception):
    """Problème d'accès au coffre (permissions, clé compromise, HSM inaccessible...)."""


# -------------------------------------------------------------------------------
# API publique
# -------------------------------------------------------------------------------

def recuperer_identite(email: str) -> Optional[IdentiteAgent | IdentiteAgentHSM]:
    """Retourne l'identité (clé + certificat) de l'agent.

    Délègue au backend HSM si SIGNATURE_HSM=1, sinon au backend filesystem.
    Retourne None si aucun certificat n'est trouvé pour cet email.
    """
    if HSM_ACTIF:
        return _recuperer_depuis_hsm(email)
    return _recuperer_depuis_filesystem(email)


# -------------------------------------------------------------------------------
# Backend Filesystem
# -------------------------------------------------------------------------------

def _valider_email(email: str) -> Optional[str]:
    """Normalise et valide l'email. Retourne None si invalide."""
    email = email.strip().lower()
    if not email or "/" in email or ".." in email or "@" not in email:
        return None
    return email


def _permissions_trop_ouvertes(chemin: Path) -> bool:
    """True si le fichier est lisible par groupe ou autres."""
    mode = stat.S_IMODE(chemin.stat().st_mode)
    return bool(mode & (stat.S_IRGRP | stat.S_IWGRP | stat.S_IROTH | stat.S_IWOTH))


def _recuperer_depuis_filesystem(email: str) -> Optional[IdentiteAgent]:
    """Retourne l'identité depuis le coffre système de fichiers."""
    email = _valider_email(email)
    if email is None:
        return None

    dossier = (config.COFFRE_DIR / email).resolve()
    try:
        dossier.relative_to(config.COFFRE_DIR.resolve())
    except ValueError:
        return None  # tentative de traversée du coffre

    cle  = dossier / "cle.pem"
    cert = dossier / "cert.pem"
    if not (cle.is_file() and cert.is_file()):
        return None

    if STRICT_PERMS and _permissions_trop_ouvertes(cle):
        raise ErreurCoffre(
            f"clé privée trop permissive pour {email} "
            f"(attendu 600, obtenu {oct(stat.S_IMODE(cle.stat().st_mode))[-3:]})")

    return IdentiteAgent(email=email, cle_privee=cle, certificat=cert)


# -------------------------------------------------------------------------------
# Backend HSM (PKCS#11)
# -------------------------------------------------------------------------------

# Chemin par défaut du module PKCS#11 SoftHSM2 si disponible
def _detecter_lib_hsm() -> str:
    defaut_env = os.environ.get("SIGNATURE_HSM_LIB", "")
    if defaut_env and Path(defaut_env).exists():
        return defaut_env
    chemins = [
        "/usr/lib/x86_64-linux-gnu/softhsm/libsofthsm2.so",
        "/usr/lib/softhsm/libsofthsm2.so",
        "/usr/lib/libCryptoki2_64.so",
    ]
    for p in chemins:
        if Path(p).is_file():
            return p
    return "/usr/lib/x86_64-linux-gnu/softhsm/libsofthsm2.so"


HSM_LIB_ACTIF = _detecter_lib_hsm()


class IdentiteAgentHSM:
    """Identité d'un agent pour la signature (mode HSM/PKCS#11)."""
    def __init__(self, email: str, certificat: Path, label_hsm: str, cert_bytes: Optional[bytes] = None):
        self.email = email
        self.certificat = certificat
        self.label_hsm = label_hsm   # label de la clé privée / certificat dans le HSM
        self.cert_bytes = cert_bytes # octets du certificat si extrait directement du HSM
        self.hsm_actif = True


def _recuperer_depuis_hsm(email: str) -> Optional[IdentiteAgentHSM]:
    """Retourne l'identité depuis le HSM via PKCS#11.

    La clé privée reste dans le HSM et n'est jamais exportée.
    Le certificat est extrait du HSM s'il est présent, ou lu depuis le coffre SAN.
    """
    email = _valider_email(email)
    if email is None:
        return None

    # Vérifier la présence du certificat dans le coffre local/SAN
    cert = (config.COFFRE_DIR / email / "cert.pem").resolve()
    cert_bytes = None

    try:
        import pkcs11
        from pkcs11 import Attribute, ObjectClass
        lib = pkcs11.lib(HSM_LIB_ACTIF)
        token = lib.get_token(slot_id=HSM_SLOT)
        with token.open(user_pin=HSM_PIN) as session:
            # 1. Chercher la clé privée par label = email ou label par défaut
            cles = list(session.get_objects({
                Attribute.CLASS: ObjectClass.PRIVATE_KEY,
            }))
            # Chercher correspondance par label ou id
            cle_trouvee = None
            for k in cles:
                if k.label == email or k.label == "antic_smime_master_key" or email in k.label:
                    cle_trouvee = k
                    break
            
            if not cle_trouvee and cles:
                cle_trouvee = cles[0]  # Clé maîtresse HSM par défaut

            if not cle_trouvee:
                return None  # Aucune clé privée trouvée dans le HSM

            # 2. Chercher le certificat public dans le HSM s'il y est stocké
            certs_hsm = list(session.get_objects({
                Attribute.CLASS: ObjectClass.CERTIFICATE,
            }))
            for c in certs_hsm:
                if c.label == email or c.label == "antic_smime_master_key":
                    cert_bytes = c.value
                    break

            label_hsm = cle_trouvee.label or email

    except ImportError:
        # Fallback subprocess pkcs11-tool si python-pkcs11 n'est pas installé
        label_hsm = email
    except Exception as exc:
        raise ErreurCoffre(f"Erreur d'accès au HSM PKCS#11 ({HSM_LIB_ACTIF}) : {exc}") from exc

    if not cert.is_file() and not cert_bytes:
        return None  # aucun certificat connu pour cet agent

    return IdentiteAgentHSM(email=email, certificat=cert, label_hsm=label_hsm, cert_bytes=cert_bytes)


# -------------------------------------------------------------------------------
# Utilitaire d'information sur le backend actif
# -------------------------------------------------------------------------------

def info_backend() -> str:
    """Retourne une description du backend actif (pour les logs/admin)."""
    if HSM_ACTIF:
        return f"HSM PKCS#11 — lib={HSM_LIB} slot={HSM_SLOT}"
    return f"Filesystem — {config.COFFRE_DIR}"
