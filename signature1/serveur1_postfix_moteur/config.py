"""Configuration du module de signature — local et production.

Tous les chemins et comportements peuvent être surchargés par variables
d'environnement (fichier `/etc/signature-cm/env` chargé par le script
d'installation, ou variables Postfix dans master.cf).

Variables d'environnement :

    SIGNATURE_COFFRE      Répertoire du coffre de clés (défaut : module/coffre)
    SIGNATURE_CHAINE      Chaîne de certification PEM (intermédiaires + racine)
    SIGNATURE_JOURNAL     Fichier journal JSON chaîné
    SIGNATURE_OPENSSL     Binaire openssl (défaut : openssl)
    SIGNATURE_SYSLOG      « 1 » pour relayer chaque entrée vers syslog (SIEM)
    SIGNATURE_ECHEC       « fail-open » (défaut) ou « fail-closed »
"""

import os
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent.parent

# --- Chemins opérationnels ---------------------------------------------------

COFFRE_DIR = Path(os.environ.get("SIGNATURE_COFFRE", MODULE_DIR / "coffre"))
CHAINE_PEM = Path(os.environ.get("SIGNATURE_CHAINE", MODULE_DIR / "pki" / "ca" / "chaine.pem"))
CRL_PEM = Path(os.environ.get("SIGNATURE_CRL", MODULE_DIR / "pki" / "ca" / "crl.pem"))
JOURNAL_FICHIER = Path(os.environ.get("SIGNATURE_JOURNAL", MODULE_DIR / "journal" / "signature.log"))
UTILISATEURS_DB = Path(
    os.environ.get("SIGNATURE_UTILISATEURS_DB", MODULE_DIR / "data" / "utilisateurs.db")
)

# --- Configuration PKI Nationale ANTIC (INFRASTRUCTURE DISTANTE DÉPORTÉE) -------
# En production, la PKI racine et intermédiaire résident sur une infrastructure
# physiquement et logiquement séparée (Zone PKI / HSM National).
PKI_MODE        = os.environ.get("SIGNATURE_PKI_MODE", "externe").strip().lower()  # "externe" en prod, "local" en lab
PKI_URL_CHAINE  = os.environ.get("PKI_URL_CHAINE", "https://pki.antic.cm/pub/chaine.pem")
PKI_URL_CRL     = os.environ.get("PKI_URL_CRL", "https://pki.antic.cm/pub/crl.pem")
PKI_API_CSR     = os.environ.get("PKI_API_CSR", "https://pki.antic.cm/api/v1/enrolment/issue")

# --- Base de Données Utilisateurs (Production SQL / LDAP / SQLite) -----------
DB_DRIVER = os.environ.get("SIGNATURE_DB_DRIVER", "sqlite").strip().lower()
DB_HOST = os.environ.get("SIGNATURE_DB_HOST", "127.0.0.1")
DB_PORT = int(os.environ.get("SIGNATURE_DB_PORT", "5432"))
DB_NAME = os.environ.get("SIGNATURE_DB_NAME", "signature_cm")
DB_USER = os.environ.get("SIGNATURE_DB_USER", "postgres")
DB_PASS = os.environ.get("SIGNATURE_DB_PASS", "")


OPENSSL_BIN = os.environ.get("SIGNATURE_OPENSSL", "openssl")
EMPREINTE = "sha256"

# --- Comportement en production ----------------------------------------------

# fail-open  : message transmis non signé si échec (disponibilité du service)
# fail-closed: Postfix retient le message en file (EX_TEMPFAIL) si échec
ECHEC_MODE = os.environ.get("SIGNATURE_ECHEC", "fail-open").strip().lower()

# Relais syslog activé (recommandé en production : collecte SIEM hors serveur)
SYSLOG_ACTIF = os.environ.get("SIGNATURE_SYSLOG", "0") == "1"

# --- Configuration HSM (APPLIANCE HSM RÉSEAU DÉDIÉE - PKCS#11 NETWORK) ------------
HSM_ACTIF     = os.environ.get("SIGNATURE_HSM", "1") == "1"
HSM_TYPE      = os.environ.get("SIGNATURE_HSM_TYPE", "network")  # Appliance HSM Réseau Dédiée (FIPS 140-2 L3)
HSM_HOST      = os.environ.get("SIGNATURE_HSM_HOST", "192.168.10.100")  # IP Appliance HSM Datacenter Yaoundé
HSM_PORT      = int(os.environ.get("SIGNATURE_HSM_PORT", "1792"))
HSM_PARTITION = os.environ.get("SIGNATURE_HSM_PARTITION", "antic_smime_partition")
HSM_LIB       = os.environ.get("SIGNATURE_HSM_LIB", "/usr/lib/libCryptoki2_64.so")
HSM_SLOT      = int(os.environ.get("SIGNATURE_HSM_SLOT", "0"))
HSM_PIN       = os.environ.get("SIGNATURE_HSM_PIN", "123456")

# --- Interface web d'administration (production + démo locale) ---------------

# demo        : composer pédagogique + admin + journal (développement local)
# production  : admin + journal uniquement, authentification obligatoire
MODE = os.environ.get("SIGNATURE_MODE", "demo").strip().lower()

INTERFACE_HOTE = os.environ.get("SIGNATURE_INTERFACE_HOTE", "127.0.0.1")
INTERFACE_PORT = int(os.environ.get("SIGNATURE_PORT", "8765"))

# Identifiants HTTP Basic (production) — définis dans /etc/signature-cm/env
ADMIN_UTILISATEUR = os.environ.get("SIGNATURE_ADMIN_USER", "")
ADMIN_MOT_DE_PASSE = os.environ.get("SIGNATURE_ADMIN_PASSWORD", "")

def mode_production() -> bool:
    return MODE == "production"
