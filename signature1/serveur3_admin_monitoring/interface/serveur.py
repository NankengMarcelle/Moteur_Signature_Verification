#!/usr/bin/env python3
"""Interface web du module de signature — administration et journal.

Modes (SIGNATURE_MODE) :
  demo        — local : composer pédagogique + admin + journal (sans auth)
  production  — VM serveur : admin + journal uniquement, auth HTTP Basic

Usage local :
    ./interface/lancer.sh

Production (installé par deploy/installer.sh) :
    systemctl start signature-cm-interface
    https://... (via reverse proxy interne) ou http://127.0.0.1:8765/
"""

import cgi
import email.utils
import json
import os
import subprocess
import sys
import tempfile
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RACINE = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
TYPES_STATIQUES = {
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".css": "text/css",
    ".js": "application/javascript",
}
sys.path.insert(0, str(RACINE / "src"))
sys.path.insert(0, str(RACINE / "interface"))
sys.path.insert(0, str(RACINE))


from env_loader import charger_fichier_env

charger_fichier_env(
    Path("/etc/signature-cm/env"),
    RACINE / "deploy" / "signature-cm.env",
)

import certificats
import config
import journal
import moteur_signature
import provisionnement
import utilisateurs
from auth import authentification_requise, verifier_en_tete
from domaines import EmailDomaineInvalide, normaliser_email_cm
from modeles import (
    page_admin,
    page_aide,
    page_attribuer_certificat,
    page_composer,
    page_config,
    page_dashboard,
    page_generer_cle,
    page_journal,
    page_monitoring,
    page_resultat_signature,
    page_utilisateurs,
)

sys.path.insert(0, str(RACINE / "src"))
import coffre
import surveillance
import notificateur


def _lire_formulaire(handler: BaseHTTPRequestHandler) -> dict:
    type_contenu = handler.headers.get("Content-Type", "")
    longueur = int(handler.headers.get("Content-Length", 0))
    corps = handler.rfile.read(longueur) if longueur else b""
    if "application/x-www-form-urlencoded" in type_contenu:
        return {k: v[0] for k, v in parse_qs(corps.decode("utf-8")).items()}
    if "multipart/form-data" in type_contenu:
        import io
        form = cgi.FieldStorage(
            fp=io.BytesIO(corps),
            headers=handler.headers,
            environ={"REQUEST_METHOD": "POST"},
        )
        return {k: form.getvalue(k) for k in form.keys()}
    return {}


def _construire_eml(expediteur: str, destinataire: str, sujet: str, corps: str) -> bytes:
    domaine = expediteur.split("@")[-1] if "@" in expediteur else "test.cm"
    msg_id = f"<{uuid.uuid4()}@{domaine}>"
    date = email.utils.formatdate(localtime=True)
    lignes = [
        f"From: {expediteur}",
        f"To: {destinataire}",
        f"Subject: {sujet}",
        f"Date: {date}",
        f"Message-ID: {msg_id}",
        "MIME-Version: 1.0",
        "Content-Type: text/plain; charset=utf-8",
        "Content-Transfer-Encoding: 8bit",
        "",
        corps,
    ]
    return "\r\n".join(lignes).encode("utf-8")


def _verifier_message_signe(contenu: bytes) -> tuple:
    with tempfile.NamedTemporaryFile(suffix=".eml", delete=False) as f:
        f.write(contenu)
        chemin = f.name
    try:
        resultat = subprocess.run(
            [
                config.OPENSSL_BIN, "cms", "-verify",
                "-in", chemin,
                "-CAfile", str(config.CHAINE_PEM),
                "-out", os.devnull,
            ],
            capture_output=True, text=True,
        )
        if resultat.returncode == 0:
            return "VALIDE", "La signature est cryptographiquement valide."
        motif = (resultat.stderr or resultat.stdout).strip().split("\n")[-1]
        return "INVALIDE", motif
    finally:
        os.unlink(chemin)


