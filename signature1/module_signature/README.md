# Module de signature CMS/S-MIME (EF-SIGN)

Module de **signature côté serveur** du projet de sécurisation de la messagerie
nationale « .cm » (ANTIC/DNC). Chaque message sortant est intercepté au niveau
du serveur **Postfix** et signé au format **CMS/S-MIME** (RFC 5652 / 5751), de
façon totalement **invisible pour l'agent** émetteur.

Le module est **prêt pour la production** : journal chaîné et protégé, coffre
durci, politique d'échec configurable, script d'installation, logrotate et
procédure d'intégration (`INTEGRATION.md`). En local, la PKI de démonstration
remplace la PKI ANTIC.

---

## 1. Correspondance avec la solution technique

Les cinq fonctions internes de la spécification (section 4.2.2) sont implémentées :

| # | Fonction (spécification) | Implémentation |
|---|--------------------------|----------------|
| 1 | Identification de l'expéditeur (champ From / enveloppe) | `src/coffre.py` — recherche du certificat dans le coffre |
| 2 | Calcul de l'empreinte SHA-256 (corps + pièces jointes) | `openssl cms -sign -md sha256` piloté par `src/moteur_signature.py` |
| 3 | Chiffrement de l'empreinte avec la clé privée | idem (clé privée de l'agent, lue dans le coffre) |
| 4 | Construction de la structure CMS/S-MIME (certificat + chaîne inclus) | idem — sortie `multipart/signed`, signature détachée |
| 5 | Journalisation (horodatage, expéditeur, identifiant du message) | `src/journal.py` — JSON chaîné, permissions 600, syslog optionnel |

**Sécurité intégrée (production) :**

- **Journal** : permissions 600/700, chaînage SHA-256 des entrées, verrou
  concurrentiel, relais syslog (`SIGNATURE_SYSLOG=1`), vérification
  `python3 src/journal.py --verifier`.
- **Coffre** : clés en 600, refus si permissions trop ouvertes
  (`SIGNATURE_STRICT_PERMS=1`).
- **Politique d'échec** : `SIGNATURE_ECHEC=fail-open` (défaut) ou `fail-closed`.
- **Déploiement** : `sudo ./deploy/installer.sh` + `deploy/signature-cm.env`.

Composants du périmètre également couverts par le prototype :

- **CA de démonstration** (`pki/creer_pki_demo.sh`) : simule la PKI ANTIC
  (racine + intermédiaire + certificats agents S/MIME, CRL de révocation).
- **Coffre logiciel** (`coffre/`) : un dossier par agent (`cle.pem` en 600 +
  `cert.pem`). En production : HSM — seul `src/coffre.py` serait à réécrire,
  son interface `recuperer_identite()` resterait identique.
- **Moteur de vérification de recette** (`scripts/verifier_signature.sh`) :
  intégrité, chaîne de confiance, validité, révocation (CRL).
- **Accroche Postfix** (`src/filtre_postfix.py`) : `content_filter` simple
  (pipe), conforme au FILTER_README de Postfix. L'alternative milter reste
  possible : seul ce fichier changerait.

**Politique d'échec** : configurable (`SIGNATURE_ECHEC`). Par défaut fail-open
(message transmis non signé, incident journalisé). En fail-closed, Postfix
retient le message en file.

---

## 2. Arborescence

```
module_signature/
├── pki/
│   └── creer_pki_demo.sh        # crée la PKI de démonstration (CA + agents + CRL)
├── coffre/                      # coffre logiciel (généré ; 1 dossier par agent)
├── src/
│   ├── config.py                # chemins (surchargeables par variables d'env.)
│   ├── coffre.py                # accès au coffre de clés (interface HSM future)
│   ├── journal.py               # journalisation JSON (traçabilité EF-NR)
│   ├── moteur_signature.py      # cœur : signature CMS/S-MIME d'un message
│   └── filtre_postfix.py        # accroche Postfix (content_filter, réinjection)
├── deploy/
│   ├── installer.sh             # installation production sur la VM
│   ├── signature-cm.env         # variables d'environnement (modèle)
│   └── logrotate.conf           # rotation du journal (365 jours)
├── scripts/
│   └── verifier_signature.sh    # vérification S/MIME (recette / tests)
├── tests/
│   ├── message_test.eml         # message texte de test
│   ├── message_piece_jointe.eml # message avec pièce jointe
│   └── test_module.sh           # suite de tests automatisée (7 scénarios)
├── docker/                      # labo de bout en bout (Postfix dans un conteneur)
│   ├── Dockerfile, docker-compose.yml, entrypoint.sh
│   ├── envoyer_message_test.py  # envoi SMTP de test
│   └── tester_labo.sh           # test E2E complet en une commande
└── journal/                     # journal des opérations (généré)
```

---

## 3. Démarrage rapide

```bash
cd module_signature

# 1. Créer la PKI de démonstration (une seule fois ; --force pour recréer)
./pki/creer_pki_demo.sh

# 2. Signer un message
python3 src/moteur_signature.py < tests/message_test.eml > /tmp/message_signe.eml

# 3. Vérifier la signature
./scripts/verifier_signature.sh /tmp/message_signe.eml
```

Agents disponibles dans le coffre de démonstration :

