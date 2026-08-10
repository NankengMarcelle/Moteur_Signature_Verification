/**
 * smime_badge.js — Plugin Roundcube pour l'affichage des badges S/MIME
 *
 * Lit l'en-tête X-SMIME-Status sur chaque ligne de la liste de messages
 * et injecte dynamiquement un badge visuel coloré AVANT l'ouverture du mail.
 *
 * Compatible Roundcube 1.5+ (skin Elastic & Larry)
 */

(function (window, document, rcmail) {
    'use strict';

    /** Définition des badges selon la valeur de X-SMIME-Status */
    const BADGES = {
        'VERIFIED': {
            icone: '🛡️',
            label: 'Signé & Vérifié ANTIC',
            classe: 'smime-badge smime-verified',
            title: 'Ce message a été signé par la PKI ANTIC et son intégrité est garantie.'
        },
        'TAMPERED': {
            icone: '⚠️',
            label: 'Signature Invalide — Message Altéré',
            classe: 'smime-badge smime-tampered',
            title: 'ATTENTION : La signature cryptographique ne correspond pas au contenu. Ce message a peut-être été modifié en transit.'
        },
        'UNSIGNED': {
            icone: '📭',
            label: 'Non signé',
            classe: 'smime-badge smime-unsigned',
            title: 'Ce message ne contient pas de signature S/MIME sécurisée.'
        },
        'UNKNOWN_CA': {
            icone: '🔶',
            label: 'Signé — CA Non Reconnue',
            classe: 'smime-badge smime-unknown-ca',
            title: 'Ce message est signé mais l\'autorité de certification n\'est pas reconnue par la PKI ANTIC.'
        }
    };

    /** Crée l'élément HTML du badge */
    function creerBadge(statut) {
        const def = BADGES[statut] || BADGES['UNSIGNED'];
        const span = document.createElement('span');
        span.className = def.classe;
        span.title = def.title;
        span.innerHTML = `${def.icone} <span class="smime-label">${def.label}</span>`;
        return span;
    }

    /** Injecte les badges dans la liste des messages (boîte de réception) */
    function injecterBadgesListe() {
        const rows = document.querySelectorAll('#messagelist tbody tr, .message-list tr.message');
        rows.forEach(function (row) {
            // Éviter les traitements répétés
            if (row.dataset.smimeBadge) return;
            row.dataset.smimeBadge = '1';

            // Lire le statut depuis l'attribut data ou la classe Roundcube
            const statut = row.dataset.smimeStatus
                || row.getAttribute('data-smime-status')
                || (row.classList.contains('smime-verified') ? 'VERIFIED' : null)
                || (row.classList.contains('smime-tampered') ? 'TAMPERED' : null)
                || (row.classList.contains('smime-unknown') ? 'UNKNOWN_CA' : null)
                || 'UNSIGNED';

            // Cible : colonne "Expéditeur" ou première cellule significative
            const cellule = row.querySelector('td.from, td.sender, td.rcmContactAddress, td:nth-child(2)');
            if (cellule) {
                const badge = creerBadge(statut);
                badge.style.float = 'right';
                badge.style.marginLeft = '6px';
                cellule.appendChild(badge);
            }
        });
    }

    /** Affiche un bandeau en haut du message ouvert */
    function afficherBandeauMessage() {
        const statut = rcmail.env.smime_status || 'UNSIGNED';
        const signeur = rcmail.env.smime_signer || '';
        const sujet = rcmail.env.smime_subject || '';
        const date = rcmail.env.smime_date || '';
        const def = BADGES[statut] || BADGES['UNSIGNED'];

        // Supprimer bandeau précédent si présent
        const ancienBandeau = document.getElementById('smime-message-banner');
        if (ancienBandeau) ancienBandeau.remove();

        // Conteneur du message ouvert
        const conteneur = document.getElementById('messagebody')
            || document.querySelector('.rcmMessageBody')
            || document.querySelector('#message-content');
        if (!conteneur) return;

        const bandeau = document.createElement('div');
        bandeau.id = 'smime-message-banner';
        bandeau.className = `smime-banner ${statut.toLowerCase()}`;

        let detail = '';
        if (signeur) detail += `<span class="smime-detail"><strong>Expéditeur signataire :</strong> ${signeur}</span>`;
        if (sujet) detail += `<span class="smime-detail"><strong>Certificat :</strong> ${sujet}</span>`;
        if (date) detail += `<span class="smime-detail"><strong>Vérifié le :</strong> ${date}</span>`;

        bandeau.innerHTML = `
            <div class="smime-banner-main">
                <span class="smime-banner-icone">${def.icone}</span>
                <span class="smime-banner-label">${def.label}</span>
                <button class="smime-banner-close" onclick="this.parentElement.parentElement.remove()">✕</button>
            </div>
            ${detail ? `<div class="smime-banner-details">${detail}</div>` : ''}
        `;

        conteneur.insertBefore(bandeau, conteneur.firstChild);
    }

    /** Initialisation du plugin au chargement de l'interface */
    if (window.rcmail) {
        rcmail.addEventListener('init', function () {
            // Injection des badges à l'ouverture de la boîte de réception
            rcmail.addEventListener('listupdate', injecterBadgesListe);
            rcmail.addEventListener('message_load', afficherBandeauMessage);

            // Premier appel immédiat
            setTimeout(injecterBadgesListe, 200);
        });
    }

}(window, document, window.rcmail || {}));
