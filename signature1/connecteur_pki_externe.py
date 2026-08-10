#!/usr/bin/env python3
"""Connecteur PKI Externe — Client d'intégration avec la PKI Nationale ANTIC distante.

En production, l'Autorité de Certification (PKI Racine et CA Intermédiaire)
ne réside PAS sur les serveurs de messagerie. Elle est hébergée sur une
infrastructure dédiée et sécurisée (Zone PKI / HSM National).

Ce module permet à la passerelle de messagerie de :
  1. Synchroniser automatiquement la chaîne de certificats publics (chaine.pem)
     et la liste de révocation (crl.pem) depuis le point de distribution distant (HTTPS/LDAP).
  2. Soumettre des demandes d'émission de certificat (CSR) à l'API d'enrôlement
     de la PKI distante via des protocoles sécurisés (EST / SCEP / REST TLS).
"""

import logging
import os
import urllib.request
import ssl
from pathlib import Path
import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("connecteur_pki")

# Configuration de la PKI distante (surchargée par variables d'environnement)
PKI_URL_CHAINE = os.environ.get("PKI_URL_CHAINE", "https://pki.antic.cm/pub/chaine.pem")
PKI_URL_CRL    = os.environ.get("PKI_URL_CRL", "https://pki.antic.cm/pub/crl.pem")
PKI_API_CSR    = os.environ.get("PKI_API_CSR", "https://pki.antic.cm/api/v1/enrolment/issue")


def synchroniser_chaine_et_crl(destination_chaine: Path = None, destination_crl: Path = None) -> bool:
    """
    Télécharge la chaîne publique de certificats et la CRL depuis la PKI distante.
    
    Retourne True si la synchronisation a réussi.
    """
    dest_chaine = destination_chaine or config.CHAINE_PEM
    dest_crl    = destination_crl or config.CRL_PEM

    dest_chaine.parent.mkdir(parents=True, exist_ok=True)
    dest_crl.parent.mkdir(parents=True, exist_ok=True)

    # Contexte SSL sécurisé (vérification des certificats du serveur PKI)
    ctx = ssl.create_default_context()

    succes = True
    logger.info(f"Synchronisation depuis la PKI distante ANTIC : {PKI_URL_CHAINE}")

    # 1. Téléchargement de la chaîne de confiance
    try:
        req = urllib.request.Request(PKI_URL_CHAINE, headers={"User-Agent": "Postfix-SMIME-Gateway/1.0"})
        with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
            if resp.status == 200:
                contenu = resp.read()
                dest_chaine.write_bytes(contenu)
                logger.info(f"Chaîne de certificats mise à jour : {dest_chaine} ({len(contenu)} octets)")
    except Exception as exc:
        logger.warning(f"Impossible de télécharger la chaîne depuis {PKI_URL_CHAINE} (mode secours local utilisé) : {exc}")
        succes = False

    # 2. Téléchargement de la Liste de Révocation (CRL)
    try:
        req = urllib.request.Request(PKI_URL_CRL, headers={"User-Agent": "Postfix-SMIME-Gateway/1.0"})
        with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
            if resp.status == 200:
                contenu = resp.read()
                dest_crl.write_bytes(contenu)
                logger.info(f"Liste de révocation CRL mise à jour : {dest_crl} ({len(contenu)} octets)")
    except Exception as exc:
        logger.warning(f"Impossible de télécharger la CRL depuis {PKI_URL_CRL} : {exc}")
        succes = False

    return succes


def soumettre_demande_certificat(csr_pem: str, email_agent: str) -> str | None:
    """
    Transmet une demande CSR d'un agent à l'API d'émission de la PKI distante.
    
    Retourne le certificat PEM signé émis par la PKI distante, ou None en cas d'erreur.
    """
    import json

    payload = json.dumps({
        "email": email_agent,
        "csr": csr_pem,
        "profile": "smime_agent_cm",
    }).encode("utf-8")

    req = urllib.request.Request(
        PKI_API_CSR,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Postfix-SMIME-Gateway/1.0",
        },
        method="POST",
    )

    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
            if resp.status == 200:
                res = json.loads(resp.read().decode("utf-8"))
                return res.get("certificate_pem")
    except Exception as exc:
        logger.error(f"Échec de l'enrôlement auprès de la PKI distante ({PKI_API_CSR}) : {exc}")
        return None


if __name__ == "__main__":
    print("=== Connecteur PKI Distante ANTIC ===")
    res = synchroniser_chaine_et_crl()
    print("Statut synchronisation :", "REUSSIE" if res else "ECHEC (mode hors-ligne)")
