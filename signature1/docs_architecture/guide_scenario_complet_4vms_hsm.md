# Guide du Scénario de Test Complet Multi-VMs & HSM PKCS#11

Ce document décrit le déploiement et l'exécution du scénario de test d'intégration bout-en-bout pour l'infrastucture nationale de signature S/MIME.

---

## 1. Cartographie des 4 Virtual Machines & HSM

| Nœud | Nom d'hôte | IP VirtualBox | Rôle & Composants |
|---|---|---|---|
| **VM Kali** | `kali.lab.cm` | `192.168.56.110` | Client SMTP externe / Poste utilisateur / Auditeur |
| **VM 1** | `postfix.minfopra.cm` | `192.168.56.103` | Serveur Postfix (Port 25) + Moteur S/MIME (`moteur_signature.py`) |
| **VM 2** | `pki.antic.cm` | `192.168.56.106` | Autorité de Certification PKI ANTIC (OpenSSL CA Intermédiaire + CRL) |
| **VM 3** | `admin.antic.cm` | `192.168.56.107` | Console Web d'Administration (`:8765`), Audit SQLite, Alertes |
| **HSM VM / SoftHSM2** | `hsm.antic.cm` | Local / `192.168.56.108` | Module Matériel de Sécurité PKCS#11 (Slot 0, PIN: `123456`) |

---

## 2. Étape 1 : Configuration de la VM HSM (PKCS#11)

Sur la VM du HSM (ou sur la VM 1 si SoftHSM2 est co-localisé) :

```bash
# 1. Exécuter le script d'initialisation du HSM PKCS#11
sudo bash /home/nankeng/Documents/Stage/hsm_configuration/configurer_hsm_vm.sh
```

Ce script configure :
- **Token Label** : `ANTIC_HSM_TOKEN`
- **Slot PKCS#11** : `0`
- **User PIN** : `123456`
- **Clé Maître RSA** : `antic_smime_master_key`

---

## 3. Étape 2 : Configuration du Serveur 1 (Postfix & Moteur)

Sur la **VM 1 (192.168.56.103)** :

```bash
# 1. Installer le moteur
sudo mkdir -p /opt/serveur1_postfix_moteur
sudo tar -xzf /tmp/vm1.tar.gz -C /opt/serveur1_postfix_moteur/

# 2. Configurer les variables HSM dans /etc/environment
cat << 'EOF' | sudo tee -a /etc/environment
SIGNATURE_HSM=1
SIGNATURE_HSM_LIB=/usr/lib/x86_64-linux-gnu/softhsm/libsofthsm2.so
SIGNATURE_HSM_SLOT=0
SIGNATURE_HSM_PIN=123456
SIGNATURE_HSM_LABEL=antic_smime_master_key
EOF

# 3. Redémarrer Postfix
sudo systemctl restart postfix
```

---

## 4. Étape 3 : Démarrage du Serveur 3 (Console d'Administration)

Sur la **VM 3 (192.168.56.107)** :

```bash
sudo mkdir -p /opt/serveur3_admin_monitoring
sudo tar -xzf /tmp/vm3.tar.gz -C /opt/serveur3_admin_monitoring/

cd /opt/serveur3_admin_monitoring
python3 interface/serveur.py &
```

---

## 5. Étape 4 : Exécution du Test d'Envoi depuis la VM Kali

Depuis la **VM Kali (192.168.56.110)** :

```bash
# 1. Test 1 : Agent AVEC Certificat S/MIME Valide
swaks --to destinataire.externe@domaine.cm \
      --from agent.public@minfopra.cm \
      --server 192.168.56.103 \
      --header "Subject: Courrier Officiel Signe S/MIME via HSM" \
      --body "Ce message est signe cryptographiquement par le HSM via Postfix."

# 2. Test 2 : Agent SANS Certificat (Validation de la politique fail-open / fail-closed)
swaks --to destinataire.externe@domaine.cm \
      --from agent.inconnu@minfopra.cm \
      --server 192.168.56.103 \
      --header "Subject: Courrier Test Politique" \
      --body "Test de politique de securite sans certificat."
```

---

## 6. Étape 5 : Inspection de la Console Web d'Administration

Sur votre navigateur :
👉 **[http://192.168.56.107:8765/journal](http://192.168.56.107:8765/journal)**

- **Message 1 (`agent.public@minfopra.cm`)** : Badge Vert **`SIGNE`** (ouvre le détail des certificats et vérifications).
- **Message 2 (`agent.inconnu@minfopra.cm`)** : Badge Orange **`NON_SIGNE_CERT_ABSENT`** (ou Rouge si `fail-closed`).
