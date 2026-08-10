#!/usr/bin/env python3
"""Interface d'administration en ligne de commande du module de signature.

Permet la gestion complète des agents publics sans passer par l'interface web.

Usage :
    python3 admin.py --creer <email> "<Nom>" [--emettre]
    python3 admin.py --emettre <email>
    python3 admin.py --lister
    python3 admin.py --revoquer <email>
    python3 admin.py --infos <email>

Exemples :
    python3 admin.py --creer agent1@minfopra.cm "Agent Public Un" --emettre
    python3 admin.py --emettre agent2@minfi.cm
    python3 admin.py --lister
"""

import argparse
import sys
from pathlib import Path

# Ajouter le dossier admin/ et le dossier src/ au chemin de recherche
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import certificats
import config
from domaines import EmailDomaineInvalide
from provisionnement import ErreurProvisionnement, provisionner_agent, revoquer_agent


def cmd_creer(args):
    """Crée un agent dans la base et optionnellement émet ses clés/certificat."""
    try:
        import utilisateurs
        u = utilisateurs.creer_utilisateur(args.email, args.nom or args.email)
        print(f"[OK] Agent créé dans la base : {u.email} ({u.nom})")
    except Exception as exc:
        print(f"[AVERT] Base : {exc}")

    if args.emettre:
        _emettre_cles(args.email, args.nom or args.email)


def cmd_emettre(args):
    """Émet la paire de clés et le certificat S/MIME pour un agent existant."""
    _emettre_cles(args.email, args.email)


def _emettre_cles(email: str, nom: str):
    import pwd
    import shutil
    try:
        dossier = provisionner_agent(email, nom)

        # Appliquer chown filtre:filtre pour que le filtre Postfix puisse lire les clés
        try:
            info = pwd.getpwnam("filtre")
            uid, gid = info.pw_uid, info.pw_gid
            shutil.chown(dossier, user="filtre", group="filtre")
            for fichier in dossier.iterdir():
                shutil.chown(fichier, user="filtre", group="filtre")
            print(f"[OK] Permissions appliquées : filtre:filtre sur {dossier.name}/")
        except (KeyError, PermissionError) as exc:
            print(f"[AVERT] chown impossible ({exc}) — exécutez manuellement :")
            print(f"        sudo chown -R filtre:filtre {dossier}")

        print(f"[OK] Clés et certificat générés dans : {dossier}")
        print(f"     cle.pem  (600) : {dossier / 'cle.pem'}")
        print(f"     cert.pem       : {dossier / 'cert.pem'}")
    except ErreurProvisionnement as exc:
        print(f"[ERREUR] Provisionnement : {exc}", file=sys.stderr)
        sys.exit(1)



def cmd_lister(args):
    """Liste tous les agents enregistrés et leur statut de certificat."""
    try:
        import utilisateurs
        agents = utilisateurs.lister(args.filtre or "")
    except Exception as exc:
        # Fallback : lire directement le coffre si la BD est indisponible
        print(f"[AVERT] Base indisponible ({exc}), lecture directe du coffre.")
        agents = _lister_depuis_coffre()

    if not agents:
        print("Aucun agent enregistré.")
        return

    print(f"{'EMAIL':<35} {'NOM':<25} {'CERTIFICAT'}")
    print("-" * 80)
    for a in agents:
        try:
            statut = a.statut_cert
        except AttributeError:
            statut = "?"
        print(f"{a.email:<35} {a.nom:<25} {statut}")


def _lister_depuis_coffre():
    """Retourne une liste simplifiée depuis le coffre (sans base de données)."""
    from dataclasses import dataclass

    @dataclass
    class AgentSimple:
        email: str
        nom: str
        statut_cert: str

    agents = []
    if not config.COFFRE_DIR.is_dir():
        return agents
    for dossier in sorted(config.COFFRE_DIR.iterdir()):
        if dossier.is_dir() and "@" in dossier.name:
            etat = certificats.analyser_certificat(dossier.name)
            agents.append(AgentSimple(
                email=dossier.name,
                nom=dossier.name.split("@")[0].replace(".", " ").title(),
                statut_cert=etat.statut,
            ))
    return agents


def cmd_revoquer(args):
    """Révoque le certificat d'un agent et régénère la CRL."""
    try:
        revoquer_agent(args.email)
        print(f"[OK] Certificat de {args.email} révoqué. CRL mise à jour.")
    except ErreurProvisionnement as exc:
        print(f"[ERREUR] Révocation : {exc}", file=sys.stderr)
        sys.exit(1)


def cmd_infos(args):
    """Affiche les détails du certificat d'un agent."""
    etat = certificats.analyser_certificat(args.email)
    print(f"Email      : {args.email}")
    print(f"Statut     : {etat.statut}")
    print(f"Détail     : {etat.detail}")
    dossier = config.COFFRE_DIR / args.email
    if dossier.is_dir():
        for f in sorted(dossier.iterdir()):
            print(f"Fichier    : {f.name}  ({oct(f.stat().st_mode)[-3:]})")


def main():
    parser = argparse.ArgumentParser(
        prog="admin.py",
        description="Administration du module de signature S/MIME (.cm)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples :
  sudo python3 admin.py creer agent1@minfopra.cm "Agent Public Un" --emettre
  sudo python3 admin.py emettre agent2@minfi.cm
  sudo python3 admin.py lister
  sudo python3 admin.py revoquer agent1@minfopra.cm
  sudo python3 admin.py infos agent1@minfopra.cm
""",
    )
    sous = parser.add_subparsers(dest="commande", required=True)

    # --- creer ---
    p_creer = sous.add_parser("creer", help="Créer un agent (+ émettre les clés avec --emettre)")
    p_creer.add_argument("email", help="Adresse e-mail de l'agent (.cm)")
    p_creer.add_argument("nom", nargs="?", default="", help="Nom complet de l'agent")
    p_creer.add_argument("--emettre", action="store_true", help="Générer la paire de clés et le certificat")
    p_creer.set_defaults(func=cmd_creer)

    # --- emettre ---
    p_emet = sous.add_parser("emettre", help="Générer les clés/certificat pour un agent")
    p_emet.add_argument("email", help="Adresse e-mail de l'agent (.cm)")
    p_emet.add_argument("nom", nargs="?", default="", help="Nom complet (optionnel)")
    p_emet.set_defaults(func=cmd_emettre)

    # --- lister ---
    p_list = sous.add_parser("lister", help="Lister tous les agents enregistrés")
    p_list.add_argument("filtre", nargs="?", default="", help="Filtre optionnel (email ou nom)")
    p_list.set_defaults(func=cmd_lister)

    # --- revoquer ---
    p_rev = sous.add_parser("revoquer", help="Révoquer le certificat d'un agent")
    p_rev.add_argument("email", help="Adresse e-mail de l'agent")
    p_rev.set_defaults(func=cmd_revoquer)

    # --- infos ---
    p_inf = sous.add_parser("infos", help="Afficher les informations de certificat d'un agent")
    p_inf.add_argument("email", help="Adresse e-mail de l'agent")
    p_inf.set_defaults(func=cmd_infos)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

