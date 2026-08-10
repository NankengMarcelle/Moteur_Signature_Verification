# Interface web — administration et journal

## Deux modes

| Mode | Variable | Usage | Pages |
|------|----------|-------|-------|
| **Démo** | `SIGNATURE_MODE=demo` | Développement local | Composer + Utilisateurs + Admin + Journal + Guide |
| **Production** | `SIGNATURE_MODE=production` | VM serveur messagerie | **Utilisateurs + Admin + Journal** (auth obligatoire) |

## Local (démo)

```bash
./interface/lancer.sh
# http://127.0.0.1:8765/
```

## Production (VM serveur)

Installée par `sudo ./deploy/installer.sh` :

- Service : `signature-cm-interface.service`
- URL : `http://127.0.0.1:8765/utilisateurs`, `/admin` et `/journal`
- Identifiants : `/etc/signature-cm/env` + `/etc/signature-cm/credentials`

```bash
systemctl status signature-cm-interface
```

Exposer aux administrateurs via reverse proxy HTTPS (réseau interne ANTIC), jamais directement sur Internet.

## Utilisateurs (`/utilisateurs`)

- Registre **persistant** (SQLite : `data/utilisateurs.db`)
- **Créer** un utilisateur .cm, avec ou sans certificat immédiat
- **Associer** un certificat à un compte déjà existant sans certificat
- Synchronisation automatique avec les agents déjà présents dans le coffre

## Administration (`/admin`)

- Tableau de bord : statut de **tous** les certificats (valide, expiré, révoqué, absent)
- **Provisionner** un nouvel utilisateur (clé → CSR → certificat → coffre)
- **Révoquer** un certificat
- Domaine **.cm uniquement** (pas .com)

## Journal (`/journal`)

- Dernières opérations de signature (sans contenu de message)
- Vérification automatique de la **chaîne d'intégrité** cryptographique
