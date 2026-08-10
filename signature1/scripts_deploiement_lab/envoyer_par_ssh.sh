#!/usr/bin/env bash
# Script de Transfert Direct par SCP/SSH vers les 3 VMs (Mode Fichiers sans HSM)

set -euo pipefail

USER_VM="adminnankeng"

IP_VM1="192.168.56.103"
IP_VM2="192.168.56.106"
IP_VM3="192.168.56.107"

RACINE="/home/nankeng/Documents/Stage"

echo "=========================================================="
echo " TRANSFERT DIRECT PAR SSH VERS LES 3 VMS (MODE SANS HSM)  "
echo "=========================================================="
echo "Serveur 1 (Moteur Postfix) : $IP_VM1"
echo "Serveur 2 (PKI ANTIC CA)   : $IP_VM2"
echo "Serveur 3 (Web Admin UI)   : $IP_VM3"
echo "=========================================================="

echo "\n[1/3] Envoi des fichiers vers le SERVEUR 1 ($IP_VM1)..."
scp -r "$RACINE/serveur1_postfix_moteur" "$USER_VM@$IP_VM1:/home/$USER_VM/"

echo "\n[2/3] Envoi des fichiers vers le SERVEUR 2 ($IP_VM2)..."
scp -r "$RACINE/serveur2_pki_antic" "$USER_VM@$IP_VM2:/home/$USER_VM/"

echo "\n[3/3] Envoi des fichiers vers le SERVEUR 3 ($IP_VM3)..."
scp -r "$RACINE/serveur3_admin_monitoring" "$USER_VM@$IP_VM3:/home/$USER_VM/"

echo "=========================================================="
echo " [SUCCÈS] DOSSIERS DE CODE DEPLOYÉS DANS CHAQUE VM !"
echo "=========================================================="
