#!/usr/bin/env bash
# =============================================================================
# Vérification d'un message signé S/MIME (côté recette / tests).
#
# Contrôles effectués par `openssl cms -verify` :
#   - recalcul de l'empreinte et comparaison (intégrité, EF-INTEG)
#   - remontée de la chaîne de certification jusqu'à la racine (authenticité)
#   - période de validité du certificat (notBefore / notAfter)
#   - avec --crl : statut de révocation via la CRL de la PKI de démonstration
#
# Usage :
#   ./verifier_signature.sh message_signe.eml [--crl]
#
# Code de sortie : 0 si la signature est valide, 1 sinon.
# =============================================================================
set -euo pipefail

SCRIPTS_DIR="$(cd "$(dirname "$0")" && pwd)"
MODULE_DIR="$(dirname "$SCRIPTS_DIR")"
CHAINE="${SIGNATURE_CHAINE:-$MODULE_DIR/pki/ca/chaine.pem}"
CRL="$MODULE_DIR/pki/ca/crl.pem"

if [[ $# -lt 1 ]]; then
    echo "Usage : $0 message_signe.eml [--crl]" >&2
    exit 2
fi
MESSAGE="$1"
AVEC_CRL="${2:-}"

TRAVAIL="$(mktemp -d)"
trap 'rm -rf "$TRAVAIL"' EXIT

# Si le message vient d'une boîte mbox (ex. /var/mail/agentX), la première
# ligne « From ... » n'est pas un en-tête RFC 5322 : on la retire.
if head -c 5 "$MESSAGE" | grep -q "^From "; then
    tail -n +2 "$MESSAGE" > "$TRAVAIL/message.eml"
else
    cp "$MESSAGE" "$TRAVAIL/message.eml"
fi

OPTIONS=(-verify -in "$TRAVAIL/message.eml" -CAfile "$CHAINE" -out /dev/null -signer "$TRAVAIL/signataire.pem")
if [[ "$AVEC_CRL" == "--crl" ]]; then
    cat "$CHAINE" "$CRL" > "$TRAVAIL/chaine_et_crl.pem"
    OPTIONS=(-verify -in "$TRAVAIL/message.eml" -CAfile "$TRAVAIL/chaine_et_crl.pem" \
             -crl_check -out /dev/null -signer "$TRAVAIL/signataire.pem")
fi

echo "--- Vérification S/MIME : $MESSAGE"
if openssl cms "${OPTIONS[@]}" 2> "$TRAVAIL/erreur.txt"; then
    echo "RESULTAT : SIGNATURE VALIDE"
    echo "Signataire :"
    openssl x509 -in "$TRAVAIL/signataire.pem" -noout -subject -ext subjectAltName \
        | sed 's/^/    /'
    exit 0
else
    echo "RESULTAT : SIGNATURE INVALIDE OU REJETEE"
    echo "Motif openssl :"
    sed 's/^/    /' "$TRAVAIL/erreur.txt"
    exit 1
fi
