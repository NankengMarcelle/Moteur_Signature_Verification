#!/usr/bin/env bash
# =============================================================================
# Suite de tests locaux du module de signature (sans serveur de messagerie).
#
# Couvre les scénarios du plan de tests de la solution technique (section 7.2,
# point 7) : scénario nominal, message altéré, certificat expiré, certificat
# révoqué — plus le cas « expéditeur sans certificat » (fail-open journalisé).
#
# Usage : ./test_module.sh
# =============================================================================
set -uo pipefail

TESTS_DIR="$(cd "$(dirname "$0")" && pwd)"
MODULE_DIR="$(dirname "$TESTS_DIR")"
SRC="$MODULE_DIR/src"
VERIFIER="$MODULE_DIR/scripts/verifier_signature.sh"
TRAVAIL="$(mktemp -d)"
trap 'rm -rf "$TRAVAIL"' EXIT

# Journal de test isolé (on ne pollue pas le journal réel du module)
export SIGNATURE_JOURNAL="$TRAVAIL/journal_test.log"

REUSSIS=0
ECHOUES=0

verdict() {  # verdict <libellé> <code retour obtenu> <code retour attendu>
    if [[ "$2" -eq "$3" ]]; then
        echo "[REUSSI ] $1"
        REUSSIS=$((REUSSIS + 1))
    else
        echo "[ECHOUE ] $1 (code $2, attendu $3)"
        ECHOUES=$((ECHOUES + 1))
    fi
    echo
}

# --- Préparation : la PKI de démonstration doit exister -----------------------
if [[ ! -f "$MODULE_DIR/pki/ca/chaine.pem" ]]; then
    echo "PKI absente : création..."
    "$MODULE_DIR/pki/creer_pki_demo.sh"
    echo
fi

echo "================================================================"
echo " TEST 1 — Scénario nominal : message texte signé puis vérifié"
echo "================================================================"
python3 "$SRC/moteur_signature.py" \
    --entree "$TESTS_DIR/message_test.eml" --sortie "$TRAVAIL/signe1.eml" 2>/dev/null
grep -q 'multipart/signed' "$TRAVAIL/signe1.eml" \
    && "$VERIFIER" "$TRAVAIL/signe1.eml"
verdict "Message texte : signature produite (multipart/signed) et valide" $? 0

echo "================================================================"
echo " TEST 2 — Scénario nominal : message avec pièce jointe"
echo "================================================================"
python3 "$SRC/moteur_signature.py" \
    --entree "$TESTS_DIR/message_piece_jointe.eml" --sortie "$TRAVAIL/signe2.eml" 2>/dev/null
"$VERIFIER" "$TRAVAIL/signe2.eml"
verdict "Message avec pièce jointe : signature valide (corps + pièce couverte)" $? 0

echo "================================================================"
echo " TEST 3 — Intégrité : corps du message altéré après signature"
echo "================================================================"
sed 's/Bonjour/Bonsoir/' "$TRAVAIL/signe1.eml" > "$TRAVAIL/altere_corps.eml"
"$VERIFIER" "$TRAVAIL/altere_corps.eml"
verdict "Corps altéré : la vérification doit ECHOUER" $? 1

echo "================================================================"
echo " TEST 4 — Intégrité : pièce jointe altérée après signature"
echo "================================================================"
sed 's/UmFwcG9ydCBt/UmFwcG9ydCBN/' "$TRAVAIL/signe2.eml" > "$TRAVAIL/altere_pj.eml"
"$VERIFIER" "$TRAVAIL/altere_pj.eml"
verdict "Pièce jointe altérée : la vérification doit ECHOUER" $? 1

echo "================================================================"
echo " TEST 5 — Expéditeur inconnu du coffre : transmis non signé + journal"
echo "================================================================"
sed 's/agent1@test.cm/inconnu@test.cm/' "$TESTS_DIR/message_test.eml" > "$TRAVAIL/inconnu.eml"
python3 "$SRC/moteur_signature.py" \
    --entree "$TRAVAIL/inconnu.eml" --sortie "$TRAVAIL/inconnu_sortie.eml" 2>/dev/null
