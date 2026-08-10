#!/usr/bin/env bash
# =============================================================================
# Test de bout en bout dans le labo Docker :
#   1. démarre le conteneur Postfix + filtre de signature ;
#   2. envoie le message de test par SMTP (agent1 -> agent2) ;
#   3. récupère le message livré dans la boîte de agent2 ;
#   4. vérifie la signature S/MIME et affiche le journal du module.
#
# Usage : ./tester_labo.sh
# Le conteneur reste actif à la fin (docker compose -f docker/docker-compose.yml down pour l'arrêter).
# =============================================================================
set -euo pipefail

DOCKER_DIR="$(cd "$(dirname "$0")" && pwd)"
MODULE_DIR="$(dirname "$DOCKER_DIR")"
CONTENEUR="labo_signature_cm"

# La PKI doit exister avant le démarrage (elle est copiée dans le conteneur).
if [[ ! -f "$MODULE_DIR/pki/ca/chaine.pem" ]]; then
    echo "==> PKI absente : création"
    "$MODULE_DIR/pki/creer_pki_demo.sh"
fi

echo "==> 1/4 Démarrage du labo (construction de l'image au premier lancement)"
docker compose -f "$DOCKER_DIR/docker-compose.yml" up -d --build

echo "==> Attente du démarrage de Postfix..."
for i in $(seq 1 30); do
    if docker exec "$CONTENEUR" postfix status >/dev/null 2>&1; then
        break
    fi
    sleep 1
done
docker exec "$CONTENEUR" postfix status

echo "==> 2/4 Envoi du message de test (agent1@test.cm -> agent2@test.cm)"
# On repart d'une boîte vide ; Postfix la recréera avec les bons droits.
docker exec "$CONTENEUR" rm -f /var/mail/agent2
docker exec "$CONTENEUR" python3 /opt/module_signature/docker/envoyer_message_test.py

echo "==> Attente de la livraison..."
for i in $(seq 1 30); do
    if docker exec "$CONTENEUR" sh -c 'test -s /var/mail/agent2'; then
        break
    fi
    sleep 1
done

echo "==> 3/4 Message livré dans la boîte de agent2 — extrait des en-têtes :"
docker exec "$CONTENEUR" sh -c 'grep -m1 -A2 "^Content-Type:" /var/mail/agent2' | sed 's/^/    /'
echo

echo "==> 4/4 Vérification de la signature S/MIME du message livré"
docker exec "$CONTENEUR" /opt/module_signature/scripts/verifier_signature.sh /var/mail/agent2

echo
echo "==> Journal du module de signature dans le conteneur :"
docker exec "$CONTENEUR" cat /opt/module_signature/journal/signature.log | sed 's/^/    /'
echo
echo "Labo toujours actif. Pour l'arrêter :"
echo "    docker compose -f $DOCKER_DIR/docker-compose.yml down"
