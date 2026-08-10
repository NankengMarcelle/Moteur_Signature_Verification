#!/usr/bin/env bash
# Lance l'interface web locale de démonstration.
set -euo pipefail

MODULE_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$MODULE_DIR"

if [[ ! -f pki/ca/chaine.pem ]]; then
    echo "==> Création de la PKI de démonstration..."
    ./pki/creer_pki_demo.sh
fi

export PYTHONPATH="$MODULE_DIR/src:$MODULE_DIR/interface"
export SIGNATURE_MODE="${SIGNATURE_MODE:-demo}"
PORT="${SIGNATURE_PORT:-8765}"

echo "Démarrage de l'interface sur http://127.0.0.1:${PORT}/"
exec python3 "$MODULE_DIR/interface/serveur.py"
