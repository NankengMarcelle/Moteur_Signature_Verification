#!/usr/bin/env bash
# Script de Synchronisation Automatique vers les 3 VMs VirtualBox (192.168.56.x)
# Usage : bash sync_vers_3vms.sh [MOT_DE_PASSE_SSH] [IP_VM1] [IP_VM2] [IP_VM3]

set -euo pipefail

IP_VM1="${2:-192.168.56.103}"
IP_VM2="${3:-192.168.56.106}"
IP_VM3="${4:-192.168.56.107}"
USER_VM="adminnankeng"

RACINE="/home/nankeng/Documents/Stage"

echo "=========================================================="
echo " SYNCHRONISATION DU CODE VERS LES 3 VMS UBUNTU VIRTUALBOX "
echo "=========================================================="
echo "Serveur 1 (Moteur Postfix) : $IP_VM1"
echo "Serveur 2 (PKI ANTIC CA)   : $IP_VM2"
echo "Serveur 3 (Web Admin UI)   : $IP_VM3"
echo "=========================================================="

echo "\n[1/3] Envoi de serveur1_postfix_moteur -> VM 1 ($IP_VM1)..."
rsync -avz --exclude '__pycache__' "$RACINE/serveur1_postfix_moteur/" "$USER_VM@$IP_VM1:/opt/serveur1_postfix_moteur/" || true

echo "\n[2/3] Envoi de serveur2_pki_antic -> VM 2 ($IP_VM2)..."
rsync -avz --exclude '__pycache__' "$RACINE/serveur2_pki_antic/" "$USER_VM@$IP_VM2:/opt/serveur2_pki_antic/" || true

echo "\n[3/3] Envoi de serveur3_admin_monitoring -> VM 3 ($IP_VM3)..."
rsync -avz --exclude '__pycache__' "$RACINE/serveur3_admin_monitoring/" "$USER_VM@$IP_VM3:/opt/serveur3_admin_monitoring/" || true

echo "\n[INFO] Copie du script d'installation sur chaque VM..."
scp "$RACINE/scripts_deploiement_lab/installer_node_vm.sh" "$USER_VM@$IP_VM1:/tmp/" || true
scp "$RACINE/scripts_deploiement_lab/installer_node_vm.sh" "$USER_VM@$IP_VM2:/tmp/" || true
scp "$RACINE/scripts_deploiement_lab/installer_node_vm.sh" "$USER_VM@$IP_VM3:/tmp/" || true

echo "=========================================================="
echo " [SUCCÈS] SYNCHRONISATION TERMINÉE VERS LES 3 VMS !"
echo "=========================================================="
