// OmniSym Frontend Logic & Multilingual Engine
const TRANSLATIONS = {
  fr: {
    // Brand & Header
    brand_title: "OmniSym — Client Multi-Debrid Symlink & DL",
    tab_queue: "File d'attente",
    tab_settings: "Paramètres",
    api_test_ok: "Test API OK",
    api_test_err: "Échec Test API",
    api_testing: "Vérification API...",
    status_dl: "DL en cours ({n})",
    status_sym: "Symlink en cours ({n})",
    status_unreachable: "Serveur OmniSym injoignable",

    // Toolbar
    btn_add_torrent: "Ajouter un torrent / magnet",
    btn_add_ddl: "Ajouter liens DDL",
    btn_download: "Télécharger",
    tip_download_local: "Basculer en téléchargement réel sur le serveur",
    modal_upload_title: "Ajouter un Téléchargement",
    tab_magnet: "Lien Magnet",
    tab_torrent_file: "Fichier .torrent",
    tab_ddl: "Liens DDL (Direct)",
    tab_ddl_nav: "Liens DDL",
    lbl_magnet_input: "Lien(s) Magnet ou URL(s) :",
    ph_magnet_input: "magnet:?xt=urn:btih:...",
    hint_magnet_multiple: "Vous pouvez coller un ou plusieurs liens (un par ligne).",
    lbl_torrent_file: "Sélectionner ou glisser un fichier .torrent :",
    dropzone_prompt: "Glissez vos fichiers .torrent ici ou cliquez pour parcourir",
    dropzone_files_selected: "{n} fichier(s) sélectionné(s) :",
    lbl_ddl_input: "Lien(s) direct(s) (Rapidgator, 1fichier, Turbobit, etc.) :",
    ph_ddl_input: "https://rapidgator.net/file/...&#10;https://1fichier.com/?...",
    lbl_ddl_password: "Mot de passe éventuel (optionnel) :",
    ph_ddl_password: "Mot de passe des archives / liens si nécessaire",
    hint_ddl_multiple: "Collez vos liens directs hébergeurs (un par ligne). Débridage automatique via AllDebrid.",
    ddl_card_title: "Téléchargements Directs Hébergeurs (DDL)",
    ddl_card_desc: "Débridez vos liens Rapidgator, 1fichier, Turbobit, Nitroflare... directement via AllDebrid et téléchargez-les sur votre serveur.",
    btn_ddl_submit: "Débrider & Télécharger en DDL",
    title_ddl_queue: "Téléchargements DDL en cours & terminés",
    lbl_max_concurrent_dl: "Nombre de téléchargements simultanés en DDL :",
    hint_max_concurrent_dl: "Nombre de téléchargements simultanés (torrents/magnets en mode copie et liens directs DDL). Par défaut : 3.",
    st_in_progress: "Débridage en cours...",
    st_init_transfer: "Initialisation transfert...",
    st_resolving: "Débridage AllDebrid...",
    st_queued: "En attente (slot DL)",
    lbl_elapsed: "Écoulé :",
    lbl_eta: "Restant :",
    lbl_size_total: "Taille totale :",
    lbl_size_progress: "Progression :",
    lbl_size_final: "Taille finale :",
    tip_elapsed_time: "Temps écoulé depuis le début du téléchargement",
    tip_eta_time: "Temps restant estimé avant la fin du téléchargement",
    tag_ddl: "DDL Direct",
    title_tabs_visibility: "Gestion des onglets de navigation",
    desc_tabs_visibility: "Activez ou masquez individuellement les onglets de la barre de navigation selon vos besoins :",
    lbl_enable_queue_tab: "Onglet File d'attente",
    hint_enable_queue_tab: "File globale des torrents, magnets et téléchargements.",
    lbl_enable_ddl_tab: "Onglet Liens DDL",
    hint_enable_ddl_tab: "Espace dédié aux téléchargements directs hébergeurs (JDownloader).",
    lbl_enable_finder_tab: "Onglet Recherche",
    hint_enable_finder_tab: "Moteur de recherche unifié (Torrents, Magnets & DDL).",
    lbl_enable_wanted_tab: "Onglet Wanted *arr",
    hint_enable_wanted_tab: "Exploration et recherche directe des médias manquants (Radarr, Sonarr, Whisparr...).",
    tab_wanted: "Wanted *arr",
    title_wanted: "🎯 Médias Manquants & Wanted (*arr)",
    desc_wanted: "Consultez la liste des médias manquants ou dont la qualité n'est pas atteinte dans Radarr, Sonarr, Whisparr... et lancez la recherche automatique en un clic ou cherchez en DDL.",
    wanted_opt_all_instances: "🌐 Toutes les instances",
    wanted_opt_missing: "❌ Manquants (Missing)",
    wanted_opt_cutoff: "⚠️ Qualité non atteinte (Cutoff Unmet)",
    wanted_ph_search: "Filtrer par titre ou mot-clé...",
    wanted_btn_refresh: "🔄 Rafraîchir",
    wanted_btn_resync: "⚡ Resynchroniser *arr",
    tip_wanted_resync: "Demande à vos services *arr de réactualiser l'état des téléchargements et fichiers",
    lbl_wanted_default_instance: "Service / Instance par défaut dans l'onglet Wanted :",
    hint_wanted_default_instance: "Définit quel service (ou toutes les instances) s'affiche en premier à l'ouverture de l'onglet Wanted.",
    lbl_finder_default_mode: "Mode de recherche par défaut dans l'onglet Recherche :",
    hint_finder_default_mode: "Définit le mode de recherche actif par défaut à l'ouverture de l'onglet Recherche (Magnets, Liens DDL ou Tout).",
    wanted_btn_search_arr: "🔍 Rechercher (*arr)",
    wanted_btn_search_ddl: "🌐 Chercher en DDL",
    wanted_btn_open_arr: "🔗 Ouvrir dans *arr",
    wanted_btn_batch_search: "⚡ Tout rechercher ({n})",
    wanted_select_all: "Tout cocher",
    wanted_no_items: "Aucun média manquant trouvé pour ces critères.",
    wanted_loading: "Chargement des éléments manquants...",
    wanted_search_triggered: "✓ Recherche lancée !",
    wanted_batch_success: "{n} recherche(s) déclenchée(s) avec succès.",
    wanted_batch_confirm: "Voulez-vous déclencher la recherche pour les {n} éléments sélectionnés ?",
    wanted_page_info: "Page {page} sur {total_pages} ({total} éléments)",
    wanted_per_page: "Par page :",
    lbl_enable_scanner_tab: "Onglet Médiathèque & Liens",
    hint_enable_scanner_tab: "Exploration et surveillance des liens et fichiers médias.",
    lbl_ddl_download_dir: "Dossier de destination complet pour les liens DDL",
    hint_ddl_download_dir: "Chemin complet où sont enregistrés les téléchargements directs hébergeurs (Rapidgator, 1fichier, etc.). Modifiable à tout moment ici ou directement lors de chaque ajout.",
    lbl_ddl_dest_path: "Dossier de destination complet :",
    lbl_remember_ddl_dest: "Retenir ce dossier par défaut pour les prochains téléchargements DDL",
    // Multi-Engine Finder
    tab_finder_nav: "Recherche",
    finder_title: "Recherche Multi-Moteurs (Torrents, Magnets & DDL)",
    finder_subtitle: "Interroge simultanément DuckDuckGo, Brave, Bing, Yandex, Google, Yahoo, Mojeek... pour extraire des liens vérifiés directement téléchargeables dans OmniSym.",
    opt_finder_mode_torrent: "🧲 Magnets & Torrents (Deep)",
    opt_finder_mode_hoster: "🔗 Liens DDL (site:)",
    opt_finder_mode_both: "⚡ Tout (Torrent + DDL)",
    ph_finder_query: "Ex: Dune Part Two 2024 MULTI 1080p...",
    btn_finder_search: "Rechercher",
    finder_adv_settings: "⚙️ Paramètres avancés (moteurs actifs, filtres, similarité)",
    finder_lbl_engines: "Moteurs de recherche actifs :",
    finder_site_filter: "Sources / Domaines (mode site:) :",
    finder_sources_presets_lbl: "Sources rapides :",
    finder_badge_source_page: "🌐 Page source",
    finder_badge_rss: "📡 RSS",
    finder_rss_feeds: "📡 Flux RSS sources (URLs séparées par des virgules)",
    ph_finder_rss_feeds: "Ex: https://exemple.com/feed/ (URLs séparées par des virgules)",
    hint_finder_rss_feeds: "Flux XML publics interrogés en complément lors des recherches (pages 1 à 3) avec filtrage local par titre.",
    finder_use_private_sources: "Sources Torrent personnelles",
    tip_finder_private_sources: "Inclure vos sources torrent personnelles configurées dans votre instance",
    finder_torrent_sources: "Sources Torrent personnelles (URLs avec {query})",
    ph_finder_torrent_sources: "Ex: https://exemple.tld/s/{query}",
    hint_finder_torrent_sources: "URLs personnelles interrogées directement en mode Torrent/Tout (stockées uniquement localement dans finder_config.json / OMNISYM_TORRENT_SOURCES, jamais dans le dépôt public).",
    btn_add_torrent_source: "+ Ajouter une source",
    finder_no_torrent_sources: "Aucune source personnelle configurée. Cliquez sur « + Ajouter une source ».",
    finder_per_page: "Par page :",
    opt_all: "Tous",
    btn_open_source_page: "Ouvrir la page ↗",
    finder_region: "Région",
    finder_safesearch: "Filtre parental",
    finder_max_results: "Résultats max / moteur",
    finder_max_scrape: "Pages max à analyser (Torrent)",
    finder_min_sim: "Similarité minimum (%)",
    finder_timeout: "Timeout réseau (sec)",
    finder_chk_verify: "Vérifier validité des liens",
    btn_save_finder_default: "💾 Enregistrer comme défaut",
    finder_searching_title: "Recherche sur les moteurs et scan des liens...",
    finder_searching_desc: "Interrogation des moteurs configurés, extraction des trackers et test de validité des liens.",
    btn_sel_all: "Tout cocher",
    btn_sel_none: "Tout décocher",
    btn_sel_magnets: "Magnets seuls",
    btn_sel_ddl: "DDL seuls",
    btn_copy_selected: "📋 Copier sélectionnés",
    btn_dl_selected_pyrdt: "Télécharger la sélection dans OmniSym",
    btn_dl_item: "Télécharger dans OmniSym",
    title_rejected_items: "⚠️ Liens écartés / non retenus",
    lbl_dest_service: "Service / Catégorie :",
    lbl_transfer_mode: "Mode de transfert :",
    opt_mode_auto: "Auto (selon le service)",
    btn_send_debrid: "Envoyer vers le débrideur",
    upload_sending: "Envoi en cours...",
    upload_success: "{n} élément(s) envoyé(s) avec succès !",
    err_no_input: "Veuillez fournir un lien magnet ou sélectionner un fichier .torrent.",
    err_upload_failed: "Échec de l'envoi vers le débrideur.",
    lbl_destination: "Destination :",
    sel_count: "{n} sélectionné(s)",
    btn_retry: "Relancer",
    btn_pause: "Pause",
    btn_resume: "Reprendre",
    btn_change_mode: "⇄ Changer type",
    btn_delete: "Supprimer",
    btn_purge_completed: "Purger terminés",
    select_all: "Tout sélectionner",

    // Queue Table Headers
    th_id: "ID (AD / Hash)",
    th_name: "Nom",
    th_service: "Service / Mode",
    th_speed: "Vitesse / Débit",
    th_status: "Statut",
    th_actions: "Actions",
    tip_sort_id: "Trier par ID (cliquer pour inverser)",
    tip_sort_name: "Trier par Nom (cliquer pour inverser)",
    tip_sort_cat: "Trier par Catégorie (cliquer pour inverser)",
    tip_sort_speed: "Trier par Vitesse / Débit (cliquer pour inverser)",
    tip_sort_status: "Trier par Statut (cliquer pour inverser)",
    no_torrents: "Aucun torrent en file d'attente",
    tag_dl: "DL réel",
    tag_sym: "Symlink",
    tip_change_mode: "Modifier le type (Symlink / DL réel) ou le service et redémarrer",
    cm_modal_title: "⇄ Modifier le type / service & redémarrer",
    cm_modal_desc_one: "{name} (actuel : {mode} • {cat})",
    cm_modal_desc_multi: "{n} téléchargement(s) sélectionné(s)",
    cm_lbl_category: "Service / Catégorie de destination :",
    cm_keep_category: "— Conserver le service actuel —",
    cm_opt_reset: "Réinitialiser et redémarrer le téléchargement (supprime les anciens fichiers / symlinks locaux)",
    cm_ddl_mode_locked: "Les liens DDL directs utilisent toujours le téléchargement réel. Vous pouvez néanmoins changer leur service et redémarrer.",
    cm_btn_apply: "Appliquer & redémarrer",
    cm_btn_apply_no_reset: "Appliquer sans redémarrer",
    tag_debrided_cache: "Déjà débridé (Cache)",
    tag_debrided_ready: "Débridé",
    tag_debrided_pending: "Non débridé",
    tip_debrided_cache: "Fichier déjà présent sur les serveurs Debrid (Instantané)",
    tip_debrided_ready: "Fichier débridé et disponible sur le cloud",
    tip_debrided_pending: "Fichier en cours de téléchargement chez le fournisseur (non débridé)",
    st_cloud_dl: "Débridage cloud",

    // Statuses
    st_completed: "Terminé",
    st_paused: "En pause",
    st_error: "Erreur",
    st_rclone_wait: "Attente rclone",
    st_rclone_retry: "Attente rclone (tentative {attempt}/{total} • dans {sec}s)",
    st_copying: "Copie locale",
    st_downloading: "Téléchargement",

    // Queue Filters & Groups
    q_filter_label: "Filtrer\u00A0:",
    q_filter_all: "Tous",
    q_filter_copying: "Copie locale",
    q_filter_queued: "En attente",
    ph_queue_search: "Rechercher dans la file...",
    tip_clear_search: "Effacer la recherche",
    q_no_search_results: "Aucun élément ne correspond à votre recherche « {query} »",
    btn_search: "Rechercher",
    tip_search_alternative: "Rechercher une source alternative dans OmniSym Finder",
    tip_view_imdb: "Voir sur IMDb",
    tip_view_tvdb: "Voir sur TheTVDB",
    tip_search_imdb: "Rechercher sur IMDb",
    tip_search_tvdb: "Rechercher sur TheTVDB",
    q_filter_downloading: "Tous transferts",
    q_filter_debriding: "Débridage en cours",
    q_filter_failed: "En échec",
    q_filter_completed: "Terminés",
    q_filter_paused: "En pause",
    q_group_by: "Grouper\u00A0:",
    q_group_status: "Par Statut / Type",
    q_group_category: "Par Catégorie",
    q_group_mode: "Par Mode",
    q_group_none: "Liste plate",
    q_sort_label: "Trier\u00A0:",
    opt_sort_status_asc: "⚡ Statut (Copie → Attente → Cloud)",
    opt_sort_status_desc: "⚡ Statut (Inversé)",
    opt_sort_speed_desc: "⚡ Vitesse (du + rapide)",
    opt_sort_speed_asc: "⚡ Vitesse (du + lent)",
    opt_sort_name_asc: "🔤 Nom (A → Z)",
    opt_sort_name_desc: "🔤 Nom (Z → A)",
    opt_sort_id_desc: "🔢 ID (Plus récent)",
    opt_sort_id_asc: "🔢 ID (Plus ancien)",
    opt_sort_cat_asc: "📁 Catégorie (A → Z)",
    opt_sort_cat_desc: "📁 Catégorie (Z → A)",
    q_expand_all: "Tout déplier",
    q_collapse_all: "Tout replier",
    btn_force_refresh: "Rafraîchir (Arr / Débrideur / rclone)",
    tip_force_refresh: "Forcer la synchronisation immédiate avec le débrideur et les services Arr",
    syncing: "Synchronisation...",
    sync_success: "Synchronisé !",
    st_debriding: "Débridage en cours",
    lbl_cloud_speed: "Débridage\u00A0:",
    lbl_local_speed: "DL Local\u00A0:",
    tip_cloud_speed: "Débit de débridage cloud AllDebrid",
    tip_local_speed: "Débit téléchargement local",
    tip_global_cloud_speed: "Débit global de débridage cloud AllDebrid",
    tip_global_local_speed: "Débit global de téléchargement local",
    tip_group_speed: "Débit cumulé de ce groupe",
    q_grp_copying: "Copie locale en cours",
    q_grp_queued: "En attente de slot",
    q_grp_debriding: "Débridage cloud en cours",
    q_grp_downloading: "Téléchargements / Transferts en cours",
    q_grp_paused: "En pause / En attente",
    q_grp_failed: "En échec / Erreurs",
    q_grp_completed: "Terminés",
    q_grp_other: "Autres",
    q_grp_cat_prefix: "Catégorie :",
    q_grp_mode_symlink: "Mode Symlink (Instantané)",
    q_grp_mode_download: "Mode Téléchargement réel (Local)",
    q_grp_mode_ddl: "Téléchargement Direct (DDL)",
    q_no_filtered_torrents: "Aucun élément ne correspond au filtre sélectionné",

    // Delete Modal
    modal_title: "Options de suppression",
    modal_desc: "Retirer {n} élément(s) de la liste OmniSym :",
    opt_del_files: "Supprimer aussi les fichiers / liens symboliques locaux",
    opt_del_ad: "Supprimer aussi le magnet chez le fournisseur",
    opt_del_remember: "Mémoriser mon choix",
    btn_cancel: "Annuler",
    btn_confirm_delete: "Confirmer la suppression",

    // Settings Sub-categories
    nav_provider: "Fournisseur & API",
    nav_storage: "Dossiers & Stockage",
    nav_services: "Services (*arr)",
    nav_finder: "Recherche & Finder",
    nav_scanner: "Médiathèque & Liens",
    nav_automation: "Automatisation",
    nav_security: "Sécurité",
    nav_appearance: "Styles & Affichage",
    nav_notifications: "Notifications",
    nav_system: "Performances & Système",

    // Settings Section Titles
    sec_provider: "1. Fournisseur & API Debrid",
    sec_storage: "2. Dossiers & Stockage",
    sec_services: "3. Services, Catégories *arr & Destinations",
    sec_finder_settings: "4. Recherche Multi-Moteurs & Finder",
    sec_scanner_settings: "5. Médiathèque & Surveillance des Liens",
    sec_automation: "6. Automatisation & Nettoyage",
    sec_security: "7. Sécurité & Authentification",
    sec_appearance: "8. Styles & Affichage",
    sec_notifications: "9. Notifications Telegram",
    sec_system: "10. Performances & Système",
    sec_about: "À propos & Version",
    hint_about_app: "Fast Multi-Debrid Symlink & Download Client pour la suite *arr.",

    // Wanted in Services section
    sec_wanted_settings: "Configuration de l'onglet Wanted (*arr)",
    hint_wanted_default_instance_desc: "Définissez le comportement par défaut de l'explorateur de médias manquants (*arr Wanted).",

    // Finder settings section
    hint_finder_settings_desc: "Configurez le comportement par défaut de l'explorateur unifié (moteurs de recherche, mode de requêtage, filtres hébergeurs, quotas et similarité).",
    hint_finder_engines: "Cochez les moteurs interrogés simultanément lors des recherches.",
    hint_finder_site_filter: "Domaines cibles (séparés par des virgules) utilisés par défaut pour les recherches DDL & sites sources.",
    hint_finder_region: "Localisation et langue préférée transmises aux moteurs de recherche.",
    hint_finder_safesearch: "Niveau de filtrage du contenu adulte ou sensible.",
    hint_finder_max_results: "Nombre maximum de résultats bruts récupérés par moteur interrogé.",
    hint_finder_max_scrape: "Nombre maximum de pages HTML explorées pour extraire les hash et liens torrents/magnets.",
    hint_finder_min_sim: "Pourcentage minimal de similarité textuelle avec votre recherche.",
    hint_finder_timeout: "Temps d'attente maximum par requête vers les moteurs et trackers.",
    opt_finder_region_fr: "France (fr-fr)",
    opt_finder_region_us: "International / US (us-en)",
    opt_safesearch_off: "Désactivé (off)",
    opt_safesearch_moderate: "Modéré",
    opt_safesearch_strict: "Strict",

    // Fields & Labels
    lbl_provider: "Fournisseur de Débridage (Provider)",
    hint_provider: "Choisissez parmi AllDebrid, Real-Debrid, Premiumize, Debrid-Link, TorBox ou High-Way.",
    lbl_api_key: "Clé / Token API",
    hint_api_key: "Clé ou Token secret généré chez votre fournisseur.",
    lbl_agent: "Nom de l'agent / User-Agent",
    hint_agent: "Identifiant envoyé aux API (ex: OmniSym-Billou).",
    lbl_api_base: "URL de l'API",
    hint_api_base: "Pré-remplie automatiquement selon le service sélectionné.",
    btn_test_api: "Tester la connexion API",
    testing_api: "Test en cours...",

    lbl_rclone_mount: "Chemin de montage Rclone (source magnets)",
    hint_rclone_mount: "Dossier monté par rclone (ex: /mnt/alldebrid/magnets).",
    lbl_rclone_rc_url: "URL Remote Control Rclone (RC)",
    hint_rclone_rc_url: "Adresse de l'API RC de rclone pour forcer le rafraîchissement VFS instantané.",
    lbl_dl_dir: "Dossier racine des téléchargements (DL)",
    hint_dl_dir: "Chaque service écrit dans son sous-dossier ici.",
    lbl_allowed_exts: "Extensions autorisées (séparées par virgules)",
    hint_allowed_exts: "Fichiers vidéos, audios ou sous-titres acceptés.",
    lbl_ignored_exts: "Extensions ignorées (séparées par virgules)",
    hint_ignored_exts: "Fichiers exclus du téléchargement et des liens symboliques (ex: .nfo, .jpg, .png, .txt).",
    lbl_subfolder_mode: "📁 Sous-dossier :",
    opt_subfolder_none: "Aucun (racine du dossier de destination)",
    opt_subfolder_auto: "Au même nom que le téléchargement (auto)",
    opt_subfolder_manual: "Personnalisé (manuel)",
    lbl_subfolder_custom: "Nom du sous-dossier :",
    ph_subfolder_custom: "ex: MonDossier",
    preview_subfolder_auto: "nom_du_téléchargement",
    lbl_default_subfolder_title: "Sous-dossier par défaut pour les ajouts de téléchargements",
    hint_default_subfolder: "Définit si les torrents, magnets ou liens directs doivent être placés dans un sous-dossier automatique ou personnalisé. Modifiable lors de chaque ajout.",
    lbl_mount_timeout: "Timeout montage Rclone (secondes)",
    hint_mount_timeout: "Temps max d'attente d'apparition du fichier avant erreur.",

    hint_services: "Par défaut, chaque service écrit dans <Dossier racine DL>/<sous-dossier>/ (vous pouvez aussi indiquer un chemin absolu commençant par /).",
    btn_add_service: "+ Ajouter un service",
    th_svc_cat: "Catégorie *arr",
    th_svc_mode: "Mode de récupération",
    th_svc_subpath: "Sous-dossier dans DL (ou chemin /)",
    opt_mode_symlink: "Symlink (instantané)",
    opt_mode_download: "Téléchargement réel (copie locale)",
    btn_remove: "Retirer",

    lbl_del_dl_done: "Supprimer automatiquement le magnet chez le fournisseur dès que le Téléchargement réel est terminé (n'affecte pas les Symlinks)",
    lbl_auto_clean: "Purger automatiquement la liste des téléchargements et les fichiers/symlinks locaux temporaires après import *arr",
    lbl_del_prov: "Supprimer aussi automatiquement le magnet chez le fournisseur lors de la purge après import (y compris pour les Symlinks)",
    lbl_fail_uncached: "Mettre immédiatement en erreur les torrents non disponibles en cache Debrid (Uncached)",
    lbl_auto_research_dead: "Relancer automatiquement une recherche dans *arr ({services}) et purger le lien mort dès sa détection",
    hint_auto_research_dead: "Lorsque le vérificateur détecte qu'un fichier a expiré du cloud Debrid, ordonne immédiatement à votre application *arr de rechercher une nouvelle release.",
    lbl_magnet_timeout: "Timeout métadonnées magnet (secondes)",
    hint_magnet_timeout: "Temps max pour résoudre le nom/fichiers d'un magnet sans seeder avant échec (défaut : 300s, 0 = désactivé).",
    lbl_stalled_timeout: "Timeout torrents bloqués / Stalled (secondes)",
    hint_stalled_timeout: "Temps max sans progression ou sans seeder avant de déclarer l'erreur à *arr (défaut : 900s, 0 = désactivé).",

    lbl_username: "Nom d'utilisateur (Web & Apps *arr — optionnel)",
    hint_username: "Si renseigné, doit correspondre aux identifiants qBittorrent dans Sonarr/Radarr.",
    lbl_password: "Mot de passe (Web & Apps *arr — optionnel)",
    hint_password: "Protège l'accès Web et l'API qBittorrent.",

    lbl_poll_interval: "Intervalle de vérification API (secondes)",
    hint_poll_interval: "Fréquence d'interrogation du fournisseur (défaut : 3.0s).",
    title_speedtests: "Tests de Débit & Performance Réseau",
    desc_speedtests: "Mesurez la bande passante réelle de votre serveur et testez les serveurs AllDebrid sans quitter l'interface :",
    title_integrated_speedtest: "Test de Débit Serveur Direct",
    hint_integrated_speedtest: "Mesure le ping AllDebrid, la latence globale et le débit descendant/montant réel de votre machine.",
    btn_run_speedtest: "Lancer le Test Direct",
    lbl_st_ad_ping: "Ping AllDebrid",
    lbl_st_global_ping: "Ping Global",
    lbl_st_dl_speed: "Débit Descendant",
    lbl_st_ul_speed: "Débit Montant",
    lbl_speedtest_ad_inapp: "Speedtest Officiel AllDebrid (Multi-Serveurs In-App)",
    hint_speedtest_ad_inapp: "Teste les nœuds de datacenters AllDebrid (Paris, Francfort, Amsterdam...) directement dans OmniSym.",
    btn_show_ad_speedtest_inapp: "Afficher le test intégré",
    btn_hide_ad_speedtest_inapp: "Masquer le test intégré",
    btn_fullscreen: "Plein écran",
    lbl_speedtest_ad: "Speedtest AllDebrid (Direct CDN)",
    hint_speedtest_ad: "Teste la vitesse de téléchargement directe et la latence entre votre connexion et les serveurs de débridage AllDebrid.",
    btn_launch_speedtest_ad: "Lancer le Speedtest AllDebrid ↗",
    lbl_speedtest_general: "Speedtest Ookla (Général)",
    hint_speedtest_general: "Mesure votre débit descendant (Download), montant (Upload) et ping général via les serveurs Ookla / Speedtest.net.",
    btn_launch_speedtest_general: "Ouvrir Speedtest.net ↗",
    lbl_theme_choice: "Thème de l'interface",
    hint_theme_choice: "Bascule entre le mode sombre et le mode clair.",
    lbl_language: "Langue de l'interface",
    hint_language: "Choisissez le français ou l'anglais pour l'affichage.",
    lbl_menu: "Menu",
    lbl_menu_layout: "Disposition du menu (Grand écran / Desktop)",
    lbl_util_layout: "Disposition",
    lbl_util_theme: "Thème",
    hint_menu_layout: "Choisissez la disposition du menu sur grand écran : en haut (barre supérieure) ou sur le côté (barre latérale). Sur smartphone, le menu s'affiche toujours dans un tiroir latéral fluide.",
    opt_menu_top: "🔝 Menu en haut (Barre supérieure)",
    opt_menu_side: "📑 Menu sur le côté (Barre latérale)",
    tip_menu_layout_toggle: "Basculer la disposition du menu (Haut / Côté)",
    tip_mobile_menu_open: "Afficher le menu de navigation",
    tip_mobile_menu_close: "Fermer le menu",
    title_display_options: "Options d'affichage & Confidentialité :",

    btn_save_settings: "Enregistrer les paramètres",
    alert_saved: "Paramètres enregistrés et appliqués immédiatement.",
    tip_switch_light: "Passer en mode clair",
    tip_switch_dark: "Passer en mode sombre",
    home_tip: "Accueil (File d'attente)",

    // Scanner & Liens Morts
    tab_scanner: "Médiathèque & Liens",
    sc_title: "🧲 Gestionnaire AllDebrid & Liens Morts Médiathèque",
    sc_last_scan_unknown: "Dernier scan : Inconnu",
    btn_scan_now: "🔄 Scanner (Rapide)",
    btn_scan_force: "⚡ Scan complet",
    lbl_auto_scan_interval: "Scan rapide automatique de la médiathèque (minutes)",
    hint_auto_scan_interval: "Lance automatiquement un scan incrémental rapide en arrière-plan à cet intervalle (défaut : 60 min, 0 = désactivé).",
    sc_stat_dead: "⚠️ Liens Morts Locaux",
    sc_stat_magnets: "🧲 Total Magnets AD",
    sc_stat_duplicates: "📑 Doublons AD",
    sc_stat_unlinked: "❓ Non Symlinkés",
    sc_stat_links: "🔗 Fichiers Détectés",
    sc_dead_head: "⚠️ Liens Morts dans votre Médiathèque",
    btn_select_all_dead: "☑ Tout cocher",
    tip_select_all_dead: "Tout cocher / décocher",
    btn_research_selected: "Relancer sélection dans *arr & Purger",
    btn_clean_selected_dead: "Purger la sélection",
    btn_research_all: "⚡ Relancer dans Radarr / Sonarr & Purger",
    btn_clean_all_dead: "🗑️ Supprimer tous les liens morts",
    msg_no_dead_links: "Aucun lien mort détecté dans la médiathèque. Lancez un scan pour vérifier.",
    th_sc_media: "Média Radarr / Sonarr",
    th_sc_deadpath: "Lien symbolique mort",
    th_sc_target: "Cible manquante (Rclone / AD)",
    th_sc_actions: "Actions",
    sc_magnets_head: "🧲 Magnets AllDebrid & Doublons",
    btn_filter_all: "Tous",
    btn_filter_duplicates: "Doublons uniquement",
    btn_filter_dead: "Morts API",
    btn_filter_unlinked: "Non symlinkés",
    ph_search_magnets: "🔍 Filtrer les magnets par titre...",
    btn_expand_all: "↕️ Déplier tout",
    btn_select_visible: "☑ Cocher visibles",
    btn_clean_duplicates: "🧹 Nettoyer doublons",
    btn_delete_checked: "🗑️ Supprimer cochés",
    msg_loading_magnets: "Chargement des magnets...",
    btn_scan_stop: "Interrompre",
    hint_enable_scanner_tab: "Active ou désactive l'accès à l'onglet et au tableau de bord Médiathèque.",
    hint_webhook_info: "À renseigner dans Sonarr/Radarr (Settings > Connect > Webhook, déclencheur : On Download / On Import) pour analyser automatiquement après un téléchargement.",
    sec_arr_integration: "🔗 Connexions aux applications *arr (Relance automatique des recherches & synchronisation)",
    btn_add_arr_instance: "+ Ajouter un service *arr",
    btn_test_arr: "🧪 Tester les clés API",
    testing_arr: "⏳ Test des connexions...",
    no_arr_to_test: "Aucune instance *arr configurée à tester. Cliquez sur « + Ajouter un service *arr ».",
    arr_test_connected: "Connecté à {name} (v{version})",
    arr_test_connected_no_ver: "Connecté à {name}",
    arr_test_missing_url: "URL non renseignée",
    arr_test_missing_key: "Clé API non renseignée",
    arr_test_invalid_key: "Clé API invalide ou non autorisée (HTTP 401/403)",
    arr_test_conn_refused: "Connexion refusée sur {url} (vérifiez l'URL ou le port)",
    arr_test_timeout: "Délai d'attente dépassé (> 8s) sur {url}",
    arr_test_not_found: "Point d'accès API introuvable",
    arr_test_net_error: "Erreur de communication : {error}",
    arr_test_network_err: "Erreur réseau lors du test : ",
    hint_arr_instances: "Configurez vos instances Radarr, Sonarr, Whisparr... Vous pouvez ajouter plusieurs instances (ex: Sonarr 4K, Sonarr Anime).",
    th_arr_type: "Type",
    th_arr_name: "Nom de l'instance",
    th_arr_url: "URL Instance",
    th_arr_key: "Clé API",
    lbl_enable_scanner_tab: "Afficher l'onglet Médiathèque & Liens dans la barre de navigation",
    lbl_radarr_url: "URL Radarr",
    lbl_radarr_key: "Clé API Radarr",
    lbl_sonarr_url: "URL Sonarr",
    lbl_sonarr_key: "Clé API Sonarr",
    lbl_whisparr_url: "URL Whisparr",
    lbl_whisparr_key: "Clé API Whisparr",
    lbl_scan_paths: "Dossiers Médiathèque à analyser",
    btn_add_scan_path: "+ Ajouter un dossier",
    ph_scan_path_single: "Ex: /mnt/virtual/Medias/Films",
    hint_scan_paths: "Dossiers scannés pour détecter les symlinks brisés / cibles inexistantes.",
    lbl_speed_limit: "Limite de vitesse de téléchargement (Mo/s)",
    hint_speed_limit: "Limite le débit de copie/téléchargement physique (0 = illimité).",
    title_resource_prot: "Gestion de la Charge & Ressources Système (CPU, RAM, I/O)",
    desc_resource_prot: "Protège la réactivité du serveur (Plex, Jellyfin, Docker) pendant les téléchargements et copies de gros fichiers.",
    lbl_resource_protection: "Activer la protection intelligente des ressources (CPU / RAM / I/O)",
    hint_resource_protection: "Libère activement le cache RAM Linux (fadvise), optimise les écritures disque pour éviter les gels et régule automatiquement si la charge CPU dépasse le seuil.",
    hint_prot_fadvise: "Zéro saturation RAM : libération active du cache Linux (fadvise) après chaque bloc.",
    hint_prot_chunks: "I/O & CPU lissés : blocs optimisés de 1 Mo et priorité réduite (nice +10) pour laisser la priorité à Plex.",
    hint_prot_adaptive: "Régulation adaptative : micro-pause automatique si la charge CPU globale dépasse le seuil.",
    lbl_cpu_threshold: "Seuil CPU :",
    lbl_cpu_threshold_mode: "Seuil CPU de régulation :",
    opt_cpu_auto: "Auto : Détection CPU ({cores} cœurs → {pct}%)",
    hint_cpu_auto_applied: "En mode Auto, s'ajuste dynamiquement selon le nombre de cœurs détectés.",
    lbl_hide_last_dl_name: "Masquer par défaut le nom du dernier téléchargement",
    hint_hide_last_dl_name: "Conserve toujours la vitesse affichée, mais masque le titre du média jusqu'à ce que vous appuyiez dessus.",
    lbl_last_download: "Dernier téléchargement :",
    lbl_avg_speed: "Vitesse moyenne :",
    lbl_show_last_dl: "Afficher le nom",
    lbl_hide_last_dl: "Masquer",

    // Notifications Telegram
    lbl_tg_enable: "Activer les notifications Telegram",
    hint_tg_enable: "Envoie des alertes en temps réel sur votre bot Telegram lors des scans, liens morts, téléchargements et erreurs.",
    lbl_tg_bot_token: "Token du Bot Telegram",
    hint_tg_bot_token: "Token secret obtenu auprès de @BotFather.",
    lbl_tg_chat_id: "Chat ID / Channel ID",
    hint_tg_chat_id: "Votre ID de discussion Telegram (obtenu via @userinfobot ou @GetMyChatID_Bot).",
    btn_test_tg: "📲 Envoyer un message de test",
    testing_tg: "Envoi du message de test...",
    title_tg_events: "Événements à notifier :",
    lbl_tg_scan_start: "Scan de médiathèque démarré",
    lbl_tg_scan_complete: "Scan de médiathèque terminé (résumé complet)",
    lbl_tg_dead_link: "Alerte : Liens morts détectés dans la médiathèque",
    lbl_tg_dl_complete: "Téléchargement réel ou Symlink terminé (avec taille et vitesse)",
    lbl_tg_progress: "Progression en direct des téléchargements (mise à jour en temps réel)",
    lbl_tg_clean_dead: "Suppression / Purge de liens morts effectuée",
    lbl_tg_error: "Erreurs critiques (débridage, timeout rclone, copie)",
    lbl_tg_disk_space: "Alerte : Espace disque libre sous le seuil configuré",
    title_disk_space: "Espace Disque Libre & Alerte de Stockage",
    desc_disk_space: "Surveille en temps réel l'espace disponible sur vos volumes de téléchargement et de données OmniSym.",
    btn_refresh_disk: "Actualiser",
    msg_loading_disk: "Analyse de l'espace disque...",
    lbl_disk_free_threshold: "Seuil d'alerte espace libre minimum (Go)",
    hint_disk_free_threshold: "Déclenche une alerte dans l'interface (et sur Telegram si activé) si l'espace libre descend sous ce seuil (défaut : 20 Go, 0 = désactivé).",
    disk_free_label: "{size} libre",
    disk_used_total_label: "Utilisé : {used} / {total}",
    disk_alert_banner_title: "⚠️ Alerte espace disque faible (seuil : {thresh} Go) :",
    disk_alert_manage_btn: "Configurer dans Système",
    disk_role_download_base: "Dossier Téléchargements (DL)",
    disk_role_ddl_dir: "Dossier DDL",
    disk_role_data_dir: "Données & Cache OmniSym",
    disk_role_service_path: "Dossier Service (*arr)",
    disk_role_media_path: "Médiathèque",
    tg_test_ok: "Notification de test reçue avec succès !",
    tg_test_err: "Échec de l'envoi vers Telegram.",
    lbl_omnisym_public_url: "URL d'accès OmniSym (liens directs dans Telegram — optionnel)",
    hint_omnisym_public_url: "Utilisée pour les liens directs vers la Médiathèque dans vos notifications Telegram (détectée automatiquement si vide).",

    // Onboarding
    ob_title: "Bienvenue sur OmniSym 🚀",
    ob_subtitle: "Assistant de première configuration pas à pas",
    ob_tab_styles: "1. Styles",
    ob_tab_provider: "2. Fournisseur",
    ob_tab_storage: "3. Stockage",
    ob_tab_services: "4. Services",
    ob_tab_automation: "5. Automatisation",
    ob_tab_notifications: "6. Notifications",
    ob_tab_bondl: "7. Bon DL",
    ob_btn_prev: "← Précédent",
    ob_btn_next: "Suivant →",
    ob_btn_skip: "Passer la configuration",
    ob_btn_finish: "🚀 Enregistrer & Terminer (Bon DL !)",
    ob_relaunch_title: "Assistant de configuration initiale (Onboarding)",
    ob_relaunch_btn: "🚀 Relancer l'assistant",
    ob_relaunch_hint: "Relance le guide pas à pas pour revoir ou modifier l'ensemble de vos paramètres.",
    ob_summary_title: "🎉 Tout est prêt ! Bon DL",
    ob_summary_desc: "Votre configuration OmniSym est prête. Cliquez ci-dessous pour appliquer vos réglages et démarrer vos téléchargements.",
    ob_hint_step1: "Personnalisez l'apparence et le confort visuel de OmniSym. Vous pouvez changer le thème ou la langue à tout moment.",
    ob_hint_step2: "Connectez votre compte Debrid pour débrider et récupérer vos fichiers à vitesse maximale.",
    ob_hint_step3: "Configurez les chemins où Rclone monte le disque distant et où OmniSym stocke les téléchargements et liens symboliques.",
    ob_hint_step4: "Configurez les catégories correspondant à Sonarr, Radarr, etc. Choisissez le mode Symlink (instantané) ou Téléchargement réel (copie sur disque).",
    ob_hint_step5: "Ajustez le comportement de nettoyage automatique et protégez l'accès à OmniSym.",
    ob_hint_step6: "Activez la surveillance des liens morts dans votre médiathèque et recevez des alertes en temps réel sur Telegram.",
    sec_reset: "Zone de Réinitialisation & Assistant",
    title_reset_settings: "Supprimer tous les paramètres & Réafficher l'Onboarding",
    btn_reset_settings: "🗑️ Supprimer & Relancer l'onboarding",
    hint_reset_settings: "Réinitialise tous les paramètres de OmniSym à leurs valeurs d'origine et réaffiche l'assistant de configuration initiale.",
    confirm_reset_settings: "Êtes-vous sûr de vouloir supprimer tous les paramètres, restaurer les valeurs par défaut et relancer l'assistant de configuration initiale ?",
    opt_theme_dark: "🌙 Sombre (Dark Mode)",
    opt_theme_light: "☀️ Clair (Light Mode)",
    opt_lang_fr: "🇫🇷 Français",
    opt_lang_en: "🇬🇧 English",
    title_clean_options: "Options de nettoyage :",
    title_auth_options: "Authentification (Optionnelle) :",
    title_medialib_surveillance: "Surveillance Médiathèque & Radarr / Sonarr :",
    title_webhook_info: "ℹ️ URL Webhook Sonarr / Radarr :",
    recap_provider_title: "🔑 Fournisseur Debrid :",
    recap_dl_dir_title: "📁 Dossier Téléchargements :",
    recap_services_title: "🎬 Services *arr configurés :",
    recap_tg_title: "🔔 Notifications Telegram :",
    ob_btn_finish_alt: "Bon DL ! Lancer OmniSym 🚀",
    ob_active: "Activées",
    ob_disabled: "Désactivées",
    ob_services_count: "{n} service(s)",
    ph_auth_empty: "Laisser vide = pas d'auth",
    ph_api_key: "Clé ou Token API",
    ph_speed_unlimited: "0 = illimité",
    ph_scan_paths: "/mnt/virtual/Medias/Films,/mnt/virtual/Medias/Series,...",
    tip_toggle_name: "Cliquer pour afficher / masquer le nom",
    tip_scan_fast: "Scan incrémental rapide utilisant le cache",
    tip_scan_force: "Forcer une réindexation complète de tous les dossiers",
    tip_close: "Fermer / Passer",
    scan_starting: "Démarrage du scan...",
    missing_target: "Cible inexistante",
    btn_purge: "🗑️ Purger",
    btn_retrigger_radarr: "🔍 Relancer Radarr",
    btn_retrigger_sonarr: "🔍 Relancer Sonarr",
    btn_retrigger_whisparr: "🔍 Relancer Whisparr",
    media_unknown: "❓ Non identifié",
    tag_symlinked: "🔗 Symlinké",
    tag_not_symlinked: "Non symlinké",
    tag_dead_api: "⚠️ Mort API",
    tag_kept_default: "(Conservé par défaut)",
    meta_size: "Taille :",
    meta_status: "Statut :",
    msg_no_magnets: "Aucun magnet trouvé. Lancez un scan pour actualiser.",
    no_dead_to_delete: "Aucun lien mort à supprimer.",
    no_dead_arr: "Aucun lien mort associé à Radarr ou Sonarr.",
    no_dead_selected: "Aucun lien mort sélectionné.",
    no_selected_dead_arr: "Aucun des liens morts cochés n'est associé à Radarr, Sonarr ou Whisparr.",
    confirm_clean_selected_dead: "Supprimer les {n} lien(s) mort(s) sélectionné(s) sur le disque ?",
    confirm_research_selected_dead: "Voulez-vous relancer la recherche dans Radarr / Sonarr pour les {n} média(s) sélectionné(s) et purger leurs liens morts ?",
    confirm_delete_magnet: "Supprimer ce magnet sur le fournisseur et purger ses liens locaux associés ?\n\n{name}",
    confirm_delete_checked_mags: "Supprimer définitivement {n} magnet(s) sélectionné(s) sur le fournisseur et leurs symlinks locaux ?",
    confirm_clean_duplicates: "Supprimer {n} doublons inutiles sur le fournisseur ?\n\nLe meilleur fichier de chaque groupe sera conservé intact.",
    confirm_clean_all_dead: "Supprimer l'intégralité des {n} liens morts détectés sur le disque ?",
    confirm_delete_from_arr: "{n} des liens morts sont associés à Radarr ou Sonarr.\n\nVoulez-vous ÉGALEMENT supprimer ces médias de votre bibliothèque Radarr / Sonarr ?",
    confirm_research_dead: "Relancer une recherche dans {mediaType} et purger le lien mort local ?",
    confirm_research_all_dead: "Voulez-vous relancer la recherche dans Radarr / Sonarr pour les {n} médias détectés et purger les liens morts ?",
    tip_brand_home: "Accueil (File d'attente)",
    tip_theme_toggle: "Basculer le thème (Clair / Sombre)",
    ph_api_key_secret: "Votre clé secrète API...",
    confirm_clean_single_dead: "Supprimer définitivement ce lien symbolique mort sur le disque ?",
    confirm_delete_media_arr: "Ce média est associé à {mediaType}{mediaTitle}.\n\nVoulez-vous ÉGALEMENT supprimer ce titre de votre bibliothèque {mediaType} ?",
    no_mags_selected: "Aucun magnet sélectionné.",
    no_dup_mags: "Aucun doublon fournisseur détecté à nettoyer.",
    last_scan_prefix: "Dernier scan : ",
    btn_collapse_all: "↕️ Plier tout",
    btn_expand_all: "↕️ Déplier tout",
    btn_check_visible: "☑ Cocher visibles",
    btn_uncheck_all: "☐ Décocher tout",
    scan_finished_success: "Scan terminé avec succès !",
    scan_interrupted_user: "Scan interrompu par l'utilisateur.",
    ph_chat_id: "Ex: 123456789 ou -100123456789",
    tip_update_available: "Mise à jour disponible",
    btn_check_updates: "Vérifier les mises à jour",
    btn_open_update_modal: "Voir la mise à jour",
    upd_modal_title: "Nouvelle mise à jour disponible !",
    upd_up_to_date: "Vous utilisez la dernière version",
    upd_avail_short: "MAJ v{ver} disponible",
    upd_checking: "Vérification...",
    upd_check_failed: "Impossible de vérifier GitHub",
    upd_view_github: "Voir le changelog complet ↗",
    upd_whats_new: "✨ Nouveautés de cette version :",
    upd_env_prefix: "Environnement détecté :",
    upd_env_docker_rw: "Docker (mise à jour en 1 clic activée)",
    upd_env_docker_ro: "Docker (montage lecture seule :ro)",
    upd_env_bare_git: "Bare-Metal / Git (mise à jour en 1 clic)",
    upd_env_bare_zip: "Bare-Metal / Archive (mise à jour en 1 clic)",
    upd_env_readonly: "Système en lecture seule",
    upd_docker_ro_desc: "Votre conteneur Docker est actuellement monté en lecture seule (:ro). Exécutez cette commande sur votre serveur hôte pour mettre à jour :",
    upd_docker_ro_tip: "Astuce : retirez \":ro\" sur ./app, ./app.py et ./requirements.txt dans docker-compose.yml pour activer la mise à jour en 1 clic depuis l'interface.",
    btn_copy: "📋 Copier",
    btn_copied: "✅ Copié !",
    upd_btn_ignore: "Ignorer cette version",
    upd_btn_later: "Plus tard",
    upd_btn_install: "Mettre à jour et redémarrer",
    upd_installing: "Téléchargement et installation de la mise à jour en cours...",
    upd_install_failed: "Échec de la mise à jour.",
    upd_restarting: "Mise à jour v{ver} installée ! Redémarrage d'OmniSym et reconnexion automatique...",
    upd_done_reloading: "OmniSym v{ver} est en ligne ! Rechargement de l'interface...",
    upd_restart_timeout: "Le serveur met plus de temps que prévu à redémarrer. Rechargez la page manuellement.",
    lbl_check_updates_enabled: "Vérifier automatiquement les mises à jour d'OmniSym (popup de notification)",
    hint_check_updates_enabled: "Décochez pour désactiver la vérification périodique et la popup automatique de mise à jour (vous pouvez toujours vérifier manuellement ci-dessus).",
    upd_auto_disabled: "Vérification auto désactivée",
  },
  en: {
    // Brand & Header
    brand_title: "OmniSym — Multi-Debrid Symlink & DL Client",
    tab_queue: "Queue",
    tab_settings: "Settings",
    api_test_ok: "API Test OK",
    api_test_err: "API Test Failed",
    api_testing: "Checking API...",
    status_dl: "Downloading ({n})",
    status_sym: "Symlinking ({n})",
    status_unreachable: "OmniSym server unreachable",

    // Toolbar
    btn_add_torrent: "Add torrent / magnet",
    btn_add_ddl: "Add DDL links",
    btn_download: "Download",
    tip_download_local: "Switch to local real download on server",
    modal_upload_title: "Add Download",
    tab_magnet: "Magnet Link",
    tab_torrent_file: ".torrent File",
    tab_ddl: "DDL Links (Direct)",
    tab_ddl_nav: "DDL Links",
    lbl_magnet_input: "Magnet link(s) or URL(s):",
    ph_magnet_input: "magnet:?xt=urn:btih:...",
    hint_magnet_multiple: "You can paste one or multiple links (one per line).",
    lbl_torrent_file: "Select or drop a .torrent file:",
    dropzone_prompt: "Drag and drop your .torrent files here or click to browse",
    dropzone_files_selected: "{n} file(s) selected:",
    lbl_ddl_input: "Direct link(s) (Rapidgator, 1fichier, Turbobit, etc.):",
    ph_ddl_input: "https://rapidgator.net/file/...&#10;https://1fichier.com/?...",
    lbl_ddl_password: "Password (optional):",
    ph_ddl_password: "Password for archives / links if needed",
    hint_ddl_multiple: "Paste hoster direct links (one per line). Automatic debriding via AllDebrid.",
    ddl_card_title: "Hosters Direct Downloads (DDL)",
    ddl_card_desc: "Debrid your Rapidgator, 1fichier, Turbobit, Nitroflare... links directly through AllDebrid and download them to your server.",
    btn_ddl_submit: "Debrid & Download DDL",
    title_ddl_queue: "Active & completed DDL downloads",
    lbl_max_concurrent_dl: "Simultaneous DDL downloads limit:",
    hint_max_concurrent_dl: "Simultaneous downloads limit (torrents/magnets in copy mode and direct DDL links). Default: 3.",
    st_in_progress: "Debriding in progress...",
    st_init_transfer: "Initializing transfer...",
    st_resolving: "Debriding...",
    st_queued: "Queued (DL slot)",
    lbl_elapsed: "Elapsed:",
    lbl_eta: "Remaining:",
    lbl_size_total: "Total size:",
    lbl_size_progress: "Progress:",
    lbl_size_final: "Final size:",
    tip_elapsed_time: "Elapsed time since download started",
    tip_eta_time: "Estimated remaining time before download completes",
    tag_ddl: "Direct DDL",
    title_tabs_visibility: "Navigation Tabs Management",
    desc_tabs_visibility: "Individually enable or hide tabs in the top navigation bar according to your needs:",
    lbl_enable_queue_tab: "Queue Tab",
    hint_enable_queue_tab: "Global queue for torrents, magnets and downloads.",
    lbl_enable_ddl_tab: "Direct Links (DDL) Tab",
    hint_enable_ddl_tab: "Dedicated section for hosters direct downloads (JDownloader-like).",
    lbl_enable_finder_tab: "Search Tab",
    hint_enable_finder_tab: "Unified multi-engine search tool (Torrents, Magnets & DDL).",
    lbl_enable_wanted_tab: "Wanted *arr Tab",
    hint_enable_wanted_tab: "Explore and trigger searches for missing media (Radarr, Sonarr, Whisparr...).",
    tab_wanted: "Wanted *arr",
    title_wanted: "🎯 Missing Media & Wanted (*arr)",
    desc_wanted: "View missing or cutoff unmet media from Radarr, Sonarr, Whisparr... and trigger automatic searches in one click or search via DDL.",
    wanted_opt_all_instances: "🌐 All instances",
    wanted_opt_missing: "❌ Missing",
    wanted_opt_cutoff: "⚠️ Cutoff Unmet",
    wanted_ph_search: "Filter by title or keyword...",
    wanted_btn_refresh: "🔄 Refresh",
    wanted_btn_resync: "⚡ Resync *arr",
    tip_wanted_resync: "Ask your *arr services to refresh download queues and missing items",
    lbl_wanted_default_instance: "Default Service / Instance for Wanted Tab:",
    hint_wanted_default_instance: "Sets which service (or all instances) is displayed first when opening the Wanted tab.",
    lbl_finder_default_mode: "Default search mode in Finder tab:",
    hint_finder_default_mode: "Defines the default active search mode when opening Finder (Magnets, DDL Links or All).",
    wanted_btn_search_arr: "🔍 Search (*arr)",
    wanted_btn_search_ddl: "🌐 Search DDL",
    wanted_btn_open_arr: "🔗 Open in *arr",
    wanted_btn_batch_search: "⚡ Search Selected ({n})",
    wanted_select_all: "Select all",
    wanted_no_items: "No missing media found matching criteria.",
    wanted_loading: "Loading missing items...",
    wanted_search_triggered: "✓ Search triggered!",
    wanted_batch_success: "{n} search(es) successfully triggered.",
    wanted_batch_confirm: "Do you want to trigger search for the {n} selected items?",
    wanted_page_info: "Page {page} of {total_pages} ({total} items)",
    wanted_per_page: "Per page:",
    lbl_enable_scanner_tab: "Library & Links Tab",
    hint_enable_scanner_tab: "Media library explorer and symlink health checker.",
    lbl_ddl_download_dir: "Default complete destination folder for DDL",
    hint_ddl_download_dir: "Complete path where direct downloads (Rapidgator, etc.) are saved. Can be modified on each add.",
    lbl_ddl_dest_path: "Complete destination folder:",
    lbl_remember_ddl_dest: "Remember this folder as default for upcoming DDL downloads",
    // Multi-Engine Finder
    tab_finder_nav: "Search",
    finder_title: "Multi-Engine Finder (Torrents, Magnets & DDL)",
    finder_subtitle: "Simultaneously queries DuckDuckGo, Brave, Bing, Yandex, Google, Yahoo, Mojeek... to extract verified links directly downloadable in OmniSym.",
    opt_finder_mode_torrent: "🧲 Magnets & Torrents (Deep)",
    opt_finder_mode_hoster: "🔗 DDL Links (site:)",
    opt_finder_mode_both: "⚡ All (Torrent + DDL)",
    ph_finder_query: "Ex: Dune Part Two 2024 MULTI 1080p...",
    btn_finder_search: "Search",
    finder_adv_settings: "⚙️ Advanced settings (active engines, filters, similarity)",
    finder_lbl_engines: "Active search engines:",
    finder_site_filter: "Target Sources / Domains (site:):",
    finder_sources_presets_lbl: "Quick sources:",
    finder_badge_source_page: "🌐 Source Page",
    finder_badge_rss: "📡 RSS",
    finder_rss_feeds: "📡 RSS Source Feeds (comma-separated URLs)",
    ph_finder_rss_feeds: "Ex: https://example.com/feed/ (comma-separated URLs)",
    hint_finder_rss_feeds: "Public XML RSS feeds queried during search (pages 1 to 3) with local title keyword filtering.",
    finder_use_private_sources: "Personal Torrent Sources",
    tip_finder_private_sources: "Include personal torrent sources configured in your local instance",
    finder_torrent_sources: "Personal Torrent Sources (URLs with {query})",
    ph_finder_torrent_sources: "Ex: https://example.tld/s/{query}",
    hint_finder_torrent_sources: "Personal URLs queried directly in Torrent/All mode (stored strictly locally in finder_config.json / OMNISYM_TORRENT_SOURCES, never in the public repo).",
    btn_add_torrent_source: "+ Add source",
    finder_no_torrent_sources: "No personal torrent source configured. Click '+ Add source'.",
    finder_per_page: "Per page:",
    opt_all: "All",
    btn_open_source_page: "Open page ↗",
    finder_region: "Region",
    finder_safesearch: "SafeSearch",
    finder_max_results: "Max results / engine",
    finder_max_scrape: "Max pages to scrape (Torrent)",
    finder_min_sim: "Min similarity (%)",
    finder_timeout: "Network timeout (sec)",
    finder_chk_verify: "Verify links validity",
    btn_save_finder_default: "💾 Save as default",
    finder_searching_title: "Searching engines and scanning links...",
    finder_searching_desc: "Querying configured engines, extracting trackers and testing link validity.",
    btn_sel_all: "Select all",
    btn_sel_none: "Deselect all",
    btn_sel_magnets: "Magnets only",
    btn_sel_ddl: "DDL only",
    btn_copy_selected: "📋 Copy selected",
    btn_dl_selected_pyrdt: "Download selection in OmniSym",
    btn_dl_item: "Download to OmniSym",
    title_rejected_items: "⚠️ Discarded / rejected links",
    lbl_dest_service: "Service / Category:",
    lbl_transfer_mode: "Transfer mode:",
    opt_mode_auto: "Auto (from service)",
    btn_send_debrid: "Send to Debrid Provider",
    upload_sending: "Sending...",
    upload_success: "{n} item(s) sent successfully!",
    err_no_input: "Please provide a magnet link or select a .torrent file.",
    err_upload_failed: "Failed to send to debrid provider.",
    lbl_destination: "Destination:",
    sel_count: "{n} selected",
    btn_retry: "Retry",
    btn_pause: "Pause",
    btn_resume: "Resume",
    btn_change_mode: "⇄ Change type",
    btn_delete: "Delete",
    btn_purge_completed: "Purge completed",
    select_all: "Select all",

    // Queue Table Headers
    th_id: "ID (AD / Hash)",
    th_name: "Name",
    th_service: "Service / Mode",
    th_speed: "Speed / Rate",
    th_status: "Status",
    th_actions: "Actions",
    tip_sort_id: "Sort by ID (click to toggle)",
    tip_sort_name: "Sort by Name (click to toggle)",
    tip_sort_cat: "Sort by Category (click to toggle)",
    tip_sort_speed: "Sort by Speed / Rate (click to toggle)",
    tip_sort_status: "Sort by Status (click to toggle)",
    no_torrents: "No torrents in queue",
    tag_dl: "Real DL",
    tag_sym: "Symlink",
    tip_change_mode: "Change transfer type (Symlink / Real DL) or service and restart",
    cm_modal_title: "⇄ Change transfer type / service & restart",
    cm_modal_desc_one: "{name} (current: {mode} • {cat})",
    cm_modal_desc_multi: "{n} download(s) selected",
    cm_lbl_category: "Destination service / category:",
    cm_keep_category: "— Keep current service —",
    cm_opt_reset: "Reset and restart download (removes existing local files / symlinks)",
    cm_ddl_mode_locked: "Direct DDL links always use real download. You can still change their service and restart.",
    cm_btn_apply: "Apply & restart",
    cm_btn_apply_no_reset: "Apply without restarting",
    tag_debrided_cache: "Cached (Instant)",
    tag_debrided_ready: "Debrided",
    tag_debrided_pending: "Not Cached",
    tip_debrided_cache: "File already cached on Debrid servers (Instant)",
    tip_debrided_ready: "File debrided and ready on cloud",
    tip_debrided_pending: "File downloading on provider (not yet cached)",
    st_cloud_dl: "Cloud debriding",

    // Statuses
    st_completed: "Completed",
    st_paused: "Paused",
    st_error: "Error",
    st_rclone_wait: "Waiting for rclone",
    st_rclone_retry: "Waiting for rclone (attempt {attempt}/{total} • in {sec}s)",
    st_copying: "Local copying",
    st_downloading: "Downloading",

    // Queue Filters & Groups
    q_filter_label: "Filter:",
    q_filter_all: "All",
    q_filter_copying: "Local copy",
    q_filter_queued: "Queued",
    ph_queue_search: "Search in queue...",
    tip_clear_search: "Clear search",
    q_no_search_results: "No items match your search \"{query}\"",
    btn_search: "Search",
    tip_search_alternative: "Search for alternative source in OmniSym Finder",
    tip_view_imdb: "View on IMDb",
    tip_view_tvdb: "View on TheTVDB",
    tip_search_imdb: "Search on IMDb",
    tip_search_tvdb: "Search on TheTVDB",
    q_filter_downloading: "All transfers",
    q_filter_debriding: "Debriding",
    q_filter_failed: "Failed",
    q_filter_completed: "Completed",
    q_filter_paused: "Paused",
    q_group_by: "Group:",
    q_group_status: "By Status / Type",
    q_group_category: "By Category",
    q_group_mode: "By Mode",
    q_group_none: "Flat list",
    q_sort_label: "Sort:",
    opt_sort_status_asc: "⚡ Status (Copying → Queued → Cloud)",
    opt_sort_status_desc: "⚡ Status (Reversed)",
    opt_sort_speed_desc: "⚡ Speed (Fastest first)",
    opt_sort_speed_asc: "⚡ Speed (Slowest first)",
    opt_sort_name_asc: "🔤 Name (A → Z)",
    opt_sort_name_desc: "🔤 Name (Z → A)",
    opt_sort_id_desc: "🔢 ID (Newest first)",
    opt_sort_id_asc: "🔢 ID (Oldest first)",
    opt_sort_cat_asc: "📁 Category (A → Z)",
    opt_sort_cat_desc: "📁 Category (Z → A)",
    q_expand_all: "Expand all",
    q_collapse_all: "Collapse all",
    btn_force_refresh: "Refresh (Arr / Debrid / rclone)",
    tip_force_refresh: "Force immediate sync with Debrid provider and Arr services",
    syncing: "Syncing...",
    sync_success: "Synced!",
    st_debriding: "Debriding in progress",
    lbl_cloud_speed: "Debriding:",
    lbl_local_speed: "Local DL:",
    tip_cloud_speed: "AllDebrid cloud debriding speed",
    tip_local_speed: "Local download speed",
    tip_global_cloud_speed: "Total AllDebrid cloud debriding speed",
    tip_global_local_speed: "Total local download speed",
    tip_group_speed: "Combined speed of this group",
    q_grp_copying: "Local copy in progress",
    q_grp_queued: "Queued for slot",
    q_grp_debriding: "Cloud Debriding in Progress",
    q_grp_downloading: "Active Downloads & Transfers",
    q_grp_paused: "Paused / Waiting",
    q_grp_failed: "Failed & Errors",
    q_grp_completed: "Completed",
    q_grp_other: "Others",
    q_grp_cat_prefix: "Category:",
    q_grp_mode_symlink: "Symlink Mode (Instant)",
    q_grp_mode_download: "Real Download Mode (Local)",
    q_grp_mode_ddl: "Direct Download (DDL)",
    q_no_filtered_torrents: "No items match the selected filter",

    // Delete Modal
    modal_title: "Deletion Options",
    modal_desc: "Remove {n} item(s) from OmniSym list:",
    opt_del_files: "Also delete local files / symbolic links",
    opt_del_ad: "Also delete magnet on provider",
    opt_del_remember: "Remember my choice",
    btn_cancel: "Cancel",
    btn_confirm_delete: "Confirm deletion",

    // Settings Sub-categories
    nav_provider: "Provider & API",
    nav_storage: "Storage & Folders",
    nav_services: "Services (*arr)",
    nav_finder: "Search & Finder",
    nav_scanner: "Media Library & Links",
    nav_automation: "Automation",
    nav_security: "Security",
    nav_appearance: "Styles & Display",
    nav_notifications: "Notifications",
    nav_system: "Performance & System",

    // Settings Section Titles
    sec_provider: "1. Debrid Provider & API",
    sec_storage: "2. Folders & Storage",
    sec_services: "3. Services, *arr Categories & Destinations",
    sec_finder_settings: "4. Multi-Engine Search & Finder",
    sec_scanner_settings: "5. Media Library & Links Monitor",
    sec_automation: "6. Automation & Cleanup",
    sec_security: "7. Security & Authentication",
    sec_appearance: "8. Styles & Display",
    sec_notifications: "9. Telegram Notifications",
    sec_system: "10. Performance & System",
    sec_about: "About & Version",
    hint_about_app: "Fast Multi-Debrid Symlink & Download Client for *arr stack.",

    // Wanted in Services section
    sec_wanted_settings: "Wanted Tab Configuration (*arr)",
    hint_wanted_default_instance_desc: "Configure default behavior for the missing media explorer (*arr Wanted).",

    // Finder settings section
    hint_finder_settings_desc: "Configure default behavior for the unified multi-engine search tool (search engines, query mode, hoster domain filters, quotas, and similarity threshold).",
    hint_finder_engines: "Check search engines to query simultaneously when searching.",
    hint_finder_site_filter: "Comma-separated target domains used by default for DDL and source-site searches.",
    hint_finder_region: "Preferred localization and language passed to search engines.",
    hint_finder_safesearch: "Filtering level for adult or explicit content.",
    hint_finder_max_results: "Maximum number of raw results retrieved per search engine.",
    hint_finder_max_scrape: "Maximum number of HTML pages scraped to extract torrent/magnet hashes and links.",
    hint_finder_min_sim: "Minimum text similarity percentage matching your query.",
    hint_finder_timeout: "Maximum timeout in seconds per request to search engines and trackers.",
    opt_finder_region_fr: "France (fr-fr)",
    opt_finder_region_us: "International / US (us-en)",
    opt_safesearch_off: "Disabled (off)",
    opt_safesearch_moderate: "Moderate",
    opt_safesearch_strict: "Strict",

    // Fields & Labels
    lbl_provider: "Debrid Provider",
    hint_provider: "Choose your debrid service: AllDebrid, Real-Debrid, Premiumize, Debrid-Link, TorBox, or High-Way.",
    lbl_api_key: "API Key / Token",
    hint_api_key: "API Key or secret token generated with your provider.",
    lbl_agent: "Agent Name / User-Agent",
    hint_agent: "Identifier sent to APIs (e.g. OmniSym-Billou).",
    lbl_api_base: "API Base URL",
    hint_api_base: "Automatically filled according to selected provider.",
    btn_test_api: "Test API Connection",
    testing_api: "Testing...",

    lbl_rclone_mount: "Rclone Mount Path (magnets source)",
    hint_rclone_mount: "Folder mounted by rclone (e.g. /mnt/alldebrid/magnets).",
    lbl_rclone_rc_url: "Rclone Remote Control (RC) URL",
    hint_rclone_rc_url: "Rclone RC API address to force instant VFS directory cache refresh.",
    lbl_dl_dir: "Root Download Folder (DL)",
    hint_dl_dir: "Each service writes to its own subfolder here.",
    lbl_allowed_exts: "Allowed Extensions (comma-separated)",
    hint_allowed_exts: "Allowed video, audio or subtitle extensions.",
    lbl_ignored_exts: "Ignored Extensions (comma-separated)",
    hint_ignored_exts: "Files excluded from downloading and symlinking (e.g. .nfo, .jpg, .png, .txt).",
    lbl_subfolder_mode: "📁 Subfolder:",
    opt_subfolder_none: "None (destination root folder)",
    opt_subfolder_auto: "Same name as download (auto)",
    opt_subfolder_manual: "Custom (manual)",
    lbl_subfolder_custom: "Subfolder name:",
    ph_subfolder_custom: "e.g.: MyFolder",
    preview_subfolder_auto: "download_name",
    lbl_default_subfolder_title: "Default subfolder for download additions",
    hint_default_subfolder: "Defines whether torrents, magnets or direct links should be placed in an automatic or custom subfolder. Can be adjusted per upload.",
    lbl_mount_timeout: "Rclone Mount Timeout (seconds)",
    hint_mount_timeout: "Max wait time for file appearance before error.",

    hint_services: "By default, each service writes to <Root DL folder>/<subfolder>/ (you can also provide an absolute path starting with /).",
    btn_add_service: "+ Add a service",
    th_svc_cat: "*arr Category",
    th_svc_mode: "Retrieval Mode",
    th_svc_subpath: "Subfolder in DL (or / path)",
    opt_mode_symlink: "Symlink (instant)",
    opt_mode_download: "Real download (local copy)",
    btn_remove: "Remove",

    lbl_del_dl_done: "Automatically delete magnet on provider as soon as Real Download completes (does not affect Symlinks)",
    lbl_auto_clean: "Automatically purge downloads list and temporary local files/symlinks after *arr import",
    lbl_del_prov: "Also delete magnet on provider upon post-import purge (including for Symlinks)",
    lbl_fail_uncached: "Immediately fail torrents not available in Debrid cache (Uncached)",
    lbl_auto_research_dead: "Automatically trigger *arr search ({services}) and purge dead link upon detection",
    hint_auto_research_dead: "When the dead links monitor detects an expired debrid cloud file, instantly orders your *arr app to search for a new release.",
    lbl_magnet_timeout: "Magnet metadata timeout (seconds)",
    hint_magnet_timeout: "Max wait time to resolve magnet metadata/name before error (default: 300s, 0 = disabled).",
    lbl_stalled_timeout: "Stalled torrent timeout (seconds)",
    hint_stalled_timeout: "Max wait time with 0 speed/seeders before marking as error to let *arr grab an alternative (default: 900s, 0 = disabled).",

    lbl_username: "Username (Web & *arr Apps — optional)",
    hint_username: "If set, must match qBittorrent credentials in Sonarr/Radarr.",
    lbl_password: "Password (Web & *arr Apps — optional)",
    hint_password: "Protects Web UI access and qBittorrent API.",

    lbl_poll_interval: "API Polling Interval (seconds)",
    hint_poll_interval: "Provider query frequency (default: 3.0s).",
    title_speedtests: "Speed Tests & Network Performance",
    desc_speedtests: "Measure your actual server bandwidth and test AllDebrid servers directly inside the UI:",
    title_integrated_speedtest: "Direct Server Speed Test",
    hint_integrated_speedtest: "Measures AllDebrid ping, global latency and actual download/upload bandwidth of your machine.",
    btn_run_speedtest: "Run Direct Speed Test",
    lbl_st_ad_ping: "AllDebrid Ping",
    lbl_st_global_ping: "Global Ping",
    lbl_st_dl_speed: "Download Speed",
    lbl_st_ul_speed: "Upload Speed",
    lbl_speedtest_ad_inapp: "Official AllDebrid Speedtest (Multi-Servers In-App)",
    hint_speedtest_ad_inapp: "Tests AllDebrid datacenter nodes (Paris, Frankfurt, Amsterdam...) directly inside OmniSym.",
    btn_show_ad_speedtest_inapp: "Show In-App Test",
    btn_hide_ad_speedtest_inapp: "Hide In-App Test",
    btn_fullscreen: "Fullscreen",
    lbl_speedtest_ad: "AllDebrid Speedtest (Direct CDN)",
    hint_speedtest_ad: "Tests download speed and latency directly between your connection and AllDebrid debriding servers.",
    btn_launch_speedtest_ad: "Launch AllDebrid Speedtest ↗",
    lbl_speedtest_general: "Ookla Speedtest (General)",
    hint_speedtest_general: "Measures your download, upload and ping via Ookla / Speedtest.net servers.",
    btn_launch_speedtest_general: "Open Speedtest.net ↗",
    lbl_theme_choice: "Interface Theme",
    hint_theme_choice: "Toggle between dark mode and light mode.",
    lbl_language: "Interface Language",
    hint_language: "Choose French or English for display.",
    lbl_menu: "Menu",
    lbl_menu_layout: "Navigation Menu Layout (Desktop)",
    lbl_util_layout: "Layout",
    lbl_util_theme: "Theme",
    hint_menu_layout: "Choose the navigation menu layout on desktop: top bar or sidebar. On smartphones, the menu is always displayed as a clean lateral drawer.",
    opt_menu_top: "🔝 Top Menu (Header bar)",
    opt_menu_side: "📑 Side Menu (Sidebar)",
    tip_menu_layout_toggle: "Toggle menu layout (Top / Side)",
    tip_mobile_menu_open: "Open navigation menu",
    tip_mobile_menu_close: "Close menu",
    title_display_options: "Display & Privacy Options:",

    btn_save_settings: "Save settings",
    alert_saved: "Settings saved and applied immediately.",
    tip_switch_light: "Switch to light mode",
    tip_switch_dark: "Switch to dark mode",
    home_tip: "Home (Queue)",

    // Scanner & Dead Links
    tab_scanner: "Library & Links",
    sc_title: "🧲 AllDebrid & Dead Links Manager",
    sc_last_scan_unknown: "Last scan: Unknown",
    btn_scan_now: "🔄 Scan (Fast)",
    btn_scan_force: "⚡ Full scan",
    lbl_auto_scan_interval: "Automatic fast library scan interval (minutes)",
    hint_auto_scan_interval: "Automatically runs a fast incremental background scan at this interval (default: 60 min, 0 = disabled).",
    sc_stat_dead: "⚠️ Local Dead Links",
    sc_stat_magnets: "🧲 Total AD Magnets",
    sc_stat_duplicates: "📑 AD Duplicates",
    sc_stat_unlinked: "❓ Not Symlinked",
    sc_stat_links: "🔗 Detected Files",
    sc_dead_head: "⚠️ Dead Links in Media Library",
    btn_select_all_dead: "☑ Select all",
    tip_select_all_dead: "Select / deselect all",
    btn_research_selected: "Retrigger selected in *arr & Purge",
    btn_clean_selected_dead: "Purge selected",
    btn_research_all: "⚡ Trigger Search in Radarr / Sonarr & Purge",
    btn_clean_all_dead: "🗑️ Delete all dead links",
    msg_no_dead_links: "No dead links detected in your media library. Run a scan to check.",
    th_sc_media: "Radarr / Sonarr Media",
    th_sc_deadpath: "Dead Symbolic Link",
    th_sc_target: "Missing Target (Rclone / AD)",
    th_sc_actions: "Actions",
    sc_magnets_head: "🧲 AllDebrid Magnets & Duplicates",
    btn_filter_all: "All",
    btn_filter_duplicates: "Duplicates only",
    btn_filter_dead: "API Dead Links",
    btn_filter_unlinked: "Not symlinked",
    ph_search_magnets: "🔍 Filter magnets by title...",
    btn_expand_all: "↕️ Expand all",
    btn_select_visible: "☑ Check visible",
    btn_clean_duplicates: "🧹 Clean duplicates",
    btn_delete_checked: "🗑️ Delete checked",
    msg_loading_magnets: "Loading magnets...",
    btn_scan_stop: "Stop Scan",
    hint_enable_scanner_tab: "Enable or disable access to the Media Library tab and dashboard.",
    hint_webhook_info: "Configure in Sonarr/Radarr (Settings > Connect > Webhook, trigger: On Download / On Import) to automatically scan after a download.",
    sec_arr_integration: "🔗 *arr Applications Connections (Auto-trigger search & synchronization)",
    btn_add_arr_instance: "+ Add *arr Service",
    btn_test_arr: "🧪 Test API Keys",
    testing_arr: "⏳ Testing connections...",
    no_arr_to_test: "No *arr instances configured to test. Click '+ Add *arr Service'.",
    arr_test_connected: "Connected to {name} (v{version})",
    arr_test_connected_no_ver: "Connected to {name}",
    arr_test_missing_url: "Missing URL",
    arr_test_missing_key: "Missing API key",
    arr_test_invalid_key: "Invalid or unauthorized API key (HTTP 401/403)",
    arr_test_conn_refused: "Connection refused on {url} (check URL or port)",
    arr_test_timeout: "Connection timed out (> 8s) on {url}",
    arr_test_not_found: "API endpoint not found",
    arr_test_net_error: "Communication error: {error}",
    arr_test_network_err: "Network error during test: ",
    hint_arr_instances: "Configure your Radarr, Sonarr, Whisparr instances... You can add multiple instances (e.g. Sonarr 4K, Sonarr Anime).",
    th_arr_type: "Type",
    th_arr_name: "Instance Name",
    th_arr_url: "Instance URL",
    th_arr_key: "API Key",
    lbl_enable_scanner_tab: "Show Media Library & Links tab in navigation bar",
    lbl_radarr_url: "Radarr URL",
    lbl_radarr_key: "Radarr API Key",
    lbl_sonarr_url: "Sonarr URL",
    lbl_sonarr_key: "Sonarr API Key",
    lbl_whisparr_url: "Whisparr URL",
    lbl_whisparr_key: "Whisparr API Key",
    lbl_scan_paths: "Media Library folders to scan",
    btn_add_scan_path: "+ Add folder",
    ph_scan_path_single: "Ex: /mnt/virtual/Medias/Movies",
    hint_scan_paths: "Folders scanned to detect broken symlinks / missing targets.",
    lbl_speed_limit: "Download Speed Limit (MB/s)",
    hint_speed_limit: "Limits physical download rate (0 = unlimited).",
    title_resource_prot: "System Resource & Load Management (CPU, RAM, I/O)",
    desc_resource_prot: "Safeguards server responsiveness (Plex, Jellyfin, Docker) during large file transfers and copies.",
    lbl_resource_protection: "Enable intelligent resource protection (CPU / RAM / I/O)",
    hint_resource_protection: "Actively purges Linux RAM cache (fadvise), optimizes disk writes to eliminate freezes, and automatically throttles if system CPU load exceeds the threshold.",
    hint_prot_fadvise: "Zero RAM bloat: actively purges Linux page cache (fadvise) after each chunk.",
    hint_prot_chunks: "Smooth I/O & CPU: optimized 1MB chunks and lower scheduling priority (nice +10) to favor Plex.",
    hint_prot_adaptive: "Adaptive throttling: automatic micro-pause when overall system CPU exceeds threshold.",
    lbl_cpu_threshold: "CPU threshold:",
    lbl_cpu_threshold_mode: "CPU throttling threshold:",
    opt_cpu_auto: "Auto: CPU Detection ({cores} cores → {pct}%)",
    hint_cpu_auto_applied: "In Auto mode, dynamically adjusts based on detected CPU cores.",
    lbl_hide_last_dl_name: "Hide last download name by default",
    hint_hide_last_dl_name: "Keeps speed visible, but hides media title until clicked.",
    lbl_last_download: "Last download:",
    lbl_avg_speed: "Average speed:",
    lbl_show_last_dl: "Show name",
    lbl_hide_last_dl: "Hide",

    // Telegram Notifications
    lbl_tg_enable: "Enable Telegram Notifications",
    hint_tg_enable: "Sends real-time alerts to your Telegram bot upon scans, dead links, downloads, and errors.",
    lbl_tg_bot_token: "Telegram Bot Token",
    hint_tg_bot_token: "Secret token obtained from @BotFather.",
    lbl_tg_chat_id: "Chat ID / Channel ID",
    hint_tg_chat_id: "Your Telegram Chat ID (obtained via @userinfobot or @GetMyChatID_Bot).",
    btn_test_tg: "📲 Send Test Message",
    testing_tg: "Sending test message...",
    title_tg_events: "Events to notify:",
    lbl_tg_scan_start: "Media library scan started",
    lbl_tg_scan_complete: "Media library scan completed (full summary)",
    lbl_tg_dead_link: "Alert: Dead links detected in media library",
    lbl_tg_dl_complete: "Real Download or Symlink completed (with size and speed)",
    lbl_tg_progress: "Real-time download progress (live updated progress bar in message)",
    lbl_tg_clean_dead: "Dead links deletion / purge performed",
    lbl_tg_error: "Critical errors (debrid, rclone timeout, copy failure)",
    lbl_tg_disk_space: "Alert: Free disk space below configured threshold",
    title_disk_space: "Free Disk Space & Storage Alert",
    desc_disk_space: "Monitors available free space in real time across OmniSym download and data volumes.",
    btn_refresh_disk: "Refresh",
    msg_loading_disk: "Checking disk space...",
    lbl_disk_free_threshold: "Minimum free disk space alert threshold (GB)",
    hint_disk_free_threshold: "Shows an alert in the UI (and via Telegram if enabled) when free space drops below this threshold (default: 20 GB, 0 = disabled).",
    disk_free_label: "{size} free",
    disk_used_total_label: "Used: {used} / {total}",
    disk_alert_banner_title: "⚠️ Low disk space alert (threshold: {thresh} GB):",
    disk_alert_manage_btn: "Configure in System",
    disk_role_download_base: "Downloads Folder (DL)",
    disk_role_ddl_dir: "DDL Folder",
    disk_role_data_dir: "OmniSym Data & Cache",
    disk_role_service_path: "*arr Service Folder",
    disk_role_media_path: "Media Library",
    tg_test_ok: "Test notification received successfully!",
    tg_test_err: "Telegram sending failed.",
    lbl_omnisym_public_url: "OmniSym Access URL (direct links in Telegram — optional)",
    hint_omnisym_public_url: "Used for direct Media Library links inside Telegram alerts (auto-detected when left blank).",

    // Onboarding
    ob_title: "Welcome to OmniSym 🚀",
    ob_subtitle: "Step-by-step first-time setup wizard",
    ob_tab_styles: "1. Styles",
    ob_tab_provider: "2. Provider",
    ob_tab_storage: "3. Storage",
    ob_tab_services: "4. Services",
    ob_tab_automation: "5. Automation",
    ob_tab_notifications: "6. Notifications",
    ob_tab_bondl: "7. Happy DL",
    ob_btn_prev: "← Previous",
    ob_btn_next: "Next →",
    ob_btn_skip: "Skip setup",
    ob_btn_finish: "🚀 Save & Finish (Happy DL!)",
    ob_relaunch_title: "Initial setup wizard (Onboarding)",
    ob_relaunch_btn: "🚀 Relaunch wizard",
    ob_relaunch_hint: "Relaunches the step-by-step guide to review or edit all your settings.",
    ob_summary_title: "🎉 All set! Happy Downloading",
    ob_summary_desc: "Your OmniSym configuration is ready. Click below to apply your settings and start downloading.",
    ob_hint_step1: "Customize the appearance and visual comfort of OmniSym. You can change theme and language at any time.",
    ob_hint_step2: "Connect your Debrid account to debrid and download files at maximum speed.",
    ob_hint_step3: "Configure the paths where Rclone mounts the cloud drive and where OmniSym stores downloads and symlinks.",
    ob_hint_step4: "Configure categories for Sonarr, Radarr, etc. Choose Symlink mode (instant) or Real Download mode (disk copy).",
    ob_hint_step5: "Adjust automatic cleanup behavior and secure access to OmniSym.",
    ob_hint_step6: "Enable dead links monitoring in your media library and receive real-time Telegram alerts.",
    sec_reset: "Reset & Wizard Zone",
    title_reset_settings: "Delete all settings & Redisplay Onboarding",
    btn_reset_settings: "🗑️ Delete & Relaunch Onboarding",
    hint_reset_settings: "Resets all OmniSym settings back to factory defaults and redisplays the initial setup wizard.",
    confirm_reset_settings: "Are you sure you want to delete all settings, restore defaults, and restart the onboarding wizard?",
    opt_theme_dark: "🌙 Dark Mode",
    opt_theme_light: "☀️ Light Mode",
    opt_lang_fr: "🇫🇷 Français (French)",
    opt_lang_en: "🇬🇧 English",
    title_clean_options: "Cleanup Options:",
    title_auth_options: "Authentication (Optional):",
    title_medialib_surveillance: "Media Library & Radarr / Sonarr Monitoring:",
    title_webhook_info: "ℹ️ Sonarr / Radarr Webhook URL:",
    recap_provider_title: "🔑 Debrid Provider:",
    recap_dl_dir_title: "📁 Downloads Folder:",
    recap_services_title: "🎬 Configured *arr Services:",
    recap_tg_title: "🔔 Telegram Notifications:",
    ob_btn_finish_alt: "Happy DL! Launch OmniSym 🚀",
    ob_active: "Active",
    ob_disabled: "Disabled",
    ob_services_count: "{n} service(s)",
    ph_auth_empty: "Leave empty = no auth",
    ph_api_key: "API Key or Token",
    ph_speed_unlimited: "0 = unlimited",
    ph_scan_paths: "/mnt/virtual/Medias/Movies,/mnt/virtual/Medias/Series,...",
    tip_toggle_name: "Click to show / hide name",
    tip_scan_fast: "Fast incremental scan using cache",
    tip_scan_force: "Force complete reindexing of all folders",
    tip_close: "Close / Skip",
    scan_starting: "Starting scan...",
    missing_target: "Missing target",
    btn_purge: "🗑️ Purge",
    btn_retrigger_radarr: "🔍 Retrigger Radarr",
    btn_retrigger_sonarr: "🔍 Retrigger Sonarr",
    btn_retrigger_whisparr: "🔍 Retrigger Whisparr",
    media_unknown: "❓ Unidentified",
    tag_symlinked: "🔗 Symlinked",
    tag_not_symlinked: "Not symlinked",
    tag_dead_api: "⚠️ Dead API",
    tag_kept_default: "(Kept by default)",
    meta_size: "Size:",
    meta_status: "Status:",
    msg_no_magnets: "No magnets found. Run a scan to refresh.",
    no_dead_to_delete: "No dead links to delete.",
    no_dead_arr: "No dead links associated with Radarr or Sonarr.",
    no_dead_selected: "No dead link selected.",
    no_selected_dead_arr: "None of the selected dead links are associated with Radarr, Sonarr, or Whisparr.",
    confirm_clean_selected_dead: "Delete the {n} selected dead link(s) on disk?",
    confirm_research_selected_dead: "Do you want to retrigger search in Radarr / Sonarr for the {n} selected media and purge their dead links?",
    confirm_delete_magnet: "Delete this magnet on provider and purge its associated local links?\n\n{name}",
    confirm_delete_checked_mags: "Permanently delete {n} selected magnet(s) on provider and their local symlinks?",
    confirm_clean_duplicates: "Delete {n} unnecessary duplicates on provider?\n\nThe best file in each group will be kept intact.",
    confirm_clean_all_dead: "Delete all {n} dead links detected on disk?",
    confirm_delete_from_arr: "{n} of the dead links are associated with Radarr or Sonarr.\n\nDo you ALSO want to delete these media from your Radarr / Sonarr library?",
    confirm_research_dead: "Retrigger a search in {mediaType} and purge the local dead link?",
    confirm_research_all_dead: "Do you want to retrigger search in Radarr / Sonarr for the {n} detected media and purge dead links?",
    tip_brand_home: "Home (Queue)",
    tip_theme_toggle: "Toggle theme (Light / Dark)",
    ph_api_key_secret: "Your secret API key...",
    confirm_clean_single_dead: "Permanently delete this dead symbolic link on disk?",
    confirm_delete_media_arr: "This media is associated with {mediaType}{mediaTitle}.\n\nDo you ALSO want to delete this title from your {mediaType} library?",
    no_mags_selected: "No magnet selected.",
    no_dup_mags: "No provider duplicates detected to clean.",
    last_scan_prefix: "Last scan: ",
    btn_collapse_all: "↕️ Collapse all",
    btn_expand_all: "↕️ Expand all",
    btn_check_visible: "☑ Check visible",
    btn_uncheck_all: "☐ Uncheck all",
    scan_finished_success: "Scan completed successfully!",
    scan_interrupted_user: "Scan interrupted by user.",
    ph_chat_id: "Ex: 123456789 or -100123456789",
    tip_update_available: "Update available",
    btn_check_updates: "Check for updates",
    btn_open_update_modal: "View update",
    upd_modal_title: "New update available!",
    upd_up_to_date: "You are on the latest version",
    upd_avail_short: "v{ver} update available",
    upd_checking: "Checking...",
    upd_check_failed: "Unable to check GitHub",
    upd_view_github: "View full changelog ↗",
    upd_whats_new: "✨ What's new in this version:",
    upd_env_prefix: "Detected environment:",
    upd_env_docker_rw: "Docker (1-click update enabled)",
    upd_env_docker_ro: "Docker (read-only :ro mount)",
    upd_env_bare_git: "Bare-Metal / Git (1-click update)",
    upd_env_bare_zip: "Bare-Metal / Archive (1-click update)",
    upd_env_readonly: "Read-only filesystem",
    upd_docker_ro_desc: "Your Docker container is currently mounted read-only (:ro). Run this command on your host server to update:",
    upd_docker_ro_tip: "Tip: remove \":ro\" on ./app, ./app.py and ./requirements.txt in docker-compose.yml to enable 1-click updates directly from the UI.",
    btn_copy: "📋 Copy",
    btn_copied: "✅ Copied!",
    upd_btn_ignore: "Ignore this version",
    upd_btn_later: "Later",
    upd_btn_install: "Update and restart",
    upd_installing: "Downloading and installing the update...",
    upd_install_failed: "Update failed.",
    upd_restarting: "Updated to v{ver}! Restarting OmniSym and reconnecting automatically...",
    upd_done_reloading: "OmniSym v{ver} is back online! Reloading interface...",
    upd_restart_timeout: "Server is taking longer than expected to restart. Please reload the page manually.",
    lbl_check_updates_enabled: "Automatically check for OmniSym updates (notification popup)",
    hint_check_updates_enabled: "Uncheck to disable periodic checks and the automatic update popup (you can still check manually above).",
    upd_auto_disabled: "Auto-check disabled",
  }
};

