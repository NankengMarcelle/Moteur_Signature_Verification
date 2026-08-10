"""Journalisation des opérations de signature — durcie pour la production.

Fonction interne n°5 de la spécification (EF-SIGN) : chaque opération est
consignée (horodatage, expéditeur, identifiant du message, statut), succès
comme échecs — condition nécessaire au support de la non-répudiation (EF-NR).

Format : une ligne JSON par événement. Aucun contenu de message n'est
journalisé (exigence « journalisation sans contenu sensible » du périmètre).

Mesures de durcissement :

1. Confidentialité — le fichier est créé en permissions 600 et son répertoire
   en 700 : seuls l'utilisateur de service du filtre et root peuvent le lire.

2. Intégrité (inaltérabilité) — les entrées sont CHAÎNÉES : chaque ligne
   contient l'empreinte SHA-256 de la ligne précédente (champ
   « empreinte_precedente », valeur « GENESE » pour la première). Modifier ou
   supprimer une entrée rompt la chaîne de toutes les suivantes ; la rupture
   est détectable avec :  python3 journal.py --verifier [fichier]

3. Concurrence — Postfix peut lancer plusieurs instances du filtre en
   parallèle : un verrou exclusif (flock) protège la lecture de la dernière
   ligne + l'écriture, sans quoi le chaînage serait corrompu.

4. Collecte distante — si la variable d'environnement SIGNATURE_SYSLOG=1 est
   définie, chaque entrée est aussi émise vers syslog (facilité LOG_MAIL) :
   le démon syslog local peut alors la relayer en temps réel vers un
   collecteur central (SIEM), hors de portée d'un attaquant qui aurait
   compromis le serveur de messagerie.

Une défaillance de la journalisation ne bloque jamais le flux de messagerie.
"""

import datetime
import fcntl
import hashlib
import json
import os
import sys

import config

# Statuts possibles — ÉMISSION (sortant)
SIGNE = "SIGNE"                                   # message signé avec succès
NON_SIGNE_CERT_ABSENT = "NON_SIGNE_CERT_ABSENT"   # expéditeur inconnu du coffre
ERREUR = "ERREUR"                                 # échec technique (openssl, etc.)

# Statuts possibles — VÉRIFICATION (entrant)
VERIFIE      = "VERIFIE"       # signature valide, certificat ANTIC reconnu
ALTERE       = "ALTERE"        # signature présente mais contenu altéré en transit
NON_SIGNE    = "NON_SIGNE"     # message entrant sans signature S/MIME
CA_INCONNUE  = "CA_INCONNUE"   # signé mais par une CA non reconnue par la PKI ANTIC

GENESE = "GENESE"  # valeur de chaînage de la toute première entrée


def consigner(statut: str, expediteur: str, message_id: str, detail: str = "") -> None:
    """Ajoute une entrée chaînée au journal. Ne lève jamais d'exception."""
    try:
        _consigner(statut, expediteur, message_id, detail)
    except Exception:
        pass


def _consigner(statut: str, expediteur: str, message_id: str, detail: str) -> None:
    chemin = config.JOURNAL_FICHIER
    chemin.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(chemin.parent, 0o700)
    except OSError:
        pass  # répertoire appartenant à un autre utilisateur (ex. /var/log)

    # Création en 600 ; O_APPEND garantit l'écriture en fin de fichier.
    fd = os.open(str(chemin), os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "rb+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        os.chmod(chemin, 0o600)

        precedente = _derniere_ligne(f)
        evenement = {
            "horodatage": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "operation": "signature",
            "statut": statut,
            "expediteur": expediteur or "(inconnu)",
            "message_id": message_id or "(absent)",
        }
        if detail:
            evenement["detail"] = detail
        evenement["empreinte_precedente"] = (
            hashlib.sha256(precedente).hexdigest() if precedente else GENESE)

        ligne = json.dumps(evenement, ensure_ascii=False)
        f.write(ligne.encode("utf-8") + b"\n")
        f.flush()
        os.fsync(f.fileno())

    _vers_syslog(ligne)


def _derniere_ligne(f) -> bytes:
    """Dernière ligne du fichier (sans le saut de ligne final), b'' si vide."""
    f.seek(0, os.SEEK_END)
    taille = f.tell()
    if taille == 0:
        return b""
    bloc = min(taille, 65536)
    f.seek(taille - bloc)
    donnees = f.read(bloc).rstrip(b"\n")
    return donnees.rsplit(b"\n", 1)[-1]


def _vers_syslog(ligne: str) -> None:
    if not config.SYSLOG_ACTIF:
        return
    try:
        import syslog
        syslog.openlog("signature-cm", 0, syslog.LOG_MAIL)
        syslog.syslog(syslog.LOG_INFO, ligne)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Vérification d'intégrité de la chaîne (outil d'audit / de recette)
# ---------------------------------------------------------------------------

def verifier_chaine(chemin=None):
    """Vérifie le chaînage du journal.

    Retourne (True, message) si la chaîne est intègre, (False, message) en
    indiquant la première ligne où la rupture est détectée.
    """
    chemin = chemin or config.JOURNAL_FICHIER
    precedente = b""
    numero = 0
    with open(chemin, "rb") as f:
        for numero, brute in enumerate(f, start=1):
            brute = brute.rstrip(b"\n")
            try:
                evenement = json.loads(brute)
            except ValueError:
                return False, f"ligne {numero} : JSON illisible (altération probable)"
            attendu = hashlib.sha256(precedente).hexdigest() if precedente else GENESE
            if evenement.get("empreinte_precedente") != attendu:
                return False, (f"ligne {numero} : rupture de chaîne — une entrée a été "
                               "modifiée, insérée ou supprimée avant ce point")
            precedente = brute
    return True, f"{numero} entrée(s), chaîne d'intégrité valide"


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--verifier":
        cible = sys.argv[2] if len(sys.argv) >= 3 else None
        valide, message = verifier_chaine(cible)
        print(("JOURNAL INTEGRE : " if valide else "JOURNAL ALTERE : ") + message)
        sys.exit(0 if valide else 1)
    print("Usage : python3 journal.py --verifier [fichier_journal]", file=sys.stderr)
    sys.exit(2)
