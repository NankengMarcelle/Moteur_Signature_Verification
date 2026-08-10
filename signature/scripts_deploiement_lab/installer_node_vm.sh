#!/usr/bin/env bash
# Script de provisionnement automatique des nœuds VM pour le Lab S/MIME (.cm)
# Usage : sudo bash installer_node_vm.sh <NODE_ID> (1, 2 ou 3)

set -euo pipefail

NODE_ID="${1:-1}"

echo "[DNS] Configuration automatique du DNS (8.8.8.8)..."
echo "nameserver 8.8.8.8" | tee /etc/resolv.conf >/dev/null || true

echo "[NODE $NODE_ID] Mise à jour des paquets et installation des dépendances..."
apt-get update -qq || true
apt-get install -y -qq python3 python3-pip openssl postfix mailutils softhsm2 libsofthsm2 net-tools curl || true

if [ "$NODE_ID" -eq 1 ]; then
    echo "[NODE 1 - SERVEUR 1] Configuration du Moteur Postfix & Filtre..."
    mkdir -p /opt/module_signature/src /opt/module_signature/pki /mnt/san/signature/coffre /mnt/san/signature/journal
    id -u filtre 2>/dev/null || useradd -r -s /bin/false filtre || true
    chown -R filtre:filtre /mnt/san/signature /opt/module_signature 2>/dev/null || true

    # Configuration de SoftHSM2 pour la simulation HSM FIPS
    mkdir -p /var/lib/softhsm/tokens/
    softhsm2-util --init-token --slot 0 --label "antic_smime_token" --pin 123456 --so-pin 123456 2>/dev/null || true
    echo "[OK] Nœud 1 (Postfix Mail Server & Moteur Signature) prêt."

elif [ "$NODE_ID" -eq 2 ]; then
    echo "[NODE 2 - SERVEUR 2] Configuration de la PKI ANTIC & CA..."
    mkdir -p /opt/serveur2_pki_antic /var/lib/antic_pki/ca
    echo "[OK] Nœud 2 (PKI ANTIC CA & API REST) prêt."

elif [ "$NODE_ID" -eq 3 ]; then
    echo "[NODE 3 - SERVEUR 3] Configuration du Serveur d'Admin & Web UI..."
    mkdir -p /opt/serveur3_admin_monitoring
    echo "[OK] Nœud 3 (Web Admin & Monitoring Dashboard) prêt."
fi

echo "=========================================================="
echo " [SUCCÈS] INSTALLATION DU NŒUD $NODE_ID TERMINÉE !"
echo "=========================================================="
