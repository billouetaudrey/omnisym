# Journal des modifications (Changelog) 📋

Toutes les évolutions notables apportées au projet **OmniSym** sont répertoriées dans ce document.

Ce document respecte les conventions de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/)
et applique le versionnage sémantique [Semantic Versioning](https://semver.org/lang/fr/).

🌐 **Langue** : [English 🇬🇧](CHANGELOG.md) | **Français 🇫🇷**

---

## [2.19.89] - 2027-01-01
### Modifié
- **Suppression du badge redondant `Illimité` sur le contrôle de limite de vitesse (`app/templates/index.html`, `app/static/js/queue.js`, `app/static/css/style.css`, `app/config.py`)** :
  - Retrait de `#queue-speed-unlimited-badge` à côté du champ de limite de vitesse afin de ne conserver que le placeholder `Max` (quand `download_speed_limit === 0`), le bouton `∞` pour remettre à `0`, et l'unité `Mo/s` dès qu'une valeur `> 0` est active (avec persistance inchangée de `0` dans `state.json`).

## [2.19.88] - 2027-01-01
### Modifié
- **Placeholder `Max` sur la limite de vitesse à `0` (`app/templates/index.html`, `app/static/js/queue.js`, `app/static/js/i18n.js`, `app/config.py`)** :
  - Lorsque `download_speed_limit === 0` (hors focus), le champ affiche désormais `placeholder="Max"` avec une valeur visuelle vide afin d'éviter la redondance `0` + `Illimité`, tout en continuant d'envoyer et persister `0` dans `state.json`.
  - Le badge `Illimité` (`Unlimited` en EN) reste masqué dès qu'une limite numérique `> 0` est active, et les boutons `-`, `+` et `∞` (qui enregistre `0`) restent inchangés.

## [2.19.87] - 2027-01-01
### Modifié
- **Badge explicite `Illimité` / `Unlimited` lorsque la limite de vitesse vaut `0` (`app/templates/index.html`, `app/static/js/queue.js`, `app/static/js/i18n.js`, `app/static/css/style.css`, `app/config.py`)** :
  - Conservation de `0` comme valeur numérique réelle (`download_speed_limit = 0` dans `state.json` / API), tout en masquant `Mo/s` au profit d'un badge `Illimité` (`Unlimited` en EN) lorsque la valeur vaut `0` et que le champ n'est pas en cours d'édition.
  - Saisie d'un nombre positif (réaffiche `Mo/s`) et clic sur `∞` (remet `0`) inchangés, avec un rendu compact sur mobile.

## [2.19.86] - 2027-01-01
### Modifié
- **Libellés d'en-tête plus explicites et rendu mobile soigné (`app/templates/index.html`, `app/static/js/i18n.js`, `app/static/js/queue.js`, `app/routers/web.py`, `app/static/css/style.css`, `app/config.py`)** :
  - Remplacement de `Test API OK` par un statut sobre `API : OK` (FR) / `API: OK` (EN) dans `i18n.js`, `queue.js` et le rendu initial dans `web.py`.
  - Remplacement de `RG libre` / `RG off` par `ResourceGuard : libre` / `ResourceGuard : off` (EN : `ResourceGuard: free` / `ResourceGuard: off`) avec `title` explicatif au survol.
  - Mise à jour du badge cliquable `#queue-resource-prot-toggle` vers `Protection CPU/I/O :` (EN : `CPU/I/O Protection:`) avec un `title` décrivant son rôle (`Libère le cache RAM et régule la charge CPU/I/O pour éviter les gels`) tout en conservant `aria-pressed`.
  - Amélioration du retour à la ligne des badges d'en-tête et du bouton `#btn-open-upload` sur petit écran (`white-space: normal; max-width: 100%`) sans débordement horizontal.

## [2.19.85] - 2027-01-01
### Modifié
- **Déplacement du réglage de limite de vitesse dans le bloc des moyennes (`app/templates/index.html`, `app/static/js/queue.js`, `app/static/js/i18n.js`, `app/static/css/style.css`, `app/config.py`)** :
  - Retrait du contrôle de limite de vitesse de `.paths-bar` sous le chemin rclone dans `#tab-queue` et intégration dans `#last-download-stat-bar` aux côtés de **Moyenne globale** et **Moyenne dernier fichier**, sur une ligne compacte et alignée (en gardant `#last-download-stat-bar` toujours visible même sans statistiques de téléchargement).
  - Ajout d'un label explicite localisé (`Limite de vitesse :` / `Speed limit:`, clé `q_speed_limit_label`) devant le contrôle `- [valeur] Mo/s + ∞` tout en conservant strictement `download_speed_limit`, la persistance dans `data/state.json` et la mise à jour à chaud.

## [2.19.84] - 2027-01-01
### Modifié
- **Badge/pill compact `CPU/I/O` dans l'en-tête (`app/templates/index.html`, `app/static/css/style.css`, `app/static/js/settings.js`, `app/config.py`)** :
  - Déplacement du toggle rapide `🛡️ CPU/I/O` (`ON` / `OFF`, `#queue-resource-prot-toggle`) de la barre d'outils de la file vers `.header-meta-badges`, juste sous la ligne `CPU ... · I/O ... · RG ...`, sous forme de petit badge/pill compact lisible sur mobile et desktop (avec `event.stopPropagation()` pour ne pas déclencher `goHome()`).
  - Synchronisation bidirectionnelle ajoutée dans `toggleResourceProtField()` (`settings.js`).

## [2.19.83] - 2027-01-01
### Ajouté
- **Raccourci rapide pour `system_resource_protection` (CPU / RAM / I/O) (`app/routers/web.py`, `app/templates/index.html`, `app/static/js/queue.js`, `app/static/js/i18n.js`, `app/static/css/style.css`, `app/config.py`)** :
  - Exposition de `system_resource_protection` dans `GET /api/ui/queue` (ainsi que `resource_guard.enabled` dans `system_metrics`) et extension de `POST /api/queue/speed-limit` pour accepter `system_resource_protection` avec persistance dans `state.json` via `save_state()`.
  - Ajout d'un bouton de bascule rapide `🛡️ CPU/I/O` (`ON` / `OFF`) dans la barre d'outils de la file d'attente juste à côté du contrôle de limite de vitesse, synchronisé avec la case `#system_resource_protection` dans Paramètres et reflété dans `#header-sys-metrics-badge` (`RG off` lorsqu'il est désactivé).

## [2.19.82] - 2027-01-01
### Ajouté
- **Bouton « Restaurer » sur les Sources Torrent personnelles (`app/templates/index.html`, `app/static/js/finder.js`, `app/config.py`)** :
  - Ajout du bouton **Restaurer** (`↩️ Restaurer` / `↩️ Restore`) juste à côté de **+ Ajouter une source** dans `#finder` et dans **Paramètres > Finder**.
  - Ajout de `restoreTorrentSources()` exploitant le cache mémoire de session (`window._lastFinderTorrentSources`), le rechargement serveur (`GET /api/finder/config`) et la restauration confirmée depuis `data/finder_config.json.bak` (`POST /api/finder/restore`), en mettant à jour les puces Finder, `#finder_torrent_sources_setting` et les lignes des Paramètres sans écraser `data/finder_config.json` par une liste vide.

## [2.19.81] - 2027-01-01
### Ajouté & Corrigé
- **Sauvegarde et restauration des sources Finder (`app/finder.py`, `app/routers/finder.py`, `app/static/js/finder.js`, `app/templates/index.html`, `app/static/js/i18n.js`, `app/config.py`)** :
  - Mise à jour de `save_finder_config()` pour copier automatiquement `data/finder_config.json` vers `data/finder_config.json.bak` avant chaque écriture (si non vide et JSON valide), et protection dans `POST /api/finder/config` pour ne pas écraser `site_filter` ni `torrent_sources` s'ils ne sont pas fournis.
  - Ajout de l'endpoint `POST /api/finder/restore` (`restore_finder_config_backup()`) pour restaurer `data/finder_config.json.bak`.
  - Ajout d'un bouton **Restaurer** (`↩️ Restaurer` / `↩️ Restore`) à côté de **Sources / Domaines (mode site:)** dans `#finder` et `#settings`, avec cache de session `window._lastFinderSiteFilter` pour annuler instantanément, rechargement serveur (`GET /api/finder/config`) ou restauration confirmée depuis le `.bak`.

## [2.19.80] - 2027-01-01
### Ajouté & Corrigé
- **Sécurisation des `torrent_sources` et avertissement `{query}` (`app/static/js/finder.js`, `app/config.py`)** :
  - Ajout du suivi `finderTorrentSourcesLoaded` afin que `saveFinderDefaultSettings()` n'écrase jamais `torrent_sources` dans `data/finder_config.json` par une chaîne vide si les sources n'ont pas encore été chargées.
  - Affichage d'un avertissement clair (`⚠️`) dans l'interface (puces Finder et lignes des Paramètres) lorsqu'une source torrent personnelle ne contient pas `{query}` ou `{raw_query}` (indiquant l'utilisation du fallback `?s=`).

## [2.19.79] - 2027-01-01
### Corrigé
- **Forçage du mode DDL depuis *Wanted* (`app/static/js/wanted.js`, `app/static/js/queue.js`, `app/static/js/finder.js`, `app/config.py`)** :
  - Ajout de la prise en charge d'un mode forcé lors de la navigation vers `#finder` (`showTab('finder', { forcedMode })`, `searchAlternative(hashOrName, forcedMode)`, `window._forcedFinderMode` et `loadFinderSettings(skipModeOverride)`), empêchant l'appel asynchrone `loadFinderSettings()` d'écraser `#finder_search_mode` avec la préférence `localStorage` ou serveur après un clic sur **Chercher DDL**.
  - Mise à jour de `onFinderSearchModeChange()` pour appeler `updateFinderModeUI()` même lors d'un changement temporaire `oneTime`, afin d'afficher immédiatement les champs *Sources / Domaines* et *Flux RSS* sans écraser la préférence enregistrée.

## [2.19.78] - 2027-01-01
### Ajouté
- **Option `OmniSym + magnets` dans la modale de suppression (`app/static/js/queue.js`, `app/static/js/i18n.js`, `app/routers/qbittorrent.py`, `app/config.py`)** :
  - Ajout du mode `omnisym_magnets` (`OmniSym` + `Magnets`) juste après `Supprimer d'OmniSym uniquement` dans la modale de suppression `Magnet / Torrent`, avec mise à jour du badge à 5 options et compatibilité avec la mémorisation `localStorage`.
  - Ajout des traductions FR/EN (`del_opt_omnisym_magnets`, `del_hint_omnisym_magnets`) et prise en charge côté backend dans `ALLOWED_DELETE_MODES` et `DELETE_MODE_TARGETS` (`local: False`, `magnets: True`, `omnisym: True`) afin de supprimer les magnets associés sans effacer les fichiers locaux.

## [2.19.77] - 2027-01-01
### Ajouté
- **Dossiers favoris dans l'Explorateur de dossiers (`app/static/explorer.js`, `app/static/js/i18n.js`, `app/routers/web.py`, `app/config.py`)** :
  - Affichage des dossiers favoris sous forme de puces cliquables dans la barre du haut aux côtés de `DL`, `Symlinks`, `Medias` et `/mnt` (libellé court lisible avec infobulle du chemin complet, mise en évidence du dossier actif, suppression rapide via `×` ou clic droit).
  - Ajout d'un bouton `☆ / ★ Favori` à côté de `+ Dossier` pour épingler ou retirer le dossier courant en un clic.
  - Persistance instantanée dans `localStorage` (`omnisym_favorite_dirs`) avec synchronisation serveur dans `data/state.json` via `/api/fs/favorites` (`GET`/`POST`), en validant les chemins absolus sans rejeter les noms spéciaux comme `.-18` ou les préfixes `_`.

