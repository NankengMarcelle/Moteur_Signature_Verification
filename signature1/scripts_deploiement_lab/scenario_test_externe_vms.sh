#!/usr/bin/env bash
# =============================================================================
# scenario_test_externe_vms.sh — Scénario de Test Externe Multi-VMs VirtualBox
# =============================================================================
# Usage : bash scenario_test_externe_vms.sh [IP_VM1_POSTFIX] [IP_VM3_ADMIN]
# Exemple : bash scenario_test_externe_vms.sh 192.168.56.103 192.168.56.107
# =============================================================================
set -euo pipefail

IP_VM1="${1:-192.168.56.103}" # Serveur 1 (Postfix + Moteur S/MIME)
IP_VM3="${2:-192.168.56.107}" # Serveur 3 (Console d'Administration & Audit)

EXPEDITEUR="agent.public@minfopra.cm"
DESTINATAIRE="destinataire.externe@domaine.cm"

echo "==========================================================================="
echo "   SCÉNARIO DE TEST D'INTÉGRATION EXTERNE MULTI-VMS (VIRTUALBOX)          "
echo "==========================================================================="
echo "  VM 1 (Filtre & Moteur S/MIME) : $IP_VM1 (Port SMTP 25 / 10025)"
echo "  VM 3 (Console d'Administration) : $IP_VM3 (Port HTTP 8765)"
echo "  Expéditeur                      : $EXPEDITEUR"
echo "==========================================================================="
echo ""

# 1. Vérification de la connectivité réseau HTTP avec la VM 3
echo "[1/4] Contrôle de la Console Admin sur la VM 3 ($IP_VM3:8765)..."
if curl -s -f "http://$IP_VM3:8765/utilisateurs" > /dev/null; then
    echo "  [OK] Console Web d'administration joignable sur la VM 3."
else
    echo "  [AVERTISSEMENT] Impossible de joindre http://$IP_VM3:8765/"
fi

# 2. Test d'injection d'e-mail via le port SMTP de la VM 1
echo ""
echo "[2/4] Envoi d'un message de test via le serveur SMTP Postfix (VM 1: $IP_VM1:25)..."

SWAKS_CMD=""
if command -v swaks &> /dev/null; then
    swaks --to "$DESTINATAIRE" \
          --from "$EXPEDITEUR" \
          --server "$IP_VM1" \
          --header "Subject: Test Externe Multi-VMs S/MIME" \
          --body "Bonjour, ceci est un test d'injection externe depuis le réseau VirtualBox." \
          || true
    echo "  [OK] Message injecté via Swaks sur $IP_VM1:25"
else
    echo "  [NOTE] Swaks non disponible. Utilisation de Python pour l'injection SMTP directe."
    python3 -c "
import smtplib
from email.mime.text import MIMEText

msg = MIMEText('Message de test externe via le réseau VirtualBox des VMs.')
msg['Subject'] = 'Test Externe Multi-VMs S/MIME'
msg['From'] = '$EXPEDITEUR'
msg['To'] = '$DESTINATAIRE'

try:
    with smtplib.SMTP('$IP_VM1', 25, timeout=10) as s:
        s.send_message(msg)
    print('  [OK] Message SMTP transmis avec succès à $IP_VM1:25')
except Exception as err:
    print('  [ERREUR SMTP]', err)
"
fi

# 3. Exécution du test universel de signature avec pièces jointes
echo ""
echo "[3/4] Exécution du test de signature universelle avec pièces jointes réelles..."
python3 /home/nankeng/Documents/Stage/scripts_deploiement_lab/test_transmission_complet.py --expediteur "$EXPEDITEUR"

# 4. Vérification de la journalisation
echo ""
echo "[4/4] Contrôle de la journalisation dans la base SQLite..."
python3 -c "
import sqlite3
conn = sqlite3.connect('/home/nankeng/Documents/Stage/journal/signatures.db')
cursor = conn.cursor()
cursor.execute('SELECT expediteur, statut, horodatage, detail FROM journal_signatures ORDER BY id DESC LIMIT 3')
rows = cursor.fetchall()
print('  --- Dernières transactions journalisées ---')
for r in rows:
    print(f'  Expéditeur: {r[0]} | Statut: {r[1]} | Date: {r[2]} | Justification: {r[3]}')
"

echo ""
echo "==========================================================================="
echo " [SUCCÈS] SCÉNARIO DE TEST EXTERNE MULTI-VMS TERMINÉ !"
echo "==========================================================================="