const PROVIDER_METAS = {
  alldebrid: {
    name: "AllDebrid",
    api_base: "https://api.alldebrid.com/v4",
    key_label_fr: "Clé API AllDebrid",
    key_label_en: "AllDebrid API Key",
    key_hint_fr: "Clé générée sur AllDebrid > Apikeys",
    key_hint_en: "Key generated on AllDebrid > Apikeys",
  },
  realdebrid: {
    name: "Real-Debrid",
    api_base: "https://api.real-debrid.com/rest/1.0",
    key_label_fr: "Token API Real-Debrid",
    key_label_en: "Real-Debrid API Token",
    key_hint_fr: "Token secret disponible sur https://real-debrid.com/apitoken",
    key_hint_en: "Secret token available on https://real-debrid.com/apitoken",
  },
  premiumize: {
    name: "Premiumize.me",
    api_base: "https://www.premiumize.me/api",
    key_label_fr: "Clé API Premiumize",
    key_label_en: "Premiumize API Key",
    key_hint_fr: "Clé API disponible sur https://www.premiumize.me/account",
    key_hint_en: "API key available on https://www.premiumize.me/account",
  },
  debridlink: {
    name: "Debrid-Link",
    api_base: "https://debrid-link.com/api/v2",
    key_label_fr: "Clé API Debrid-Link",
    key_label_en: "Debrid-Link API Key",
    key_hint_fr: "Clé API disponible sur https://debrid-link.com/webapp/account",
    key_hint_en: "API key available on https://debrid-link.com/webapp/account",
  },
  torbox: {
    name: "TorBox",
    api_base: "https://api.torbox.app/v1/api",
    key_label_fr: "Clé API TorBox",
    key_label_en: "TorBox API Key",
    key_hint_fr: "Clé API disponible sur https://torbox.app/settings",
    key_hint_en: "API key available on https://torbox.app/settings",
  },
  highway: {
    name: "High-Way.me",
    api_base: "https://cloud.high-way.me/center-api",
    key_label_fr: "API Token High-Way",
    key_label_en: "High-Way API Token",
    key_hint_fr: "Token disponible dans votre espace Download Center > Sitzungen",
    key_hint_en: "Token available in your Download Center > Sitzungen",
  },
};

