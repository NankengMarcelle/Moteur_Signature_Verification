#!/usr/bin/env bash
# =============================================================================
# Mini-PKI de démonstration — simule la PKI de l'ANTIC pour le prototype.
#
# Crée :
#   - une autorité racine (auto-signée)
#   - une autorité intermédiaire (signée par la racine)
#   - des certificats S/MIME pour des agents de test, rangés dans le coffre :
#       agent1@test.cm        certificat valide
#       agent2@test.cm        certificat valide
#       agent-expire@test.cm  certificat EXPIRÉ   (test négatif)
#       agent-revoque@test.cm certificat RÉVOQUÉ  (test négatif, via CRL)
#
# Usage :  ./creer_pki_demo.sh [--force]
#   --force : détruit et recrée la PKI et le coffre existants
# =============================================================================
set -euo pipefail

PKI_DIR="$(cd "$(dirname "$0")" && pwd)"
MODULE_DIR="$(dirname "$PKI_DIR")"
CA_DIR="$PKI_DIR/ca"
COFFRE_DIR="$MODULE_DIR/coffre"
INT_DIR="$CA_DIR/intermediaire_db"

if [[ "${1:-}" == "--force" ]]; then
    rm -rf "$CA_DIR" "$COFFRE_DIR"
fi

if [[ -f "$CA_DIR/chaine.pem" ]]; then
    echo "La PKI existe déjà ($CA_DIR). Utilisez --force pour la recréer."
    exit 0
fi

mkdir -p "$CA_DIR" "$COFFRE_DIR" "$INT_DIR/newcerts"
touch "$INT_DIR/index.txt"
echo "unique_subject = no" > "$INT_DIR/index.txt.attr"
echo 1000 > "$INT_DIR/serial"
echo 1000 > "$INT_DIR/crlnumber"

echo "==> 1/4 Autorité racine (ANTIC Démo)"
openssl req -x509 -newkey rsa:3072 -sha256 -days 3650 -nodes \
    -keyout "$CA_DIR/racine.key" -out "$CA_DIR/racine.crt" \
    -subj "/C=CM/O=ANTIC Demonstration/CN=Autorite Racine ANTIC Demo" \
    -addext "basicConstraints=critical,CA:TRUE" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" 2>/dev/null

echo "==> 2/4 Autorité intermédiaire"
openssl req -newkey rsa:3072 -sha256 -nodes \
    -keyout "$CA_DIR/intermediaire.key" -out "$CA_DIR/intermediaire.csr" \
    -subj "/C=CM/O=ANTIC Demonstration/CN=Autorite Intermediaire Messagerie CM Demo" 2>/dev/null

cat > "$CA_DIR/ext_intermediaire.cnf" <<EOF
basicConstraints=critical,CA:TRUE,pathlen:0
keyUsage=critical,keyCertSign,cRLSign
EOF

openssl x509 -req -sha256 -days 1825 \
    -in "$CA_DIR/intermediaire.csr" \
    -CA "$CA_DIR/racine.crt" -CAkey "$CA_DIR/racine.key" -CAcreateserial \
    -extfile "$CA_DIR/ext_intermediaire.cnf" \
    -out "$CA_DIR/intermediaire.crt" 2>/dev/null

# Chaîne de confiance complète (intermédiaire + racine) : c'est l'« ancre ANTIC »
# que les clients (Thunderbird, SOGo, rc_smime...) devront connaître.
cat "$CA_DIR/intermediaire.crt" "$CA_DIR/racine.crt" > "$CA_DIR/chaine.pem"

# Configuration « openssl ca » de l'intermédiaire : nécessaire pour émettre des
# certificats à dates arbitraires (agent expiré) et pour gérer la révocation (CRL).
cat > "$CA_DIR/intermediaire.cnf" <<EOF
[ ca ]
default_ca = ca_intermediaire

[ ca_intermediaire ]
dir              = $INT_DIR
database         = \$dir/index.txt
new_certs_dir    = \$dir/newcerts
serial           = \$dir/serial
crlnumber        = \$dir/crlnumber
certificate      = $CA_DIR/intermediaire.crt
private_key      = $CA_DIR/intermediaire.key
default_md       = sha256
default_days     = 730
default_crl_days = 30
policy           = politique_souple
x509_extensions  = ext_agent
email_in_dn      = yes

[ politique_souple ]
countryName            = optional
organizationName       = optional
organizationalUnitName = optional
commonName             = supplied
emailAddress           = supplied

[ ext_agent ]
basicConstraints = CA:FALSE
keyUsage         = critical,digitalSignature,nonRepudiation
extendedKeyUsage = emailProtection
subjectAltName   = email:copy
EOF

# ----------------------------------------------------------------------------
# emettre_agent <email> <nom complet> [options openssl ca supplémentaires...]
# Génère la paire de clés + CSR + certificat, et range le tout dans le coffre.
# ----------------------------------------------------------------------------
emettre_agent() {
    local email="$1" ; local nom="$2" ; shift 2
    local dossier="$COFFRE_DIR/$email"
    mkdir -p "$dossier"

    openssl req -newkey rsa:2048 -nodes \
        -keyout "$dossier/cle.pem" -out "$dossier/demande.csr" \
        -subj "/C=CM/O=Administration Demo/CN=$nom/emailAddress=$email" 2>/dev/null

    openssl ca -batch -config "$CA_DIR/intermediaire.cnf" \
        -in "$dossier/demande.csr" -out "$dossier/cert.pem" "$@" 2>/dev/null

    chmod 700 "$dossier"
    chmod 600 "$dossier/cle.pem"
    rm -f "$dossier/demande.csr"
}

echo "==> 3/4 Certificats des agents de test"
emettre_agent "agent1@test.cm"        "Agent Un Demo"
emettre_agent "agent2@test.cm"        "Agent Deux Demo"
emettre_agent "agent-expire@test.cm"  "Agent Expire Demo" \
    -startdate 20240101000000Z -enddate 20250101000000Z
emettre_agent "agent-revoque@test.cm" "Agent Revoque Demo"

echo "==> 4/4 Révocation de agent-revoque@test.cm + génération de la CRL"
openssl ca -batch -config "$CA_DIR/intermediaire.cnf" \
    -revoke "$COFFRE_DIR/agent-revoque@test.cm/cert.pem" 2>/dev/null
openssl ca -batch -config "$CA_DIR/intermediaire.cnf" \
    -gencrl -out "$CA_DIR/crl.pem" 2>/dev/null

echo
echo "PKI de démonstration créée :"
echo "  Ancre de confiance : $CA_DIR/chaine.pem  (racine + intermédiaire)"
echo "  CRL                : $CA_DIR/crl.pem"
echo "  Coffre des agents  : $COFFRE_DIR/"
ls -1 "$COFFRE_DIR"