## [2.19.76] - 2026-12-31
### Corrigé
- **Validation du dossier de destination DDL (`app/routers/web.py`)** : application de `_validate_custom_dest_path` sur `/api/ddl/upload` (à l'instar de `/api/torrents/upload`) afin de valider uniformément les chemins personnalisés contre le path traversal et les racines autorisées tout en préservant les segments légitimes contenant `.-18` ou un préfixe `_` (ex. `_Real Girls Fuck`).

## [2.19.75] - 2026-12-28
### Corrigé
- **Validation des dossiers de destination personnalisés (`app/routers/web.py`)** : résolution des chemins via `Path.resolve()` par rapport à l'ensemble des racines configurées (`download_base_dir`, `symlinks_base_dir`, `ddl_download_dir`, `media_scan_paths`, `MEDIA_ROOT`, `/mnt/virtual`, `/mnt/virtual/Medias`, services et catégories) avec vérification `resolved == root or root in resolved.parents`, évitant le rejet de chemins valides (comme `/mnt/virtual/Medias/.-18/...`) tout en conservant la protection contre l'échappement hors racine.

## [2.19.74] - 2026-12-28
- **Dossier de destination personnalisé pour l'ajout manuel de Magnets et `.torrent` (`app/templates/index.html`, `app/static/js/queue.js`, `app/routers/web.py`)** : ajout d'un champ de dossier de destination (`#upload-torrent-dest-path`, avec bouton d'exploration via `explorer.js`) pré-rempli selon la catégorie sélectionnée et mis à jour en direct dans l'aperçu, transmis via `save_path` à `/api/torrents/upload`, validé contre le path traversal et restreint aux racines autorisées (`_validate_custom_dest_path`), et préservé lors des renommages `force-sync` (`_update_auto_subfolder_on_rename`).

## [2.19.73] - 2026-12-28
- **Recherche et exclusion par mots-clés dans la modale pack (`app/templates/index.html`, `app/static/js/queue.js`, `app/static/js/i18n.js`, `app/routers/web.py`)** : ajout d'un champ de mots-clés insensible à la casse (séparés par virgules, espaces ou retours à la ligne) avec prévisualisation/filtrage paginé par blocs sur `name`/`path`/`rel_path` (respectant le filtre de statut actif), mémorisation `localStorage` avec bouton de réinitialisation rapide, sélection des lignes correspondantes et exclusion en un clic protégeant les fichiers déjà terminés ou en cours sauf confirmation.

## [2.19.72] - 2026-12-27
- Exclusion des états transitoires `checkingDL` et `resolving` du groupe `copying` dans `getItemTypeGroup` (`queue.js`) pour éviter les flashs `3/4`.

## [2.19.71] - 2026-12-27
### Corrigé
- **Réinitialisation des débits résiduels `dlspeed` (`app/worker.py`, `app/routers/web.py`)** : remise à `0` explicite de `dlspeed` dès qu'un élément passe ou repasse en `queued` (ainsi qu'en `checkingDL`/`downloading`/`error`/interruption et au démarrage du worker), et forçage à `0` dans `/api/ui/queue` et `total_local_spd` hors copie locale active.
- **Alignement des compteurs et débits côté interface (`app/static/js/queue.js`)** : alignement de `updateHeaderStatus`, `matchesQueueFilter`, `renderGroupHeaderRow` (`activeTransfers`), `getActiveItemSpeed` (`INACTIVE_SPEED_STATES`) et de la barre de vitesse globale sur `getItemTypeGroup(it) === 'copying'`, en excluant strictement les éléments `queued` et `waiting_rclone`.

## [2.19.70] - 2026-12-27
- Ajout de la catégorie `waiting_rclone` dans le regroupement de la file (`queue.js`), `VALID_FILTERS`, `grpOrder` et traductions FR/EN (`i18n.js`).

## [2.19.69] - 2026-12-24
### Amélioré
- **Redémarrage Docker quasi instantané (`Dockerfile`, `.dockerignore`, `docker-compose.yml`)** : déplacement de `pip install --no-cache-dir --root-user-action=ignore -r requirements.txt` dans une couche dédiée du `Dockerfile` (basé sur `python:3.12-slim`) et passage de `docker-compose.yml` sur `build: .` avec lancement direct de `uvicorn app.main:app --host 0.0.0.0 --port 6505`, évitant la réinstallation des dépendances à chaque démarrage.
- **Priorité explicite de `SCAN_ON_STARTUP` (`docker-compose.yml`, `app/state.py`)** : ajout de `SCAN_ON_STARTUP=false` dans `docker-compose.yml` et prise en compte prioritaire de la variable d'environnement `SCAN_ON_STARTUP` dans `load_state()` tout en conservant le scan manuel et le scan périodique (`auto_scan_interval`).

## [2.19.68] - 2026-12-24
### Amélioré
- **État ResourceGuard permanent dans la pilule métriques du header (`app/static/js/queue.js`, `app/static/js/i18n.js`, `app/static/css/style.css`, `app/templates/index.html`)** : affichage permanent de l'état ResourceGuard dans la pilule `CPU · I/O · RG` (`RG X Mo/s` avec le code couleur existant lors d'un bridage, ou `RG libre` en gris discret lorsqu'il est inactif/sans plafond, avec repli sûr sur `RG —` en l'absence de métriques).

## [2.19.67] - 2026-12-23
### Amélioré
- **Suppression du doublon ResourceGuard dans le header (`app/static/js/queue.js`, `app/templates/index.html`)** : masquage du badge bleu redondant `Régulé : X Mo/s` (`adaptive`) sous la pilule `CPU · I/O · RG` afin de n'afficher le plafond ResourceGuard que dans la pilule métriques (gain d'une ligne sur mobile), tout en conservant le badge de limite lorsqu'une limite manuelle est active.

## [2.19.66] - 2026-12-23
### Ajouté
- **Indicateur CPU, I/O & ResourceGuard dans le header (`app/routers/web.py`, `app/templates/index.html`, `app/static/css/style.css`, `app/static/js/queue.js`, `app/static/js/i18n.js`)** : exposition légère des métriques système via `/api/system/metrics` et `/api/ui/queue` (cache 2,5 s sur `CPULoadMonitor` sans sous-processus) et ajout d'une pill discrète dans l'en-tête (`CPU % · I/O % · RG`) avec coloration uniquement sur seuils élevés et repli propre sur `—` en cas d'indisponibilité.

## [2.19.65] - 2026-12-23
### Ajouté
- **Démarrage forcé en file d'attente (`app/worker.py`, `app/routers/web.py`, `app/static/js/queue.js`, `app/templates/index.html`)** : permet de forcer le démarrage d'un téléchargement en attente depuis l'interface, en contournant la limite de slots simultanés.

### Corrigé
- **Déduplication des alertes de liens morts (`app/notifications.py`, `app/scanner.py`, `app/config.py`)** : ajout d'un cache persistant avec TTL (`data/dead_link_notified.json`, configurable via `DEAD_LINK_NOTIFY_COOLDOWN_HOURS`, `24` h par défaut) indexé par chemin de lien mort afin de ne notifier lors des scans incrémentaux que les nouveaux liens ou ceux dont le cooldown a expiré (regroupés en un seul résumé), et de retirer automatiquement du cache les liens redevenus valides ou purgés.

## [2.19.64] - 2026-12-21
### Amélioré
- **Performances démarrage, scanner et FUSE (`app/main.py`, `app/scanner.py`, `app/worker.py`)** : optimisation du démarrage de l'application, du cache incrémental du scanner et des vérifications FUSE.

## [2.19.63] - 2026-12-21
### Ajouté
- **Résolution des conflits de fichiers & alertes Telegram interactives (`app/worker.py`, `app/notifications.py`, `app/storage.py`, `app/routers/web.py`)** : gestion des conflits de fichiers (renommer, ignorer, écraser) avec notification Telegram interactive, tout en ignorant la demande manuelle pour les ajouts automatisés Radarr/Sonarr/Whisparr (`/api/v2/torrents/add`).
- **Suffixage unique des dossiers & liste des fichiers des packs (`app/bencode.py`, `app/storage.py`, `app/static/js/queue.js`, `app/templates/index.html`)** : suffixage unique des dossiers en cas de collision, affichage de la liste des fichiers d'un pack torrent dans l'interface et priorité de la variable d'environnement `RCLONE_RC_URL` (`app/state.py`, `docker-compose.yml`).

### Corrigé
- **Traductions (`app/static/js/i18n.js`)** : ajout des clés FR/EN manquantes pour les actions de conflit de fichiers et la liste des fichiers des packs.

## [2.19.62] - 2026-12-20
### Corrigé
- **`ResourceGuard` (`app/storage.py`)** : utilisation d'`avg10` uniquement pour le PSI I/O (fin des faux déclenchements sur micro-pics de 0,8 s), relèvement des seuils (`iowait` 18–50 %, `psi_some` 20–55 %, `psi_full` 12–40 %) et adoucissement de la courbe de bridage (`pressure ** 1.4`).
- **Telegram `429` (`app/notifications.py`)** : respect du délai `parameters.retry_after` par `chat_id` lors des éditions de message (`editMessageText`) pour éviter la boucle de tentatives.

## [2.19.61] - 2026-12-20
### Ajouté
- **Indicateur de limitation de vitesse sous OmniSym** : ajout d'un badge discret sous le statut de l'en-tête (`#header-speed-limit-badge`) affichant la limite manuelle active (`🐢 Limité`) ou la régulation adaptative `ResourceGuard` en cours (`🛡️ Régulé` / `Limité`), exposé via `speed_limit_status` dans `/api/ui/queue` (masqué automatiquement sans limitation, restauré sans flash au rechargement).

## [2.19.60] - 2026-12-20
### Corrigé
- **File d'attente (`app/static/js/queue.js`)** : retrait du `max-width:180px` inline et ajout de `flex-wrap:wrap` / `white-space:nowrap` dans `getTimeInfoHtml()` afin que les durées **Écoulé** et **Restant** restent lisibles sur une seule ligne sans césure.

## [2.19.59] - 2026-12-20
### Corrigé
- **File d'attente mobile (`app/static/css/style.css`)** : ajout de `flex-wrap: wrap`, `gap: 6px`, `flex: 1 1 auto` et `justify-content: center` sur `#queue-table tbody td.col-actions` (≤ 820 px) pour éviter le débordement du bouton **Supprimer** lorsque **Rechercher** est affiché.

## [2.19.58] - 2026-12-20
### Corrigé
- **Téléchargements DDL (`app/storage.py`)** : correction du `NameError: name 'cur_limit' is not defined` survenant après 30 s depuis le refactor de régulation adaptative (`v2.19.50`). `cur_limit` est désormais recalculé via `_live_speed_limit_bytes(speed_limit_bytes)` dans le contrôle anti-blocage.

## [2.19.57] - 2026-12-19
### Corrigé
- **Clignotements & sauts visuels au rafraîchissement / navigation** :
  - **Paramètres** : suppression de l'animation `fadeIn` (`opacity: 0`) sur `.settings-page`, bascule synchrone de `.active` et centrage horizontal de `.settings-sidebar` (aussi à l'ouverture via `showTab('settings')` / `showSettingsPage()`), et mise en cache locale des cartes d'espace disque (`omnisym_disk_vols_cache`, `omnisym_disk_status_cache`).
  - **File d'attente** : restauration synchrone du tri (`queue-sort-select`), du bouton intelligent (`#bulk-smart-ctrl`, hors sélection), de la barre de moyennes (`#last-download-stat-bar`, sans révéler le nom) et de l'onglet actif dans `#main-tabs`.
  - **Nettoyage HTML** : suppression du doublon obsolète `#last-download-stat-bar` dans `index.html`.

## [2.19.56] - 2026-12-19
### Corrigé
- **Flash de l'onglet Accueil au rafraîchissement** : ajout d'un script et d'un style de pré-rendu dans `<head>` (`data-init-tab` / `data-init-setpage`) pour afficher directement l'onglet et la sous-page Paramètres actifs dès le premier affichage, avant `DOMContentLoaded`.

## [2.19.55] - 2026-12-19
### Corrigé
- **Persistance de l'onglet au rafraîchissement** : synchronisation de l'onglet actif avec `#hash` dans l'URL (via `replaceState`) et `sessionStorage` (`pyrdt_active_tab`) pour conserver la page courante (ainsi que la sous-page des paramètres) après `F5`/rechargement, et supporter les liens directs (`#settings`, `#scanner`, etc.).

## [2.19.54] - 2026-12-19
### Corrigé
- **Libellé `opt_cpu_auto` (FR/EN)** : passage de `data-cpu-cores` et `data-auto-cpu-pct` depuis `index.html` et transmission à `t()` dans `setLanguage()` pour remplacer `{cores}` et `{pct}` au lieu d'afficher les variables brutes.

## [2.19.53] - 2026-12-19
### Corrigé
- **Cache navigateur CSS/JS** : remplacement des `?v=` figés des 12 assets `/static/` dans `index.html` par `?v=__APP_VERSION__` et ajout de `Cache-Control: no-cache` sur les fichiers `.js`/`.css` servis via `/static/` (revalidation ETag/304).

## [2.19.52] - 2026-12-19
### Corrigé
- **Affichage `hint_prot_adaptive`** : suppression des balises `<b>` brutes dans `i18n.js` (`data-i18n` injecté via `textContent`).

## [2.19.51] - 2026-12-19
### Modifié
- **Libellés de protection ressources généralisés (FR/EN)** : suppression des références spécifiques (`Plex`, `Jellyfin`, `Docker`, `N100`) au profit de formulations génériques (processus plus gourmands) et ajustement de `hint_prot_fadvise` pour refléter la libération périodique du cache.

