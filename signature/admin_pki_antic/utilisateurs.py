"""Registre persistant des utilisateurs messagerie (.cm).

Base SQLite locale au module — permet de :
  - créer un compte utilisateur sans certificat ;
  - associer ensuite un certificat S/MIME (coffre) ;
  - conserver les utilisateurs même sans entrée dans le coffre.

Le statut certificat (valide / absent / …) est toujours lu en direct
depuis le coffre, pour rester cohérent avec la PKI.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, List, Optional

import certificats
import config
from connecteur_db import connecteur
from domaines import EmailDomaineInvalide, normaliser_email_cm


class ErreurUtilisateur(Exception):
    pass


@dataclass
class Utilisateur:
    email: str
    nom: str
    prenom: str
    cree_le: str
    maj_le: str
    notes: str = ""
    statut_cert: str = "absent"
    detail_cert: str = ""
    a_certificat: bool = False
    a_cle_privee: bool = False
    sujet_cert: str = ""
    serie_cert: str = ""
    valide_de: str = ""
    valide_jusqua: str = ""


@contextmanager
def _connexion():
    with connecteur.obtenir_connexion() as conn:
        yield conn


def _maintenant() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _enrichir(row: sqlite3.Row) -> Utilisateur:
    email = row["email"]
    nom_complet = row["nom"] or ""
    parties = nom_complet.strip().split(" ", 1)
    prenom = parties[0] if len(parties) > 0 else ""
    nom_famille = parties[1] if len(parties) > 1 else prenom

    etat = certificats.analyser_certificat(email)
    
    # Vérification présence clé privée et certificat dans le coffre / HSM
    dossier = (config.COFFRE_DIR / email.strip().lower())
    cle_fichier = (dossier / "cle.pem").is_file()
    cert_fichier = (dossier / "cert.pem").is_file()

    # HSM Check si activé
    a_cle = cle_fichier
    a_cert = cert_fichier or (etat.statut in ("valide", "expire", "revoque"))

    try:
        import coffre
        identite = coffre.recuperer_identite(email)
        if identite:
            a_cert = True
            if hasattr(identite, "cle_privee") and identite.cle_privee.is_file():
                a_cle = True
            elif hasattr(identite, "hsm_actif") and identite.hsm_actif:
                a_cle = True
    except Exception:
        pass

    return Utilisateur(
        email=email,
        nom=nom_famille,
        prenom=prenom,
        cree_le=row["cree_le"],
        maj_le=row["maj_le"],
        notes=row["notes"] or "",
        statut_cert=etat.statut,
        detail_cert=etat.detail,
        a_certificat=a_cert,
        a_cle_privee=a_cle,
        sujet_cert=etat.sujet,
        serie_cert=etat.serie,
        valide_de=etat.valide_de,
        valide_jusqua=etat.valide_jusqua,
    )


def creer_utilisateur(email: str, nom: str, notes: str = "") -> Utilisateur:
    """Enregistre un utilisateur .cm (sans émettre de certificat)."""
    try:
        email = normaliser_email_cm(email)
    except EmailDomaineInvalide as exc:
        raise ErreurUtilisateur(str(exc)) from exc
    nom = (nom or "").strip()
    if not nom:
        raise ErreurUtilisateur("le nom complet est obligatoire")
    notes = (notes or "").strip()
    maintenant = _maintenant()

    with _connexion() as conn:
        existant = conn.execute(
            "SELECT email FROM utilisateurs WHERE email = ?", (email,)
        ).fetchone()
        if existant:
            raise ErreurUtilisateur(f"un utilisateur existe déjà pour {email}")
        conn.execute(
            "INSERT INTO utilisateurs (email, nom, cree_le, maj_le, notes) "
            "VALUES (?, ?, ?, ?, ?)",
            (email, nom, maintenant, maintenant, notes),
        )
    return obtenir(email)


def upsert_utilisateur(email: str, nom: str, notes: str = "") -> Utilisateur:
    """Crée ou met à jour un utilisateur (utilisé après provisionnement PKI)."""
    try:
        email = normaliser_email_cm(email)
    except EmailDomaineInvalide as exc:
        raise ErreurUtilisateur(str(exc)) from exc
    nom = (nom or "").strip() or email
    notes = (notes or "").strip()
    maintenant = _maintenant()

    with _connexion() as conn:
        existant = conn.execute(
            "SELECT email FROM utilisateurs WHERE email = ?", (email,)
        ).fetchone()
        if existant:
            conn.execute(
                "UPDATE utilisateurs SET nom = ?, maj_le = ?, notes = ? WHERE email = ?",
                (nom, maintenant, notes, email),
            )
        else:
            conn.execute(
                "INSERT INTO utilisateurs (email, nom, cree_le, maj_le, notes) "
                "VALUES (?, ?, ?, ?, ?)",
                (email, nom, maintenant, maintenant, notes),
            )
    return obtenir(email)


def obtenir(email: str) -> Optional[Utilisateur]:
    email = (email or "").strip().lower()
    with _connexion() as conn:
        row = conn.execute(
            "SELECT * FROM utilisateurs WHERE email = ?", (email,)
        ).fetchone()
    return _enrichir(row) if row else None


def lister(filtre: str = "") -> List[Utilisateur]:
    """Liste les utilisateurs persistés, enrichis du statut coffre."""
    synchroniser_depuis_coffre()
    filtre = (filtre or "").strip().lower()
    with _connexion() as conn:
        rows = conn.execute(
            "SELECT * FROM utilisateurs ORDER BY email COLLATE NOCASE"
        ).fetchall()
    utilisateurs = [_enrichir(r) for r in rows]
    if filtre:
        utilisateurs = [
            u for u in utilisateurs
            if filtre in u.email.lower() or filtre in u.nom.lower()
        ]
    return utilisateurs


def synchroniser_depuis_coffre() -> int:
    """Importe dans la base les agents déjà présents dans le coffre."""
    if not config.COFFRE_DIR.is_dir():
        return 0
    ajoutes = 0
    maintenant = _maintenant()
    with _connexion() as conn:
        for dossier in sorted(config.COFFRE_DIR.iterdir()):
            if not dossier.is_dir() or "@" not in dossier.name:
                continue
            email = dossier.name.strip().lower()
            try:
                email = normaliser_email_cm(email)
            except EmailDomaineInvalide:
                continue
            existant = conn.execute(
                "SELECT email FROM utilisateurs WHERE email = ?", (email,)
            ).fetchone()
            if existant:
                continue
            nom = email.split("@")[0].replace(".", " ").replace("-", " ").title()
            conn.execute(
                "INSERT INTO utilisateurs (email, nom, cree_le, maj_le, notes) "
                "VALUES (?, ?, ?, ?, ?)",
                (email, nom, maintenant, maintenant, "importé depuis le coffre"),
            )
            ajoutes += 1
    return ajoutes


def sans_certificat() -> List[Utilisateur]:
    return [u for u in lister() if u.statut_cert == "absent"]


def statistiques() -> dict:
    users = lister()
    return {
        "total": len(users),
        "avec_cert": sum(1 for u in users if u.statut_cert != "absent"),
        "sans_cert": sum(1 for u in users if u.statut_cert == "absent"),
        "valide": sum(1 for u in users if u.statut_cert == "valide"),
    }
