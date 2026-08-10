#!/usr/bin/env python3
"""Envoie le message de test via SMTP (simule le clic « Envoyer » du webmail).

S'exécute À L'INTÉRIEUR du conteneur :
    docker exec labo_signature_cm python3 /opt/module_signature/docker/envoyer_message_test.py

Ou depuis la machine hôte (port publié 2525) :
    python3 docker/envoyer_message_test.py --hote localhost --port 2525
"""

import argparse
import smtplib
from pathlib import Path

analyseur = argparse.ArgumentParser()
analyseur.add_argument("--hote", default="localhost")
analyseur.add_argument("--port", type=int, default=25)
analyseur.add_argument("--message",
                       default=str(Path(__file__).resolve().parent.parent
                                   / "tests" / "message_test.eml"))
args = analyseur.parse_args()

brut = Path(args.message).read_bytes()

with smtplib.SMTP(args.hote, args.port) as smtp:
    smtp.sendmail("agent1@test.cm", ["agent2@test.cm"], brut)

print(f"Message envoyé de agent1@test.cm vers agent2@test.cm via {args.hote}:{args.port}")
print("Le filtre de signature Postfix va maintenant le signer puis le livrer.")