def _expediteurs_disponibles() -> list:
    if not config.COFFRE_DIR.is_dir():
        return []
    return sorted(d.name for d in config.COFFRE_DIR.iterdir() if d.is_dir())


def _refus_domaine(expediteur: str, destinataire: str, motif: str) -> dict:
    """Réponse UI lorsque Gmail / .com / hors .cm est détecté."""
    brouillon = (
        f"From: {expediteur}\nTo: {destinataire}\n"
        f"(message non créé — adresse hors périmètre .cm)"
    )
    return {
        "expediteur": expediteur,
        "statut_cert": "absent",
        "statut_signature": journal.ERREUR,
        "politique": config.ECHEC_MODE,
        "detail": motif,
        "resume": f"Création refusée : {motif}",
        "verification": "N/A",
        "detail_verif": "",
        "message_original": brouillon,
        "message_signe": brouillon,
    }


def _traiter_signature(formulaire: dict) -> dict:
    expediteur = formulaire.get("expediteur", "").strip()
    destinataire = formulaire.get("destinataire", "").strip()
    sujet = formulaire.get("sujet", "").strip()
    corps = formulaire.get("corps", "")

    try:
        expediteur = normaliser_email_cm(expediteur)
        destinataire = normaliser_email_cm(destinataire)
    except EmailDomaineInvalide as exc:
        return _refus_domaine(expediteur, destinataire, str(exc))

    message_brut = _construire_eml(expediteur, destinataire, sujet, corps)
    etat_cert = certificats.analyser_certificat(expediteur) if expediteur else None
    statut_cert = etat_cert.statut if etat_cert else "absent"

    try:
        resultat, statut_sig = moteur_signature.signer_message(message_brut, expediteur)
    except moteur_signature.ErreurSignature as exc:
        return {
            "expediteur": expediteur,
            "statut_cert": statut_cert,
            "statut_signature": journal.ERREUR,
            "politique": config.ECHEC_MODE,
            "detail": str(exc),
            "resume": f"Échec technique : {exc}",
            "verification": "N/A",
            "detail_verif": "",
            "message_original": message_brut.decode("utf-8", errors="replace"),
            "message_signe": message_brut.decode("utf-8", errors="replace"),
        }

    if statut_sig == journal.NON_SIGNE_CERT_ABSENT:
        resume = "Certificat absent — message transmis NON signé (fail-open)."
        verif, detail_verif = "N/A", "Pas de signature à vérifier."
        message_signe = resultat.decode("utf-8", errors="replace")
    else:
        verif, detail_verif = _verifier_message_signe(resultat)
        if statut_cert == "valide" and verif == "VALIDE":
            resume = "Message signé avec succès. Vérification valide."
        elif statut_cert in ("expire", "revoque"):
            resume = (f"Message signé, mais certificat {statut_cert} — "
                      "la vérification côté destinataire échouera.")
        else:
            resume = f"Message signé (statut certificat : {statut_cert})."
        message_signe = resultat.decode("utf-8", errors="replace")

    return {
        "expediteur": expediteur,
        "statut_cert": statut_cert,
        "statut_signature": statut_sig,
        "politique": config.ECHEC_MODE,
        "detail": etat_cert.detail if etat_cert else "",
        "resume": resume,
        "verification": verif,
        "detail_verif": detail_verif,
        "message_original": message_brut.decode("utf-8", errors="replace"),
        "message_signe": message_signe,
    }


def _lire_journal(lignes_max: int = 200) -> tuple:
    entrees = []
    stats = {"total": 0, "signe": 0, "non_signe": 0, "erreur": 0}
    integrite = (True, "Journal absent ou vide.")

    if config.JOURNAL_FICHIER.is_file():
        brutes = config.JOURNAL_FICHIER.read_text(encoding="utf-8").splitlines()[-lignes_max:]
        for ligne in brutes:
            try:
                e = json.loads(ligne)
            except json.JSONDecodeError:
                continue
            entrees.append(e)
            stats["total"] += 1
            statut = e.get("statut", "")
            if statut == journal.SIGNE:
                stats["signe"] += 1
            elif statut == journal.NON_SIGNE_CERT_ABSENT:
                stats["non_signe"] += 1
            elif statut == journal.ERREUR:
                stats["erreur"] += 1

        valide, message = journal.verifier_chaine()
        integrite = (valide, message)

    entrees.reverse()
    return entrees, integrite, stats


