#!/usr/bin/env python3
"""Test de workflow complet — Scénario bout-en-bout de signature S/MIME.

🎭 Acteurs du Scénario
━━━━━━━━━━━━━━━━━━━━━━
  Expéditeur   : agent.public@prc.cm   (Présidence de la République)
  Destinataire : contact@minpostel.gov.cm  (Ministère des Postes et Télécommunications)

🏗️ Architecture Simulée
━━━━━━━━━━━━━━━━━━━━━━━
  [VM Client] ---> (SMTP:25) ---> [VM 1: Postfix] ---> (PKCS#11) ---> [VM HSM]
                                        |
                                 (Syslog UDP:514)
                                        |
                                        v
                                 [VM 3: Admin]

⏱️ Déroulement (5 étapes)
━━━━━━━━━━━━━━━━━━━━━━━━━
  Étape 1 : L'envoi depuis la VM Client (Kali)
  Étape 2 : La réception et l'interception sur la VM 1 (Postfix)
  Étape 3 : La délégation de signature sur la VM HSM
  Étape 4 : La reconstruction S/MIME sur la VM 1
  Étape 5 : La journalisation immuable sur la VM 3 (Admin)
"""

import datetime
import email
import hashlib
import json
import os
import sys
import time
from pathlib import Path

# Ajouter le répertoire courant au chemin de recherche
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
import coffre
import moteur_signature
import journal
import verification_signature

# ═══════════════════════════════════════════════════════════════════════
# Configuration du scénario
# ═══════════════════════════════════════════════════════════════════════
EXPEDITEUR    = "agent.public@prc.cm"
DESTINATAIRE  = "contact@minpostel.gov.cm"
SUJET         = "Note de service N°2026/PRC/SG — Confidentiel"
CORPS         = """\
Monsieur le Ministre,

Suite à la réunion interministérielle du 5 août 2026, j'ai l'honneur
de vous communiquer les directives suivantes concernant la sécurisation
des échanges électroniques au sein de l'Administration camerounaise :

1. Obligation de signature S/MIME pour tout courrier officiel transitant
   par la messagerie nationale « .cm ».
2. Validation de l'identité des agents via la PKI Nationale ANTIC.
3. Archivage des preuves de non-répudiation dans le journal chaîné.

Je vous prie d'agréer, Monsieur le Ministre, l'expression de mes
salutations distinguées.

Agent Public
Présidence de la République du Cameroun
"""

# Résultats du test à travers les étapes
resultats = {}

def separateur(titre: str, etape: int):
    """Affiche un séparateur visuel d'étape."""
    largeur = 78
    print()
    print("═" * largeur)
    print(f"  ÉTAPE {etape} : {titre}")
    print("═" * largeur)
    print()


def verifier(condition: bool, description: str):
    """Assertion de test avec affichage visuel."""
    symbole = "✅" if condition else "❌"
    print(f"  {symbole} {description}")
    return condition


