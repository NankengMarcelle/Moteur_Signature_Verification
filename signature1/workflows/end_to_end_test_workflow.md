---
description: Déploiement et exécution d’un test bout‑en‑bout S/MIME sur un environnement multi‑VM
---

# End‑to‑End Test Workflow – S/MIME Distributed

## 🎯 Objectif
Vérifier, dans un environnement réaliste, que le **flux complet** :
1. Envoi du mail depuis un client (VM Client – Kali).
2. Interception et signature par le serveur de messagerie (VM 1 – Postfix + `moteur_signature.py`).
3. Délégation de la signature à un HSM dédié (VM HSM – SoftHSM2 ou Appliance réseau).
4. Livraison du mail signé au destinataire (VM Dest – serveur SMTP simple).
5. Journalisation immuable sur la VM d’administration (VM 3 – Syslog → `journal.py`).

est fonctionnel et que les **badges** affichés dans le webmail sont corrects.

## 🏗️ Architecture réseau (Host‑Only `192.168.100.0/24`)
```
[VM Client (Kali)]   192.168.100.10  → SMTP 25 → [VM Postfix] 192.168.100.5
                                            │
                                            ├─ PKCS#11 (111) → [VM HSM] 192.168.100.8
                                            │
                                            └─ UDP 514 → Syslog → [VM Admin] 192.168.100.7

[VM Postfix] → SMTP 25 → [VM Dest] 192.168.100.7 (relay uniquement)
```

## 📦 Prérequis
- **VirtualBox** (ou Proxmox) installé sur l’hôte.
- Scripts de déploiement présents dans `signature1/scripts_deploiement_lab/`.
- `softhsm2` installé sur la VM HSM.
- `postfix`, `python3`, `openssl` installés sur les VM Postfix, Admin et Dest.
- Accès `sudo` sur chaque VM (utilisateur `nankeng`).

## 🛠️ Étapes de déploiement
### 1️⃣ Créer le laboratoire multi‑VM
```bash
cd /home/nankeng/Documents/Stage/signature1/scripts_deploiement_lab
./deployer_lab_virtualbox.sh --target-test   # crée vm-client, vm-postfix, vm-hsm, vm-admin, vm-dest
```
### 2️⃣ Provisionner le HSM
```bash
# Sur vm‑hsm
ssh vm-hsm "sudo softhsm2-util --init-token --free --label antic_hsm --pin 123456 --so-pin 654321"
scp -r /home/nankeng/Documents/Stage/signature/coffre/agent.public@prc.cm vm-hsm:/opt/softhsm/tokens/antic_hsm/
```
### 3️⃣ Copier les artefacts sur chaque VM
| VM | Fichiers à copier |
|---|---|
| vm‑postfix | `moteur_signature.py`, `verification_signature.py`, `coffre.py`, `config.py`, `journal.py`, `filtre_reception_postfix.py` |
| vm‑admin | `journal.py`, `config.py` (avec `JOURNAL_FICHIER=/var/log/signature.log`) |
| vm‑client | `test_workflow_distributed.py` (nouveau script) |
| vm‑dest | `postfix` (relay uniquement) et, si souhaité, le plugin Roundcube pour les badges |
```bash
# Exemple de copie depuis l’hôte
scp serveur1_postfix_moteur/*.py vm-postfix:/opt/signature/
scp serveur3_admin_monitoring/journal.py vm-admin:/opt/signature/
scp test_workflow_distributed.py vm-client:/opt/signature/
```
### 4️⃣ Configurer Postfix (vm‑postfix)
1. **master.cf** – ajouter le filtre :
```
signature unix - n n - 10 pipe
  flags=Rq user=signature null_sender=
  argv=/opt/signature/moteur_signature.py -f ${sender} -- ${recipient}
```
2. **main.cf** – activer le content‑filter :
```
content_filter = signature:dummy
```
3. Redémarrer : `sudo systemctl restart postfix`.
### 5️⃣ Configurer le syslog (vm‑admin)
```conf
module(load="imudp")
input(type="imudp" port="514")
```
Redémarrer : `sudo systemctl restart rsyslog`.
### 6️⃣ Configurer le HSM (vm‑hsm)
Le token a déjà été initialisé ; vérifier :
```bash
softhsm2-util --show-slots
```
Le `slot` doit correspondre à `0` et le `label` à `antic_hsm`.
### 7️⃣ Déployer le script de test distribué (vm‑client)
Le script `test_workflow_distributed.py` effectue :
1. Connexion SMTP à `vm‑postfix` (192.168.100.5).  
2. Envoi d’un mail MIME brut.  
3. Attente de la présence du mail signé dans le `maildir` de `vm‑dest` (polling via SSH).  
4. Exécution de `openssl cms -verify` sur le mail reçu.  
5. Requête SSH vers `vm‑admin` pour valider le chaînage du journal.  
6. Retour d’un rapport JSON détaillé.

## ▶️ Exécution du scénario
```bash
ssh vm-client "cd /opt/signature && python3 test_workflow_distributed.py"
```
Le script affichera :
- ✅ chaque étape réussie,
- le statut `VERIFIED` de la vérification CMS,
- le badge attendu (`🛡️ Signé & Vérifié ANTIC`),
- la validation du journal (`CHAINE_VALIDE`).

## 📊 Critères de succès
| Critère | Condition | Résultat attendu |
|---|---|---|
| Envoi | Le mail est accepté par `vm‑postfix` (code 250). | ✅
| Signature | `moteur_signature.py` injecte `X‑SMIME‑Status: VERIFIED`. | ✅
| HSM | La clé privée ne quitte jamais le HSM (log du HSM). | ✅
| Livraison | `vm‑dest` reçoit le mail dans son `maildir`. | ✅
| Vérification | `openssl cms -verify` renvoie `Verification successful`. | ✅
| Journal | `journal.py --verifier` retourne `CHAINE_VALIDE`. | ✅
| Badge | Le webmail (Roundcube ou SOGo) affiche le badge vert. | ✅

---

*Ce workflow peut être adapté pour un environnement de production en remplaçant le SoftHSM2 par l’Appliance HSM Réseau (IP `192.168.10.100`).*