function onProviderChange(provId) {
  const meta = PROVIDER_METAS[provId] || PROVIDER_METAS['alldebrid'];
  const baseInput = document.getElementById('api_base_input');
  if (baseInput) {
    baseInput.value = meta.api_base;
  }
  const lblKey = document.getElementById('lbl-api-key');
  if (lblKey) {
    lblKey.textContent = currentLang === 'en' ? meta.key_label_en : meta.key_label_fr;
  }
  const hintKey = document.getElementById('hint-api-key');
  if (hintKey) {
    hintKey.textContent = currentLang === 'en' ? meta.key_hint_en : meta.key_hint_fr;
  }
  const testBtn = document.getElementById('btn-test-api');
  if (testBtn) {
    testBtn.textContent = (currentLang === 'en' ? 'Test API ' : "Tester l'API ") + meta.name;
  }
}

let currentTab = 'queue';
let currentLang = localStorage.getItem('pyrdt_lang') || 'fr';
let pendingDeleteHashes = [];
let modalOpen = false;
let isFetching = false;

function t(key, params = {}) {
  const dict = TRANSLATIONS[currentLang] || TRANSLATIONS['fr'];
  let text = dict[key] || TRANSLATIONS['fr'][key] || key;
  for (const [k, v] of Object.entries(params)) {
    text = text.replace(new RegExp(`\\{${k}\\}`, 'g'), v);
  }
  return text;
}