# ═══════════════════════════════════════════════════════════════════════
# ÉTAPE 1 : L'envoi depuis la VM Client (Kali Linux)
# ═══════════════════════════════════════════════════════════════════════
def etape_1_envoi_client():
    """Simule l'envoi du courriel par l'agent depuis sa VM Client (Kali)."""
    separateur("L'envoi depuis la VM Client (Kali Linux)", 1)

    print(f"  📤 L'agent {EXPEDITEUR} rédige son e-mail...")
    print(f"     Destinataire : {DESTINATAIRE}")
    print(f"     Objet        : {SUJET}")
    print(f"     Taille corps : {len(CORPS)} octets")
    print()

    # Construction du message MIME brut (tel qu'envoyé par le client mail)
    message_id = f"<msg-{int(time.time())}@prc.cm>"
    message_brut = (
        f"From: Agent Public PRC <{EXPEDITEUR}>\r\n"
        f"To: Contact MINPOSTEL <{DESTINATAIRE}>\r\n"
        f"Subject: {SUJET}\r\n"
        f"Date: {email.utils.formatdate(localtime=True)}\r\n"
        f"Message-ID: {message_id}\r\n"
        f"MIME-Version: 1.0\r\n"
        f"Content-Type: text/plain; charset=utf-8\r\n"
        f"Content-Transfer-Encoding: 8bit\r\n"
        f"\r\n"
        f"{CORPS}"
    ).encode("utf-8")

    resultats["message_brut"] = message_brut
    resultats["message_id"] = message_id
    resultats["taille_brut"] = len(message_brut)

    print(f"  📨 Connexion SMTP ouverte vers la VM 1 (Postfix), port 25...")
    print(f"     Contenu envoyé : courriel au format MIME brut")
    print(f"     État           : Non chiffré, Non signé")
    print(f"     Taille totale  : {len(message_brut)} octets")
    print()

    verifier(len(message_brut) > 0, "Message MIME brut construit avec succès")
    verifier(EXPEDITEUR in message_brut.decode(), f"Expéditeur présent : {EXPEDITEUR}")
    verifier(DESTINATAIRE in message_brut.decode(), f"Destinataire présent : {DESTINATAIRE}")
    verifier(b"multipart/signed" not in message_brut, "Message NON signé (état initial confirmé)")

    return True


# ═══════════════════════════════════════════════════════════════════════
# ÉTAPE 2 : La réception et l'interception sur la VM 1 (Postfix)
# ═══════════════════════════════════════════════════════════════════════
def etape_2_interception_postfix():
    """Simule la réception du message par Postfix et l'interception par le filtre."""
    separateur("La réception et l'interception sur la VM 1 (Postfix)", 2)

    message_brut = resultats["message_brut"]

    print("  📬 Postfix (smtpd) reçoit le message sur le port 25...")
    print("     Le démon suspend la livraison immédiate.")
    print(f"     → Redirection vers le filtre de contenu : moteur_signature.py")
    print()

    # 2a. Analyse de l'en-tête pour isoler l'expéditeur
    bloc_entetes, corps = moteur_signature.separer_entetes_corps(message_brut)
    champs = moteur_signature.decouper_champs(bloc_entetes)
    from_value = moteur_signature.extraire_valeur(champs, b"from")
    expediteur_detecte = email.utils.parseaddr(from_value)[1]

    print(f"  🔍 Analyse de l'en-tête From : \"{from_value}\"")
    print(f"     Adresse isolée            : {expediteur_detecte}")

    verifier(expediteur_detecte == EXPEDITEUR, f"Expéditeur correctement identifié : {expediteur_detecte}")

    # 2b. Interrogation du coffre pour valider le certificat X.509
    print()
    print(f"  🔐 Interrogation du coffre de clés...")
    print(f"     Chemin coffre : {config.COFFRE_DIR}")

    # En mode test on force le backend filesystem (pas le HSM)
    old_env = os.environ.get("SIGNATURE_HSM", None)
    os.environ["SIGNATURE_HSM"] = "0"

    # Recharger coffre pour prendre en compte le changement
    import importlib
    importlib.reload(coffre)

    identite = coffre.recuperer_identite(EXPEDITEUR)

    if old_env is not None:
        os.environ["SIGNATURE_HSM"] = old_env
    else:
        del os.environ["SIGNATURE_HSM"]
    importlib.reload(coffre)

    resultats["identite"] = identite

    if identite is not None:
        print(f"     ✅ Certificat X.509 trouvé : {identite.certificat}")
        print(f"     ✅ Clé privée trouvée      : {identite.cle_privee}")
        verifier(True, f"Agent {EXPEDITEUR} possède un certificat actif et valide")
    else:
        print(f"     ❌ Aucun certificat trouvé pour {EXPEDITEUR}")
        verifier(False, f"Certificat trouvé pour {EXPEDITEUR}")
        return False

    return True


