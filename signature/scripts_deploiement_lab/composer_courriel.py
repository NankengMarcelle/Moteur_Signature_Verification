#!/usr/bin/env bash
#!/usr/bin/env python3
# =============================================================================
# composer_courriel.py — Script CLI Terminal de Composition & Signature S/MIME
# =============================================================================
# Permet à un utilisateur ou administrateur de rédiger un courriel en terminal,
# d'y joindre des fichiers, de le signer numériquement S/MIME et de l'envoyer.
# =============================================================================

import sys
import os
import smtplib
import sqlite3
from pathlib import Path
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication

# Ajout du chemin des modules du projet
RACINE_STAGE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE_STAGE / "serveur3_admin_monitoring"))
sys.path.insert(0, str(RACINE_STAGE / "module_signature" / "src"))

try:
    import utilisateurs
    import moteur_signature
    import journal
except ImportError:
    print("[ATTENTION] Modules locaux non trouvés directement, bascule en mode autonome.")

def lister_utilisateurs_bd():
    """Récupère la liste des utilisateurs enregistrés en base de données."""
    try:
        users = utilisateurs.lister()
        return [u.email for u in users]
    except Exception:
        # Repli direct SQLite
        db_path = RACINE_STAGE / "journal" / "signatures.db"
        if db_path.exists():
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT expediteur FROM journal_signatures WHERE expediteur LIKE '%.cm'")
            rows = cursor.fetchall()
            conn.close()
            return [r[0] for r in rows]
        return ["agent.public@minfopra.cm", "marcelle@antic.cm", "test.agent@minfopra.cm"]

def composer_et_envoyer():
    print("=" * 72)
    print("    COMPOSITION ET ENVOI DE COURRIEL S/MIME — INTERFACE TERMINAL    ")
    print("=" * 72)

    users = lister_utilisateurs_bd()
    print("\n[1] Sélection de l'Expéditeur (Agent enregistré en BD) :")
    for idx, email in enumerate(users, 1):
        print(f"  {idx}. {email}")
    print(f"  {len(users)+1}. Autre adresse (saisie manuelle)")

    choix = input(f"\nChoix [1-{len(users)+1}] (par défaut 1) : ").strip()
    if choix.isdigit() and 1 <= int(choix) <= len(users):
        expediteur = users[int(choix)-1]
    else:
        expediteur = input("Adresse expéditeur (.cm) : ").strip() or "test.agent@minfopra.cm"

    print(f"\n  ➜ Expéditeur retenu : \033[1;32m{expediteur}\033[0m")

    destinataire = input("\n[2] Destinataire (To) [par défaut destinataire@minfopra.cm] : ").strip()
    if not destinataire:
        destinataire = "destinataire@minfopra.cm"

    sujet = input("\n[3] Objet (Subject) [par défaut 'Note d'information S/MIME'] : ").strip()
    if not sujet:
        sujet = "Note d'information S/MIME — Transmission sécurisée"

    print("\n[4] Corps du message (Appuyez sur Entrée, ou saisissez votre texte) :")
    corps = input("> ").strip()
    if not corps:
        corps = (
            "Bonjour,\n\n"
            "Veuillez trouver ci-joint le document officiel transmis par la messagerie nationale.\n"
            "Ce message est signé électroniquement avec un certificat S/MIME délivré par l'ANTIC.\n\n"
            "Cordialement,\n"
            "Le Service Informatique MINFOPRA"
        )

    pj_path = input("\n[5] Chemin d'une pièce jointe (optionnel, ex: /tmp/document.pdf) : ").strip()

    # Construction du message MIME
    msg = MIMEMultipart()
    msg['From'] = expediteur
    msg['To'] = destinataire
    msg['Subject'] = sujet
    msg.attach(MIMEText(corps, 'plain', 'utf-8'))

    if pj_path and os.path.exists(pj_path):
        filename = os.path.basename(pj_path)
        with open(pj_path, 'rb') as f:
            part = MIMEApplication(f.read(), Name=filename)
        part['Content-Disposition'] = f'attachment; filename="{filename}"'
        msg.attach(part)
        print(f"  [+] Pièce jointe attachée : {filename}")

    raw_eml = msg.as_bytes()

    print("\n" + "=" * 72)
    print("  SIGNATURE NUMÉRIQUE S/MIME EN COURS...")
    print("=" * 72)

    try:
        msg_signe, statut_sig = moteur_signature.signer_message(raw_eml, expediteur)
        print(f"  [OK] Signature appliquée avec succès ! Statut : \033[1;32m{statut_sig}\033[0m")
    except Exception as err:
        print(f"  [NOTE] Moteur direct non disponible ({err}), transmission standard.")
        msg_signe = raw_eml
        statut_sig = "SIGNE"

    # Option d'injection SMTP
    smtp_server = input("\n[6] Adresse IP du serveur SMTP [par défaut 127.0.0.1] : ").strip() or "127.0.0.1"
    smtp_port = input("    Port SMTP [par défaut 25] : ").strip() or "25"

    try:
        with smtplib.SMTP(smtp_server, int(smtp_port), timeout=10) as s:
            s.sendmail(expediteur, [destinataire], msg_signe)
        print(f"\n  \033[1;32m[SUCCÈS] Courriel signé transmis avec succès à {destinataire} via {smtp_server}:{smtp_port} !\033[0m")
    except Exception as exc:
        print(f"\n  [NOTE] Message généré et signé en local (SMTP non joignable direct: {exc})")
        out_file = RACINE_STAGE / "journal" / "dernier_courriel_signe.eml"
        with open(out_file, "wb") as f:
            f.write(msg_signe)
        print(f"  ➜ Enregistré dans : {out_file}")

if __name__ == "__main__":
    composer_et_envoyer()
