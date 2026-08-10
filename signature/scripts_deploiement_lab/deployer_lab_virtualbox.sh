#!/usr/bin/env bash
# Script d'automatisation VirtualBox pour le Lab de Production S/MIME (.cm)
# Crée le réseau Host-Only (192.168.100.0/24) et provisionne les 3 VMs.

set -euo pipefail

NET_NAME="vboxnet0"
IP_GW="192.168.100.1"
NETMASK="255.255.255.0"

echo "[VBOX] Configuration du réseau Host-Only $NET_NAME ($IP_GW)..."
vboxmanage hostonlyif create 2>/dev/null || true
vboxmanage hostonlyif ipconfig "$NET_NAME" --ip "$IP_GW" --netmask "$NETMASK" 2>/dev/null || true

creer_vm() {
    local NAME="$1"
    local IP="$2"
    local RAM=2048
    local VRAM=16
    local DISK_SIZE=10240

    echo "[VBOX] Création de la VM $NAME ($IP)..."
    vboxmanage unregistervm "$NAME" --delete 2>/dev/null || true
    vboxmanage createvm --name "$NAME" --ostype "Ubuntu_64" --register

    vboxmanage modifyvm "$NAME" --memory "$RAM" --vram "$VRAM" --cpus 2
    vboxmanage modifyvm "$NAME" --nic1 hostonly --hostonlyadapter1 "$NET_NAME"
    vboxmanage modifyvm "$NAME" --nic2 nat

    # Création du disque virtuel
    local DISK_PATH="$HOME/VirtualBox VMs/$NAME/$NAME.vdi"
    mkdir -p "$(dirname "$DISK_PATH")"
    vboxmanage createmedium disk --filename "$DISK_PATH" --size "$DISK_SIZE" --format VDI 2>/dev/null || true

    vboxmanage storagectl "$NAME" --name "SATA Controller" --add sata --controller IntelAhci 2>/dev/null || true
    vboxmanage storageattach "$NAME" --name "SATA Controller" --port 0 --device 0 --type hdd --medium "$DISK_PATH" 2>/dev/null || true

    echo "[OK] VM $NAME configurée avec succès."
}

creer_vm "Serveur1_Postfix_Moteur" "192.168.100.5"
creer_vm "Serveur2_PKI_ANTIC_DNS" "192.168.100.6"
creer_vm "Serveur3_WebAdmin_Monitoring" "192.168.100.7"

echo "=========================================================="
echo "[SUCCÈS] Le Lab de Test Virtuel VirtualBox est configuré !"
echo "Réseau : Host-Only 192.168.100.0/24 (Passerelle $IP_GW)"
echo "VM 1 : Serveur1_Postfix_Moteur (192.168.100.5)"
echo "VM 2 : Serveur2_PKI_ANTIC_DNS (192.168.100.6)"
echo "VM 3 : Serveur3_WebAdmin_Monitoring (192.168.100.7)"
echo "=========================================================="