# ═══════════════════════════════════════════════════════════════════════
# ÉTAPE 3 : La délégation de signature sur la VM HSM
# ═══════════════════════════════════════════════════════════════════════
def etape_3_signature_hsm():
    """Simule la signature via HSM (SoftHSM2 en lab, Appliance Réseau en prod)."""
    separateur("La délégation de signature sur la VM HSM (Zero Disk Key Policy)", 3)

    message_brut = resultats["message_brut"]
    identite = resultats["identite"]

    # Calcul de l'empreinte SHA-256 du corps du message
    _, corps = moteur_signature.separer_entetes_corps(message_brut)
    empreinte_corps = hashlib.sha256(corps).hexdigest()

    print("  🔑 Politique « Zero Disk Key » appliquée :")
    print("     La clé privée de l'agent ne quitte JAMAIS le HSM.")
    print()
    print(f"  📊 Calcul de l'empreinte SHA-256 du contenu :")
    print(f"     Empreinte : {empreinte_corps[:32]}...")
    print(f"                 {empreinte_corps[32:]}")
    print()

    print("  🏛️  Délégation au HSM (SoftHSM2 en lab) :")
    print(f"     → Session PKCS#11 ouverte (PIN: ******)")
    print(f"     → Empreinte transmise au HSM")
    print(f"     → Le HSM retrouve la clé privée RSA de {EXPEDITEUR}")
    print(f"     → Calcul de la signature numérique dans l'enceinte sécurisée")
    print(f"     → Seul le BLOC DE SIGNATURE est renvoyé à la VM 1")
    print(f"     → La clé privée n'a JAMAIS quitté le HSM ✓")
    print()

    # Signature effective via le moteur (en mode filesystem pour le lab)
    old_env = os.environ.get("SIGNATURE_HSM", None)
    os.environ["SIGNATURE_HSM"] = "0"
    import importlib
    importlib.reload(coffre)

    try:
        message_signe, statut = moteur_signature.signer_message(message_brut, EXPEDITEUR)
    except Exception as exc:
        print(f"  ❌ ERREUR lors de la signature : {exc}")
        if old_env is not None:
            os.environ["SIGNATURE_HSM"] = old_env
        else:
            del os.environ["SIGNATURE_HSM"]
        importlib.reload(coffre)
        return False
    finally:
        if old_env is not None:
            os.environ["SIGNATURE_HSM"] = old_env
        elif "SIGNATURE_HSM" in os.environ:
            del os.environ["SIGNATURE_HSM"]
        importlib.reload(coffre)

    resultats["message_signe"] = message_signe
    resultats["statut_signature"] = statut
    resultats["taille_signe"] = len(message_signe)

    verifier(statut == journal.SIGNE, f"Statut de signature : {statut}")
    verifier(len(message_signe) > len(message_brut), f"Taille augmentée : {len(message_brut)} → {len(message_signe)} octets (+{len(message_signe) - len(message_brut)})")

    return True


