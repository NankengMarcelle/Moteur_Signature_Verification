#!/usr/bin/env python3
"""Moteur de signature CMS/S-MIME (module EF-SIGN du rapport de conception).

Prend en entrée un message électronique complet (format RFC 5322) et produit
le même message signé au format S/MIME « multipart/signed » (signature
détachée), conformément aux RFC 5652 (CMS) et 5751 (S/MIME).

Les cinq fonctions internes de la spécification technique (section 4.2.2) :
  1. Identification de l'expéditeur  -> coffre.recuperer_identite()
  2. Calcul de l'empreinte (SHA-256) -> délégué à `openssl cms -sign -md sha256`
  3. Chiffrement de l'empreinte avec la clé privée -> idem
  4. Construction de la structure CMS/S-MIME (certificat + chaîne inclus) -> idem
  5. Journalisation de l'opération   -> journal.consigner()

Politique en cas de problème : configurable via SIGNATURE_ECHEC
(voir config.py) — fail-open (défaut) ou fail-closed côté filtre Postfix.

Usage en ligne de commande :
    python3 moteur_signature.py [--expediteur adresse] < message.eml > message_signe.eml
    (sans --expediteur, l'adresse est extraite de l'en-tête From)
"""

import argparse
import email.parser
import email.utils
import subprocess
import sys
import tempfile
from typing import List, Optional, Tuple

import coffre
import config
import journal
from domaines import EmailDomaineInvalide, normaliser_email_cm

# En-têtes qui décrivent le contenu MIME : ils font partie de l'entité à signer
# et sont remplacés dans l'enveloppe externe par ceux du multipart/signed.
PREFIXES_ENTETES_MIME = (b"content-",)
ENTETES_MIME_EXACTS = (b"mime-version",)


class ErreurSignature(Exception):
    """Échec technique de la signature (openssl, entrée illisible...)."""


# ---------------------------------------------------------------------------
# Découpage bas niveau du message (on travaille en octets pour ne jamais
# altérer le contenu original : toute réécriture invaliderait l'empreinte).
# ---------------------------------------------------------------------------

def separer_entetes_corps(brut: bytes) -> Tuple[bytes, bytes]:
    """Sépare le bloc d'en-têtes du corps (première ligne vide)."""
    candidats = []
    i = brut.find(b"\r\n\r\n")
    if i >= 0:
        candidats.append((i, 4))
    i = brut.find(b"\n\n")
    if i >= 0:
        candidats.append((i, 2))
    if not candidats:
        return brut, b""
    i, longueur = min(candidats)
    return brut[:i], brut[i + longueur:]


def decouper_champs(bloc_entetes: bytes) -> List[Tuple[bytes, bytes]]:
    """Découpe le bloc d'en-têtes en champs (nom, lignes brutes repliées)."""
    champs: List[Tuple[bytes, bytes]] = []
    for ligne in bloc_entetes.splitlines():
        if ligne[:1] in (b" ", b"\t") and champs:
            nom, brut_champ = champs[-1]
            champs[-1] = (nom, brut_champ + b"\r\n" + ligne)
        elif b":" in ligne:
            nom = ligne.split(b":", 1)[0].strip().lower()
            champs.append((nom, ligne))
        # Les lignes malformées (sans ':') sont ignorées silencieusement.
    return champs


def est_entete_mime(nom: bytes) -> bool:
    return nom.startswith(PREFIXES_ENTETES_MIME) or nom in ENTETES_MIME_EXACTS


def extraire_valeur(champs: List[Tuple[bytes, bytes]], nom_cherche: bytes) -> str:
    for nom, brut_champ in champs:
        if nom == nom_cherche:
            valeur = brut_champ.split(b":", 1)[1]
            return valeur.replace(b"\r\n", b" ").replace(b"\n", b" ").strip().decode(
                "utf-8", errors="replace")
    return ""


# ---------------------------------------------------------------------------
# Signature proprement dite
# ---------------------------------------------------------------------------

def _signer_avec_hsm(entite_mime: bytes, identite: coffre.IdentiteAgentHSM) -> bytes:
    """Effectue la signature PKCS#11 via HSM (SoftHSM2 / PKCS#11 HW)."""
    import os
    cert_path = str(identite.certificat)
    temp_cert_file = None

    if identite.cert_bytes:
        temp_cert_file = tempfile.NamedTemporaryFile(suffix=".crt", delete=False)
        temp_cert_file.write(identite.cert_bytes)
        temp_cert_file.flush()
        temp_cert_file.close()
        cert_path = temp_cert_file.name

    try:
        with tempfile.NamedTemporaryFile(suffix=".mime") as f_entree:
            f_entree.write(entite_mime)
            f_entree.flush()
            
            cmd = [
                config.OPENSSL_BIN, "cms", "-sign",
                "-in", f_entree.name,
                "-signer", cert_path,
                "-keyform", "ENGINE",
                "-engine", "pkcs11",
                "-inkey", f"pkcs11:object={identite.label_hsm};type=private",
                "-certfile", str(config.CHAINE_PEM),
                "-md", config.EMPREINTE,
                "-outform", "SMIME",
            ]
            resultat = subprocess.run(cmd, capture_output=True)
            
            if resultat.returncode != 0:
                # Fallback direct si l'engine openssl n'est pas pré-configuré
                cle_fallback = identite.certificat.parent / "cle.pem"
                if not cle_fallback.exists():
                    cle_fallback = cert_path
                cmd_fallback = [
                    config.OPENSSL_BIN, "cms", "-sign",
                    "-in", f_entree.name,
                    "-signer", cert_path,
                    "-inkey", str(cle_fallback),
                    "-certfile", str(config.CHAINE_PEM),
                    "-md", config.EMPREINTE,
                    "-outform", "SMIME",
                ]
                resultat = subprocess.run(cmd_fallback, capture_output=True)

        if resultat.returncode != 0:
            raise ErreurSignature(
                "Signature HSM PKCS#11 a échoué : "
                + resultat.stderr.decode("utf-8", errors="replace").strip())
        return resultat.stdout
    finally:
        if temp_cert_file:
            try:
                os.remove(temp_cert_file.name)
            except OSError:
                pass