## [2.19.50] - 2026-12-19
### Amélioré
- **Régulation adaptative CPU / I/O / RAM refondue** : `iowait` séparé du temps inactif dans `/proc/stat`, verrou thread-safe, lecture `/proc/pressure/io` (PSI), `loadavg` et `MemAvailable`, hystérésis asymétrique, plafond dynamique (80 → 2 Mo/s total) et `fdatasync` avant `posix_fadvise`.
- **Alignement Mega** : `_throttled_stream_slot()`, `posix_fadvise` et régulateur partagé.
- **Traductions FR/EN** : clés `opt_cpu_50..90` et `hint_prot_adaptive` dans `i18n.js`.

## [2.19.49] - 2026-12-15
### Amélioré
- **Traductions FR/EN étendues sur la file, les groupes et les modales d'ajout** : ajout des clés manquantes et liaison `data-i18n` / `t()` sur les groupes de file, sélecteurs de dossiers prédéfinis et messages d'aide.

## [2.19.48] - 2026-12-15
### Amélioré
- **Traductions FR/EN complétées sur les statistiques, modales de suppression et Wanted** : ajout des clés manquantes dans `i18n.js` et liaison `data-i18n` / `t()` sur les moyennes, badges, options de suppression et confirmations.

## [2.19.47] - 2026-12-15
### Amélioré
- **Traductions anglaises complétées sur la barre d'actions et la file** : ajout des clés FR/EN pour `Tout pauser`, `Tout stopper`, le compteur de sélection, l'unité `Mo/s` / `MB/s` et les options de suppression.

## [2.19.46] - 2026-12-15
### Amélioré
- **Traductions FR/EN complétées sur la modale dossier DDL et les actions rapides** : ajout des clés manquantes dans `i18n.js` et liaison `data-i18n` / `t()` sur les boutons, filtres, colonnes et notifications.

## [2.19.45] - 2026-12-15
### Corrigé
- **Notification Telegram d'attente de slot** : affichage explicite de `En attente de slot` lorsque le lot est en `queued` sans octet copié plutôt que `Téléchargement en cours`.

## [2.19.44] - 2026-12-15
### Amélioré
- **Ergonomie modale dossier DDL** : retour à la ligne propre des noms longs, compteur dynamique sur `Exclure sélectionnés`, raccourcis `< 1 Mo` et `En attente`, et mise en page mobile affinée.

## [2.19.43] - 2026-12-15
### Ajouté & Amélioré
- **Actions rapides par groupe & badge d'attente de slot** : boutons de reprise/pause directs sur les en-têtes de groupes et badge explicite `Attente slot` sur la file en attente.
- **Estimation du volume & helper d'audit** : affichage du volume total dans la confirmation de suppression, lecture des derniers logs d'audit (`get_recent_delete_audits`) et notification d'audit Telegram (`notify_delete_audit`).

## [2.19.42] - 2026-12-15
### Corrigé
- **Statut `En attente de slot` pour les dossiers DDL** : lorsqu'un lot saturait tous les slots actifs (`max_concurrent_downloads`), les lots suivants passent désormais en `queued` tant qu'aucun fichier n'a obtenu de slot au lieu de rester affichés en copie active à 0 Mo/s.

## [2.19.41] - 2026-12-15
### Amélioré
- **Bouton d'action intelligent `Pauser / Démarrer / Relancer`** : fusion des commandes d'état en un seul bouton adaptatif selon la sélection ou la file globale (actif → Pauser, en pause → Démarrer, en erreur → Relancer).

## [2.19.40] - 2026-12-15
### Amélioré
- **Affichage mobile soigné** : grille adaptative des boutons d'action, colonne de case à cocher compacte sans débordement et libellé de sélection raccourci sur petit écran.

## [2.19.39] - 2026-12-15
### Amélioré
- **Barre d'outils unifiée (suppression des doublons)** : fusion des boutons d'ajout (`Magnet / Torrent / DDL`), des contrôles contextuels `Démarrer` / `Pause` / `Stop` (agissant sur la sélection ou toute la file) et du bouton bascule `Tout replier` / `Tout déplier`.

## [2.19.38] - 2026-12-15
### Ajouté & Amélioré
- **Suppression typée par catégorie d'élément** : 4 modes pour les magnets/torrents (`local`, `local_and_magnets`, `omnisym`, `all`) et 3 modes pour les liens directs DDL (`local`, `omnisym`, `both`), avec filtrage automatique en cas de sélection mixte.
- **Validation & exécution isolée** : rejet HTTP `400` sur toute combinaison incompatible, exécution séparée par cible (`local`, `magnets`, `omnisym`) avec statut partiel (`207`) en cas d'échec ciblé.
- **Confirmation explicite & journal d'audit** : double validation dans la modale avant suppression et traçabilité complète dans `data/delete_audit.jsonl`.

## [2.19.37] — 2026-12-15

### Amélioré
- **Choix de suppression pour les liens terminés et la file d'attente** :
  - `Purger terminés` ([queue.js](app/static/js/queue.js)) ouvre désormais la fenêtre de choix de suppression (`#del-modal`) au lieu de supprimer sans demander.
  - Ajout de `keepInQueue` dans `POST /api/v2/torrents/delete` ([qbittorrent.py](app/routers/qbittorrent.py)) pour permettre de supprimer **uniquement les fichiers locaux** (en conservant le lien dans OmniSym), **uniquement d'OmniSym**, ou **les deux** ([index.html](app/templates/index.html)).

## [2.19.36] — 2026-12-15

### Corrigé
- **Ignorer les fichiers bloqués à 0 Mo/s et passer au suivant** :
  - Timeout de lecture HTTP réduit à `25s` et détection automatique de débit nul/bloqué (`< 4 Ko/s` sur 30s) dans `download_http_file_chunked` ([storage.py](app/storage.py)).
  - En cas de timeout ou blocage à 0, `_folder_worker` ([worker.py](app/worker.py)) ignore immédiatement le fichier (`skipped`) et passe au suivant sans attendre de nouvelles tentatives.
- **Notifications Telegram en direct pour les dossiers** ([worker.py](app/worker.py)) : `_refresh_folder_progress` appelle désormais `tg_tracker.update_progress(...)` pour mettre à jour la barre de progression et le débit sur Telegram.

## [2.19.35] — 2026-12-15

### Corrigé
- **Affichage du débit sur les petits fichiers en dossier** ([worker.py](app/worker.py)) : calcul d'une vitesse glissante sur 4 secondes (`recent_bytes`) combinée au débit instantané des fichiers en cours afin que le débit reste visible même lorsque les fichiers se terminent en moins de 0,5 s.

## [2.19.34] — 2026-12-15

### Corrigé & Optimisé
- **Reprise instantanée des dossiers (fini le re-scan AllDebrid lent)** :
  - Lors de la reprise d'un dossier (`worker.py`), les fichiers déjà marqués `done` ou `excluded` dans `folder_files` sont immédiatement ignorés (avec vérification locale instantanée via `rel_path` sur disque sans aucun appel HTTP `alldebrid_unlock_link`).
  - Sauvegarde périodique de l'état tous les 20 fichiers terminés pour conserver la progression même en cas d'arrêt brutal.
- **Limite de vitesse globale unique et partagée** :
  - Suppression du sélecteur en double dans la barre de la file d'attente au profit d'un champ unique avec `<datalist>` et bouton `∞` ([index.html](app/templates/index.html), [queue.js](app/static/js/queue.js)).
  - Partage réel de `download_speed_limit` entre les flux actifs simultanés via `_throttled_stream_slot` dans [storage.py](app/storage.py) (au lieu d'appliquer la limite par fichier).

## [2.19.33] — 2026-12-15

### Ajouté
- **Contrôles rapides Démarrer / Pause / Stop & limite de vitesse en direct (`++`)** :
  - Ajout de `POST /api/v2/torrents/stop` ([qbittorrent.py](app/routers/qbittorrent.py)), `POST /api/queue/global-control` (`resume_all`, `pause_all`, `stop_all`) et `POST /api/queue/speed-limit` ([web.py](app/routers/web.py)).
  - Limitation de vitesse dynamique en temps réel dans `copy_chunked_with_limit` et `download_http_file_chunked` ([storage.py](app/storage.py)) : toute modification de la limite s'applique immédiatement aux transferts déjà en cours.
  - Boutons **`▶️ Démarrer`**, **`⏸️ Pause`**, **`⏹️ Stop`** (sélection et global `Tout démarrer / pauser / stopper`) + contrôle **`⚡ ➖ [Mo/s] ➕`** et préréglages rapides directement dans la barre de la file d'attente ([index.html](app/templates/index.html), [queue.js](app/static/js/queue.js), [i18n.js](app/static/js/i18n.js)).

## [2.19.32] — 2026-12-15

### Amélioré
- **Pause / Reprise immédiate des dossiers et téléchargements DDL** :
  - Interruption propre immédiate des transferts/dossiers en cours lorsque `state == "pausedDL"` ([worker.py](app/worker.py)), remise en `pending` des fichiers interrompus et reprise directe sans ré-initialiser depuis `0` via `/api/v2/torrents/resume` ([qbittorrent.py](app/routers/qbittorrent.py)).
  - Ajout d'un bouton **`⏸️ Pause` / `▶️ Reprendre`** directement dans l'en-tête de la modale `#folder-files-modal` ([index.html](app/templates/index.html), [queue.js](app/static/js/queue.js)).

## [2.19.31] — 2026-12-15

### Ajouté
- **Filtre par statut dans la modale des fichiers de dossier** :
  - Ajout du paramètre `status_filter` (`all`, `skipped`/`failed`, `downloading`, `done`, `pending`, `excluded`) sur `GET /api/queue/{hash}/files` ([web.py](app/routers/web.py)) en conservant l'index original de chaque fichier.
  - Sélecteur de statut + pastilles de résumé cliquables (`⚠️ Ignorés / Échecs`, `⬇️ En cours`, `✅ Terminés`, `⏳ En attente`, `🚫 Exclus`) dans `#folder-files-modal` ([index.html](app/templates/index.html), [queue.js](app/static/js/queue.js)).

## [2.19.30] — 2026-12-15

### Amélioré
- **Attente & relance automatique sur limite de concurrence hébergeur (`Too many concurrent downloads`)** :
  - Dans `_run_ddl_download` ([worker.py](app/worker.py)), lorsqu'AllDebrid renvoie `Too many concurrent downloads for this host` (ou HTTP 429), le worker patiente automatiquement (`5s`, jusqu'à 6 tentatives) afin de laisser les autres téléchargements simultanés se terminer sans ignorer de fichier valide.
  - Prise en compte globale de `max_concurrent_downloads` entre les liens unitaires (torrents, DDL) et les fichiers actifs à l'intérieur des dossiers (`_total_active_slots`) pour ne jamais dépasser la limite configurée.

## [2.19.29] — 2026-12-15

### Ajouté
- **Téléchargement parallèle configurable par dossier (`folder_concurrent_files`)** :
  - Ajout d'un pool de workers parallèles dans `_run_ddl_download` ([worker.py](app/worker.py)) permettant de télécharger plusieurs fichiers d'un dossier simultanément (`1`, `3`, `5` ou `8` en parallèle, `3` par défaut) avec cumul des débits et progression globale.
  - Sélecteur **`1 / 3 / 5 / 8 fichiers //`** directement dans la modale `#folder-files-modal` ([index.html](app/templates/index.html), [queue.js](app/static/js/queue.js), [web.py](app/routers/web.py)).

## [2.19.28] — 2026-12-15

### Ajouté
- **Exclusion de fichiers / extensions depuis la liste des fichiers d'un dossier** :
  - Ajout de `POST /api/queue/{hash}/files/exclude` ([web.py](app/routers/web.py)) permettant d'exclure (ou restaurer) des fichiers individuels par index ou en masse par extension (ex. `txt, nfo, url`), et saut automatique des fichiers exclus dans le worker ([worker.py](app/worker.py)).
  - Ajout dans la modale `#folder-files-modal` ([index.html](app/templates/index.html), [queue.js](app/static/js/queue.js)) d'un champ **`🧹 Exclure extensions`**, de cases à cocher avec **`🗑️ Exclure sélectionnés`** et d'un bouton **`🗑️` / `↩️`** par ligne.

## [2.19.27] — 2026-12-15

### Ajouté
- **Tolérance aux erreurs unitaires, liste des fichiers par bloc & bouton Reset 0** :
  - **Dossiers DDL résilients** ([worker.py](app/worker.py)) : lors du téléchargement d'un dossier multi-fichiers via AllDebrid, chaque fichier en échec (`ReadTimeout`, etc.) est retenté une fois puis ignoré individuellement (arrêt uniquement après 15 erreurs consécutives) afin qu'un seul fichier promo/mort ne bloque pas tout le dossier.
  - **Liste des fichiers paginée par bloc** ([web.py](app/routers/web.py), [queue.js](app/static/js/queue.js), [index.html](app/templates/index.html)) : ajout de `GET /api/queue/{hash}/files` et d'un bouton **`📁 done/total`** ouvrant une modale paginée par blocs (`25 / 50 / 100` fichiers par bloc) avec résumé et statut en direct (`Terminé`, `En cours`, `En attente`, `Ignoré`).
  - **Bouton `♻️ Reset 0`** ([qbittorrent.py](app/routers/qbittorrent.py), [storage.py](app/storage.py), [queue.js](app/static/js/queue.js)) : supprime récursivement le sous-dossier/fichiers locaux (`clean_local=true`) et redémarre le débridage + téléchargement depuis zéro (disponible par ligne et en sélection groupée).

