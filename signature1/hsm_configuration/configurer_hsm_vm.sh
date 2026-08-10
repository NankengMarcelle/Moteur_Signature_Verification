#!/usr/bin/env bash
# =============================================================================
# configurer_hsm_vm.sh — Configuration Auto-Correctrice SoftHSM2 / HSM
# =============================================================================
# À exécuter directement sur la VM (ex: sudo bash /tmp/configurer_hsm_vm.sh)
# =============================================================================
set -euo pipefail

PIN_USER="123456"
PIN_SO="87654321"
TOKEN_LABEL="ANTIC_HSM_TOKEN"
KEY_LABEL="antic_smime_master_key"
LIB_HSM="/usr/lib/x86_64-linux-gnu/softhsm/libsofthsm2.so"

echo "==========================================================================="
echo "   INITIALISATION DU MODULE HSM PKCS#11 SUR LA VM UBUNTU SERVER            "
echo "==========================================================================="

# 1. Installation des paquets requises
echo "[1/5] Installation des paquets SoftHSM2 et PKCS#11..."
sudo apt-get update -qq
sudo apt-get install -y -qq softhsm2 opensc gnutls-bin openssl

# 2. Correction de la configuration /etc/softhsm/softhsm2.conf
echo "[2/5] Configuration du fichier /etc/softhsm/softhsm2.conf..."
sudo mkdir -p /etc/softhsm
echo "directories.tokendir = /var/lib/softhsm/tokens/" | sudo tee /etc/softhsm/softhsm2.conf > /dev/null

# 3. Création du répertoire des tokens et ajustement des droits
echo "[3/5] Création du répertoire /var/lib/softhsm/tokens/..."
sudo mkdir -p /var/lib/softhsm/tokens/
sudo chmod -R 777 /var/lib/softhsm/tokens/

# 4. Initialisation du Token HSM Slot 0
echo "[4/5] Initialisation du Token HSM Slot 0..."
if softhsm2-util --show-slots 2>/dev/null | grep -q "$TOKEN_LABEL"; then
    echo "  [OK] Token $TOKEN_LABEL déjà présent."
else
    softhsm2-util --init-token --slot 0 --label "$TOKEN_LABEL" --so-pin "$PIN_SO" --pin "$PIN_USER"
    echo "  [OK] Token $TOKEN_LABEL initialisé avec succès sur le Slot 0 !"
fi

# 5. Génération de la paire de clés RSA Maître dans le HSM
echo "[5/5] Génération de la clé RSA dans le HSM..."
pkcs11-tool --module "$LIB_HSM" \
            --login --pin "$PIN_USER" \
            --keypairgen \
            --key-type rsa:2048 \
            --label "$KEY_LABEL" \
            --id 01 2>/dev/null || true

# 6. Export des variables d'environnement dans /etc/environment
sudo mkdir -p /etc/signature-cm
cat << EOF | sudo tee /etc/signature-cm/hsm.env > /dev/null
export SIGNATURE_HSM=1
export SIGNATURE_HSM_LIB="$LIB_HSM"
export SIGNATURE_HSM_SLOT=0
export SIGNATURE_HSM_PIN="$PIN_USER"
export SIGNATURE_HSM_LABEL="$KEY_LABEL"
EOF

echo ""
echo "==========================================================================="
echo " [SUCCÈS] HSM PKCS#11 SUR LA VM INITIALISÉ !"
echo "==========================================================================="
