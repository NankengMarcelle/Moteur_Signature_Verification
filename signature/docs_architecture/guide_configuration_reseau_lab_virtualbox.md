# Guide Pratique : Simulation Haute-Fidélité du Lab de Production (VirtualBox)

Ce guide répond précisément à vos 4 questions techniques pour réussir le déploiement virtuel **exactement comme en production réelle**.

---

## 1. Comment simuler un émetteur venant "Vraiment d'Internet" (WAN) ?

En production, les e-mails arrivent de l'extérieur via le pare-feu et le routeur cœur (`10.0.0.1`).

### Solution dans VirtualBox :
1. **Créer 2 Cartes Réseau sur la VM 1 (Postfix Moteur)** :
   - **Carte 1 (WAN / Internet Virtuel)** : Mode **NAT** ou **Host-Only `10.0.0.0/24`**. C'est par cette carte que l'émetteur (ou votre machine hôte / un client de test) envoie le mail sur le port `587` (SMTP Submission).
   - **Carte 2 (LAN Interne Datacenter)** : Mode **Host-Only `192.168.100.0/24`** (`192.168.100.5`). C'est par cette carte que le Serveur 1 communique avec le HSM, le SAN et la PKI.

2. **Commande de test depuis l'extérieur (Machine Hôte ou VM Client)** :
   ```bash
   # Simulation d'un envoi SMTP depuis l'Internet vers le serveur Postfix (port 587)
   swaks --to destinataire@ubuntuserver \
         --from agent.public@minfopra.cm \
         --server 192.168.100.5:587 \
         --body "Ceci est un message transmis depuis Internet." \
         --attach /chemin/vers/document.pdf
   ```

---

## 2. Faut-il une VM pour la Baie de Stockage (SAN MSA 2050) ?

### Recommandation :
- **Oui, créez une petite VM dédiée `VM_SAN_MSA` (512 Mo RAM / 10 Go disque, IP : `192.168.100.200`)** sous Ubuntu Server ou TrueNAS.
- **Rôle** : Elle agit comme cible iSCSI / NFS en exportant le volume `/mnt/san/signature`.

### Étapes rapides sur la VM SAN (`192.168.100.200`) :
```bash
# Installation du serveur NFS / iSCSI
sudo apt-get update && sudo apt-get install -y nfs-kernel-server
sudo mkdir -p /export/san_signature/coffre /export/san_signature/journal
sudo chmod -R 777 /export/san_signature

# Exportation vers les serveurs 1, 2 et 3
echo "/export/san_signature 192.168.100.0/24(rw,sync,no_subtree_check,no_root_squash)" | sudo tee -a /etc/exports
sudo systemctl restart nfs-kernel-server
```

---

## 3. Faut-il une VM pour déployer le HSM (Hardware Security Module) ?

### Recommandation :
- **Oui, créez une VM dédiée `VM_HSM_Appliance` (1 Go RAM, IP : `192.168.100.8`)**.
- **Rôle** : Elle simule l'équipement HSM matériel réseau FIPS 140-2 Level 3.

### Étapes rapides sur la VM HSM (`192.168.100.8`) :
```bash
# Installation de SoftHSM2 (Émulateur matériel PKCS#11)
sudo apt-get update && sudo apt-get install -y softhsm2 libsofthsm2

# Initialisation du jeton cryptographique sécurisé
softhsm2-util --init-token --slot 0 --label "antic_smime_token" --pin 123456 --so-pin 123456
```

---

## 4. Comment créer les Réseaux Virtuels dans VirtualBox ?

Vous devez créer **2 Réseaux Hôtes (Host-Only Networks)** dans VirtualBox :

### Méthode Graphique (UI VirtualBox) :
1. Allez dans **Fichier** $\rightarrow$ **Outils** $\rightarrow$ **Gestionnaire de réseau hôte** (Host Network Manager).
2. **Créer le Réseau LAN Datacenter** :
   - Nom : `vboxnet0`
   - IP IPv4 : `192.168.100.1`
   - Masque : `255.255.255.0`
   - Décocher le serveur DHCP (les IPs seront fixes).
3. **Créer le Réseau WAN / Internet Virtuel** :
   - Nom : `vboxnet1`
   - IP IPv4 : `10.0.0.1`
   - Masque : `255.255.255.0`

### Attribution des Cartes aux VMs dans VirtualBox :
- **VM 1 (Serveur 1 - Postfix)** : Carte 1 = `vboxnet1` (`10.0.0.5`), Carte 2 = `vboxnet0` (`192.168.100.5`).
- **VM 2 (Serveur 2 - PKI ANTIC)** : Carte 1 = `vboxnet0` (`192.168.100.6`).
- **VM 3 (Serveur 3 - Web Admin)** : Carte 1 = `vboxnet0` (`192.168.100.7`).
- **VM 4 (HSM Appliance)** : Carte 1 = `vboxnet0` (`192.168.100.8`).
- **VM 5 (SAN MSA Storage)** : Carte 1 = `vboxnet0` (`192.168.100.200`).

---

### 🎯 Architecture Finale de votre Lab Virtuel (5 VMs)

```
[ ÉMETTEUR EXTERNE / INTERNET (10.0.0.100) ]
                     |  (Lien WAN - vboxnet1)
                     v
   [ VM 1: SERVEUR 1 POSTFIX (10.0.0.5 / 192.168.100.5) ]
                     |  (Lien LAN Datacenter - vboxnet0)
     +───────────────+───────────────+───────────────+
     |                               |               |
[ VM 2: PKI ANTIC ]          [ VM 3: WEB ADMIN ]  [ VM 4: HSM APPLIANCE ]
  (192.168.100.6)              (192.168.100.7)      (192.168.100.8)
     |                               |               |
     +───────────────────────────────+───────────────+
                                     |
                         [ VM 5: SAN STORAGE MSA ]
                             (192.168.100.200)
```
