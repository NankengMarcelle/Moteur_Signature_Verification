<?php
/**
 * Plugin Roundcube : smime_badge
 *
 * Affiche un badge visuel de statut S/MIME dans la liste des messages
 * (boîte de réception) AVANT l'ouverture du courrier, en lisant
 * l'en-tête X-SMIME-Status injecté par le filtre Postfix de réception.
 *
 * Badges affichés :
 *   🛡️  VERIFIED     — Signé & Vérifié ANTIC          (vert)
 *   ⚠️  TAMPERED     — Signature Invalide / Altéré     (rouge)
 *   📭  UNSIGNED     — Non signé                       (gris)
 *   🔶  UNKNOWN_CA   — Signé — CA Non Reconnue         (orange)
 *
 * Installation :
 *   1. Copier ce dossier dans /var/www/html/roundcube/plugins/smime_badge/
 *   2. Ajouter 'smime_badge' dans $config['plugins'] de config.inc.php
 *   3. Redémarrer Apache / PHP-FPM
 */

class smime_badge extends rcube_plugin
{
    public $task = 'mail';

    public function init()
    {
        $this->include_stylesheet($this->local_skin_path() . '/smime_badge.css');
        $this->include_script('smime_badge.js');

        // Accrocher sur l'événement de rendu de la liste des messages
        $this->add_hook('messages_list', [$this, 'injecter_badge_liste']);

        // Accrocher sur l'affichage complet d'un message ouvert
        $this->add_hook('message_load', [$this, 'charger_entetes_smime']);
        $this->add_hook('message_headers_output', [$this, 'afficher_bandeau_message']);
    }

    /**
     * Injecte les données de statut S/MIME dans chaque ligne de la liste de messages.
     * Roundcube récupère les en-têtes supplémentaires et les passe à JavaScript
     * via l'objet rcmail.env.messages.
     */
    public function injecter_badge_liste($args)
    {
        // Demander à Roundcube de récupérer l'en-tête X-SMIME-Status
        // lors de la récupération IMAP de la liste des messages
        if (!in_array('X-SMIME-Status', rcube::get_instance()->config->get('fetch_headers', []))) {
            $headers = rcube::get_instance()->config->get('fetch_headers', []);
            $headers[] = 'X-SMIME-Status';
            $headers[] = 'X-SMIME-Signer';
            rcube::get_instance()->config->set('fetch_headers', $headers);
        }
        return $args;
    }

    /**
     * Charge les en-têtes X-SMIME-* lors de l'ouverture d'un message.
     */
    public function charger_entetes_smime($args)
    {
        if (!empty($args['object'])) {
            $msg = $args['object'];
            $statut  = $msg->headers->get('x-smime-status')  ?? 'UNSIGNED';
            $signeur = $msg->headers->get('x-smime-signer')  ?? '';
            $sujet   = $msg->headers->get('x-smime-cert-subject') ?? '';
            $date    = $msg->headers->get('x-smime-verified-at')  ?? '';

            $this->rc->output->set_env('smime_status',  strtoupper(trim($statut)));
            $this->rc->output->set_env('smime_signer',  $signeur);
            $this->rc->output->set_env('smime_subject', $sujet);
            $this->rc->output->set_env('smime_date',    $date);
        }
        return $args;
    }

    /**
     * Affiche un bandeau de statut S/MIME en haut du message ouvert.
     */
    public function afficher_bandeau_message($args)
    {
        return $args;
    }

    /**
     * Chemin vers les fichiers de style selon le skin actif.
     */
    private function local_skin_path()
    {
        return $this->home . '/skins/elastic';
    }
}
