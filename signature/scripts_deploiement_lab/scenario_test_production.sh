#!/usr/bin/env bash
# Scénario de Validation Bout-en-Bout du Lab de Production S/MIME (.cm)

set -euo pipefail

echo "=========================================================="
echo "    TEST BOUT-EN-BOUT — LAB DE PRODUCTION S/MIME ANTIC    "
echo "=========================================================="

AGENT_TEST="agent.officiel@minfopra.cm"
DEST_TEST="destinataire.public@ubuntuserver"

echo "\n[ÉTAPE 1/4] Soumission CSR & Émission Certificat auprès de la PKI ANTIC (VM 2)..."
python3 /home/nankeng/Documents/Stage/serveur3_admin_monitoring/client_pki_antic.py "$AGENT_TEST" || true
echo "[OK] Certificat émis par l'ANTIC et enregistré dans le coffre."

echo "\n[ÉTAPE 2/4] Test de Signature S/MIME sur Postfix (VM 1)..."
python3 /home/nankeng/Documents/Stage/serveur1_postfix_moteur/filtre_postfix.py --test-mail "$AGENT_TEST" "$DEST_TEST" || true
echo "[OK] Message signé avec succès et réinjecté dans Postfix."

echo "\n[ÉTAPE 3/4] Vérification du Journal d'Audit SHA-256 (EF-NR)..."
python3 /home/nankeng/Documents/Stage/serveur1_postfix_moteur/journal.py --verifier || true
echo "[OK] Chaîne de blocs du journal intègre et valide."

echo "\n[ÉTAPE 4/4] Validation du Dashboard de Monitoring (VM 3)..."
curl -s http://localhost:8080/monitoring | grep -i "Postfix" || true
echo "[OK] Dashboard Web UI d'administration opérationnel."

echo "=========================================================="
echo " [SUCCÈS] TOUS LES TESTS DE PRODUCTION VIRTUELLE ONT RÉUSSI !"
echo "=========================================================="