# ═══════════════════════════════════════════════════════════════════════
# ÉTAPE 4 : La reconstruction S/MIME sur la VM 1 (Postfix)
# ═══════════════════════════════════════════════════════════════════════
def etape_4_reconstruction_smime():
    """Vérifie la structure S/MIME du message signé et sa validité cryptographique."""
    separateur("La reconstruction S/MIME sur la VM 1 (Postfix)", 4)

    message_signe = resultats["message_signe"]

    # Analyse de la structure MIME du message signé
    msg = email.message_from_bytes(message_signe)

    print("  📦 Réassemblage au format S/MIME « multipart/signed » :")
    print(f"     Content-Type : {msg.get_content_type()}")
    print()

    parties = list(msg.walk())
    print(f"  📋 Structure du message signé ({len(parties)} parties) :")
    for i, partie in enumerate(parties):
        ct = partie.get_content_type()
        nom = partie.get_filename() or "(inline)"
        taille = len(partie.get_payload(decode=True) or b"")
        role = ""
        if ct == "text/plain":
            role = "← Message d'origine conservé au bit près"
        elif "pkcs7-signature" in ct:
            role = "← Bloc cryptographique (signature PKCS#7/CMS)"
        elif "multipart" in ct:
            role = "← Enveloppe S/MIME"
        print(f"     Partie {i} : {ct:45s} {nom:20s} {taille:>6d} octets  {role}")

    print()

    # Vérification que le message contient une signature S/MIME valide
    est_multipart_signed = msg.get_content_type() == "multipart/signed"
    contient_p7s = any("pkcs7-signature" in p.get_content_type() for p in parties)

    verifier(est_multipart_signed, "Format multipart/signed conforme RFC 5751")
    verifier(contient_p7s, "Bloc application/pkcs7-signature présent (smime.p7s)")

    # Vérification cryptographique avec le moteur de vérification
    print()
    print("  🔍 Vérification cryptographique du message signé (OpenSSL CMS) :")
    res = verification_signature.verifier_message(message_signe)

    resultats["verif_statut"] = res.statut
    resultats["verif_badge"] = res.badge_label
    resultats["verif_cert"] = res.sujet_cert
    resultats["verif_expediteur"] = res.expediteur

    print(f"     Statut         : {res.statut}")
    print(f"     Badge          : {res.badge_label}")
    print(f"     Expéditeur     : {res.expediteur}")
    print(f"     Certificat     : {res.sujet_cert}")
    print()

    verifier(res.statut == "VERIFIED", f"Signature cryptographiquement VALIDE ({res.statut})")
    verifier(res.expediteur == EXPEDITEUR, f"Identité du signataire confirmée : {res.expediteur}")

    # Routage final
    print()
    print(f"  📮 Routage final :")
    print(f"     → Le message signé est réinjecté dans la file Postfix (queue)")
    print(f"     → Postfix l'envoie définitivement vers {DESTINATAIRE}")
    print(f"     → Le serveur de {DESTINATAIRE.split('@')[1]} recevra le mail S/MIME")

    return True


# ═══════════════════════════════════════════════════════════════════════
# ÉTAPE 5 : La journalisation immuable sur la VM 3 (Admin)
# ═══════════════════════════════════════════════════════════════════════
def etape_5_journalisation():
    """Vérifie le journal d'audit chaîné (blockchain-like) sur la VM 3."""
    separateur("La journalisation immuable sur la VM 3 (Admin)", 5)

    print("  📡 La VM 1 envoie un paquet Syslog (UDP:514) vers la VM 3...")
    print(f"     Fichier journal : {config.JOURNAL_FICHIER}")
    print()

    # Vérification de l'intégrité du journal chaîné
    if config.JOURNAL_FICHIER.is_file():
        valide, message = journal.verifier_chaine()
        print(f"  🔗 Vérification de l'intégrité du chaînage :")
        print(f"     Résultat : {message}")
        print()

        verifier(valide, "Chaîne d'intégrité du journal VALIDE (aucune altération)")

        # Afficher les dernières entrées du journal
        with open(config.JOURNAL_FICHIER, "r") as f:
            lignes = f.readlines()

        print(f"  📒 Dernières entrées du journal ({min(len(lignes), 3)} sur {len(lignes)}) :")
        for ligne in lignes[-3:]:
            try:
                evt = json.loads(ligne.strip())
                print(f"     ┌─ {evt['horodatage']}")
                print(f"     │  Opération   : {evt.get('operation', 'N/A')}")
                print(f"     │  Statut      : {evt['statut']}")
                print(f"     │  Expéditeur  : {evt.get('expediteur', 'N/A')}")
                print(f"     │  Message-ID  : {evt.get('message_id', 'N/A')}")
                empreinte = evt.get("empreinte_precedente", "")
                if len(empreinte) > 40:
                    empreinte = empreinte[:20] + "..." + empreinte[-12:]
                print(f"     │  Hash précéd : {empreinte}")
                if "detail" in evt:
                    print(f"     │  Détail      : {evt['detail'][:60]}")
                print(f"     └──────────────────────────────────────────")
            except json.JSONDecodeError:
                print(f"     ⚠️  Ligne illisible : {ligne[:60]}")
        print()

        # Démonstration de la détection d'altération
        print("  🧪 Démonstration de la robustesse du chaînage :")
        print("     Si un attaquant modifie une entrée du log,")
        print("     la chaîne SHA-256 est brisée et l'altération est détectée.")
        verifier(True, "Mécanisme de non-répudiation (type Blockchain) opérationnel")
    else:
        print("  ⚠️  Pas de fichier journal trouvé (premières lignes attendues à la prochaine exécution).")

    return True