function setLanguage(lang) {
  if (lang !== 'fr' && lang !== 'en') lang = 'fr';
  currentLang = lang;
  localStorage.setItem('pyrdt_lang', lang);
  document.documentElement.lang = lang;

  document.querySelectorAll('.lang-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.lang === lang);
  });

  const hiddenLangInput = document.getElementById('ui_language');
  if (hiddenLangInput) hiddenLangInput.value = lang;
  const langSelect = document.getElementById('lang-select');
  if (langSelect) langSelect.value = lang;
  const obLangSelect = document.getElementById('ob_lang');
  if (obLangSelect) obLangSelect.value = lang;

  // Mise à jour de tous les éléments balisés avec data-i18n
  document.querySelectorAll('[data-i18n]').forEach(el => {
    const key = el.dataset.i18n;
    if (key === 'lbl_auto_research_dead') {
      const svcs = window.OMNISYM_ARR_SERVICES_STR || (currentLang === 'en' ? 'no configured services' : 'aucun service configuré');
      el.textContent = t(key, { services: svcs });
    } else {
      el.textContent = t(key);
    }
  });

  document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
    const key = el.dataset.i18nPlaceholder;
    el.placeholder = t(key);
  });

  document.querySelectorAll('[data-i18n-title]').forEach(el => {
    const key = el.dataset.i18nTitle;
    el.title = t(key);
  });

  // Mettre à jour le texte du data-attribute pour le responsive
  const thFirst = document.querySelector('thead th:first-child');
  if (thFirst) thFirst.setAttribute('data-text-all', t('select_all'));

  const provSelect = document.getElementById('provider-select');
  if (provSelect) {
    onProviderChange(provSelect.value);
  }

  const themeBtn = document.getElementById('theme-btn');
  if (themeBtn) {
    themeBtn.title = currentTheme === 'light' ? t('tip_switch_dark') : t('tip_switch_light');
  }

  const brandEl = document.querySelector('.brand');
  if (brandEl) {
    brandEl.title = t('home_tip');
  }

  if (typeof scannerData !== 'undefined' && scannerData) {
    renderScannerView();
  }
  if (typeof updateObRecap === 'function') {
    updateObRecap();
  }
  if (typeof refreshUpdateIndicators === 'function') {
    refreshUpdateIndicators();
  }
  if (typeof window !== 'undefined' && window.OMNISYM_DISK_STATUS) {
    if (typeof updateDiskAlertBanner === 'function') updateDiskAlertBanner(window.OMNISYM_DISK_STATUS);
    if (typeof renderSystemDiskSpace === 'function') renderSystemDiskSpace(window.OMNISYM_DISK_STATUS, true);
  }
  if (typeof renderSourceChipsFor === 'function') {
    renderSourceChipsFor('finder_site_filter', 'finder-source-chips');
    renderSourceChipsFor('finder_site_filter_setting', 'finder-setting-source-chips');
  }
  if (typeof renderTorrentSourcesUI === 'function') {
    renderTorrentSourcesUI();
  }
  if (typeof finderLastResults !== 'undefined' && Array.isArray(finderLastResults) && finderLastResults.length > 0 && typeof renderFinderResultsList === 'function') {
    renderFinderResultsList(finderLastResults);
  }

  updateSelection();
  updateLastDlDisplay();
  refreshQueue();
}

