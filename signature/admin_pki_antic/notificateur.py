"""Service de notifications d'expiration de certificat (EF-NOTIF).

Envoie des alertes automatiques par courrier électronique :
- À l'agent dont le certificat S/MIME approche de son expiration (J-30, J-7, J-1).
- À l'administrateur de l'infrastructure pour le suivi de renouvellement.

Configuration (variables d'environnement) :
    SMTP_HOTE      Adresse du serveur SMTP (défaut : 127.0.0.1)
    SMTP_PORT      Port SMTP (défaut : 25)
    EXPEDITEUR_NOTIF Email d'envoi (défaut : pki-notifications@antic.cm)
    ADMIN_EMAIL    Email de l'admin (défaut : admin.pki@antic.cm)
"""

import os
import smtplib
import sys
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

# Ajouter le chemin pour certificats.py
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path("/opt/module_signature/src")))

import certificats

SMTP_HOTE       = os.environ.get("SMTP_HOTE", "127.0.0.1")
SMTP_PORT       = int(os.environ.get("SMTP_PORT", "25"))
EXPEDITEUR_NOTIF = os.environ.get("EXPEDITEUR_NOTIF", "pki-notifications@antic.cm")
ADMIN_EMAIL     = os.environ.get("ADMIN_EMAIL", "admin.pki@antic.cm")


def composer_email_notification(agent_email: str, jours_restants: int, date_expiration: str) -> MIMEMultipart:
    """Construit l'email d'avertissement au format HTML et Texte brut."""
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[IMPORTANT] Expiration de votre certificat S/MIME ({jours_restants} jours restants)"
    msg["From"] = EXPEDITEUR_NOTIF
    msg["To"] = agent_email
    msg["Cc"] = ADMIN_EMAIL

    texte_brut = f"""Bonjour,

Votre certificat de signature S/MIME (.cm) pour l'adresse {agent_email} expirera le {date_expiration} (dans {jours_restants} jours).

Pour éviter toute interruption dans la signature officielle de vos courriers électroniques, veuillez vous rapprocher de l'administrateur PKI ou renouveler votre certificat via le portail de l'ANTIC.

Cordialement,
Service de Sécurité de la Messagerie Nationale (.cm)
Agence Nationale des Technologies de l'Information et de la Communication (ANTIC)
"""

    texte_html = f"""<html>
<head>
<style>
  body {{ font-family: Arial, sans-serif; color: #333; line-height: 1.6; }}
  .box {{ background-color: #f8f9fa; border-left: 4px solid #dc7800; padding: 15px; margin: 20px 0; }}
  .header {{ color: #00529b; font-size: 18px; font-weight: bold; }}
  .footer {{ font-size: 12px; color: #666; margin-top: 30px; border-top: 1px solid #ddd; padding-top: 10px; }}
</style>
</head>
<body>
  <div class="header">RÉPUBLIQUE DU CAMEROUN — PKI ANTIC</div>
  <p>Bonjour,</p>
  <div class="box">
    <strong>Avis d'expiration de certificat S/MIME</strong><br/>
    <strong>Agent :</strong> {agent_email}<br/>
    <strong>Date d'expiration :</strong> <span style="color:#d9534f; font-weight:bold;">{date_expiration}</span><br/>
    <strong>Délai restant :</strong> {jours_restants} jour(s)
  </div>
  <p>Pour garantir la non-répudiation et l'authenticité de vos courriers officiels, veuillez renouveler votre certificat dans les plus brefs délais.</p>
  <div class="footer">
    Ceci est un message automatique généré par l'infrastructure de messagerie nationale (.cm).
  </div>
</body>
</html>
"""

    msg.attach(MIMEText(texte_brut, "plain", "utf-8"))
    msg.attach(MIMEText(texte_html, "html", "utf-8"))
    return msg


def envoyer_notification(agent_email: str, jours_restants: int, date_expiration: str) -> bool:
    """Envoie l'email de notification via le serveur SMTP local ou relais."""
    msg = composer_email_notification(agent_email, jours_restants, date_expiration)
    try:
        with smtplib.SMTP(SMTP_HOTE, SMTP_PORT, timeout=10) as s:
            destinataires = [agent_email, ADMIN_EMAIL]
            s.sendmail(EXPEDITEUR_NOTIF, destinataires, msg.as_string())
        print(f"[OK NOTIF] Email d'expiration envoyé à {agent_email} ({jours_restants}j restants)")
        return True
    except Exception as exc:
        print(f"[ERREUR NOTIF] Échec d'envoi d'email à {agent_email} : {exc}", file=sys.stderr)
        return False


def traiter_alertes_expiration(coffre_dir: Path = Path("/opt/module_signature/coffre")) -> int:
    """Parcourt les certificats du coffre et alerte pour ceux qui expirent sous 30, 7 ou 1 jours."""
    import datetime
    import subprocess

    if not coffre_dir.is_dir():
        print(f"[AVERT] Coffre introuvable : {coffre_dir}")
        return 0

    nb_envoyes = 0
    for dossier in sorted(coffre_dir.iterdir()):
        if not dossier.is_dir() or "@" not in dossier.name:
            continue
        email = dossier.name
        cert_path = dossier / "cert.pem"
        if not cert_path.is_file():
            continue

        try:
            res = subprocess.run(
                ["openssl", "x509", "-in", str(cert_path), "-noout", "-enddate"],
                capture_output=True, text=True
            )
            ligne = res.stdout.strip()
            if "=" in ligne:
                date_str = ligne.split("=", 1)[1]
                exp_date = datetime.datetime.strptime(date_str, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=datetime.timezone.utc)
                maintenant = datetime.datetime.now(datetime.timezone.utc)
                delta = (exp_date - maintenant).days

                # Alerte aux seuils J-30, J-7, J-1
                if delta in (30, 7, 1) or delta <= 0:
                    exp_fmt = exp_date.strftime("%d/%m/%Y à %H:%M UTC")
                    if envoyer_notification(email, delta, exp_fmt):
                        nb_envoyes += 1
        except Exception as exc:
            print(f"[AVERT] Analyse impossible pour {email} : {exc}", file=sys.stderr)

    return nb_envoyes


if __name__ == "__main__":
    print("Traitement des notifications d'expiration...")
    count = traiter_alertes_expiration()
    print(f"Notifications envoyées : {count}")
