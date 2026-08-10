# Prompts Nano Banana & Schéma Détaillé des Échanges Postfix → Moteur S/MIME

Ce document contient les prompts **Nano Banana** (en Anglais et en Français) optimisés pour générer une illustration 3D/2D photoréaliste du flux d'échange complet entre le client SMTP, Postfix, le Filtre Pipe, le Moteur S/MIME, le HSM, la PKI et la réinjection.

---

## 🎨 1. PROMPT NANO BANANA (High-Tech 3D Sequence & Architecture Flow)

### 🌟 Option A : Prompt 3D Isometric Workflow (Style Data Architecture Moderne - Recommandé)

```text
High-resolution 3D isometric technical diagram showing the detailed step-by-step sequence flow of an email passing through Postfix and an S/MIME Signature Engine. 
Visual sequence numbered from 1 to 7 with glowing neon directional arrows:
1. "SMTP Client (Kali VM / Thunderbird)" sending raw email via Port 25 to "Postfix SMTP Daemon (smtpd)".
2. "Postfix Incoming Queue" delegating message via UNIX Pipe Stream (stdin) to "Signature Filter Engine (python3 moteur_signature.py)".
3. "Signature Engine" checking X.509 Certificate with "ANTIC PKI CA (Port 8443)" and requesting RSA-4096 signature from "Physical Hardware HSM (192.168.56.8 via PKCS#11)".
4. "Cryptographic Audit Log" sealing transaction with SHA-256 blockchain hash.
5. "Signed S/MIME Mail (multipart/signed)" reinjected via Localhost Loopback (127.0.0.1:10026) back into Postfix with content_filter disabled.
6. "Postfix Outgoing Queue" delivering signed email to Destination MTA.
Clean dark blue technical UI layout, glowing cyan and gold data streams, professional network architecture infographic, 8k resolution, octane render, photorealistic lighting --ar 16:9 --v 6.0
```

---

### 🎨 Option B : Prompt 2D Infographie Séquentielle (Style Rapport & Soutenance)

```text
A detailed 2D technical sequence infographic diagram illustrating the internal Postfix email filtering pipeline.
Flow breakdown:
- Step 1: SMTP Client -> [Port 25] -> Postfix smtpd daemon.
- Step 2: Postfix Queue -> [Pipe stdin] -> Python S/MIME Engine (user: signature).
- Step 3: S/MIME Engine <-> [PKCS#11 API] <-> Hardware HSM (RSA-4096 Key) + ANTIC PKI Certificate check.
- Step 4: S/MIME Engine -> Writes SHA-256 Audit Log -> [Port 10026 Loopback] -> Postfix smtpd (no_filter).
- Step 5: Postfix -> Destination MTA.
Dark mode theme, crisp typography, blue and emerald glowing arrows, vector infographic style, high contrast, clean technical presentation, 8k resolution --ar 16:9
```

---

## 📊 2. DIAGRAMME DE SÉQUENCE MERMAID (Pour intégration directe dans la documentation Markdown)

```mermaid
sequenceDiagram
    autonumber
    actor Client as Client SMTP (Kali VM / Agent)
    participant Postfix25 as Postfix smtpd (Port 25)
    participant QueueIn as File d'Attente (Incoming Queue)
    participant Pipe as Filtre Pipe (master.cf / user:signature)
    participant Moteur as Moteur S/MIME (moteur_signature.py)
    participant PKI as API PKI ANTIC (192.168.56.106:8443)
    participant HSM as Appliance HSM (192.168.56.8 / PKCS#11)
    participant Audit as Journal SHA-256 (Serveur 3)
    participant Loopback as Postfix Re-injection (127.0.0.1:10026)
    participant MTA as MTA Destinataire (Internet / Intranet)

    Client->>Postfix25: 1. SMTP EHLO / MAIL FROM / RCPT TO / DATA (Mail brut RFC 5322)
    Postfix25->>QueueIn: 2. Enregistrement dans la file d'attente
    QueueIn->>Pipe: 3. Déclenchement du filtre (content_filter = signature_filter)
    Pipe->>Moteur: 4. Transmission du mail sur stdin (sys.stdin.buffer.read)
    
    activate Moteur
    Moteur->>PKI: 5. Vérification du certificat émetteur (GET /v1/certificats/{email})
    PKI-->>Moteur: 6. Statut certificat (VALIDE / EXPIRED / REVOKED)
    
    alt Mode HSM (SIGNATURE_HSM=1)
        Moteur->>HSM: 7a. Session PKCS#11 : CKM_RSA_PKCS_PSS (Condensat SHA-256)
        HSM-->>Moteur: 7b. Empreinte chiffrée par la clé maîtresse RSA 4096
    else Mode Fichiers (SIGNATURE_HSM=0)
        Moteur->>Moteur: 7c. Signature OpenSSL via cert.pem + cle.pem local
    end
    
    Moteur->>Audit: 8. Écriture du log d'audit avec hachage SHA-256 chaîné
    Moteur->>Moteur: 9. Emballage MIME multipart/signed (S/MIME v3.2)
    
    Moteur->>Loopback: 10. Connection SMTP 127.0.0.1:10026 (sendmail / socket)
    deactivate Moteur
    
    Loopback->>Loopback: 11. Validation IP 127.0.0.1 + Désactivation filtrage (-o content_filter=)
    Loopback->>MTA: 12. Acheminement du message signé S/MIME vers le destinataire final
```

---

## 📋 Instructions pour Nano Banana :

1. Ouvrez l'interface **Nano Banana** (ou Midjourney / DALL-E 3).
2. Copiez l'un des prompts (Option A ou B).
3. Définissez le format d'image sur **16:9**.
4. Vous obtiendrez un visuel haute définition du flux de messagerie et de signature prêt pour vos présentations ou rapports !