let currentTheme = document.documentElement.getAttribute('data-theme') || localStorage.getItem('pyrdt_theme') || 'dark';

function applyTheme(theme) {
  currentTheme = theme === 'light' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', currentTheme);
  try {
    localStorage.setItem('pyrdt_theme', currentTheme);
  } catch (e) {}
  const icon = document.getElementById('theme-icon');
  const mobIcon = document.querySelector('.mobile-theme-icon');
  const btn = document.getElementById('theme-btn');
  const mobBtn = document.querySelector('.mobile-theme-btn');
  if (icon) {
    icon.textContent = currentTheme === 'light' ? '🌙' : '☀️';
  }
  if (mobIcon) {
    mobIcon.textContent = currentTheme === 'light' ? '🌙' : '☀️';
  }
  if (btn) {
    btn.title = currentTheme === 'light' ? t('tip_switch_dark') : t('tip_switch_light');
  }
  if (mobBtn) {
    mobBtn.title = currentTheme === 'light' ? t('tip_switch_dark') : t('tip_switch_light');
  }
  const sel = document.getElementById('theme-select');
  if (sel) {
    sel.value = currentTheme;
  }
  const obSel = document.getElementById('ob_theme');
  if (obSel) {
    obSel.value = currentTheme;
  }
  const hiddenInput = document.getElementById('ui_theme');
  if (hiddenInput) {
    hiddenInput.value = currentTheme;
  }
}