cmp -s "$TRAVAIL/inconnu.eml" "$TRAVAIL/inconnu_sortie.eml" \
    && grep -q 'NON_SIGNE_CERT_ABSENT' "$SIGNATURE_JOURNAL"
verdict "Expéditeur inconnu : message inchangé et incident journalisé" $? 0

echo "================================================================"
echo " TEST 6 — Certificat expiré : signé mais REJETE à la vérification"
echo "================================================================"
sed 's/agent1@test.cm/agent-expire@test.cm/' "$TESTS_DIR/message_test.eml" > "$TRAVAIL/expire.eml"
python3 "$SRC/moteur_signature.py" \
    --entree "$TRAVAIL/expire.eml" --sortie "$TRAVAIL/expire_signe.eml" 2>/dev/null
"$VERIFIER" "$TRAVAIL/expire_signe.eml"
verdict "Certificat expiré : la vérification doit ECHOUER (certificate expired)" $? 1

echo "================================================================"
echo " TEST 7 — Certificat révoqué : REJETE avec contrôle CRL"
echo "================================================================"
sed 's/agent1@test.cm/agent-revoque@test.cm/' "$TESTS_DIR/message_test.eml" > "$TRAVAIL/revoque.eml"
python3 "$SRC/moteur_signature.py" \
    --entree "$TRAVAIL/revoque.eml" --sortie "$TRAVAIL/revoque_signe.eml" 2>/dev/null
"$VERIFIER" "$TRAVAIL/revoque_signe.eml" --crl
verdict "Certificat révoqué : la vérification avec CRL doit ECHOUER (revoked)" $? 1

echo "================================================================"
echo " TEST 8 — Journal : permissions strictes (600) et chaîne intègre"
echo "================================================================"
PERMISSIONS="$(stat -c %a "$SIGNATURE_JOURNAL")"
[[ "$PERMISSIONS" == "600" ]] \
    && python3 "$SRC/journal.py" --verifier "$SIGNATURE_JOURNAL"
verdict "Journal en 600 (obtenu : $PERMISSIONS) et chaînage cryptographique valide" $? 0

echo "================================================================"
echo " TEST 9 — Journal : une altération doit être détectée"
echo "================================================================"
sed '2d' "$SIGNATURE_JOURNAL" > "$TRAVAIL/journal_altere.log"   # suppression d'une entrée
python3 "$SRC/journal.py" --verifier "$TRAVAIL/journal_altere.log"
verdict "Entrée supprimée : la vérification de chaîne doit ECHOUER" $? 1

echo "================================================================"
echo " TEST 10 — Création refusée pour une adresse .com"
echo "================================================================"
python3 -c "
import sys
sys.path.insert(0, '$SRC')
from provisionnement import provisionner_agent, ErreurProvisionnement
try:
    provisionner_agent('agent@exemple.com', 'Test Com')
    sys.exit(1)
except ErreurProvisionnement:
    sys.exit(0)
" 2>/dev/null
verdict "Adresse .com : la création de certificat doit être REFUSEE" $? 0

echo "================================================================"
echo " TEST 11 — Création refusée pour une adresse Gmail"
echo "================================================================"
python3 -c "
import sys
sys.path.insert(0, '$SRC')
from domaines import EmailDomaineInvalide, normaliser_email_cm
from provisionnement import provisionner_agent, ErreurProvisionnement
ok = 0
for adr in ('user@gmail.com', 'user@googlemail.com', 'agent@outlook.com'):
    try:
        normaliser_email_cm(adr)
        sys.exit(1)
    except EmailDomaineInvalide:
        ok += 1
try:
    provisionner_agent('user@gmail.com', 'Test Gmail')
    sys.exit(1)
except ErreurProvisionnement:
    ok += 1
sys.exit(0 if ok == 4 else 1)
" 2>/dev/null
verdict "Adresse Gmail / publique : doit être REFUSEE" $? 0

echo "================================================================"
echo " Journal produit pendant les tests :"
echo "================================================================"
cat "$SIGNATURE_JOURNAL" 2>/dev/null | sed 's/^/    /'
echo
echo "================================================================"
echo " BILAN : $REUSSIS réussis, $ECHOUES échoués"
echo "================================================================"
[[ "$ECHOUES" -eq 0 ]]