| Adresse | État du certificat | Usage |
|---|---|---|
| `agent1@test.cm` | valide | scénarios nominaux |
| `agent2@test.cm` | valide | destinataire / second émetteur |
| `agent-expire@test.cm` | **expiré** | test négatif |
| `agent-revoque@test.cm` | **révoqué** (CRL) | test négatif (vérif. avec `--crl`) |

---

## 4. Comment tester (du plus simple au plus complet)

### Niveau 0 — Interface web pédagogique (recommandé pour débuter)

```bash
./interface/lancer.sh
```

Ouvrez **http://127.0.0.1:8765/** — composez un message, administrez les certificats,
visualisez le mail signé complet. Voir `interface/README.md`.

### Niveau 1 — Suite de tests automatisée (sans serveur mail)

```bash
./tests/test_module.sh
```

7 scénarios, alignés sur le plan de tests de la solution technique (§7.2) :

1. message texte signé → vérification **valide** ;
2. message avec pièce jointe signé → vérification **valide** ;
3. corps altéré après signature → vérification **rejetée** (intégrité) ;
4. pièce jointe altérée → vérification **rejetée** ;
5. expéditeur inconnu du coffre → message transmis **non signé** + journal ;
6. certificat expiré → **rejeté** (`certificate has expired`) ;
7. certificat révoqué → **rejeté** avec contrôle CRL (`certificate revoked`) ;
8. journal en permissions **600** et chaîne d'intégrité **valide** ;
9. entrée supprimée du journal → rupture de chaîne **détectée**.

### Niveau 2 — Vérifications manuelles avec OpenSSL

```bash
# Voir la structure multipart/signed produite
python3 src/moteur_signature.py < tests/message_test.eml | less

# Vérifier « à la main »
openssl cms -verify -in /tmp/message_signe.eml -CAfile pki/ca/chaine.pem -out /dev/null

# Simuler une altération : modifier un caractère du corps puis revérifier → échec
```

### Niveau 3 — Labo de bout en bout avec Postfix (Docker)

Reproduit la machine virtuelle de messagerie de l'architecture existante :
un conteneur Debian + Postfix, le filtre accroché en `content_filter`,
deux boîtes locales (`agent1@test.cm`, `agent2@test.cm`).

```bash
./docker/tester_labo.sh
```

Le script : démarre le conteneur, envoie le message par SMTP (comme le ferait
le webmail), attend la livraison dans la boîte de `agent2`, vérifie que le
message livré est bien signé et valide, puis affiche le journal du module.

Le port SMTP du labo est aussi publié sur `localhost:2525` : vous pouvez y
envoyer vos propres messages (`python3 docker/envoyer_message_test.py --hote
localhost --port 2525`). Arrêt du labo :
`docker compose -f docker/docker-compose.yml down`.

### Niveau 4 — Vérification visuelle dans Thunderbird

C'est le test « côté destinataire » le plus parlant pour une démonstration :

1. Importer l'ancre de confiance : Thunderbird → Paramètres → Vie privée et
   sécurité → Certificats → Gérer les certificats → onglet **Autorités** →
   **Importer** → `pki/ca/racine.crt` → cocher « Confirmer cette AC pour
   identifier les utilisateurs de courrier ».
2. Ouvrir un message signé : sauvegarder la sortie du moteur en `.eml`
   (`python3 src/moteur_signature.py < tests/message_test.eml > signe.eml`)
   puis Fichier → Ouvrir → Fichier message enregistré.
3. Thunderbird affiche l'icône de **signature valide** (S/MIME). Altérer le
   fichier et rouvrir → l'icône passe en signature invalide.

Ce même test se rejouera plus tard sur l'environnement ANTIC avec SOGo
(vérification native) et Roundcube + `rc_smime`.

---

## 5. Intégration future sur l'infrastructure réelle

> Procédure complète (phases, prérequis exploitation, recette, rollback) :
> voir **`INTEGRATION.md`**.

Sur la machine virtuelle de messagerie active (serveur 1 / ESXi), l'accroche
se déclare ainsi (extrait à valider avec l'exploitation) :

```
# /etc/postfix/master.cf
signature unix - n n - 10 pipe
  flags=Rq user=filtre null_sender=
  argv=/opt/module_signature/src/filtre_postfix.py -f ${sender} -- ${recipient}

# activation sur le service smtpd d'émission uniquement (pas de boucle :
# la réinjection passe par pickup, qui n'a pas de content_filter)
smtp inet n - y - - smtpd
  -o content_filter=signature:dummy
```

Points restant à trancher avec l'exploitation (cf. rapport, « éléments à
confirmer ») : mécanisme définitif (milter vs content_filter), VM active vs
passive, accès à la PKI de test ANTIC (remplace la CA de démonstration),
flux CRL/OCSP au pare-feu, remplacement du coffre logiciel par le HSM.

## 6. Ce qui reste spécifique au déploiement ANTIC

- Remplacement de la **PKI de démonstration** par la PKI ANTIC (certificats réels).
- Remplacement du **coffre logiciel** par le **HSM** en production nationale
  (interface `recuperer_identite()` inchangée).
- **Provisionnement automatique** des certificats à la création de compte
  (module séparé dans la conception).
- Décision formelle **fail-open vs fail-closed** avec l'exploitation.
