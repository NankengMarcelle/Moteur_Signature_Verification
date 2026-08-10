# Guide de Déploiement du Lab de Test Virtuel Style Production

Ce guide permet de déployer l'architecture complète sur un environnement de virtualisation local (**VirtualBox** ou **Proxmox VE**) de façon **100% identique à la production gouvernementale**, sans impacter l'infrastructure réelle.

---

## 1. Cartographie du Lab Virtuel

- **Réseau Host-Only / Bridge Virtuel** : `192.168.100.0/24` (Passerelle : `192.168.100.1`)
- **VM 1 (Postfix Mail Server & Moteur de Signature)** :
  - OS : Ubuntu Server 22.04 / 24.04 LTS
  - IP : `192.168.100.5`
  - Dossier : `serveur1_postfix_moteur/`
  - Rôle : Ingestion SMTP port 587, interception et signature S/MIME.
- **VM 2 (Serveur DNS National & API PKI ANTIC)** :
  - OS : Ubuntu Server 22.04 / 24.04 LTS
  - IP : `192.168.100.6`
  - Dossier : `serveur2_pki_antic/`
  - Rôle : Résolution DNS du domaine `.cm` et Autorité de Certification CA ANTIC.
- **VM 3 (Console Web d'Administration, Monitoring & Backup)** :
  - OS : Ubuntu Server 22.04 / 24.04 LTS
  - IP : `192.168.100.7`
  - Dossier : `serveur3_admin_monitoring/`
  - Rôle : Dashboard Web UI sur le port 8080, CLI admin, service notificateur d'expiration.
- **Appliance HSM Virtuelle (SoftHSM2)** :
  - Émulateur matériel PKCS#11 certifié FIPS (`192.168.100.8` / local VM 1).
- **Baie de Stockage Virtuelle SAN MSA** :
  - Cible iSCSI `192.168.100.200` hébergeant le coffre centralisé (`/mnt/san/signature/coffre`).

---

## 2. Déploiement Automatisé sur VirtualBox (en 1 commande)

Sur votre machine hôte Linux (Kali / Ubuntu), exécutez le script d'automatisation :

```bash
chmod +x /home/nankeng/Documents/Stage/scripts_deploiement_lab/deployer_lab_virtualbox.sh
/home/nankeng/Documents/Stage/scripts_deploiement_lab/deployer_lab_virtualbox.sh
```

Ce script va automatiquement :
1. Créer le réseau Host-Only VirtualBox (`vboxnet0` : `192.168.100.1/24`).
2. Configurer les 3 VMs avec 2 Go de RAM et 10 Go de disque.
3. Attacher l'ISO d'Ubuntu Server.

---

## 3. Provisionnement Automatique dans chaque VM (`installer_node_vm.sh`)

Une fois les VMs démarrées, transférez et exécutez le script d'installation sur chaque nœud :

```bash
# Sur la VM 1 (192.168.100.5) :
sudo bash /tmp/installer_node_vm.sh 1

# Sur la VM 2 (192.168.100.6) :
sudo bash /tmp/installer_node_vm.sh 2

# Sur la VM 3 (192.168.100.7) :
sudo bash /tmp/installer_node_vm.sh 3
```

---

## 4. Exécution du Scénario de Test Bout-en-Bout (`scenario_test_production.sh`)

Pour valider l'ensemble du flux cryptographique et applicatif :

```bash
chmod +x /home/nankeng/Documents/Stage/scripts_deploiement_lab/scenario_test_production.sh
/home/nankeng/Documents/Stage/scripts_deploiement_lab/scenario_test_production.sh
```

### Étapes vérifiées automatiquement par le test :
1. **Émission CSR** : Soumission à la VM 2 (API PKI ANTIC) et réception du certificat.
2. **Signature S/MIME HSM** : Transmission d'un email d'un agent public via Postfix (VM 1), signature matérielle avec SoftHSM2 et vérification CMS.
3. **Mise à jour CRL** : Synchronisation de la liste de révocation.
4. **Monitoring Web UI** : Vérification du statut vert (OK) sur la VM 3 (`http://192.168.100.7:8080/monitoring`).