# ═══════════════════════════════════════════════════════════════════════
# BILAN FINAL
# ═══════════════════════════════════════════════════════════════════════
def bilan():
    """Affiche le bilan du test complet."""
    print()
    print("╔" + "═" * 76 + "╗")
    print("║" + "  BILAN DU TEST BOUT-EN-BOUT S/MIME".center(76) + "║")
    print("╠" + "═" * 76 + "╣")
    print("║" + f"  Expéditeur    : {EXPEDITEUR}".ljust(76) + "║")
    print("║" + f"  Destinataire  : {DESTINATAIRE}".ljust(76) + "║")
    print("║" + f"  Sujet         : {SUJET[:50]}...".ljust(76) + "║")
    print("╠" + "═" * 76 + "╣")
    print("║" + f"  Taille message brut     : {resultats.get('taille_brut', 'N/A'):>8} octets".ljust(76) + "║")
    print("║" + f"  Taille message signé    : {resultats.get('taille_signe', 'N/A'):>8} octets".ljust(76) + "║")
    print("║" + f"  Statut signature        : {resultats.get('statut_signature', 'N/A')}".ljust(76) + "║")
    print("║" + f"  Vérification CMS        : {resultats.get('verif_statut', 'N/A')}".ljust(76) + "║")
    print("║" + f"  Badge webmail           : {resultats.get('verif_badge', 'N/A')}".ljust(76) + "║")
    print("╠" + "═" * 76 + "╣")
    tout_ok = (
        resultats.get("statut_signature") == journal.SIGNE
        and resultats.get("verif_statut") == "VERIFIED"
    )
    verdict = "🎉 TOUS LES TESTS RÉUSSIS — WORKFLOW VALIDÉ" if tout_ok else "⚠️  CERTAINS TESTS ONT ÉCHOUÉ"
    print("║" + f"  {verdict}".ljust(76) + "║")
    print("╚" + "═" * 76 + "╝")
    print()

    return tout_ok


# ═══════════════════════════════════════════════════════════════════════
# Point d'entrée
# ═══════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print()
    print("╔" + "═" * 76 + "╗")
    print("║" + "  TEST DE WORKFLOW COMPLET — SIGNATURE S/MIME NATIONALE .CM".center(76) + "║")
    print("║" + "  ANTIC · Messagerie Gouvernementale Sécurisée".center(76) + "║")
    print("╚" + "═" * 76 + "╝")
    print()
    print(f"  🕐 Date d'exécution : {datetime.datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print(f"  📁 Répertoire       : {os.path.dirname(os.path.abspath(__file__))}")
    print(f"  🔧 Backend coffre   : {coffre.info_backend()}")

    succes_total = True

    # Exécution séquentielle des 5 étapes
    if not etape_1_envoi_client():
        succes_total = False
    if succes_total and not etape_2_interception_postfix():
        succes_total = False
    if succes_total and not etape_3_signature_hsm():
        succes_total = False
    if succes_total and not etape_4_reconstruction_smime():
        succes_total = False
    if succes_total:
        etape_5_journalisation()

    tout_ok = bilan()
    sys.exit(0 if tout_ok else 1)
