# Procédure d'intégration du module de signature sur le serveur de messagerie « .cm »

Ce document décrit l'intégration du module de signature (EF-SIGN) sur la machine
virtuelle de messagerie **Postfix** de l'architecture existante (serveur 1,
hôte ESXi 1, VM active). Il est destiné à être joint au **plan de mise en
œuvre** du rapport de conception et à être déroulé **d'abord sur
l'environnement de test** mis à disposition par l'exploitation — jamais
directement en production.

Rappel du principe : la signature est **entièrement côté serveur**. Aucune
installation sur les postes des agents ; l'agent clique « Envoyer », le serveur
signe. Le module a été validé en local (suite de tests 7/7 + test de bout en
bout Postfix dans le labo Docker, voir `README.md`).

---

## Phase 0 — Prérequis à obtenir auprès de l'exploitation

Ces points reprennent les « éléments à confirmer » du rapport et le tableau 7.1
de la solution technique. Ils conditionnent la suite :

| # | Point à confirmer | Impact |
|---|-------------------|--------|
| 1 | Quelle VM Postfix est **active** (des deux VM du serveur 1) et rôle de la seconde (bascule, miroir, inactive) | Machine cible du déploiement ; stratégie pour la VM passive |
| 2 | Mécanisme d'accroche retenu : **content_filter** (prototype actuel) ou **milter** | Seul `src/filtre_postfix.py` change ; le moteur de signature est indépendant |
| 3 | Service Postfix par lequel les webmails SOGo / Roundcube **soumettent** le courrier des agents (submission 587, smtpd 25 interne, autre) | C'est LE service sur lequel activer le filtre — on ne signe que le courrier sortant des agents |
| 4 | Accès à la **PKI de test ANTIC** : procédure de demande de certificats S/MIME agents, chaîne de certification, mécanisme de révocation (CRL ou OCSP) | Remplace la CA de démonstration du prototype |
| 5 | Flux sortants autorisés au pare-feu vers les points de distribution CRL / répondeur OCSP | Nécessaire à la vérification de révocation en conditions réelles |
| 6 | Environnement de **test** isolé (clone de la VM ou VM dédiée) et fenêtre d'intervention | Aucune manœuvre directe en production |
| 7 | Politique en cas d'échec de signature : **fail-open** (message part non signé, incident journalisé — comportement actuel du prototype) ou **fail-closed** (message retenu en file) | Une ligne à changer dans `filtre_postfix.py` si fail-closed |

---

## Phase 1 — Installation sur la VM (environnement de test)

```bash
# Depuis la copie du dépôt sur la VM, en root :
sudo ./deploy/installer.sh
```

Le script :
- crée l'utilisateur `filtre` (sans shell) ;
- installe le module dans `/opt/module_signature` ;
- place le journal dans `/var/log/signature-cm/signature.log` (permissions 600, répertoire 700) ;
- déploie `/etc/signature-cm/env` (chemins, fail-open/closed, syslog) ;
- installe la rotation `logrotate` (365 jours) ;
- tente `chattr +a` sur le journal (append-only, si le système de fichiers le permet).

Vérifier ensuite les certificats dans le coffre :

```bash
sudo -u filtre find /opt/module_signature/coffre -type f -name cle.pem -exec ls -l {} \;
# attendu : -rw------- filtre ... cle.pem
```

Prérequis logiciels : Python ≥ 3.8, OpenSSL ≥ 1.1.1, Postfix, `rsync`.

## Phase 2 — Bascule de la PKI de démonstration vers la PKI ANTIC

Le prototype utilise une CA de démonstration. Sur le serveur de test :

1. Obtenir de la PKI de test ANTIC, pour chaque boîte de test :
   la **clé privée + le certificat S/MIME** de l'agent (ou générer la clé sur
   le serveur et soumettre une CSR — préférable : la clé ne circule pas).
2. Ranger chaque identité dans le coffre :
   `/opt/module_signature/coffre/<adresse>/cle.pem` (600) et `cert.pem`.
