#!/usr/bin/env bash
# Script de montage iSCSI / NFS de la Baie de Stockage SAN MSA 2050
# Exécuté sur le SERVEUR 1 pour attacher le coffre de clés et le journal.

set -euo pipefail

SAN_IP="192.168.100.200"
CIBLE_IQN="iqn.2026-07.cm.antic:san-msa2050-signature"
POINT_MONTAGE="/mnt/san/signature"

echo "[SAN] Connexion iSCSI à la baie MSA 2050 ($SAN_IP)..."
iscsiadm -m discovery -t sendtargets -p "$SAN_IP"
iscsiadm -m node -T "$CIBLE_IQN" -p "$SAN_IP" --login

mkdir -p "$POINT_MONTAGE"
mount -t ext4 /dev/disk/by-path/ip-"$SAN_IP":3260-iscsi-"$CIBLE_IQN"-lun-0 "$POINT_MONTAGE"

chown -R filtre:filtre "$POINT_MONTAGE"
echo "[SAN] Coffre et journal montés avec succès sur $POINT_MONTAGE"
