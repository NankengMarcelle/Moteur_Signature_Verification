"""Authentification HTTP Basic pour l'interface d'administration (production)."""

import base64
from secrets import compare_digest

import config


def authentification_requise() -> bool:
    """True si l'interface exige une authentification."""
    if config.mode_production():
        return bool(config.ADMIN_UTILISATEUR and config.ADMIN_MOT_DE_PASSE)
    return False


from typing import Optional


def verifier_en_tete(authorization: Optional[str]) -> bool:
    if not authorization or not authorization.startswith("Basic "):
        return False
    try:
        decode = base64.b64decode(authorization[6:]).decode("utf-8")
        utilisateur, mot_de_passe = decode.split(":", 1)
    except (ValueError, UnicodeDecodeError):
        return False
    return (
        compare_digest(utilisateur, config.ADMIN_UTILISATEUR)
        and compare_digest(mot_de_passe, config.ADMIN_MOT_DE_PASSE)
    )