3. Déposer la chaîne de certification ANTIC (intermédiaires + racine) à la
   place de `pki/ca/chaine.pem`, ou pointer vers son emplacement via la
   variable d'environnement `SIGNATURE_CHAINE` (voir `src/config.py`).

Aucun code à modifier : seuls les fichiers changent.

> **Cible production** : le coffre logiciel est remplacé par le HSM. Seul
> `src/coffre.py` est à réécrire (interface PKCS#11), son interface
> `recuperer_identite()` reste identique. Le provisionnement automatique
> (création de compte → clés → CSR → certificat) est un module séparé de la
> conception, hors du périmètre de ce document.

## Phase 3 — Accroche Postfix

### 3.1 Variables d'environnement (production)

Charger `/etc/signature-cm/env` avant l'exécution du filtre, ou les exporter
dans `master.cf` via un wrapper. Fichier modèle : `deploy/signature-cm.env`.

| Variable | Production recommandée | Rôle |
|----------|------------------------|------|
| `SIGNATURE_JOURNAL` | `/var/log/signature-cm/signature.log` | Journal hors du répertoire applicatif |
| `SIGNATURE_SYSLOG` | `1` | Relais temps réel vers SIEM |
| `SIGNATURE_ECHEC` | `fail-open` ou `fail-closed` | Politique si signature impossible |
| `SIGNATURE_STRICT_PERMS` | `1` | Refuse une clé privée en permissions > 600 |

### 3.2 Déclaration du filtre (`/etc/postfix/master.cf`)

```
# --- Module de signature S/MIME (EF-SIGN) ---
signature unix - n n - 10 pipe
  flags=Rq user=filtre null_sender=
  argv=/opt/module_signature/src/filtre_postfix.py -f ${sender} -- ${recipient}
```

### 3.3 Activation sur le service de soumission UNIQUEMENT

On active le filtre sur le service par lequel les agents (via SOGo/Roundcube)
**émettent** leur courrier — typiquement `submission` (port 587) — et surtout
pas sur le smtpd port 25 qui reçoit le courrier entrant d'Internet :

```
submission inet n - y - - smtpd
  -o content_filter=signature:dummy
  ... (options existantes à conserver)
```

Deux garde-fous de conception :
- le filtre réinjecte via `sendmail`, donc par le service `pickup`, qui n'a
  pas de `content_filter` : **pas de boucle** ;
- ne PAS mettre `content_filter` globalement dans `main.cf` (sinon tout le
  courrier, y compris entrant, serait signé).

### 3.4 Prise en compte

```bash
sudo postfix check && sudo postfix reload
```

### 3.5 Interface d'administration et journal (production)

Installée automatiquement par `deploy/installer.sh` (service systemd
`signature-cm-interface`). **Présente en production** pour :

| Page | URL | Rôle |
|------|-----|------|
| **Administration** | `/admin` | État des certificats, provisionnement, révocation |
| **Journal** | `/journal` | Consultation des opérations + vérification d'intégrité de la chaîne |

Configuration dans `/etc/signature-cm/env` :

```bash
SIGNATURE_MODE=production
SIGNATURE_INTERFACE_HOTE=127.0.0.1    # localhost uniquement
SIGNATURE_PORT=8765
SIGNATURE_ADMIN_USER=admin
SIGNATURE_ADMIN_PASSWORD=...            # généré à l'installation
```

Sécurité :
- écoute sur **127.0.0.1** uniquement (pas exposée sur Internet) ;
- authentification **HTTP Basic** obligatoire en production ;
- exposer aux administrateurs via **reverse proxy HTTPS** sur le réseau interne ;
- le **Composer** pédagogique est désactivé en production (`SIGNATURE_MODE=demo` en local uniquement).

Commandes :

```bash
systemctl status signature-cm-interface
systemctl restart signature-cm-interface
# Identifiants initiaux : /etc/signature-cm/credentials
```

## Phase 4 — Recette sur l'environnement de test

Dérouler dans l'ordre (mêmes scénarios que la suite locale `tests/test_module.sh`) :

| # | Scénario | Résultat attendu |
|---|----------|------------------|
| 1 | Envoi SOGo/Roundcube depuis une boîte provisionnée vers une boîte interne | Message reçu en `multipart/signed`, vérification `openssl cms -verify` valide |
| 2 | Même envoi, vérification **visuelle** : SOGo (natif), Roundcube + `rc_smime`, Thunderbird — avec la racine ANTIC installée | Indicateur « signature valide » |
| 3 | Message altéré après signature (rejouer le `.eml` modifié) | Indicateur / vérification **invalide** |
| 4 | Expéditeur sans certificat dans le coffre | Message livré **non signé** ; ligne `NON_SIGNE_CERT_ABSENT` dans le journal |
| 5 | Certificat expiré puis révoqué (avec la CRL/OCSP ANTIC) | Vérification rejetée (`expired` / `revoked`) |
| 6 | Envoi vers un destinataire externe (ex. Gmail) | Message livré ; corps lisible ; signature présente en pièce `smime.p7s` (le module de compatibilité prendra le relais, hors périmètre ici) |
| 7 | Charge : rafale d'envois (ex. 50 messages) | Tous signés et livrés ; latence acceptable ; file Postfix vide (`mailq`) |

| 8 | Intégrité du journal | `python3 .../journal.py --verifier` → chaîne valide |
| 9 | Interface admin | Connexion `/admin`, liste des certificats à jour |
| 10 | Interface journal | `/journal` affiche les opérations + bandeau « INTÈGRE » |

Surveillance pendant la recette :

```bash
tail -f /var/log/mail.log
tail -f /var/log/signature-cm/signature.log
python3 /opt/module_signature/src/journal.py --verifier   # audit intégrité
mailq
```

## Phase 5 — Sécurité du journal et du coffre (production)

Le journal soutient la **non-répudiation** (EF-NR). Mesures en place :

| Menace | Mesure |
|--------|--------|
| Lecture par un utilisateur local | Fichier `600`, répertoire `700`, propriétaire `filtre` |
| Modification / suppression d'entrées | Chaînage SHA-256 (`empreinte_precedente`) — détectable avec `journal.py --verifier` |
| Concurrence Postfix (plusieurs filtres) | Verrou `flock` sur le fichier journal |
| Compromission du serveur messagerie | Relais `SIGNATURE_SYSLOG=1` vers collecteur **hors** du serveur |
| Suppression même par le compte filtre | `chattr +a` (append-only), appliqué par `deploy/installer.sh` si supporté |
| Contenu sensible dans les logs | Aucun corps de message ; uniquement expéditeur, horodatage, statut, message-id |

Le coffre : clés en `600`, répertoires en `700`, refus automatique d'une clé trop
permisse si `SIGNATURE_STRICT_PERMS=1`. Cible production : HSM (clés non exportables).

## Phase 6 — Retour arrière (rollback)

Le retour arrière est immédiat et sans risque pour le flux :

```bash
# retirer l'option -o content_filter=signature:dummy du service submission
sudo nano /etc/postfix/master.cf
sudo postfix reload
```

Le courrier circule alors exactement comme avant l'intégration. Le module
peut rester en place (inactif) pour une réactivation ultérieure.

## Phase 7 — Points de vigilance pour la production

- **VM passive** : déployer le module à l'identique sur la seconde VM Postfix
  une fois son rôle confirmé (bascule), sinon une bascule ferait perdre la
  signature.
- **Sauvegardes / réplication** (MSA 2050 → MSA 2040) : les clés privées du
  coffre ne doivent pas partir en sauvegarde sans chiffrement et contrôle
  d'accès — point déjà relevé dans l'analyse de l'architecture existante.
  La cible HSM supprime ce risque (clés non exportables).
- **Journal** : rotation via `/etc/logrotate.d/signature-cm` ; vérification
  périodique de la chaîne d'intégrité ; alerte SIEM sur statuts `ERREUR` et
  `NON_SIGNE_CERT_ABSENT`.
- **Politique d'échec** : décision formelle fail-open / fail-closed à faire
  valider et à documenter dans le rapport.
