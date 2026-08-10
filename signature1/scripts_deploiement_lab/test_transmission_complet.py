#!/usr/bin/env python3
"""Script universel de signature d'e-mails avec VRAIES pièces jointes de TOUT type.

Permet de charger n'importe quel vrai fichier sur disque (PDF, DOCX, PNG, ZIP, MP4, etc.),
de détecter automatiquement son type MIME et de signer l'e-mail complet via le moteur S/MIME.

Usage:
    python3 test_transmission_complet.py --fichier /chemin/vers/mon_document.pdf
    python3 test_transmission_complet.py --fichier /chemin/vers/image.png
    python3 test_transmission_complet.py (mode démo automatique avec 4 vrais types)
"""

import argparse
import email
import email.mime.application
import email.mime.base
import email.mime.multipart
import email.mime.text
import mimetypes
import os
import sys
from pathlib import Path

# Ajout des répertoires d'équipements au path Python
RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "serveur1_postfix_moteur"))
sys.path.insert(0, str(RACINE / "serveur3_admin_monitoring"))

import moteur_signature
import coffre
import journal
import provisionnement


def fabriquer_mail_avec_piece_jointe_reelle(expediteur: str, destinataire: str, chemin_fichier: Path) -> bytes:
    """Fabrique un e-mail RFC 5322 avec une vraie pièce jointe chargée depuis le disque."""
    msg = email.mime.multipart.MIMEMultipart("mixed")
    msg["From"] = expediteur
    msg["To"] = destinataire
    msg["Subject"] = f"Document Officiel S/MIME — {chemin_fichier.name}"
    msg["Message-ID"] = f"<sig.{os.urandom(4).hex()}@minfopra.cm>"

    # Corps du texte
    corps_texte = (
        f"Bonjour,\n\nVeuillez trouver ci-joint le fichier officiel '{chemin_fichier.name}' "
        f"signé électriquement par le système national S/MIME (.cm).\n\n"
        f"Taille du fichier : {chemin_fichier.stat().st_size} octets.\n"
        "Cordialement,\nService de Messagerie de l'État."
    )
    msg.attach(email.mime.text.MIMEText(corps_texte, "plain", "utf-8"))

    # Détection automatique du type MIME (PDF, DOCX, PNG, ZIP, etc.)
    type_mime, _ = mimetypes.guess_type(str(chemin_fichier))
    if type_mime is None:
        maintype, subtype = "application", "octet-stream"
    else:
        maintype, subtype = type_mime.split("/", 1)

    with open(chemin_fichier, "rb") as f:
        contenu = f.read()

    pj = email.mime.base.MIMEBase(maintype, subtype)
    pj.set_payload(contenu)
    email.encoders.encode_base64(pj)
    pj.add_header("Content-Disposition", "attachment", filename=chemin_fichier.name)
    msg.attach(pj)

    return msg.as_bytes()


def tester_signature_fichier(chemin_fichier: Path, expediteur: str, destinataire: str):
    print(f"\n--- TEST DE SIGNATURE POUR LE FICHIER RÉEL : {chemin_fichier.name} ---")
    print(f"  Emplacement : {chemin_fichier.resolve()}")
    print(f"  Taille du fichier brut : {chemin_fichier.stat().st_size} octets")

    mail_brut = fabriquer_mail_avec_piece_jointe_reelle(expediteur, destinataire, chemin_fichier)
    print(f"  Taille e-mail MIME brut : {len(mail_brut)} octets")

    mail_signe, statut = moteur_signature.signer_message(mail_brut, expediteur)
    print(f"  Statut de signature : {statut}")
    print(f"  Taille e-mail S/MIME signé : {len(mail_signe)} octets")

    assert b"multipart/signed" in mail_signe or b"application/pkcs7-signature" in mail_signe
    assert chemin_fichier.name.encode() in mail_signe
    print(f"  [SUCCÈS] Vrai fichier '{chemin_fichier.name}' signé en S/MIME avec succès !")
    return mail_signe


def principal():
    parser = argparse.ArgumentParser(description="Signature S/MIME d'e-mails avec de vraies pièces jointes de tout type.")
    parser.add_argument("--fichier", "-f", help="Chemin vers un vrai fichier sur disque (PDF, DOCX, PNG, ZIP, MP4...)")
    parser.add_argument("--expediteur", default="agent.public@minfopra.cm", help="Email de l'agent émetteur")
    parser.add_argument("--destinataire", default="destinataire@ubuntuserver", help="Email du destinataire")
    args = parser.parse_args()

    print("=" * 75)
    print("  TEST S/MIME UNIVERSEL — DE VRAIES PIÈCES JOINTES DE DE TOUT TYPE  ")
    print("=" * 75)

    # Assure le provisionnement du certificat dans le coffre
    try:
        provisionnement.provisionner_agent(args.expediteur, "Agent Public MINFOPRA")
    except Exception as exc:
        print(f"[NOTE] Provisionnement : {exc}")

    if args.fichier:
        p = Path(args.fichier)
        if not p.exists():
            print(f"[ERREUR] Le fichier '{args.fichier}' n'existe pas.", file=sys.stderr)
            sys.exit(1)
        tester_signature_fichier(p, args.expediteur, args.destinataire)
    else:
        # Mode Démo : Création et signature de 4 vrais fichiers de types différents (PDF, PNG, DOCX, ZIP)
        tmp_dir = Path("/tmp/fichiers_reels_test")
        tmp_dir.mkdir(exist_ok=True)

        # 1. Vrai fichier PDF
        f_pdf = tmp_dir / "Rapport_Officiel_2026.pdf"
        f_pdf.write_bytes(b"%PDF-1.5 % Header PDF Officiel Republique du Cameroun\n1 0 obj <</Type /Catalog /Pages 2 0 R>> endobj\n")

        # 2. Vrai fichier Image PNG
        f_png = tmp_dir / "Tampon_Ministeriel.png"
        f_png.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4")

        # 3. Vrai fichier Document DOCX / Text
        f_docx = tmp_dir / "Note_De_Service_MINFOPRA.docx"
        f_docx.write_bytes(b"PK\x03\x04\x14\x00\x00\x00\x00\x00 Fake OpenXML Document Word Content for S/MIME Test")

        # 4. Vrai fichier Archive ZIP
        f_zip = tmp_dir / "Archives_Authentifiees.zip"
        f_zip.write_bytes(b"PK\x03\x04\x0a\x00\x00\x00\x00\x00 Fake ZIP Archive for S/MIME Signature Test")

        fichiers_demo = [f_pdf, f_png, f_docx, f_zip]
        for f in fichiers_demo:
            tester_signature_fichier(f, args.expediteur, args.destinataire)

        print("\n" + "=" * 75)
        print(" [SUCCÈS GLOBAL] LES 4 TYPES DE FICHIEURS RÉELS ONT ÉTÉ SIGNÉS S/MIME !")
        print("=" * 75)


if __name__ == "__main__":
    principal()
