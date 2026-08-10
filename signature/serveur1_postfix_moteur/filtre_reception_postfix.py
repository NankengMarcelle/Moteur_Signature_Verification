#!/usr/bin/env python3
"""Filtre de contenu Postfix — RÉCEPTION (inbound) avec vérification S/MIME.

Ce filtre est déclenché pour chaque message ENTRANT reçu sur le serveur.
Il délègue la vérification à verification_signature.py et injecte les
en-têtes X-SMIME-Status qui permettent à Roundcube/SOGo d'afficher
le badge visuel dans la boîte de réception AVANT ouverture du mail.

Déclaration dans master.cf (service de réception inbound) :
    verification unix - n n - 10 pipe
      flags=Rq user=filtre null_sender=
      argv=/opt/module_signature/src/filtre_reception_postfix.py -f ${sender} -- ${recipient}

Activation sur le service SMTP entrant :
    smtp inet n - y - - smtpd
      -o content_filter=verification:dummy
"""

import subprocess
import sys

import config
import verification_signature

EX_TEMPFAIL = 75
SENDMAIL    = "/usr/sbin/sendmail"


def principal(arguments) -> int:
    expediteur    = ""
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

    # Vérification S/MIME + injection des en-têtes de statut
    brut_annote = verification_signature.traiter_message_entrant(brut)

    # Réinjection du message annoté dans la file de distribution Postfix
    reinjection = subprocess.run(
        [SENDMAIL, "-G", "-i", "-f", expediteur, "--", *destinataires],
        input=brut_annote,
    )
    if reinjection.returncode != 0:
        return EX_TEMPFAIL
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
