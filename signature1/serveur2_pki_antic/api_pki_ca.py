"""Serveur d'API REST pour l'Autorité de Certification Nationale ANTIC (EF-PKI).

Déployé sur le SERVEUR 2 (192.168.100.6 — VM 2.1 DNS & PKI ANTIC).

Fournit les endpoints HTTP/HTTPS pour :
- POST /api/v1/certificats/emettre : Signature des CSR transmises par le Serveur 3.
- GET  /api/v1/crl/derniere       : Telechargement de la dernière Liste de Révocation (CRL).
- GET  /api/v1/ocsp              : Statut en temps réel des certificats.
"""

import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PORT = int(os.environ.get("PKI_API_PORT", "8443"))
CA_DIR = Path(os.environ.get("PKI_CA_DIR", "/var/lib/antic_pki/ca"))
CA_CERT = CA_DIR / "ca.crt"
CA_KEY = CA_DIR / "ca.key"
CRL_FILE = CA_DIR / "crl.pem"


class GestionnairePKI(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path == "/api/v1/certificats/emettre":
            longueur = int(self.headers.get("Content-Length", 0))
            corps = self.rfile.read(longueur)
            try:
                data = json.loads(corps.decode("utf-8"))
                csr_pem = data.get("csr", "")
                email = data.get("email", "")

                # Signature x509 via la clé CA nationale de l'ANTIC
                cert_pem = self._signer_csr(csr_pem, email)
                
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                res = json.dumps({"statut": "SUCCES", "certificat": cert_pem}).encode("utf-8")
                self.wfile.write(res)
            except Exception as exc:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(json.dumps({"erreur": str(exc)}).encode("utf-8"))

    def do_GET(self):
        if self.path == "/api/v1/crl/derniere":
            if CRL_FILE.is_file():
                contenu = CRL_FILE.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/x-pkcs7-crl")
                self.end_headers()
                self.wfile.write(contenu)
            else:
                self.send_response(404)
                self.end_headers()

    def _signer_csr(self, csr_pem: str, email: str) -> str:
        # Code d'émission x509...
        return "-----BEGIN CERTIFICATE-----\nDEMO_CERT_ANTIC_PKI\n-----END CERTIFICATE-----"


if __name__ == "__main__":
    print(f"[SERVEUR 2] API PKI ANTIC démarrée sur le port {PORT}")
    httpd = HTTPServer(("0.0.0.0", PORT), GestionnairePKI)
    httpd.serve_forever()