class Gestionnaire(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"[{self.log_date_time_string()}] {args[0]}")

    def _autorise(self) -> bool:
        if not authentification_requise():
            return True
        if verifier_en_tete(self.headers.get("Authorization")):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Signature CM - Administration"')
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"Authentification requise.")
        return False

    def _repondre(self, code: int, html_page: str):
        data = html_page.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _servir_statique(self, chemin: str) -> bool:
        """Sert les fichiers de interface/static/ (logo ANTIC, etc.)."""
        if not chemin.startswith("/static/"):
            return False
        relatif = chemin[len("/static/") :].lstrip("/")
        if not relatif or ".." in relatif or relatif.startswith("/"):
            self.send_response(403)
            self.end_headers()
            return True
        fichier = (STATIC_DIR / relatif).resolve()
        try:
            fichier.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self.send_response(403)
            self.end_headers()
            return True
        if not fichier.is_file():
            self.send_response(404)
            self.end_headers()
            return True
        type_mime = TYPES_STATIQUES.get(fichier.suffix.lower(), "application/octet-stream")
        contenu = fichier.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", type_mime)
        self.send_header("Content-Length", str(len(contenu)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        self.wfile.write(contenu)
        return True

    def do_GET(self):
        chemin = urlparse(self.path).path
        if self._servir_statique(chemin):
            return
        if not self._autorise():
            return

        if chemin in ("/", "/dashboard"):
            entrees, _, _ = _lire_journal()
            donnees_mon = {
                "postfix": surveillance.verifier_postfix(),
                "coffre": surveillance.verifier_coffre(),
                "journal": surveillance.verifier_journal(),
            }
            self._repondre(
                200,
                page_dashboard(
                    utilisateurs.statistiques(),
                    entrees,
                    donnees_mon,
                ),
            )
            return

        if chemin == "/utilisateurs":
            self._repondre(
                200,
                page_utilisateurs(
                    utilisateurs.lister(),
                    utilisateurs.statistiques(),
                ),
            )
            return

        if chemin == "/generer-cle":
            self._repondre(200, page_generer_cle(utilisateurs.lister()))
            return

        if chemin == "/attribuer-certificat":
            self._repondre(200, page_attribuer_certificat(utilisateurs.lister()))
            return

        if chemin == "/config":
            self._repondre(200, page_config(config.ECHEC_MODE))
            return

        if chemin == "/admin":
            self._repondre(200, page_admin(certificats.lister_agents()))
            return

        if chemin == "/journal":
            entrees, integrite, stats = _lire_journal()
            self._repondre(
                200,
                page_journal(
                    entrees,
                    integrite,
                    stats,
                    str(config.JOURNAL_FICHIER),
                ),
            )
            return

        if chemin == "/monitoring":
            donnees_mon = {
                "postfix": surveillance.verifier_postfix(),
                "coffre": surveillance.verifier_coffre(),
                "journal": surveillance.verifier_journal(),
                "alertes_expiration": surveillance.verifier_expiration(),
                "backend_info": coffre.info_backend(),
            }
            self._repondre(200, page_monitoring(donnees_mon))
            return

        if chemin == "/aide":
            self._repondre(200, page_aide())
            return

        self._repondre(404, "<h1>404 Not Found</h1>")

    def do_POST(self):
        if not self._autorise():
            return
        chemin = urlparse(self.path).path
        form = _lire_formulaire(self)

        if chemin == "/signer":
            if config.mode_production():
                self._repondre(403, "<h1>Composer désactivé en production</h1>")
                return
            donnees = _traiter_signature(form)
            self._repondre(200, page_resultat_signature(donnees))
            return

        if chemin == "/utilisateurs/creer":
            email = form.get("email", "")
            nom = form.get("nom", "")
            notes = form.get("notes", "")
            emettre = form.get("emettre_certificat") == "1"
            try:
                utilisateurs.creer_utilisateur(email, nom, notes)
                if emettre:
                    provisionnement.provisionner_agent(email, nom)
                    msg = f"Utilisateur créé et certificat associé : {email}"
                else:
                    msg = (
                        f"Utilisateur créé sans certificat : {email}. "
                        "Vous pourrez l'associer plus tard."
                    )
                self._repondre(
                    200,
                    page_utilisateurs(
                        utilisateurs.lister(),
                        utilisateurs.statistiques(),
                        message=msg,
                    ),
                )
            except (utilisateurs.ErreurUtilisateur, provisionnement.ErreurProvisionnement, connecteur_db.ErreurConnecteurDB) as exc:
                # Si l'utilisateur existe déjà ou une erreur survient, on l'affiche proprement dans la page
                self._repondre(
                    200,
                    page_utilisateurs(
                        utilisateurs.lister(),
                        utilisateurs.statistiques(),
                        erreur=str(exc),
                    ),
                )
            return

        if chemin == "/utilisateurs/associer":
            email = form.get("email", "")
            nom = (form.get("nom") or "").strip()
            try:
                u = utilisateurs.obtenir(email.strip().lower())
                if u is None:
                    raise utilisateurs.ErreurUtilisateur(
                        f"aucun utilisateur enregistré pour {email} — "
                        "créez d'abord le compte"
                    )
                if u.statut_cert != "absent":
                    raise utilisateurs.ErreurUtilisateur(
                        f"{email} possède déjà un certificat ({u.statut_cert})"
                    )
                provisionnement.provisionner_agent(email, nom or u.nom)
                msg = f"Certificat associé à {email}"
                self._repondre(
                    200,
                    page_utilisateurs(
                        utilisateurs.lister(),
                        utilisateurs.statistiques(),
                        message=msg,
                    ),
                )
            except (utilisateurs.ErreurUtilisateur, provisionnement.ErreurProvisionnement) as exc:
                self._repondre(
                    200,
                    page_utilisateurs(
                        utilisateurs.lister(),
                        utilisateurs.statistiques(),
                        erreur=str(exc),
                    ),
                )
            return

        if chemin == "/admin/provisionner":
            try:
                provisionnement.provisionner_agent(form.get("email", ""), form.get("nom", ""))
                msg = f"Certificat créé pour {form.get('email', '')}"
                self._repondre(200, page_admin(certificats.lister_agents(), message=msg))
            except provisionnement.ErreurProvisionnement as exc:
                self._repondre(200, page_admin(certificats.lister_agents(), erreur=str(exc)))
            return

        if chemin == "/admin/revoquer":
            try:
                provisionnement.revoquer_agent(form.get("email", ""))
                msg = f"Certificat révoqué : {form.get('email', '')}"
                # Après révocation, rediriger selon le referer simple : page utilisateurs si présent
                referer = self.headers.get("Referer", "")
                if "/utilisateurs" in referer:
                    self._repondre(
                        200,
                        page_utilisateurs(
                            utilisateurs.lister(),
                            utilisateurs.statistiques(),
                            message=msg,
                        ),
                    )
                else:
                    self._repondre(200, page_admin(certificats.lister_agents(), message=msg))
            except provisionnement.ErreurProvisionnement as exc:
                self._repondre(200, page_admin(certificats.lister_agents(), erreur=str(exc)))
            return

        if chemin == "/admin/expirer":
            if config.mode_production():
                self._repondre(403, "<h1>Action de test indisponible en production</h1>")
                return
            try:
                provisionnement.emettre_certificat_expire(form.get("email", ""), form.get("nom", ""))
                msg = f"Certificat expiré créé : {form.get('email', '')}"
                self._repondre(200, page_admin(certificats.lister_agents(), message=msg))
            except provisionnement.ErreurProvisionnement as exc:
                self._repondre(200, page_admin(certificats.lister_agents(), erreur=str(exc)))
            return

        if chemin == "/generer-cle":
            email = form.get("email", "").strip()
            u = utilisateurs.obtenir(email)
            try:
                if not email or not u:
                    raise provisionnement.ErreurProvisionnement("Veuillez choisir un utilisateur valide présent dans la BD.")
                # Génération EXCLUSIVE de la paire de clés RSA (sans certificat)
                provisionnement.generer_cle_seule(email, u.nom)
                msg = f"Paire de clés RSA générée avec succès (sans certificat) pour l'utilisateur {email}."
                self._repondre(200, page_generer_cle(utilisateurs.lister(), message=msg))
            except Exception as exc:
                self._repondre(200, page_generer_cle(utilisateurs.lister(), erreur=str(exc)))
            return

        if chemin == "/attribuer-certificat":
            email = form.get("email", "").strip()
            u = utilisateurs.obtenir(email)
            try:
                if not email or not u:
                    raise provisionnement.ErreurProvisionnement("Veuillez choisir un utilisateur valide présent dans la BD.")
                # Émission du certificat S/MIME à partir de la clé/CSR existante
                provisionnement.emettre_certificat_seul(email, u.nom)
                msg = f"Certificat S/MIME émis par la PKI et attribué avec succès à {email}."
                self._repondre(200, page_attribuer_certificat(utilisateurs.lister(), message=msg))
            except Exception as exc:
                self._repondre(200, page_attribuer_certificat(utilisateurs.lister(), erreur=str(exc)))
            return

        if chemin == "/config":
            politique = form.get("politique", "fail-open").strip().lower()
            if politique in ("fail-open", "fail-closed"):
                config.ECHEC_MODE = politique
                msg = f"Politique d'envoi mise à jour avec succès : {politique}."
                self._repondre(200, page_config(config.ECHEC_MODE, message=msg))
            else:
                self._repondre(200, page_config(config.ECHEC_MODE, erreur="Politique invalide."))
            return

        if chemin == "/monitoring/notifier":
            email = form.get("email", "")
            if email:
                notificateur.envoyer_notification(email, 30, "Alerte manuelle Web UI")
                msg = f"Email de rappel d'expiration envoyé à {email}"
            else:
                msg = "Adresse email manquante"
            donnees_mon = {
                "postfix": surveillance.verifier_postfix(),
                "coffre": surveillance.verifier_coffre(),
                "journal": surveillance.verifier_journal(),
                "alertes_expiration": surveillance.verifier_expiration(),
                "backend_info": coffre.info_backend(),
            }
            self._repondre(200, page_monitoring(donnees_mon))
            return

        self._repondre(404, "<h1>404 Not Found</h1>")


def main():
    if not config.CHAINE_PEM.is_file() and config.mode_production():
        print("AVERTISSEMENT : chaîne de certification absente dans le coffre (mode initialisation).", file=sys.stderr)

    mode = "PRODUCTION" if config.mode_production() else "DÉMO"
    print(f"Interface [{mode}] : http://{config.INTERFACE_HOTE}:{config.INTERFACE_PORT}/")
    if config.mode_production():
        print("  Pages : Administration (/admin), Journal (/journal)")
        if authentification_requise():
            print(f"  Authentification : utilisateur « {config.ADMIN_UTILISATEUR} »")
        else:
            print("  ATTENTION : définir SIGNATURE_ADMIN_USER et SIGNATURE_ADMIN_PASSWORD")
    else:
        print("  Ctrl+C pour arrêter.")

    serveur = HTTPServer((config.INTERFACE_HOTE, config.INTERFACE_PORT), Gestionnaire)
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt.")
        serveur.server_close()


if __name__ == "__main__":
    main()