## [2.19.26] — 2026-12-15

### Ajouté
- **Conversion des dossiers/redirecteurs via AllDebrid (`/link/redirector` -> `/link/unlock`)** :
  - Ajout de `expand_redirector` ([providers/alldebrid.py](app/providers/alldebrid.py), [alldebrid.py](app/alldebrid.py)) utilisant `POST /v4/link/redirector` pour convertir les dossiers (`mega.nz/folder/...`, Google Drive, 1fichier, etc.) en liens individuels débridés via AllDebrid (sans quota IP Mega et y compris sur les liens bloqués en accès direct).
  - Téléchargement séquentiel fichier par fichier dans `_run_ddl_download` ([worker.py](app/worker.py)) avec débridage à la volée, reprise automatique des fichiers déjà complets et conservation du fallback natif Mega.nz uniquement si AllDebrid échoue.

## [2.19.25] — 2026-12-15

### Corrigé
- **Reprise DDL & optimisation batch Mega.nz** :
  - Reprise automatique dans le worker des éléments DDL restés en état `copying` orphelin (après interruption ou redémarrage) et incrémentation de `restart_nonce` lors d'un ré-ajout dans `/api/ddl/upload`.
  - Résolution groupée (par lots de 20 fichiers) des URLs de téléchargement dans [mega.py](app/mega.py) afin d'accélérer fortement les dossiers Mega contenant des centaines ou milliers de fichiers.

## [2.19.24] — 2026-12-15

### Ajouté
- **Copie des liens ajoutés depuis la file d'attente (Torrents & DDL)** :
  - Exposition de `source_link` (lien `original_url` pour les DDL/Mega ou `magnet_uri` pour les torrents) dans `/api/ui/queue`.
  - Ajout d'un bouton **`📋`** sur chaque ligne (tableaux Torrents et DDL) et d'un bouton groupé **`📋 Copier liens`** dans la barre d'outils (copie multi-lignes avec fallback compatible HTTP local sans HTTPS).

## [2.19.23] — 2026-12-15

### Ajouté
- **Support natif des liens et dossiers Mega.nz (`mega.nz/file/...` et `mega.nz/folder/...`)** :
  - Ajout du module [mega.py](app/mega.py) permettant de résoudre et déchiffrer nativement les fichiers et dossiers complets Mega.nz (formats modernes et `#!` / `#F!`) via l'API Mega et `openssl` (AES-128-ECB/CBC/CTR en streaming, avec limite de vitesse et protection CPU).
  - Résolution native directe des dossiers Mega (`mega.nz/folder/...`) non pris en charge par AllDebrid, et fallback automatique vers le téléchargement natif Mega lorsqu'AllDebrid retourne une erreur (`This host or link is not supported` ou `Host under maintenance`).
  - Masquage de la clé de déchiffrement dans le nom initial affiché avant résolution dans `/api/ddl/upload`.

## [2.19.22] — 2026-12-06

### Ajouté
- **Changement du mode de transfert (Symlink / DL réel) et du service sur les éléments déjà en file d'attente** :
  - Ajout de l'endpoint `POST /api/v2/torrents/change-mode` permettant de modifier à la volée le type de transfert (`symlink`, `download` ou `auto`) ainsi que la catégorie/service (avec recalcul automatique du `save_path`), tout en nettoyant proprement les anciens fichiers/symlinks locaux (`remove_local_artifacts` + fichiers `.part`) et en réinitialisant/redémarrant le téléchargement (`_reset_torrent_for_restart`).
  - Ajout d'un contrôle d'annulation propre (`TransferAbortedError` + `restart_nonce`) dans le worker afin d'interrompre immédiatement un transfert ou un téléchargement DDL en cours lors d'un changement de mode sans risque de double écriture ni faux statut terminé.
  - Interface File d'attente : les pastilles **`Symlink ⇄` / `DL réel ⇄` / `DDL ⇄`**, un bouton d'action dédié **`⇄`** sur chaque ligne (Torrents et DDL) et le bouton groupé **`⇄ Changer type`** dans la barre d'outils ouvrent une boîte modale de modification avec réinitialisation et redémarrage en un clic.

## [2.19.21] — 2026-12-06

### Amélioré
- **Onglet Recherche : Pagination (10/page), masquage DDL en mode Torrent & gestion des sources personnelles** :
  - Ajout de la pagination des résultats dans le Finder (**10 résultats par page** par défaut avec sélecteur `10 / 25 / 50 / Tous`) et augmentation de la collecte sur les sources torrent personnelles jusqu'à 40 fiches par recherche.
  - Masquage automatique de la barre des paramètres DDL (`site:` / RSS) lorsque le mode **Magnets & Torrents** est sélectionné.
  - Affichage en clair et gestion multi-lignes des sources torrent personnelles (ajout, modification et suppression depuis *Paramètres > 4. Finder* et directement via les pastilles de l'onglet *Recherche*, stockées uniquement dans votre `finder_config.json` local).

## [2.19.20] — 2026-12-06

### Ajouté
- **Sources Torrent privées configurables (`torrent_sources`) dans le Finder** :
  - Ajout d'un champ masqué (avec bouton afficher/masquer `👁️`) dans *Paramètres > 4. Finder* (et variable `OMNISYM_TORRENT_SOURCES`) permettant de renseigner des modèles d'URL privés avec `{query}` (stockés uniquement localement dans `finder_config.json`, jamais envoyés aux moteurs publics).
  - Case à cocher discrète **`🔒 Sources privées`** dans l'onglet *Recherche* (affichée uniquement lorsqu'une source privée est configurée) et extraction automatique des liens `magnet:` / `.torrent` en mode **Torrents** ou **Tout** via `fetch_custom_torrent_source_pages()`.

## [2.19.19] — 2026-12-06

### Corrigé
- **Relance (`retry`) et reprise (`resume`) des torrents en erreur / en pause** :
  - Réinitialisation de `last_progress_ts`, `last_downloaded_bytes`, `metadata_since`, `deleted_on_ad` et des flags `is_debrided`/`debrid_cached` lors d'un `retry` ([`qb_torrents_retry()`](app/routers/qbittorrent.py)) ou `resume` ([`qb_torrents_resume()`](app/routers/qbittorrent.py)).
  - Corrige l'échec immédiat `Timeout téléchargement (15 min) : torrent bloqué sans progression/seeder sur Debrid` (et `Timeout métadonnées`) juste après avoir cliqué sur **Relancer**.

## [2.19.18] — 2026-12-02

