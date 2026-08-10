#!/bin/bash
# Démarrage du labo : configure Postfix puis le lance au premier plan.
set -e

# Le module est monté (lecture seule) depuis la machine hôte : on en fait une
# copie interne appartenant à l'utilisateur « filtre », car le coffre contient
# des clés privées en permissions 600 que le filtre doit pouvoir lire.
rm -rf /opt/module_signature
cp -r /opt/module_signature_hote /opt/module_signature
mkdir -p /opt/module_signature/journal
chown -R filtre:nogroup /opt/module_signature

# --- Configuration Postfix du domaine de test ---------------------------------
postconf -e \
    "myhostname = mail.test.cm" \
    "mydomain = test.cm" \
    "myorigin = \$mydomain" \
    "mydestination = \$mydomain, localhost" \
    "inet_interfaces = all" \
    "mynetworks = 127.0.0.0/8"

# Accroche du module de signature (cf. FILTER_README de Postfix) :
#  - le filtre est déclaré comme service « pipe » dans master.cf ;
#  - il n'est activé que sur le service smtpd (les messages réinjectés par le
#    filtre passent par pickup et ne rebouclent donc pas dans le filtre).
postconf -M signature/unix="signature unix - n n - 10 pipe flags=Rq user=filtre null_sender= argv=/opt/module_signature/src/filtre_postfix.py -f \${sender} -- \${recipient}"
postconf -M smtp/inet="smtp inet n - y - - smtpd -o content_filter=signature:dummy"

echo "Labo Postfix + module de signature prêt (domaine test.cm)."
exec postfix start-fg