function toggleTheme() {
  applyTheme(currentTheme === 'dark' ? 'light' : 'dark');
}

let currentMenuLayout = document.documentElement.getAttribute('data-menu-layout') || localStorage.getItem('omnisym_menu_layout') || 'top';
if (!currentMenuLayout || currentMenuLayout.indexOf('__') !== -1 || (currentMenuLayout !== 'top' && currentMenuLayout !== 'side')) {
  currentMenuLayout = 'top';
}

function applyMenuLayout(layout, saveToServer) {
  currentMenuLayout = layout === 'side' ? 'side' : 'top';
  document.documentElement.setAttribute('data-menu-layout', currentMenuLayout);
  try {
    localStorage.setItem('omnisym_menu_layout', currentMenuLayout);
  } catch (e) {}

  const sel = document.getElementById('menu-layout-select');
  if (sel) sel.value = currentMenuLayout;

  const hiddenInput = document.getElementById('ui_menu_layout');
  if (hiddenInput) hiddenInput.value = currentMenuLayout;

  const btn = document.getElementById('menu-layout-btn');
  const icon = document.getElementById('menu-layout-icon');
  if (icon) {
    icon.textContent = currentMenuLayout === 'side' ? '🔝' : '📑';
  }
  if (btn) {
    btn.title = currentMenuLayout === 'side' ? (t('opt_menu_top') || 'Passer au menu en haut') : (t('opt_menu_side') || 'Passer au menu sur le côté');
  }

  // Fermer le menu mobile s'il était ouvert
  closeMobileMenu();
}