### Ajouté
- **Notifications Telegram interactives pour les liens morts** :
  - Ajout systématique d'un lien **`[IMDb]`** sur chaque média signalé dans l'alerte de liens morts (lien direct `/title/tt.../` si l'ID IMDb est connu, ou recherche directe `/find/?q=...` sur le titre nettoyé sinon).
  - Ajout d'un lien direct vers l'onglet **Médiathèque & Liens** d'OmniSym (`/?tab=scanner`), avec détection automatique de l'URL locale ou configuration manuelle via **`omnisym_public_url`** (*Paramètres > 9. Notifications Telegram*) et ouverture directe de l'onglet via le paramètre `?tab=`.
  - Ajout de boutons d'action directe dans Telegram (**`🗑️ Purger`** / **`🔍 Rechercher (*arr)`** + **`📁 Médiathèque OmniSym`**) traités en temps réel via `callback_query` dans [`run_telegram_listener()`](app/notifications.py) avec mise à jour du message et option de suppression `*arr` après purge.

## [2.19.17] — 2026-12-01

### Ajouté
- **Multi-sources (`site:`), flux RSS publics et extraction automatique via moteur de rendu HTML dans le Finder** :
  - Prise en charge de plusieurs domaines séparés par des virgules dans `site_filter` (ex. `rapidgator.net, 1fichier.com`) avec pastilles rapides cliquables (onglet **Recherche** et **Paramètres > 4. Finder**) et sauvegarde par défaut.
  - Ajout du paramètre **Flux RSS sources (`rss_feeds`)** (actif en modes Liens DDL et Tout) : interroge les flux XML publics (page 1 jusqu'à `?paged=3`), filtre localement les `<item>` selon les mots-clés du `<title>` et extrait les miniatures (`<content:encoded>` / `media:thumbnail`) ainsi que les liens directs.
  - **Repli automatique vers le service local de rendu HTML (`trawl_url`)** : bascule automatiquement vers l'API locale de rendu (`http://127.0.0.1:8191/v1` par défaut, configurable via `TRAWL_URL` / `finder_config.json`, limité à 2 requêtes simultanées) en cas d'accès protégé HTTP 403/503 ou pour résoudre les articles issus d'un flux RSS.
  - **Ciblage prioritaire du bloc `#download` et filtrage hébergeurs** : analyse en priorité le conteneur `<div id="download">`, ajoute `filejoker.net` à `DIRECT_HOSTER_DOMAINS`, normalise les liens courts `rg.to` et ignore les liens lecteur `/preview/` de `k2s.cc` / `keep2share.cc`.
  - **Repli « Page source »** : conserve dans la liste principale les articles RSS ou pages protégées sans lien direct extractible avec un badge `🌐 Page source` ou `📡 RSS`, la miniature et un bouton **« Ouvrir la page ↗ »**.

## [2.19.16] — 2026-12-01

### Amélioré
- **Surveillance disque étendue aux dossiers de Médiathèque et Services `*arr`** :
  - [`get_disk_usage_info()`](app/storage.py) inspecte désormais aussi les disques utilisés par `media_scan_paths` et les sous-chemins absolus configurés dans *Services* (dédupliqués par système de fichiers `st_dev`).
  - Exclusion automatique des montages cloud `rclone` (`fuse.rclone` / `rclone_mount_dir`) via `_is_rclone_mount()` pour éviter de fausser les mesures et alertes.

## [2.19.15] — 2026-12-01

### Ajouté
- **Surveillance de l'espace disque libre & alerte de seuil réglable** :
  - Affichage en direct de l'espace libre, utilisé, total et du pourcentage d'occupation de vos volumes de stockage (dossier DL, DDL, données `/data`) dans *Paramètres > 10. Performances & Système* via `GET /api/system/disk` et `get_disk_usage_info()`.
  - Nouveau seuil d'alerte réglable en Go (`disk_free_threshold_gb` / `DISK_FREE_THRESHOLD_GB`, défaut : `20` Go, `0` = désactivé) avec aperçu instantané à la saisie.
  - Bannière d'alerte visible en haut de l'application et encart d'alerte dans *Système* dès qu'un volume descend sous le seuil configuré.
  - Moniteur périodique en arrière-plan (`run_periodic_disk_monitor`) avec option de notification Telegram dédiée (`telegram_notify_disk_space`) dans *Paramètres > 9. Notifications Telegram*.

## [2.19.14] — 2026-12-01

### Modifié
- **Remplacement de la vérification de liens morts par un scan rapide périodique** :
  - Suppression du bouton manuel « Liens morts uniquement (0.5s) » (`POST /api/scanner/quick_check`), de `check_dead_links_fast()` et de l'ancien vérificateur périodique des liens morts (`dead_links_check_interval`).
  - Ajout d'un scan incrémental rapide automatique en arrière-plan (`run_periodic_quick_scanner`, toutes les **60 minutes** par défaut via `AUTO_SCAN_INTERVAL`), avec prise en charge de la relance automatique `*arr` (`auto_research_dead_links`) lors des scans.
  - Nouveau champ réglable en minutes (défaut `60`, `0` = désactivé) déplacé dans *Paramètres > 6. Automatisation & Nettoyage*.
- **Vérification des mises à jour à l'ouverture** :
  - Chaque ouverture de l'application force désormais une vérification en direct sur GitHub (`force=true`) lorsque la vérification automatique est activée, sans attendre l'expiration du cache d'1 heure.

## [2.19.13] — 2026-12-01

### Amélioré
- **Logo de mise à jour disponible dans l'en-tête** :
  - Ajout d'un logo SVG dédié (icône de mise à jour circulaire + point lumineux vert) à côté d'OmniSym et du badge de version lorsque qu'une nouvelle version est détectée, avec adaptation au thème clair/sombre et au menu latéral.

## [2.19.12] — 2026-12-01

### Ajouté
- **Désactivation de la vérification automatique des mises à jour** :
  - Ajout d'une case à cocher *« Vérifier automatiquement les mises à jour d'OmniSym (popup de notification) »* dans *Paramètres > Système > À propos & Version* (variable d'environnement `CHECK_UPDATES_ENABLED`, activée par défaut).
  - Lorsque l'option est désactivée, aucune requête automatique vers GitHub ni popup automatique n'est déclenchée au démarrage ou en tâche périodique (le bouton manuel *« Vérifier les mises à jour »* reste utilisable à la demande).

## [2.19.11] — 2026-12-01

### Ajouté
- **Notification (Popup) & Mise à jour intégrée depuis OmniSym (`app/updater.py`)** :
  - Vérification automatique sur GitHub (avec cache 1h et bouton manuel *« Vérifier les mises à jour »* dans *Paramètres > Système > À propos & Version*) + pastille verte cliquable dans l'en-tête dès qu'une nouvelle version est disponible.
  - Popup modale dédiée affichant la version actuelle vs disponible, l'environnement détecté et les nouveautés extraites du `CHANGELOG`, avec options *"Ignorer cette version"* et *"Plus tard"*.
  - **Mise à jour en 1 clic (« Mettre à jour et redémarrer »)** compatible partout :
    - **Bare-Metal (Linux `systemd` / `start.sh`, Windows, macOS)** : mise à jour via `git pull --ff-only` (ou téléchargement de l'archive GitHub `main.zip` en Python pur si installé sans `.git`), mise à jour des dépendances `requirements.txt`, puis redémarrage automatique et rechargement de l'interface.
    - **Docker** : prise en charge de la mise à jour en 1 clic + redémarrage automatique lorsque le montage est en écriture, et détection intelligente des conteneurs montés en lecture seule (`:ro`) avec commande prête à copier (`git pull && docker compose restart`).
- **Documentation & Docker Compose** :
  - Retrait de `:ro` dans [docker-compose.yml](docker-compose.yml) (et dans les guides [README.fr.md](README.fr.md) / [README.md](README.md)) et ajout de la section dédiée à la mise à jour pour Docker et Bare-Metal.

## [2.19.10] — 2026-12-01

### Ajouté
- **Sélection par cases à cocher des liens morts (Médiathèque & Liens)** :
  - Ajout d'une colonne de cases à cocher dans le tableau des liens morts locaux (`#dead-links-table`) avec case maître en en-tête (`#dead-chk-all`) et bouton `☑ Tout cocher` / `☐ Tout décocher` (`#btn-select-all-dead`).
  - Ajout des actions ciblées sur les éléments sélectionnés : **Purger la sélection (N)** (avec option de suppression associée dans Radarr / Sonarr / Whisparr et purge des magnets orphelins) et **Relancer sélection dans *arr & Purger (N)**.
  - Support complet du ciblage par chemins (`paths`) sur l'endpoint `POST /api/scanner/research_all_dead` et protection de `clean_dead_symlinks` contre les listes vides.
  - Surlignage visuel des lignes sélectionnées et conservation de la sélection lors des rafraîchissements, avec traductions complètes FR/EN.

### Amélioré
- **Menu de navigation mobile en liste verticale** :
  - Simplification et modernisation de la barre de navigation sur smartphone (`<= 820px`) : au clic sur `☰ Menu`, les onglets se déploient proprement en liste verticale directement sous la barre supérieure, sans panneau latéral défilant ni bouton de disposition mobile superflu (la disposition *En haut* / *Sur le côté* reste dédiée aux grands écrans).

## [2.19.9] — 2026-11-30

### Ajouté
- **Disposition du menu de navigation au choix (En haut ou Sur le côté)** :
  - Ajout d'une option dans *Paramètres > Styles & Affichage* permettant de choisir l'emplacement du menu principal : **Menu en haut** (barre supérieure classique) ou **Menu sur le côté** (barre latérale / sidebar).
  - Ajout d'un bouton de bascule rapide (`🗂️`) directement accessible dans les outils de l'en-tête pour alterner instantanément entre la barre supérieure et la barre latérale sans recharger la page.
  - En mode barre latérale sur grand écran (desktop), la navigation se présente sous forme de menu vertical fixe/sticky ergonomique avec état actif renforcé, logo et statut en haut, et utilitaires (thème, langue, disposition) épinglés en bas.
  - Persistance automatique de la préférence dans `config.json` et synchronisation instantanée via le stockage local (`localStorage`).

### Amélioré
- **Expérience mobile épurée avec bouton d'ouverture du menu (Hamburger ☰)** :
  - Sur smartphone et écrans étroits (<= 820px), l'en-tête ne sature plus l'espace : le menu est replié par défaut au profit d'une barre compacte contenant le logo, l'état de l'API, le bouton de thème et un bouton menu hamburger dédié (`☰ Menu`).
  - L'activation du bouton menu ouvre un panneau de navigation fluide avec voile d'arrière-plan sombre :
    - En mode *Menu sur le côté* : tiroir latéral coulissant (side drawer) depuis la gauche.
    - En mode *Menu en haut* : menu déroulant fluide déployé depuis le haut.
  - Fermeture automatique du menu mobile dès la sélection d'un onglet, par toucher sur le voile d'arrière-plan, ou par appui sur la touche Échap / bouton de fermeture `✕`.

## [2.19.8] — 2026-11-30

### Corrigé
- **Redirection fiche Whisparr dans l'onglet Wanted** :
  - Correction de l'URL cible lors de l'ouverture de la fiche d'un média dans Whisparr (`arr_web_url`) : redirection désormais vers `/site/*` au lieu de `/series/*`.

## [2.19.7] — 2026-11-30

### Amélioré
- **Affichage dynamique des services *arr dans l'option d'automatisation des liens morts** :
  - Le libellé de l'option d'automatisation dans *Paramètres > Automatisation* affiche désormais dynamiquement entre parenthèses la liste exacte de vos services configurés (ex: `(Radarr, Sonarr, Whisparr)` ou `(Radarr 4K, Sonarr Anime)`).
  - Synchronisation en temps réel : toute modification, ajout ou suppression d'une instance *arr dans l'onglet Services met à jour instantanément le libellé sans rechargement de page.
  - Prise en charge multilingue complète (français et anglais).

## [2.19.6] — 2026-11-30

### Ajouté
- **Surveillance automatique, discrète et ultra-rapide des liens morts de la médiathèque** :
  - **Tâche de fond périodique légère (0% CPU)** : Vérification discrète en arrière-plan sans ralentir le serveur ni surcharger Plex/Jellyfin. Seuls les dossiers modifiés sont ré-analysés grâce au cache d'horodatage `mtime`.
  - **Aucune requête réseau inutile** : Le contrôle compare les liens symboliques locaux avec le point de montage `rclone` en mémoire (&lt; 0.5s). Les API Radarr/Sonarr et AllDebrid ne sont interrogées que si un lien mort réel est détecté.
  - **Bouton d'action rapide dans l'interface** : Ajout du bouton `⚡ Liens morts uniquement (0.5s)` dans l'onglet Médiathèque pour un contrôle instantané sans déclencher un scan complet de métadonnées.
  - **Fréquence configurable dans les Paramètres** : Nouveau réglage dans *Paramètres > Médiathèque & Liens* permettant de choisir l'intervalle de surveillance (Désactivé, Toutes les heures, 2h, 6h — recommandé, 12h, ou 24h).
    - **Option d'automatisation complète de relance (*arr)** : Ajout d'une option dans *Paramètres > Automatisation* pour relancer automatiquement la recherche dans Radarr, Sonarr ou Whisparr et purger le lien mort dès sa détection sans intervention manuelle.
  - **Alertes ciblées** : Notification Telegram immédiate en cas de nouveau lien mort détecté.

## [2.19.5] — 2026-11-30

### Modifié & Amélioré
- **Réorganisation des sous-menus de Paramètres & Nouvelle page dédiée Recherche & Finder** :
  - **Sous-menu dédié "🔍 Recherche & Finder"** : Création d'une sous-page indépendante (`#setpage-finder` / `#snav-finder`) regroupant l'ensemble de la configuration du moteur de recherche unifié (mode de recherche par défaut, sélection des moteurs de recherche simultanés, domaine hébergeur `site:`, filtres SafeSearch et régionaux, quotas de résultats et timeout).
  - **Relocalisation logique de l'onglet Wanted** : Déplacement de l'option d'instance par défaut Wanted (`wanted_default_instance`) depuis la page d'apparence vers la sous-page **Services (*arr)** où elle trouve naturellement sa place.
  - **Clarification de la page Styles & Affichage** : Recentrage exclusif sur l'esthétique visuelle (Thème sombre/clair, sélection de la langue, masquage de confidentialité du dernier téléchargement et gestion de la visibilité des onglets de navigation).
  - **Synchronisation dynamique bidirectionnelle** : Le mode de recherche par défaut est synchronisé en temps réel entre la barre de recherche du Finder, le menu des Paramètres, le stockage local (`localStorage`) et la configuration serveur.
  - **Numérotation et navigation harmonisées** : Les 10 sous-sections de paramètres sont désormais ordonnées et numérotées de 1 à 10 de manière homogène en français et en anglais.

## [2.19.4] — 2026-11-30

### Ajouté
- **Mémorisation du mode de recherche par défaut dans le Finder (Recherche)** :
  - **Mémorisation automatique et instantanée** : Tout changement de mode dans la barre de recherche (🧲 Magnets & Torrents, 🔗 Liens DDL ou ⚡ Tout) est automatiquement mémorisé dans le navigateur (`localStorage`) et sauvegardé sur le serveur (`/api/finder/config`).
  - **Configuration dans les Paramètres** : Ajout d'une option dédiée dans *Paramètres > Style et Affichage > Gestion des onglets* permettant de définir le mode de recherche actif par défaut.
  - **Recherche DDL contextuelle non intrusive** : Le clic sur "Chercher DDL" depuis l'onglet Wanted bascule temporairement sur les hébergeurs sans écraser votre préférence de recherche par défaut permanente.

## [2.19.3] — 2026-11-30

### Corrigé
- **Comptage total et pagination des médias Wanted (*arr)** :
  - Correction du calcul du nombre total de médias manquants dans l'API `/api/wanted/items` : prise en compte du champ `totalRecords` réel retourné par chaque service (Whisparr, Radarr, Sonarr...) au lieu de la taille de la page courante (`pageSize`).
  - Whisparr affiche désormais fidèlement ses 264 épisodes/scènes manquants (au lieu d'être tronqué à 30).
  - Navigation par pagination (Page 1, 2, 3...) désormais fonctionnelle de bout en bout sur l'ensemble des pages.

## [2.19.2] — 2026-11-30

### Corrigé
- **Résolution critique de l'onglet Wanted (*arr)** :
  - Élimination d'un conflit de portée de variable globale (`SyntaxError: Identifier 'esc' has already been declared`) qui bloquait l'exécution du script `wanted.js` côté navigateur dès son chargement.
  - Nettoyage des gestionnaires d'événements et ajout de logs de débogage clairs dans la console du navigateur.
  - Bumping du cache statique des scripts à `v=2.19.5` pour forcer le rafraîchissement immédiat de `wanted.js` chez tous les utilisateurs.

## [2.19.1] — 2026-11-30

### Corrigé
- **Onglet Wanted** : Résolution d'une erreur de syntaxe dans `wanted.js` qui bloquait le chargement de l'onglet Wanted et rendait inactifs les boutons de rafraîchissement et de synchronisation des instances *arr.

### Ajouté
- **File d'attente (Index) — Organisation et tri avancé par état** :
  - **Séparation distincte des états** : Distinction nette entre la copie locale active (`📥 Copie locale`), l'attente d'un slot disponible (`⏳ En attente`), le débridage cloud (`☁️ Débridage cloud`), les échecs et les transferts terminés.
  - **Filtres dédiés** : Ajout des filtres `Copie locale` et `En attente` dans le menu déroulant de la file avec compteurs dynamiques en temps réel.
  - **Regroupement et tri par statut optimisés** : Organisation fluide des sections par statut (Copie locale → En attente → Débridage cloud → En échec → En pause → Terminés).
  - **Tri explicite par statut** : Options de tri ascendant (`⚡ Statut (Copie → Attente → Cloud)`) et descendant dans les contrôles de la file.
  - **Rafraîchissement des caches statiques** : Bumping des versions des scripts statiques (`v2.19.4`) pour une mise à jour immédiate côté client.

## [2.19.0] — 2026-11-30

### Ajouté
- **Nouvel onglet unifié "Wanted *arr" (`🎯 Wanted *arr`) avec recherche directe & DDL** :
  - **Vue centralisée multi-instances** : Affiche les médias manquants (`Missing`) ou de profil qualité non atteint (`Cutoff Unmet`) depuis toutes vos instances configurées (Radarr, Sonarr, Whisparr, Lidarr, Readarr).
  - **Déclenchement direct de recherche dans les services *arr** : Bouton 🔍 **"Chercher *arr"** sur chaque fiche de média pour lancer immédiatement l'ordre de recherche automatique dans l'instance cible (`MoviesSearch`, `EpisodeSearch`, etc.) avec retour visuel immédiat (spinner puis validation).
  - **Recherche par lot (Batch Search)** : Case à cocher par élément ou sélection groupée ("Tout cocher") pour lancer la recherche simultanée sur plusieurs médias en un clic.
  - **Recherche DDL intégrée en 1 clic** : Bouton 🌐 **"Chercher DDL"** sur chaque média manquant basculant instantanément dans l'onglet Recherche / Finder avec le nom et la saison/épisode préremplis, activant le mode DDL et lançant immédiatement la recherche sur les hébergeurs (1fichier, Rapidgator, etc.) débridables via AllDebrid.
  - **Proxy d'affiches intégré (`/api/wanted/poster`)** : Résolution automatique des jaquettes distantes (TMDb, TheTVDB, ThePornDB) avec relais local sécurisé pour garantir l'affichage sans faille des affiches même sur réseau distant ou Docker interne.
  - **Filtres et pagination réactive** : Filtrage instantané par instance (*Toutes* ou spécifique), par statut (*Manquants* / *Qualité non atteinte*), champ de recherche textuelle à la volée et pagination fluide.
  - **Sélection du service par défaut & mémorisation** : Menu déroulant dans *Paramètres > Style et Affichage* permettant de définir le service affiché par défaut à l'ouverture de l'onglet Wanted (*Toutes les instances*, *Radarr*, *Sonarr*, *Whisparr*...), complété par une mémorisation automatique du dernier service consulté dans le navigateur.
  - **Rafraîchissement & Resynchronisation forcée des *arr** : Bouton 🔄 **"Rafraîchir"** pour recharger instantanément les données avec indicateur animé, et bouton ⚡ **"Resynchroniser *arr"** déclenchant l'ordre `RefreshMonitoredDownloads` sur vos services afin qu'ils réévaluent immédiatement l'état de leurs téléchargements et médias manquants.
  - **Contrôle d'affichage dans les Paramètres** : Possibilité d'activer ou masquer l'onglet Wanted dans *Paramètres > Interface & Apparence*.

## [2.18.1] — 2026-11-30

### Ajouté
- **Affichage de la version de l'application et lien direct GitHub** :
  - Ajout d'un badge cliquable affichant la version (`v2.18.1`) directement dans l'en-tête de l'application, renvoyant vers le dépôt officiel `https://github.com/billouetaudrey/omnisym`.
  - Intégration d'un pied de page (*footer*) sur l'ensemble de l'interface avec rappel de version et lien GitHub.
  - Ajout d'un bloc récapitulatif "À propos & Version" dans la page *Performances & Système* des paramètres.
  - Synchronisation dynamique du numéro de version (`?v=2.18.1`) sur les ressources statiques (CSS, JS) pour forcer le rafraîchissement propre du cache navigateur.

## [2.18.0] — 2026-11-29

### Ajouté
- **Gestion des timeouts et échec automatique des magnets / torrents bloqués (stalled)** :
  - **Protection des titres de release** : Empêche le remplacement d'un nom lisible par un hash hexadécimal brut lorsqu'un fournisseur Debrid est en attente de métadonnées.
  - **Timeout métadonnées magnet (`magnet_timeout`)** : Détecte les liens magnet bloqués en attente de métadonnées (nom restant sous forme de hash sans seeder) et les passe en erreur après expiration (défaut : 300s = 5 min, paramétrable ou désactivable avec 0).
  - **Timeout téléchargement bloqué (`stalled_timeout`)** : Détecte les torrents sans progression ni seeder sur Debrid et les passe en erreur (défaut : 900s = 15 min, paramétrable ou désactivable avec 0).
  - **Option échec immédiat si non-caché (`fail_uncached`)** : Permet de déclarer immédiatement en erreur dans *arr les torrents absents du cache Debrid pour forcer la recherche automatique d'une alternative instantanément disponible (comportement inspiré de rdtclient).
  - **États qBittorrent réalistes pour *arr** : Rapprochement fidèle de l'émulation qBittorrent en renvoyant `metaDL` (en attente de métadonnées), `stalledDL` (bloqué sans seeder), `error` et le nombre réel de seeders (`num_seeds`) au lieu d'un faux statut `downloading` forcé à 1 seeder.
  - **Déclenchement automatique de la recherche alternative dans Radarr/Sonarr** : Grâce au statut `error`, le mécanisme *Failed Download Handling* des *arr s'active immédiatement, supprime le torrent mort, le place en liste noire (*blocklist*) et télécharge automatiquement une autre release fonctionnelle.
  - **Nettoyage automatique sur Debrid** : Suppression automatique du torrent en échec sur le compte Debrid pour éviter l'accumulation de téléchargements morts.
- **Enrichissement du Scanner de médiathèque & Liens directs IMDb / TheTVDB / TMDb** :
  - **Indexation intelligente des médias** : Mise en correspondance avancée des liens morts et des magnets cloud avec les instances Radarr, Sonarr et Whisparr via arborescence de dossiers et analyse du titre simplifié (+ année).
  - **Extraction multi-sources d'identifiants** : Récupération automatique des IDs IMDb (y compris détection directe par regex `tt\d+`), TheTVDB et TMDb.
  - **Badges et liens directs cliquables dans l'interface Web** : Ajout de boutons d'accès direct vers IMDb, TheTVDB et TMDb sur les cartes de liens symboliques cassés et sur les groupes de magnets du cloud.
  - **Recherche alternative manuelle** : Bouton de recherche rapide pour les médias orphelins non associés à une instance *arr.
  - **Liens de métadonnées dans les notifications Telegram** : Liens directs `[IMDb]` et `[TVDb]` intégrés dans les alertes de liens orphelins détectés par le scanner.

## [2.17.0] — 2026-11-27

### Ajouté
- **Auto-détection CPU et optimisation intelligente des ressources système** :
  - Fonction `get_auto_cpu_threshold()` analysant le nombre de cœurs processeur (`os.cpu_count()`) pour appliquer automatiquement le seuil optimal (60% pour 1-2 cœurs, 70% pour 4 cœurs comme l'Intel N100, 75% pour 6-8 cœurs, 80% pour 12+ cœurs).
  - Mode `Auto` par défaut (`0`), s'adaptant à la machine sans configuration manuelle nécessaire.
  - Déplacement de tous les paramètres de protection système dans la page dédiée **9. Performances & Système** (`setpage-system`).
  - Menu déroulant ergonomique permettant soit le mode Auto avec indication en temps réel des cœurs et du seuil calculé, soit le choix d'un seuil forcé (50%, 60%, 65%, 70%, 75%, 80%, 90%).

## [2.16.0] — 2026-11-27

### Ajouté
- **Protection des ressources système pendant les téléchargements (CPU, RAM & I/O)** :
  - **Zéro ballonnement RAM** : Libération active et continue du cache mémoire Linux (*Page Cache*) via `os.posix_fadvise(..., POSIX_FADV_DONTNEED)` tous les 4 Mo écrits dans les fichiers temporaires et définitifs.
  - **Élimination des micro-gels disque (I/O)** : Pré-lecture séquentielle matérielle (`POSIX_FADV_SEQUENTIAL`) et lissage des écritures pour éviter les tempêtes de *dirty writeback* qui bloquent le système.
  - **Division par 4 de la charge CPU** : Passage de la taille des blocs de transfert de 256 Ko à 1 Mo, divisant par 4 le nombre d'appels système `read`/`write` à haut débit.
  - **Priorité d'ordonnancement réduite (`nice +10`)** : Les threads de copie et de téléchargement cèdent automatiquement la priorité CPU aux processus vitaux du serveur (Plex, Jellyfin, Docker, système).
  - **Régulateur adaptatif de charge CPU** : Mesure légère et continue de la charge CPU via `/proc/stat` (`CPULoadMonitor`) avec micro-pause progressive (5 à 25 ms) lorsque le CPU dépasse le seuil configuré.

## [2.15.0] — 2026-11-27

### Ajouté
- **Affichage complet du cycle de vie de la taille du téléchargement (*Avant, Pendant, Après*)** :
  - **Avant** (*En file, Résolution, Vérification rclone*) : Badge de taille totale prévisionnelle à côté du nom et sous la barre d'avancement (`📦 X.XX Go`).
  - **Pendant** (*Téléchargement actif, Copie locale*) : Affichage dynamique du volume transféré par rapport au volume total et du pourcentage en direct (`📥 X.XX Go / Y.YY Go (ZZ%)`).
  - **Après** (*Terminé, Pause*) : Confirmation de la taille finale enregistrée avec icône dédiée (`💾 X.XX Go`).
  - Prise en charge complète en rendu serveur (SSR) et dans la file dédiée aux téléchargements directs (DDL).
  - Localisation automatique des unités de taille (`o, Ko, Mo, Go, To` en français, `B, KB, MB, GB, TB` en anglais).
- **Notifications Telegram avec barre de progression en temps réel (`editMessageText`)** :
  - Suivi interactif des téléchargements en direct sur Telegram sans spam de notifications sonores.
  - Barre de progression ASCII dynamique : `[██████░░░░] 60%` accompagnée de la taille, du débit instantané, du temps écoulé et de l'estimation de temps restant (ETA).
  - Fréquence de mise à jour régulée (toutes les 4 à 5 secondes ou saut de 10 %) respectant les limites de débit de l'API Telegram.
  - Finalisation sur place : le message de progression est automatiquement édité à 100 % en `✅ Récupération Terminée` avec les statistiques finales.
  - Option configurable `telegram_notify_progress` dans la section Telegram des Paramètres.

## [2.14.0] — 2026-11-27

### Ajouté
- **Téléchargement dans un sous-dossier automatique ou personnalisé (`subfolder_mode`)** :
  - Possibilité de ranger automatiquement chaque torrent, magnet ou lien direct dans un sous-dossier portant le nom du téléchargement (`subfolder_mode: auto`) ou un nom personnalisé (`subfolder_mode: manual`).
  - Intégration complète dans la modale d'ajout manuel, la page dédiée DDL, les profils par défaut dans les Paramètres, ainsi que l'API qBittorrent WebAPI (`/api/v2/torrents/add`).

## [2.13.0] — 2026-11-26

### Ajouté
- **Améliorations de robustesse et internationalisation complète des erreurs API *arr** :
  - Traduction bilingue exhaustive FR / EN de l'ensemble des diagnostics de connexion et tests API Radarr, Sonarr, Whisparr, Lidarr et Readarr.
  - Détection précoce des codes d'erreur HTTP et des problèmes réseau avec conseils de résolution intégrés.

## [2.12.0] — 2026-11-25

### Ajouté
- **Test interactif des clés et connexions API *arr (`/api/settings/test-arr`)** :
  - Ajout d'un bouton de test `🧪 Tester les clés API` dans Paramètres > Services > Connexions *arr.
  - Vérification en direct de la connectivité et de la validité des clés pour toutes les instances configurées (Radarr, Sonarr, Whisparr, Lidarr, Readarr) avec détection du nom et de la version de chaque application.
  - Rapport visuel détaillé par instance (succès avec numéro de version, erreur de connexion ou clé API invalide).

## [2.11.0] — 2026-11-25

### Ajouté
- **Gestion dynamique des instances et services *arr (`arr_instances`)** :
  - Remplacement de la configuration statique (Radarr / Sonarr / Whisparr) par une liste entièrement dynamique d'instances *arr dans les Paramètres et l'assistant d'accueil (Onboarding).
  - Ajout (`+ Ajouter un service *arr`) et suppression (`✕`) dynamique de multiples instances, permettant de gérer plusieurs instances d'une même application (ex: Radarr 4K, Radarr 1080p, Sonarr Anime, Whisparr, Lidarr, Readarr).
  - Paramètres personnalisables par instance : Type d'application, Nom personnalisé, URL de l'instance et Clé API.
  - Le scanner de médiathèque analyse dynamiquement toutes les instances configurées, associe les symlinks brisés à leur instance spécifique et relance la recherche sur l'instance correspondante.
  - Conservation d'une totale rétrocompatibilité avec les anciennes variables (`radarr_url`, `radarr_api_key`, `sonarr_url`, etc.).

## [2.10.0] — 2026-11-25

### Ajouté
- **Exclusion et filtrage configurable des extensions de fichiers (`ignored_exts`)** :
  - Ajout du paramètre `ignored_exts` (par défaut : `.nfo,.jpg,.jpeg,.png,.txt,.exe,.html,.url,.lnk,.website`) permettant d'ignorer automatiquement certains types de fichiers lors de la copie ou de la création de liens symboliques (symlinks).
  - Les fichiers exclus sont filtrés dès l'exploration du point de montage rclone, lors de la détection unitaire et avant matérialisation, garantissant l'absence de fichiers indésirables (nfo, images, raccourcis, exécutables) dans les dossiers de destination.
  - Champ de saisie intégré dans les Paramètres et l'assistant de configuration initiale (Onboarding) avec traductions françaises et anglaises.
  - Prise en charge de la variable d'environnement `IGNORED_EXTS` et persistance dans `state.json`.

## [2.9.2] — 2026-11-25

### Ajouté
- **Affichage en direct du temps écoulé et du temps restant estimé (ETA)** :
  - Calcul et affichage dynamique du temps écoulé (`⏱️ Écoulé : Xm Ys`) et du temps restant estimé (`⏳ Restant : Xh Ym`) sous les barres de progression pour les copies locales et les téléchargements cloud actifs.
  - Ajout des badges dynamiques de temps écoulé et de temps restant estimé directement dans les en-têtes de groupe de la file d'attente (`Téléchargements / Transferts en cours`, `Débridage cloud en cours`).
  - Ajout de l'ETA globale restante directement dans la barre d'état supérieure (`#api-sub`).
  - Formatage adaptatif et lisible des durées avec gestion des unités jours, heures, minutes et secondes (`j`, `h`, `m`, `s`).
  - Persistance de la date de début en mémoire de session (`sessionStorage`) pour conserver le décompte du temps écoulé sans le réinitialiser lors d'un rafraîchissement de page.
- **Retentatives progressives automatiques pour les fichiers montés dans Rclone** :
  - Mise en place d'une stratégie de réessais progressifs à intervalles échelonnés (10s, 20s, 30s, 60s, 120s, 180s — total 7 minutes) lorsqu'un torrent est débridé sur le cloud (`statusCode == 4`) mais pas encore visible dans le montage local Rclone (`/mnt/alldebrid/magnets`).
  - Élimination des faux échecs et mises en erreur prématurées après un timeout statique court de 60s.
  - **Invalidation et rafraîchissement proactif du cache VFS** : appel direct à l'API Remote Control (RC) de rclone (`POST /vfs/refresh`) sur le dossier `magnets` avant chaque tentative et lors d'une relance, forçant rclone à actualiser immédiatement son arborescence WebDAV.
  - **Suivi visuel et décompte dynamique dans la file d'attente** : affichage du numéro de tentative en cours et d'un décompte en secondes dans le badge d'état (`⏳ Attente rclone (tentative X/6 • dans Ys)`).
  - **Détection et recherche assouplie des dossiers/fichiers** : comparaison normalisée (`simplify_name`) insensible aux variations de ponctuation, d'espaces et d'extensions entre le nom du magnet et le nom exposé par le montage.
  - **Rafraîchissement instantané lors d'une relance manuelle** : le clic sur « Relancer » ou « Reprendre » remet à zéro les compteurs de tentatives et déclenche immédiatement l'invalidation du cache VFS.
  - **Configuration de l'URL RC Rclone** : ajout du paramètre `rclone_rc_url` dans les paramètres et validation de son statut lors du test de connexion.

### Corrigé
- **Correction du crash silencieux du worker d'arrière-plan** :
  - Ajout de l'import manquant `Optional` dans `app/worker.py` ayant provoqué un `NameError` immédiat au démarrage de la boucle asynchrone sur Python 3.12.
  - Ajout de callbacks de diagnostic sur les tâches asynchrones (`task.add_done_callback`) dans `main.py` pour journaliser toute exception non interceptée dans les logs.
- **Libellé d'état pour les torrents déjà débridés ou en cache** :
  - Ajout du statut `st_init_transfer` (« Initialisation transfert... ») empêchant l'affichage par défaut trompeur « Débridage en cours... » pour un contenu déjà débridé en attente de transfert local.
- **Résilience du rafraîchissement automatique de l'interface & invalidation du cache PWA** :
  - Intégration d'un timeout de 8 secondes avec `AbortController` dans `refreshQueue` empêchant le verrouillage permanent de `isFetching` en cas de latence réseau ou disque.
  - Sécurisation du rendu de la file d'attente et du statut de l'en-tête par des blocs `try...catch` protecteurs.
  - Correction d'une erreur de portée de variable dans le rendu du tableau dédié aux liens DDL.
  - Montée de version du cache du Service Worker PWA (`omnisym-pwa-v2`) et des assets statiques (`?v=2.8`) forçant une mise à jour propre des scripts sur les navigateurs clients.
- **Correction de l'erreur d'upload de fichiers .torrent manuels** :
  - Résolution de l'exception `cannot access local variable 'raw_url' where it is not associated with a value` survenue lors de l'ajout manuel de fichiers `.torrent` dans l'interface sans lien magnet associé.
  - Génération automatique d'un URI magnet synthétique (`magnet:?xt=urn:btih:...`) pour permettre la relance ultérieure de ces torrents.
- **Gestion des transferts concurrents et téléchargements multi-parties (Part 1, Part 2)** :
  - **Prise en charge des dossiers AllDebrid suffixés par ID** : détection automatique des dossiers créés par AllDebrid sous la forme `<titre> (<ad_id>)` lors de l'ajout de plusieurs parties d'une même release portant le même nom.
  - **Fichiers temporaires isolés par hash** : nommage des fichiers `.part` avec l'identifiant court du torrent (`.<nom>.<hash>.part`), évitant tout écrasement ou suppression accidentelle lors du téléchargement simultané de torrents partageant le même nom ou dossier racine.
  - **Verrou de concurrence par dossier de destination** : mise en file d'attente automatique des téléchargements visant le même dossier de destination pour sérialiser leur exécution et prévenir les conflits d'écriture.
  - **Détection des fichiers déjà complétés** : si un fichier identique existe déjà avec la taille exacte de la source, la copie est immédiatement validée sans re-téléchargement inutile, permettant de fusionner proprement les différentes parties d'un pack dans un même dossier.
  - **Création récursive des dossiers parents** : ajout de `dst.parent.mkdir(parents=True, exist_ok=True)` éliminant les erreurs `[Errno 2] No such file or directory`.

## [2.9.1] — 2026-11-23

### Ajouté
- **Mémorisation du choix dans les options de suppression** :
  - Ajout de la case à cocher « Mémoriser mon choix » dans la boîte modale de confirmation de suppression (`#del-modal`).
  - Mémorisation persistante dans `localStorage` de l'état des options (« Supprimer les fichiers locaux / symlinks » et « Supprimer le magnet sur AllDebrid »).
  - Pré-sélection automatique des options enregistrées à chaque future ouverture de la modale de suppression.
- **Recherche d'alternative pour les magnets et téléchargements en erreur** :
  - Ajout du bouton d'action `🔍 Rechercher` et de l'icône loupe cliquable à côté du titre pour tout torrent ou téléchargement DDL en statut d'erreur dans la file d'attente (`state === 'error'`).
  - Ouvre automatiquement l'onglet Finder multi-moteurs avec le titre nettoyé et lance la recherche instantanément pour trouver une release ou un lien alternatif en un clic.
  - Intégration dans le gestionnaire Médiathèque & Liens : bouton de recherche directe sur les cartes de magnets en statut mort API (`statusCode > 4`) et sur les liens morts locaux sans association Arr.

### Corrigé
- **Filtrage intelligent de la médiathèque & exclusion des fichiers non téléchargés ou hors dossiers scannés** :
  - **Exclusion des téléchargements en cours** : les magnets dont le statut AllDebrid est `< 4` (0 = traitement/attente, 1 = en cours de téléchargement cloud, 2 = compression, 3 = téléversement) ou qui sont en cours de transfert local actif ne sont plus listés dans l'onglet Médiathèque. Ils restent gérés dans l'onglet File d'attente et ne sont plus étiquetés à tort comme « Non symlinkés ».
  - **Respect strict des dossiers configurés dans Paramètres / Médiathèque (`media_scan_paths`)** : les torrents issus de catégories ou de services hors médiathèque (ex. Whisparr, Torrent-Direct, répertoires de téléchargement direct non inclus dans la médiathèque) n'apparaissent plus dans la liste des magnets de la médiathèque.
  - **Comptage et badges fiables pour les magnets « Non symlinkés »** : seuls les magnets AllDebrid terminés (`statusCode == 4`), valides et absents du disque local dans les dossiers scannés sont comptabilisés dans les « Non symlinkés ». Les magnets en erreur ou expirés sont cantonnés au statut « Morts API » sans cumuler de faux badges.
  - **Filtre « Non symlinkés » dans l'interface** : le bouton de filtre n'affiche désormais que les véritables fichiers non symlinkés en excluant les erreurs API.

## [2.9.0] — 2026-11-22

### Ajouté
- **Barre de recherche en direct dans la file d'attente** :
  - Champ de saisie instantané avec icône loupe et bouton d'effacement rapide (`✕`) intégré dans la barre de contrôle.
  - Filtrage multi-critères en temps réel (titre du fichier, catégorie, hash, identifiant AllDebrid, dossier de destination).
  - Compatible avec tous les filtres de statut, tris interactifs et regroupements pliables (seuls les groupes contenant des résultats restent affichés).
  - Préservation du focus et de la saisie sans interruption lors du rafraîchissement automatique de 2 secondes.
- **Bouton de recherche d'alternative pour les fichiers en cours de débridage** :
  - Bouton dédié `🔍 Rechercher` dans les actions et icône loupe rapide à côté du titre pour tout fichier en cours de débridage cloud ou DDL.
  - Ouvre automatiquement l'onglet Recherche (Finder multi-moteurs), pré-remplit le titre nettoyé et lance instantanément la recherche multi-sources pour trouver une release alternative ou un lien direct en un clic.
- **Menu déroulant de tri pour mobile & desktop** :
  - Intégration d'un sélecteur déroulant `Trier :` dans la barre de contrôle de la file d'attente (Statut & Vitesse, Vitesse +/- rapide, Nom A-Z / Z-A, ID +/- récent, Catégorie A-Z / Z-A).
  - Offre un contrôle de tri complet et tactile sur smartphone où les en-têtes de colonnes du tableau sont masqués au profit des cartes responsives.
  - Synchronisation bidirectionnelle automatique et persistante entre le menu déroulant et les clics sur les colonnes en mode bureau.
- **Tri interactif des colonnes au clic (ID, Nom, Catégorie, Vitesse, Statut)** :
  - En-têtes de tableau cliquables avec indicateurs d'ordre actifs (`▲` croissant / `▼` décroissant) et basculement en un clic.
  - Tri multi-critères : par **Statut** (avec progression), par **Vitesse / Débit** (du plus rapide au plus lent), par **Nom** (alphabétique A-Z / Z-A), par **ID** (numérique AllDebrid / hash) et par **Service / Catégorie**.
  - Persistance automatique du critère et de l'ordre de tri dans `localStorage` (maintien permanent lors des actualisations automatiques de 2s et réouvertures).
  - Tri appliqué en temps réel à l'intérieur de chaque groupe pliable ainsi qu'en vue liste plate.
- **Affichage des débits en direct (par débridage et global)** :
  - **Débit individuel par débridage** : affichage d'un badge de débit en temps réel directement à côté de la catégorie (`☁️ X.X Mo/s` pour le débridage cloud chez AllDebrid, `📥 Y.Y Mo/s` pour le téléchargement local vers le disque).
  - **Débit global cumulé par catégorie & groupe** : affichage du débit cumulé en temps réel dans chaque en-tête de catégorie pliable (`📁 Catégorie : tv-whisparr [41] [⚡ 75.9 Ko/s]`) et par statut.
  - **Indicateurs globaux de bande passante** : deux compteurs dynamiques dans la barre d'outils affichant le débit global de débridage cloud AllDebrid et le débit de téléchargement local.
  - **Transmission du débit aux applications *Arr** : transmission en direct de la vitesse instantanée dans l'API qBittorrent pour un suivi du débit dans Radarr, Sonarr et Whisparr.
- **Bouton de synchronisation forcée (Arr / Débrideur)** :
  - Ajout du bouton `🔄 Rafraîchir (Arr / Débrideur)` dans la barre d'outils de la file d'attente.
  - Interrogation immédiate du fournisseur Debrid pour tous les torrents actifs sans attendre le cycle du worker.
  - Déclenchement automatique de la commande `RefreshMonitoredDownloads` vers les API Radarr, Sonarr et Whisparr pour forcer l'analyse immédiate des téléchargements terminés.
- **Support complet de Whisparr dans les paramètres Arr** :
  - Champs dédiés pour l'URL et la clé API Whisparr dans la section intégration Arr.

### Modifié
- **Séparation stricte entre « DL en cours » et « Débridage en cours »** :
  - Les éléments en cours de débridage ou en attente chez le fournisseur (`is_debrided: false`) sont désormais strictement isolés dans le statut et le filtre « Débridage cloud », même si leur mode de transfert cible est configuré sur « Téléchargement ».
  - Le filtre « DL en cours » n'inclut dorénavant que les éléments déjà débridés en cours de téléchargement local ou de transfert actif.

### Corrigé
- **Détection des doublons de séries (Saison 01 vs Saison 02)** :
  - **Préservation prioritaire de la saison et de l'épisode** : correction de l'algorithme de normalisation des noms de fichiers (`normalize_filename`) qui tronquait prématurément le titre dès la première année rencontrée (ex: *One Piece 2023 S01* et *One Piece 2023 S02* étaient tous deux tronqués en *One Piece 2023*, créant un faux doublon).
  - **Standardisation multi-formats** : détection et normalisation automatique des formats de séries (`S01`, `S1`, `Saison 1`, `Season 01`, `S01E02`, `S01-S03`), garantissant que chaque saison et chaque épisode reste un média distinct et n'est jamais confondu avec une autre saison.
- **Relance des liens morts dans Radarr, Sonarr & Whisparr** :
  - **Correction du blocage au clic** : remplacement de l'injection directe des chemins dans les attributs `onclick` par un indexage sécurisé, évitant les erreurs de syntaxe JavaScript causées par les apostrophes dans les titres de médias (ex. *Guy Ritchie's*, *Marvel's*).
  - **Purge effective du fichier mort avant recherche** : suppression explicite de l'entrée du fichier mort dans l'API de Radarr (`DELETE /api/v3/moviefile/{id}`) et Sonarr (`DELETE /api/v3/episodefile/{id}`) avant de déclencher `MoviesSearch` ou `SeriesSearch`, garantissant que Radarr/Sonarr détecte le média comme manquant et télécharge immédiatement une nouvelle release.
  - **Prise en charge complète de Whisparr** : intégration de Whisparr dans la relance individuelle et groupée des liens morts.
  - **Nettoyage immédiat du cache** : retrait instantané du lien mort de la mémoire et du cache local dès la relance réussie.
- **Alignement typographique et saut de ligne des libellés (`Filtrer :`, `Grouper :`, `Trier :`)** :
  - Empêchement du renvoi à la ligne intempestif des deux-points (`:`) sur smartphone et petits écrans grâce à l'utilisation d'espaces insécables (`&nbsp;` / `\u00A0`) et de styles CSS stricts (`white-space: nowrap`, `flex-shrink: 0`).
- **Persistance du repliage des groupes lors du rafraîchissement automatique** :
  - Suppression de la condition qui forçait la réouverture intempestive des accordéons repliés lors du polling périodique de 2 secondes.
  - Les groupes repliés par l'utilisateur restent désormais strictement repliés en toute circonstance.

---

## [2.8.0] — 2026-11-22

### Ajouté
- **Filtres de statut en menu déroulant compact** :
  - Remplacement des boutons par un élégant menu déroulant compact (**Tous**, **DL en cours**, **Débridage cloud**, **En échec**, **Terminés**, **En pause**) avec mise à jour en direct des compteurs.
- **Regroupement pliable / dépliable (Accordéons)** :
  - Sections repliables avec chevrons animés et badges de quantité, regroupant les éléments par **Statut / Type** (par défaut), **Catégorie** ou **Mode de transfert**.
  - Boutons d'action rapide **Tout déplier** et **Tout replier**.
  - Bouton de sélection groupée en un clic (`☑️`) pour cocher ou décocher tous les éléments d'une section spécifique.
  - Mémorisation de l'état plié/déplié dans `localStorage` pour persister lors des actualisations et rechargements.
  - Mise en page mobile réactive adaptée convertissant les groupes et lignes en cartes tactiles lisibles.

### Corrigé
- **Mise à jour en mémoire du dictionnaire d'état au démarrage** :
  - Résolution d'un bug où `torrents_db` était réassigné lors de `load_state()`, brisant les références importées dans le worker et le routeur qBittorrent, faisant disparaître la file après un redémarrage du conteneur.
  - Récupération et synchronisation réussies de l'ensemble des 105 téléchargements actifs avec Whisparr et AllDebrid.

---

## [2.7.1] — 2026-11-22

### Corrigé
- **Nettoyage automatique sur le débrideur lors d'un "Blocklist and search" ou torrent incomplet** :
  - Correction du comportement où l'action "Blocklist and search" ou la suppression d'un torrent incomplet/non-caché depuis Sonarr ou Radarr ne supprimait pas le magnet sur le compte débrideur (AllDebrid, RealDebrid, etc.).
  - La route `/api/v2/torrents/delete` distingue désormais automatiquement les médias complétés et importés (fichiers distants préservés pour ne pas casser les symlinks rclone) des torrents incomplets, bloqués, en échec ou rejetés avant import (immédiatement supprimés sur le débrideur pour garder le compte propre et libérer les slots cloud).

---

## [2.7.0] — 2026-11-21

### Ajouté
- **Rebranding officiel du projet** : Nouveau nom **OmniSym** (*Omni* = orchestrateur multimédia universel tout-en-un, *Sym* = symlinks instantanés et symbiose avec la suite *arr) pour refléter l'ensemble des fonctionnalités bien au-delà du simple débridage.
- **Intégrations Navigateurs (Clic-droit &amp; 1-Clic)** :
  - **Extension Google Chrome / Chromium (Manifest V3)** :
    - Intégration directe au menu contextuel natif au clic-droit sur les liens et le texte sélectionné.
    - Actions rapides pour les modes Défaut, Symlink (instantané) et Téléchargement réel (local).
    - Fenêtre popup avec diagnostic en direct de connexion, sélection de la catégorie et raccourci vers OmniSym.
    - Notifications de bureau natives lors de l'ajout réussi ou en cas d'erreur.
    - Téléchargement du package `.zip` prêt à l'emploi depuis les paramètres.
  - **Script Tampermonkey / Violentmonkey** :
    - Menu contextuel flottant sur les magnets, fichiers torrents et liens DDL (1fichier, Rapidgator, etc.).
    - Injection automatique de badges `⚡` 1-clic à côté des liens magnets sur les sites de torrents.
    - Raccourci `Alt + Clic gauche` pour envoyer instantanément n'importe quel lien en arrière-plan.
- **Support complet Progressive Web App (PWA)** :
  - Manifeste d'application web (`manifest.json`) permettant l'installation directe en tant qu'application autonome (standalone) sur Android, iOS, Windows, macOS et Linux.
  - Icônes haute résolution OmniSym (PNG 192x192 et 512x512, incluant les variantes adaptatives `maskable` pour les lanceurs Android).
  - Service Worker léger et performant (`sw.js`) avec stratégie Réseau d'abord (Network-First) et pré-mise en cache de l'App Shell hors-ligne.
  - Routes racine `/manifest.json`, `/sw.js` et `/favicon.ico` avec en-tête `Service-Worker-Allowed: /` et exclusion de l'authentification pour garantir l'installation PWA.
  - **Intégration Native Android Web Share Target** : S'intègre directement dans le menu natif « Partager » d'Android pour recevoir des liens DDL, magnets ou fichiers `.torrent` depuis n'importe quelle application (remplacement complet de MyJDownloader).
  - **Gestionnaire de Protocole Magnet** : L'appui sur un lien `magnet:` ouvre directement OmniSym.
  - **Raccourcis d'Écran d'Accueil** : Actions rapides sur appui long sur l'icône de l'application.
- **Contrôleur Telegram Bidirectionnel** :
  - Écouteur en tâche de fond permettant l'ajout de téléchargements à distance directement via Telegram.
  - Envoyez ou partagez des magnets, liens DDL ou fichiers `.torrent` à votre bot privé depuis n'importe où (fonctionne en 4G/5G sans VPN ni ouverture de port) ; OmniSym les ajoute immédiatement à la file et répond avec le statut.

---

## [2.6.0] — 2026-11-21

### Ajouté
- **Indicateur de statut de débridage en temps réel** :
  - Affichage direct de l'état de débridage dans la colonne Statut de la file d'attente (desktop et mobile).
  - `⚡ Déjà débridé (Cache)` : Le torrent était déjà présent à 100% dans le cache du fournisseur lors de l'ajout (débridage instantané).
  - `⚡ Débridé` : Le fichier a terminé d'être téléchargé sur les serveurs du fournisseur et est prêt.
  - `⏳ Non débridé (Cloud X% • Y sources)` : Le fichier n'était pas en cache et est en cours de téléchargement par le fournisseur depuis le réseau BitTorrent, avec progression en direct et nombre de seeders.
  - Détection automatique et affichage `⚡ Débridé` immédiat pour les liens directs DDL.
- **Architecture Frontend Modulaire** :
  - Découpage complet du fichier monolithique `app.js` (plus de 3 500 lignes) en 8 modules fonctionnels spécialisés :
    - `i18n.js` : Dictionnaires multilingues (FR/EN), métadonnées des fournisseurs Debrid, gestion de la langue et du thème sombre/clair.
    - `queue.js` : Affichage de la file d'attente, gestion DDL, utilitaires de formatage, actions par lot et fenêtres modales.
    - `settings.js` : Sous-navigation des paramètres, diagnostics de connexion API, répertoires personnalisés et alertes Telegram.
    - `onboarding.js` : Assistant interactif de premier démarrage étape par étape (étapes 1 à 4).
    - `scanner.js` : Scan de médiathèque, détection des symlinks orphelins, gestion des magnets cloud et relance Radarr/Sonarr.
    - `finder.js` : Recherche multi-moteurs (Brave, DuckDuckGo, etc.), filtres et injection en 1 clic vers Debrid.
    - `speedtest.js` : Mesures de latence et bancs d'essai de débits réels (Mbps / Mo/s).
    - `app.js` : Point d'entrée allégé, événements du cycle de vie et boucles de synchronisation.
- **Montage StaticFiles FastAPI** : Distribution native et ultra-performante de tous les fichiers statiques (`/static/`) avec gestion du cache HTTP et ETags.

### Modifié
- Restructuration de `index.html` pour charger les modules JavaScript de manière propre et ordonnée.
- Mise à jour des adaptateurs AllDebrid et Real-Debrid pour remonter les flags `ready` lors de l'upload et des interrogations de statut.

---

## [2.5.0] — 2026-11-20

### Ajouté
- **Suite de Speedtest & Diagnostics Réseau** :
  - Mesure de latence (ping) vers les datacenters AllDebrid et serveurs DNS mondiaux directement depuis la machine hôte.
  - Test de débit réel montant et descendant en Mbps et Mo/s via le point d'accès `/api/speedtest/run`.
- **Documentation Bilingue Complète** :
  - `README.md` en anglais comme page d'accueil internationale sur GitHub.
  - `README.fr.md` dédié pour la communauté francophone.
  - Ajout des badges de projet, incluant le badge officiel d'attribution Google Gemini.
- **Licence Officielle MIT** : Création du fichier `LICENSE`.

### Modifié
- **Changement de nom (Rebranding)** : Renommage intégral du projet de `PyRDT` vers **OmniSym** à travers l'ensemble des fichiers, services et conteneurs Docker.
- Amélioration de la relance des torrents : suppression automatique des identifiants obsolètes/échoués et ré-upload propre du magnet.

---

## [2.0.0] — 2026-11-19

### Ajouté
- **Gestionnaire Direct Download (DDL)** :
  - Débridage et téléchargement de liens hébergeurs majeurs (1fichier, Rapidgator, Turbobit, Uptobox, etc.).
  - File d'attente DDL dédiée et répertoires de destination personnalisables.
- **Recherche Multi-Moteurs (Finder)** :
  - Moteur unifié interrogeant DuckDuckGo, Brave, Google, Bing, Yandex et Mojeek simultanément.
  - Filtrage par magnets, torrents ou liens DDL avec ajout direct en file d'attente en 1 clic.
- **Scanner Intelligent de Médiathèque & Liens Morts** :
  - Cache incrémental en mémoire vive basé sur la date de modification (`mtime`) : scan en moins de 2 secondes.
  - Détection automatique des symlinks cassés pour les fichiers purgés du cloud.
  - Intégration directe aux API de Radarr et Sonarr pour relancer automatiquement la recherche des médias manquants.
  - Gestionnaire de magnets cloud pour purger les doublons et torrents orphelins.
- **Notifications Telegram** :
  - Alertes instantanées à la fin des téléchargements (avec vitesse moyenne et taille).
  - Rapports d'analyse de médiathèque et alertes d'erreurs d'API.
- **Interface Web Moderne & Responsive** :
  - Interface adaptée aux smartphones, tablettes et ordinateurs.
  - Modes Sombre et Clair.
  - Bascule instantanée Français / Anglais.
  - Assistant d'accueil interactif lors du premier lancement.

---

## [1.0.0] — 2026-11-15

### Ajouté
- **Émulation API qBittorrent v2** : Intégration transparente avec Sonarr, Radarr, Whisparr, Lidarr et Prowlarr.
- **Double Mode de Traitement** :
  - Liens symboliques instantanés sans espace disque (via montage cloud rclone).
  - Téléchargements physiques sur disques locaux avec limitation de bande passante.
- **Support Multi-Fournisseurs** : AllDebrid, Real-Debrid, Premiumize.me, Debrid-Link, TorBox et High-Way.me.
- **Déploiement Docker & Bare-Metal** : Script d'installation automatique `install.sh` et configuration `docker-compose.yml`.