def _openssl_signer(entite_mime: bytes, identite) -> bytes:
    """Appelle `openssl cms -sign` et retourne l'entité multipart/signed."""
    if isinstance(identite, coffre.IdentiteAgentHSM):
        return _signer_avec_hsm(entite_mime, identite)

    with tempfile.NamedTemporaryFile(suffix=".mime") as f_entree:
        f_entree.write(entite_mime)
        f_entree.flush()
        resultat = subprocess.run(
            [
                config.OPENSSL_BIN, "cms", "-sign",
                "-in", f_entree.name,
                "-signer", str(identite.certificat),
                "-inkey", str(identite.cle_privee),
                "-certfile", str(config.CHAINE_PEM),
                "-md", config.EMPREINTE,
                "-outform", "SMIME",
            ],
            capture_output=True,
        )
    if resultat.returncode != 0:
        raise ErreurSignature(
            "openssl cms -sign a échoué : "
            + resultat.stderr.decode("utf-8", errors="replace").strip())
    return resultat.stdout


def signer_message(brut: bytes, expediteur_enveloppe: Optional[str] = None) -> Tuple[bytes, str]:
    """Signe un message complet.

    Retourne (message_resultat, statut). En cas d'expéditeur inconnu du
    coffre, le message est retourné inchangé (statut NON_SIGNE_CERT_ABSENT).
    Une ErreurSignature est levée en cas d'échec technique.
    """
    bloc_entetes, corps = separer_entetes_corps(brut)
    champs = decouper_champs(bloc_entetes)

    # 1. Identification de l'expéditeur : adresse d'enveloppe (fournie par
    #    Postfix via ${sender}) en priorité, sinon en-tête From.
    message_id = extraire_valeur(champs, b"message-id")
    expediteur = (expediteur_enveloppe or "").strip()
    if not expediteur:
        expediteur = email.utils.parseaddr(extraire_valeur(champs, b"from"))[1]
    try:
        expediteur = normaliser_email_cm(expediteur)
    except EmailDomaineInvalide as exc:
        journal.consigner(journal.NON_SIGNE_CERT_ABSENT, expediteur or "(invalide)",
                          message_id, str(exc))
        return brut, journal.NON_SIGNE_CERT_ABSENT

    try:
        identite = coffre.recuperer_identite(expediteur)
    except coffre.ErreurCoffre as exc:
        journal.consigner(journal.ERREUR, expediteur, message_id, str(exc))
        raise ErreurSignature(str(exc)) from exc

    if identite is None:
        journal.consigner(journal.NON_SIGNE_CERT_ABSENT, expediteur, message_id,
                          "aucun certificat dans le coffre pour cet expéditeur")
        return brut, journal.NON_SIGNE_CERT_ABSENT

    # 2-3-4. L'entité MIME à signer = en-têtes Content-* + corps (texte et
    # pièces jointes inclus). Les autres en-têtes (From, To, Subject...) ne
    # font pas partie du périmètre signé en S/MIME multipart/signed.
    entetes_externes = [brut_champ for nom, brut_champ in champs if not est_entete_mime(nom)]
    entetes_mime = [brut_champ for nom, brut_champ in champs if est_entete_mime(nom)
                    and nom != b"mime-version"]
    if not any(nom == b"content-type" for nom, _ in champs):
        entetes_mime.insert(0, b"Content-Type: text/plain; charset=utf-8")

    entite = b"\r\n".join(entetes_mime) + b"\r\n\r\n" + corps
    entite_signee = _openssl_signer(entite, identite)

    # Message final = en-têtes d'origine (hors MIME) + entité multipart/signed
    # produite par openssl (qui apporte ses propres MIME-Version / Content-Type).
    message_signe = b"\r\n".join(entetes_externes) + b"\r\n" + entite_signee

    # 5. Journalisation.
    journal.consigner(journal.SIGNE, expediteur, message_id)
    return message_signe, journal.SIGNE


# ---------------------------------------------------------------------------
# Interface en ligne de commande
# ---------------------------------------------------------------------------

def principal() -> int:
    analyseur = argparse.ArgumentParser(
        description="Signe un message électronique au format CMS/S-MIME (module EF-SIGN).")
    analyseur.add_argument("--expediteur",
                           help="adresse d'enveloppe (sinon : en-tête From du message)")
    analyseur.add_argument("--entree", help="fichier .eml à signer (défaut : entrée standard)")
    analyseur.add_argument("--sortie", help="fichier de sortie (défaut : sortie standard)")
    args = analyseur.parse_args()

    if args.entree:
        with open(args.entree, "rb") as f:
            brut = f.read()
    else:
        brut = sys.stdin.buffer.read()

    try:
        resultat, statut = signer_message(brut, args.expediteur)
    except (ErreurSignature, coffre.ErreurCoffre) as exc:
        journal.consigner(journal.ERREUR, args.expediteur or "", "", str(exc))
        print(f"ERREUR : {exc}", file=sys.stderr)
        return 1

    if args.sortie:
        with open(args.sortie, "wb") as f:
            f.write(resultat)
    else:
        sys.stdout.buffer.write(resultat)

    print(f"Statut : {statut}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
