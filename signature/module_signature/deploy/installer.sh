#!/usr/bin/env bash
# =============================================================================
# Installation du module de signature sur la VM de messagerie (production / test).
#
# Usage (en root) :
#   sudo ./deploy/installer.sh
#
# Prérequis : Python 3.8+, OpenSSL, Postfix, utilisateur « filtre » créé.
# =============================================================================
set -euo pipefail

DEPLOY_DIR="$(cd "$(dirname "$0")" && pwd)"
MODULE_SRC="$(dirname "$DEPLOY_DIR")"
INSTALL_ROOT="${SIGNATURE_INSTALL_ROOT:-/opt/module_signature}"
UTILISATEUR="${SIGNATURE_USER:-filtre}"
GROUPE="${SIGNATURE_GROUP:-$UTILISATEUR}"
JOURNAL_DIR="/var/log/signature-cm"
ENV_FILE="/etc/signature-cm/env"

if [[ "$(id -u)" -ne 0 ]]; then
    echo "Exécuter en root : sudo $0" >&2
    exit 1
fi

echo "==> 1/6 Utilisateur de service"
if ! id "$UTILISATEUR" &>/dev/null; then
    useradd -r -s /usr/sbin/nologin -d "$INSTALL_ROOT" "$UTILISATEUR"
fi

echo "==> 2/6 Déploiement des fichiers vers $INSTALL_ROOT"
install -d -m 755 "$INSTALL_ROOT"
rsync -a --delete \
    --exclude 'journal/' \
    --exclude 'coffre/' \
    --exclude 'data/' \
    --exclude 'pki/ca/' \
    --exclude '__pycache__/' \
    --exclude '.git/' \
    "$MODULE_SRC/" "$INSTALL_ROOT/"
install -d -m 700 -o "$UTILISATEUR" -g "$GROUPE" "$INSTALL_ROOT/coffre"
install -d -m 755 -o "$UTILISATEUR" -g "$GROUPE" "$INSTALL_ROOT/pki/ca"
install -d -m 750 -o "$UTILISATEUR" -g "$GROUPE" "$INSTALL_ROOT/data"

echo "==> 3/6 Journal et configuration"
install -d -m 700 -o "$UTILISATEUR" -g "$GROUPE" "$JOURNAL_DIR"
touch "$JOURNAL_DIR/signature.log"
chown "$UTILISATEUR:$GROUPE" "$JOURNAL_DIR/signature.log"
chmod 600 "$JOURNAL_DIR/signature.log"

install -d -m 755 /etc/signature-cm
if [[ ! -f "$ENV_FILE" ]]; then
    install -m 640 -o root -g "$UTILISATEUR" "$DEPLOY_DIR/signature-cm.env" "$ENV_FILE"
else
    echo "    $ENV_FILE existe déjà — conservé"
fi

echo "==> 4/6 Permissions"
chown -R "$UTILISATEUR:$GROUPE" "$INSTALL_ROOT"
find "$INSTALL_ROOT/coffre" -type d -exec chmod 700 {} \; 2>/dev/null || true
find "$INSTALL_ROOT/coffre" -name 'cle.pem' -exec chmod 600 {} \; 2>/dev/null || true
find "$INSTALL_ROOT/coffre" -name 'cert.pem' -exec chmod 644 {} \; 2>/dev/null || true
chmod 755 "$INSTALL_ROOT/src"/*.py
chown root:root "$INSTALL_ROOT/deploy"/*.sh 2>/dev/null || true

echo "==> 5/6 Logrotate"
install -m 644 "$DEPLOY_DIR/logrotate.conf" /etc/logrotate.d/signature-cm

echo "==> 6/6 Durcissement optionnel (append-only sur le journal)"
if command -v chattr &>/dev/null; then
    chattr +a "$JOURNAL_DIR/signature.log" 2>/dev/null && \
        echo "    chattr +a appliqué sur $JOURNAL_DIR/signature.log" || \
        echo "    chattr +a non appliqué (filesystem non supporté ou droits insuffisants)"
fi

echo "==> 7/7 Interface d'administration et journal (production)"
CREDENTIALS="/etc/signature-cm/credentials"
if [[ ! -f "$CREDENTIALS" ]]; then
    MDP_INTERFACE="$(openssl rand -base64 18 | tr -d '/+=' | head -c 16)"
    echo "SIGNATURE_ADMIN_PASSWORD=$MDP_INTERFACE" > "$CREDENTIALS"
    chmod 600 "$CREDENTIALS"
    chown root:"$GROUPE" "$CREDENTIALS"
    echo "    Mot de passe interface généré → $CREDENTIALS"
fi
# Injecter le mot de passe dans l'env si placeholder
if grep -q 'CHANGER_MOI' "$ENV_FILE" 2>/dev/null && [[ -f "$CREDENTIALS" ]]; then
    source "$CREDENTIALS"
    sed -i "s/^SIGNATURE_ADMIN_PASSWORD=.*/SIGNATURE_ADMIN_PASSWORD=${SIGNATURE_ADMIN_PASSWORD}/" "$ENV_FILE"
fi
install -m 644 "$DEPLOY_DIR/signature-cm-interface.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable signature-cm-interface.service
systemctl restart signature-cm-interface.service 2>/dev/null || \
    echo "    Démarrez manuellement : systemctl start signature-cm-interface"

cat <<EOF

Installation terminée.

Prochaines étapes :
  1. Déposer les certificats agents dans $INSTALL_ROOT/coffre/<email>/
  2. Déposer la chaîne ANTIC dans $INSTALL_ROOT/pki/ca/chaine.pem
  3. Adapter $ENV_FILE si besoin (SIGNATURE_ECHEC, SIGNATURE_SYSLOG)
  4. Configurer Postfix (voir INTEGRATION.md, phase 3)
  5. Recette : $INSTALL_ROOT/tests/test_module.sh

Interface d'administration (production) :
  URL      : http://127.0.0.1:8765/admin  (reverse proxy HTTPS recommandé)
  Journal  : http://127.0.0.1:8765/journal
  Identifiants : utilisateur dans $ENV_FILE, mot de passe dans $CREDENTIALS
  Service  : systemctl status signature-cm-interface

Variables chargées depuis : $ENV_FILE
Journal : $JOURNAL_DIR/signature.log
Vérification intégrité : python3 $INSTALL_ROOT/src/journal.py --verifier

EOF