function toggleMenuLayout() {
  const nextLayout = currentMenuLayout === 'side' ? 'top' : 'side';
  applyMenuLayout(nextLayout, true);
}

function toggleMobileMenu() {
  const controls = document.getElementById('header-controls');
  if (!controls) return;
  if (controls.classList.contains('mobile-open')) {
    closeMobileMenu();
  } else {
    openMobileMenu();
  }
}

function openMobileMenu() {
  const controls = document.getElementById('header-controls');
  const backdrop = document.getElementById('mobile-menu-backdrop');
  const btn = document.getElementById('mobile-menu-btn');
  const icon = document.getElementById('mobile-menu-icon');
  if (controls) {
    controls.style.transform = '';
    controls.style.transition = '';
    controls.classList.add('mobile-open');
  }
  if (backdrop) backdrop.classList.add('active');
  if (btn) {
    btn.classList.add('active');
    btn.setAttribute('aria-expanded', 'true');
  }
  if (icon) icon.textContent = '✕';
  document.body.classList.add('mobile-menu-lock');
}

function closeMobileMenu() {
  const controls = document.getElementById('header-controls');
  const backdrop = document.getElementById('mobile-menu-backdrop');
  const btn = document.getElementById('mobile-menu-btn');
  const icon = document.getElementById('mobile-menu-icon');
  if (controls) {
    controls.style.transform = '';
    controls.style.transition = '';
    controls.classList.remove('mobile-open');
  }
  if (backdrop) backdrop.classList.remove('active');
  if (btn) {
    btn.classList.remove('active');
    btn.setAttribute('aria-expanded', 'false');
  }
  if (icon) icon.textContent = '☰';
  document.body.classList.remove('mobile-menu-lock');
}
