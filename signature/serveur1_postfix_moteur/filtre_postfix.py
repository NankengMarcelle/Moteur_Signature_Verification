#!/usr/bin/env python3
"""Filtre de contenu Postfix — point d'accroche du module de signature.

Postfix remet chaque message sortant à ce script (content_filter). Le script
signe le message puis le réinjecte via sendmail(1). L'alternative milter
reste possible en production : seul ce fichier changerait.

Déclaration dans master.cf :

    signature unix - n n - 10 pipe
      flags=Rq user=filtre null_sender=
      argv=/opt/module_signature/src/filtre_postfix.py -f ${sender} -- ${recipient}

Activation sur le service de soumission UNIQUEMENT (ex. submission / 587) :

    submission inet n - y - - smtpd
      -o content_filter=signature:dummy

Politique d'échec (variable SIGNATURE_ECHEC) :
    fail-open   : message transmis non signé, incident journalisé (défaut)
    fail-closed : code EX_TEMPFAIL → Postfix retient le message en file
"""

import subprocess
import sys

import config
import journal
import moteur_signature
from coffre import ErreurCoffre

EX_TEMPFAIL = 75
SENDMAIL = "/usr/sbin/sendmail"


def _echec_temporaire() -> bool:
    return config.ECHEC_MODE == "fail-closed"


def principal(arguments) -> int:
    expediteur = ""
    destinataires = []
    i = 0
    while i < len(arguments):
        if arguments[i] == "-f" and i + 1 < len(arguments):
            expediteur = arguments[i + 1]
            i += 2
        elif arguments[i] == "--":
            destinataires = arguments[i + 1:]
            break
        else:
            destinataires.append(arguments[i])
            i += 1

    brut = sys.stdin.buffer.read()
    message_id = ""

    try:
        resultat, statut = moteur_signature.signer_message(brut, expediteur)
        if statut == journal.NON_SIGNE_CERT_ABSENT and _echec_temporaire():
            journal.consigner(journal.ERREUR, expediteur, message_id,
                              "fail-closed : certificat absent, message retenu")
            return EX_TEMPFAIL
    except ErreurCoffre as exc:
        journal.consigner(journal.ERREUR, expediteur, message_id, str(exc))
        if _echec_temporaire():
            return EX_TEMPFAIL
        resultat = brut
    except moteur_signature.ErreurSignature as exc:
        journal.consigner(journal.ERREUR, expediteur, message_id, str(exc))
        if _echec_temporaire():
            return EX_TEMPFAIL
        resultat = brut

    reinjection = subprocess.run(
        [SENDMAIL, "-G", "-i", "-O", "content_filter=", "-f", expediteur, "--", *destinataires],
        input=resultat,
    )
    if reinjection.returncode != 0:
        return EX_TEMPFAIL
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
