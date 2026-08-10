#!/usr/bin/env python3
"""Script de Test SMTP Multi-VM.

Permet de simuler l'envoi d'un message d'un agent public (depuis la VM Agent Émetteur)
vers le serveur de messagerie Postfix VM (192.168.100.5), afin d'éprouver la chaîne
complète de signature CMS/S-MIME côté serveur.

Usage :
    python3 scripts/tester_multi_vm.py --hote 192.168.100.5 --port 587 \
        --expediteur agent1@test.cm --destinataire agent2@test.cm
"""

import argparse
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Test SMTP Multi-VM (S/MIME ANTIC)")
    parser.add_argument("--hote", required=True, help="IP de la VM Postfix (ex. 192.168.100.5)")
    parser.add_argument("--port", type=int, default=587, help="Port SMTP submission (défaut : 587)")
    parser.add_argument("--expediteur", default="agent1@test.cm", help="Email de l'agent émetteur")
    parser.add_argument("--destinataire", default="agent2@test.cm", help="Email du destinataire")
    parser.add_argument("--sujet", default="Test Signature S/MIME Multi-VM ANTIC", help="Sujet du mail")
    parser.add_argument("--corps", default="Ceci est un test de signature serveur S/MIME entre 2 VM.", help="Corps du message")
    parser.add_argument("--fichier", help="Fichier EML à envoyer (optionnel)")

    args = parser.parse_args()

    if args.fichier:
        chemin = Path(args.fichier)
        if not chemin.is_file():
            print(f"Erreur : fichier {args.fichier} introuvable.", file=sys.stderr)
            sys.exit(1)
        contenu = chemin.read_bytes()
        expediteur = args.expediteur
        destinataire = args.destinataire
    else:
        msg = EmailMessage()
        msg["From"] = args.expediteur
        msg["To"] = args.destinataire
        msg["Subject"] = args.sujet
        msg.set_content(args.corps)
        contenu = msg.as_bytes()
        expediteur = args.expediteur
        destinataire = args.destinataire

    print(f"--- Envoi du message SMTP vers VM Postfix ({args.hote}:{args.port}) ---")
    print(f"  Émetteur    : {expediteur}")
    print(f"  Destinataire : {destinataire}")

    try:
        with smtplib.SMTP(args.hote, args.port, timeout=15) as client:
            client.ehlo()
            # Si le serveur supporte STARTTLS
            if client.has_extn("STARTTLS"):
                client.starttls()
                client.ehlo()
            client.sendmail(expediteur, [destinataire], contenu)
        print("✓ Message transmis avec succès au serveur Postfix.")
        print("  --> Le filtre Postfix va traiter, signer et enregistrer l'opération dans le journal.")
    except Exception as exc:
        print(f"❌ Échec de la transmission SMTP à la VM {args.hote}:{args.port} : {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
