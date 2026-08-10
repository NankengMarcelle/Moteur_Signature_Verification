# Guide d'Installation : Filtres de Vérification S/MIME & Plugin Roundcube/SOGo
# ANTIC — Messagerie Nationale Sécurisée .cm

## 1. Configuration Postfix (master.cf) — Filtre de Réception

Ajouter dans /etc/postfix/master.cf :

```
# === Filtre de signature à l'ÉMISSION (sortant — port 587) ===
signature unix - n n - 10 pipe
  flags=Rq user=filtre argv=/opt/module_signature/src/filtre_postfix.py -f ${sender} -- ${recipient}

# === Filtre de vérification à la RÉCEPTION (entrant — port 25) ===
verification unix - n n - 10 pipe
  flags=Rq user=filtre argv=/opt/module_signature/src/filtre_reception_postfix.py -f ${sender} -- ${recipient}
```

Activer les filtres dans /etc/postfix/main.cf :

```
# Filtre d'émission (messages sortants via le port soumission 587)
smtpd_milters =
submission_content_filter = signature:dummy

# Filtre de vérification (messages entrants via le port SMTP 25)
smtp_content_filter = verification:dummy
```

## 2. Installation du Plugin Roundcube

```bash
# Copier le plugin dans le répertoire des plugins Roundcube
sudo cp -r roundcube_plugin/smime_badge /var/www/html/roundcube/plugins/

# Activer le plugin dans la configuration Roundcube
sudo nano /var/www/html/roundcube/config/config.inc.php
```

Ajouter dans config.inc.php :
```php
$config['plugins'] = array_merge($config['plugins'], ['smime_badge']);

// Récupérer les en-têtes S/MIME lors de la liste des messages
$config['fetch_headers'] = 'X-SMIME-Status X-SMIME-Signer X-SMIME-Cert-Subject X-SMIME-Verified-At';
```

## 3. Configuration SOGo (sogo.conf)

SOGo détecte nativement les en-têtes X-SMIME-Status grâce à son serveur ActiveSync.
Ajouter dans /etc/sogo/sogo.conf :

```
/* En-têtes supplémentaires à transmettre au client */
SOGoFetchAdditionalMailHeaders = (
    "X-SMIME-Status",
    "X-SMIME-Signer",
    "X-SMIME-Cert-Subject",
    "Authentication-Results"
);
```

## 4. Test de Vérification en Ligne de Commande

```bash
# Tester la vérification sur un fichier .eml
python3 /opt/module_signature/src/verification_signature.py /chemin/vers/message.eml

# Résultat attendu pour un message valide :
# Statut      : VERIFIED
# Badge       : Signé & Vérifié ANTIC
# Expéditeur  : agent@ministere.cm
# Certificat  : CN=Agent Dupont, O=Ministère de l'Économie, emailAddress=agent@ministere.cm
# Horodatage  : 2026-08-05T20:00:00+00:00
```
