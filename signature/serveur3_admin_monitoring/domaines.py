"""Validation des adresses email du service « .cm ».

Seules les adresses dont le domaine se termine par « .cm » sont acceptées
(ex. agent@ministere.cm, agent1@test.cm). Les domaines publics (Gmail, etc.)
et les extensions autres que « .cm » sont refusés à la création de certificat
et à la composition / signature.
"""

import re

# Format : local@domaine.cm (domaine en minuscules, TLD .cm obligatoire)
_EMAIL_CM = re.compile(
    r"^[^@\s/]+@"           # partie locale
    r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?"  # domaine
    r"\.cm$",
    re.IGNORECASE,
)

# Fournisseurs publics explicitement refusés (même si le TLD n'est pas .com)
_DOMAINES_PUBLICS_REFUSES = frozenset({
    "gmail.com",
    "googlemail.com",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "yahoo.com",
    "yahoo.fr",
    "icloud.com",
    "proton.me",
    "protonmail.com",
})


class EmailDomaineInvalide(ValueError):
    """Adresse hors périmètre du service .cm."""


def _domaine(email: str) -> str:
    return email.rsplit("@", 1)[-1].lower()


def normaliser_email_cm(email: str) -> str:
    """Valide et normalise une adresse .cm. Lève EmailDomaineInvalide sinon."""
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        raise EmailDomaineInvalide("adresse email invalide")

    domaine = _domaine(email)

    if domaine in _DOMAINES_PUBLICS_REFUSES or domaine.endswith(".gmail.com"):
        raise EmailDomaineInvalide(
            "les adresses Gmail / messageries publiques ne sont pas autorisées — "
            "seul le domaine national .cm est accepté")

    if email.endswith(".com") or domaine.endswith(".com"):
        raise EmailDomaineInvalide(
            "les adresses en .com ne sont pas autorisées — "
            "seul le domaine national .cm est accepté")

    if not _EMAIL_CM.match(email):
        raise EmailDomaineInvalide(
            "seules les adresses se terminant par .cm sont autorisées "
            "(ex. agent@ministere.cm) — Gmail et autres domaines publics sont refusés")

    return email
