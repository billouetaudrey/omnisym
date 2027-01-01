# Changelog 📋

All notable changes to **OmniSym** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

🌐 **Language**: **English 🇬🇧** | [Français 🇫🇷](CHANGELOG.fr.md)

---

## [2.19.89] - 2027-01-01
### Changed
- **Removed redundant `Unlimited` badge from speed limit control (`app/templates/index.html`, `app/static/js/queue.js`, `app/static/css/style.css`, `app/config.py`)**:
  - Removed `#queue-speed-unlimited-badge` next to the speed limit input so `Max` placeholder + `∞` button remain clean without redundant text, showing `MB/s` (`Mo/s`) whenever a numeric limit `> 0` is active and still persisting `0` in `state.json`.

## [2.19.88] - 2027-01-01
### Changed
- **Speed limit `Max` placeholder when `0` (`app/templates/index.html`, `app/static/js/queue.js`, `app/static/js/i18n.js`, `app/config.py`)**:
  - When `download_speed_limit === 0` (and the input is not focused), the speed limit input now displays `placeholder="Max"` with an empty visible value instead of `0` next to `Unlimited` (`Illimité`), while still sending and persisting `0` in `state.json`.
  - Kept the `Unlimited` (`Illimité`) badge hidden whenever a numeric limit `> 0` is active, and preserved `-`, `+`, and `∞` (which persists `0`).

## [2.19.87] - 2027-01-01
### Changed
- **Explicit `Unlimited` / `Illimité` badge when speed limit is `0` (`app/templates/index.html`, `app/static/js/queue.js`, `app/static/js/i18n.js`, `app/static/css/style.css`, `app/config.py`)**:
  - Kept `download_speed_limit = 0` as the real numeric value in `state.json` and API calls, while hiding `MB/s` (`Mo/s`) and displaying an `Unlimited` (`Illimité`) badge next to the input whenever the value is `0` and the user is not actively typing in it.
  - Preserved positive numeric entry (which switches back to `MB/s` / `Mo/s`) and clicking `∞` to reset to `0`, keeping the control compact on mobile.

## [2.19.86] - 2027-01-01
### Changed
- **Clearer header labels & mobile badge wrapping (`app/templates/index.html`, `app/static/js/i18n.js`, `app/static/js/queue.js`, `app/routers/web.py`, `app/static/css/style.css`, `app/config.py`)**:
  - Replaced `Test API OK` / `API Test OK` with concise `API : OK` (FR) / `API: OK` (EN) in `i18n.js`, `queue.js`, and server-side rendering (`web.py`).
  - Replaced opaque `RG libre` / `RG free` / `RG off` with explicit `ResourceGuard : libre` / `ResourceGuard: free` / `ResourceGuard: off` (with explanatory hover tooltips).
  - Updated `#queue-resource-prot-toggle` label to `Protection CPU/I/O :` / `CPU/I/O Protection:` with a descriptive tooltip explaining RAM cache release and CPU/I/O load regulation to prevent freezes, keeping `aria-pressed` and clickable pill styling.
  - Improved mobile header badge & `#btn-open-upload` wrapping (`white-space: normal; max-width: 100%`) so small screens render without horizontal overflow.

## [2.19.85] - 2027-01-01
### Changed
- **Global speed limit control moved into the average speeds bar (`app/templates/index.html`, `app/static/js/queue.js`, `app/static/js/i18n.js`, `app/static/css/style.css`, `app/config.py`)**:
  - Removed the speed limit control from `.paths-bar` under the rclone mount path in `#tab-queue` and placed it inside `#last-download-stat-bar` alongside **Global average** and **Last file average** on a compact, aligned line (keeping `#last-download-stat-bar` always visible so the speed limit remains accessible even before download stats exist).
  - Added an explicit localized label (`Speed limit:` / `Limite de vitesse :`, key `q_speed_limit_label`) in front of the `- [value] MB/s + ∞` control while preserving `download_speed_limit`, `state.json` persistence, and live updates.

## [2.19.84] - 2027-01-01
### Changed
- **Compact `CPU/I/O` toggle pill in header (`app/templates/index.html`, `app/static/css/style.css`, `app/static/js/settings.js`, `app/config.py`)**:
  - Moved the `🛡️ CPU/I/O` (`ON` / `OFF`) quick toggle (`#queue-resource-prot-toggle`) from the queue toolbar into `.header-meta-badges` right underneath the `CPU ... · I/O ... · RG ...` status badge, styled as a compact pill/badge for both mobile and desktop (with `event.stopPropagation()` to avoid triggering `goHome()`).
  - Synced `#queue-resource-prot-toggle` from `toggleResourceProtField()` in `settings.js` as well.

## [2.19.83] - 2027-01-01
### Added
- **Quick toggle for `system_resource_protection` (CPU / RAM / I/O) (`app/routers/web.py`, `app/templates/index.html`, `app/static/js/queue.js`, `app/static/js/i18n.js`, `app/static/css/style.css`, `app/config.py`)**:
  - Exposed `system_resource_protection` in `GET /api/ui/queue` (and `resource_guard.enabled` in `system_metrics`) and extended `POST /api/queue/speed-limit` to accept `system_resource_protection` and persist it in `state.json` via `save_state()`.
  - Added a quick `🛡️ CPU/I/O` (`ON` / `OFF`) toggle button in the queue toolbar right next to the global speed limit control, synced with `#system_resource_protection` in Settings and reflected in `#header-sys-metrics-badge` (`RG off` when disabled).

## [2.19.82] - 2027-01-01
### Added
- **Restore button for Personal Torrent Sources (`app/templates/index.html`, `app/static/js/finder.js`, `app/config.py`)**:
  - Added a **Restore** (`↩️ Restaurer` / `↩️ Restore`) button next to **+ Add source** in both `#finder` and **Settings > Finder**.
  - Added `restoreTorrentSources()` using session memory cache (`window._lastFinderTorrentSources`), server config reload (`GET /api/finder/config`), and confirmed backup restore (`POST /api/finder/restore` from `data/finder_config.json.bak`), updating Finder source pills, `#finder_torrent_sources_setting`, and Settings rows without overwriting `data/finder_config.json` with an empty list.

## [2.19.81] - 2027-01-01
### Added & Fixed
- **Finder `site_filter` & config backup/restore (`app/finder.py`, `app/routers/finder.py`, `app/static/js/finder.js`, `app/templates/index.html`, `app/static/js/i18n.js`, `app/config.py`)**:
  - Updated `save_finder_config()` to automatically back up the previous valid `data/finder_config.json` to `data/finder_config.json.bak` before overwriting, and prevented `POST /api/finder/config` from overwriting `site_filter` or `torrent_sources` when omitted or `None`.
  - Added `POST /api/finder/restore` (`restore_finder_config_backup()`) to restore `data/finder_config.json.bak`.
  - Added a **Restore** (`↩️ Restaurer` / `↩️ Restore`) button next to **Target Sources / Domains (`site:`)** in `#finder` and `#settings`, backed by `window._lastFinderSiteFilter` for instant session undo, server reload (`GET /api/finder/config`), and confirmed backup restore (`POST /api/finder/restore`).

## [2.19.80] - 2027-01-01
### Added & Fixed
- **Personal torrent sources safeguard & placeholder warning (`app/static/js/finder.js`, `app/config.py`)**:
  - Added `finderTorrentSourcesLoaded` tracking so `saveFinderDefaultSettings()` never overwrites `torrent_sources` in `data/finder_config.json` with an empty string if the field was not loaded yet.
  - Added inline UI warnings (`⚠️`) in both Finder source pills and Settings rows whenever a custom torrent source URL is missing `{query}` or `{raw_query}` (indicating the `?s=` fallback will be used).

## [2.19.79] - 2027-01-01
### Fixed
- **Wanted `Search DDL` mode override (`app/static/js/wanted.js`, `app/static/js/queue.js`, `app/static/js/finder.js`, `app/config.py`)**:
  - Added forced-mode navigation support (`showTab('finder', { forcedMode })`, `searchAlternative(hashOrName, forcedMode)`, `window._forcedFinderMode`, and `loadFinderSettings(skipModeOverride)`), preventing the async `loadFinderSettings()` call from overwriting `#finder_search_mode` with `localStorage` or saved config when navigating from Wanted **Search DDL**.
  - Updated `onFinderSearchModeChange()` to call `updateFinderModeUI()` even for `oneTime` switches so the DDL *Sources / Domains* and *RSS Feeds* fields are displayed immediately without persisting the temporary override.

## [2.19.78] - 2027-01-01
### Added
- **Delete modal `OmniSym + magnets` option (`app/static/js/queue.js`, `app/static/js/i18n.js`, `app/routers/qbittorrent.py`, `app/config.py`)**:
  - Added the `omnisym_magnets` deletion mode (`OmniSym` + `Magnets`) right after `Remove from OmniSym only` in the `Magnet / Torrent` delete modal, updating the badge count to 5 options and preserving `localStorage` remember-choice compatibility.
  - Added FR/EN translations (`del_opt_omnisym_magnets`, `del_hint_omnisym_magnets`) and backend support in `ALLOWED_DELETE_MODES` and `DELETE_MODE_TARGETS` (`local: False`, `magnets: True`, `omnisym: True`) so associated magnets are removed without deleting local files.

## [2.19.77] - 2027-01-01
### Added
- **Folder Explorer favorite directories (`app/static/explorer.js`, `app/static/js/i18n.js`, `app/routers/web.py`, `app/config.py`)**:
  - Added clickable favorite folder chips in the top shortcut bar alongside `DL`, `Symlinks`, `Medias`, and `/mnt` (displaying a readable short label with full-path tooltip, active highlight, one-click `×` removal, and right-click removal).
  - Added a `☆ / ★ Favorite` toggle button next to `+ Folder` to pin or unpin the current folder in one click.
  - Added instant `localStorage` persistence (`omnisym_favorite_dirs`) synchronized with backend `data/state.json` via `/api/fs/favorites` (`GET`/`POST`), safely normalizing absolute paths without rejecting special folder names such as `.-18` or leading `_` prefixes.

## [2.19.76] - 2026-12-31
### Fixed
- **DDL destination path validation (`app/routers/web.py`)**: applied `_validate_custom_dest_path` to `/api/ddl/upload` (matching `/api/torrents/upload`) so custom destination paths are consistently validated against allowed roots and path traversal while preserving special folder names such as `.-18` and leading `_` prefixes (e.g., `_Real Girls Fuck`).

## [2.19.75] - 2026-12-28
### Fixed
- **Custom destination path validation (`app/routers/web.py`)**: resolved paths via `Path.resolve()` against an expanded set of configured roots (`download_base_dir`, `symlinks_base_dir`, `ddl_download_dir`, `media_scan_paths`, `MEDIA_ROOT`, `/mnt/virtual`, `/mnt/virtual/Medias`, services, and categories) using `resolved == root or root in resolved.parents`, preventing false rejections on valid paths (such as `/mnt/virtual/Medias/.-18/...`) while preserving traversal protection outside allowed roots.

## [2.19.74] - 2026-12-28
- **Custom destination folder for manual Magnet & `.torrent` uploads (`app/templates/index.html`, `app/static/js/queue.js`, `app/routers/web.py`)**: added a destination folder input (`#upload-torrent-dest-path`, with automatic folder browser button via `explorer.js`) pre-filled from the selected service/category and updated live in the preview, sent as `save_path` on `/api/torrents/upload`, validated against path traversal and restricted to allowed roots (`_validate_custom_dest_path`), and preserved across `force-sync` renames (`_update_auto_subfolder_on_rename`).

## [2.19.73] - 2026-12-28
- **Pack modal keyword search & exclusion (`app/templates/index.html`, `app/static/js/queue.js`, `app/static/js/i18n.js`, `app/routers/web.py`)**: added a case-insensitive keyword input (comma, space, or newline separated) with live block-paginated preview/filtering across `name`/`path`/`rel_path` (respecting the active status filter), `localStorage` persistence with quick reset, matching row selection, and one-click keyword exclusion with protection for `done`/`downloading` files unless confirmed.

## [2.19.72] - 2026-12-27
- Exclude `checkingDL` and `resolving` transient states from `copying` in `getItemTypeGroup` (`queue.js`) to prevent `3/4` badge flashes.

## [2.19.71] - 2026-12-27
### Fixed
- **Residual `dlspeed` reset on queued/inactive items (`app/worker.py`, `app/routers/web.py`)**: explicitly reset `dlspeed = 0` whenever an item enters or returns to `queued` (or `checkingDL`/`downloading`/`error`/aborted states, as well as on worker startup), and force `dlspeed` to `0` in `/api/ui/queue` and `total_local_spd` when an item is not actively copying.
- **Aligned UI active transfer counters & speeds (`app/static/js/queue.js`)**: aligned `updateHeaderStatus`, `matchesQueueFilter`, `renderGroupHeaderRow` (`activeTransfers`), `getActiveItemSpeed` (`INACTIVE_SPEED_STATES`), and the global speed bar on `getItemTypeGroup(it) === 'copying'`, strictly excluding `queued` and `waiting_rclone` items.

## [2.19.70] - 2026-12-27
- Add `waiting_rclone` group in queue grouping (`queue.js`), `VALID_FILTERS`, `grpOrder`, and FR/EN labels (`i18n.js`).

## [2.19.69] - 2026-12-24
### Improved
- **Fast Docker restarts (`Dockerfile`, `.dockerignore`, `docker-compose.yml`)**: moved `pip install --no-cache-dir --root-user-action=ignore -r requirements.txt` into a dedicated `Dockerfile` layer (based on `python:3.12-slim`) and switched `docker-compose.yml` to `build: .` with a direct `uvicorn app.main:app --host 0.0.0.0 --port 6505` command, eliminating dependency reinstallation on every container restart.
- **Explicit `SCAN_ON_STARTUP` override (`docker-compose.yml`, `app/state.py`)**: added `SCAN_ON_STARTUP=false` to `docker-compose.yml` and ensured `load_state()` honors explicit `SCAN_ON_STARTUP` environment values over persisted settings while keeping manual and periodic (`auto_scan_interval`) scans functional.

## [2.19.68] - 2026-12-24
### Improved
- **Always-visible ResourceGuard status in header metrics pill (`app/static/js/queue.js`, `app/static/js/i18n.js`, `app/static/css/style.css`, `app/templates/index.html`)**: permanently display ResourceGuard state inside the `CPU · I/O · RG` pill (`RG X MB/s` with existing warning/critical colors when throttling, or `RG free` in discrete gray when idle/uncapped, with safe `RG —` fallback when metrics are unavailable).

## [2.19.67] - 2026-12-23
### Improved
- **Deduplicated header ResourceGuard indicator (`app/static/js/queue.js`, `app/templates/index.html`)**: hid the redundant blue `Throttled: X MB/s` (`adaptive`) badge below the `CPU · I/O · RG` pill so ResourceGuard throttling is displayed solely inside the metrics pill (saving a line on mobile), while preserving the speed limit badge when a manual download limit is configured.

## [2.19.66] - 2026-12-23
### Added
- **Header CPU, I/O & ResourceGuard indicator (`app/routers/web.py`, `app/templates/index.html`, `app/static/css/style.css`, `app/static/js/queue.js`, `app/static/js/i18n.js`)**: added a lightweight 2.5s-cached `/api/system/metrics` feed (also included in `/api/ui/queue`) using `CPULoadMonitor` (`/proc/stat`, `/proc/loadavg`, `/proc/pressure/io`) without subprocesses, and a discrete header pill (`CPU % · I/O % · RG`) with threshold-only color coding and graceful `—` fallback.

## [2.19.65] - 2026-12-23
### Added
- **Force-start queued downloads (`app/worker.py`, `app/routers/web.py`, `app/static/js/queue.js`, `app/templates/index.html`)**: allows force-starting queued downloads directly from the queue UI, bypassing the concurrent slot limit.

### Fixed
- **Dead link alert deduplication (`app/notifications.py`, `app/scanner.py`, `app/config.py`)**: added a persistent TTL cache (`data/dead_link_notified.json`, configurable via `DEAD_LINK_NOTIFY_COOLDOWN_HOURS`, default `24` h) indexed by dead link path so incremental scans only notify on newly detected dead links or expired cooldowns, grouped in a single summary, and automatically purge recovered or deleted links from the cache.

## [2.19.64] - 2026-12-21
### Improved
- **Startup, scanner & FUSE performance (`app/main.py`, `app/scanner.py`, `app/worker.py`)**: optimized application startup, incremental scanner cache reuse, and FUSE mount checks.

## [2.19.63] - 2026-12-21
### Added
- **File conflict resolution & interactive Telegram alerts (`app/worker.py`, `app/notifications.py`, `app/storage.py`, `app/routers/web.py`)**: added conflict handling (rename, skip, overwrite) with interactive Telegram notifications, while skipping manual conflict prompts for automated Radarr/Sonarr/Whisparr additions (`/api/v2/torrents/add`).
- **Unique folder suffixing & torrent pack file list (`app/bencode.py`, `app/storage.py`, `app/static/js/queue.js`, `app/templates/index.html`)**: added unique folder suffixing on collisions, torrent pack file listing in the UI, and `RCLONE_RC_URL` environment variable priority (`app/state.py`, `docker-compose.yml`).

### Fixed
- **Localization (`app/static/js/i18n.js`)**: added missing FR/EN translation keys for file conflict actions and torrent pack file list.

## [2.19.62] - 2026-12-20
### Fixed
- **`ResourceGuard` (`app/storage.py`)**: switched PSI I/O tracking to `avg10` only (removes 0.8 s micro-spike false triggers), raised thresholds (`iowait` 18–50%, `psi_some` 20–55%, `psi_full` 12–40%), and smoothed the adaptive throttle curve (`pressure ** 1.4`).
- **Telegram `429` (`app/notifications.py`)**: honors `parameters.retry_after` per `chat_id` on `editMessageText` calls to stop retry storms.

## [2.19.61] - 2026-12-20
### Added
- **Speed limit indicator under OmniSym**: added a compact header badge (`#header-speed-limit-badge`) showing active manual speed limits (`🐢 Limited`) and active adaptive `ResourceGuard` throttling (`🛡️ Throttled` / `Limited`), backed by `speed_limit_status` in `/api/ui/queue` (auto-hidden when unrestricted, restored without reload flicker).

## [2.19.60] - 2026-12-20
### Fixed
- **Queue (`app/static/js/queue.js`)**: removed the inline `max-width:180px` and added `flex-wrap:wrap` / `white-space:nowrap` in `getTimeInfoHtml()` so **Elapsed** and **Remaining** durations stay cleanly on one line without mid-value wrapping.

## [2.19.59] - 2026-12-20
### Fixed
- **Mobile queue (`app/static/css/style.css`)**: added `flex-wrap: wrap`, `gap: 6px`, `flex: 1 1 auto`, and `justify-content: center` to `#queue-table tbody td.col-actions` (≤ 820 px) so the **Delete** button no longer overflows when **Search** is shown.

## [2.19.58] - 2026-12-20
### Fixed
- **DDL downloads (`app/storage.py`)**: fixed `NameError: name 'cur_limit' is not defined` occurring after 30 s since the adaptive throttling refactor (`v2.19.50`). `cur_limit` is now recomputed via `_live_speed_limit_bytes(speed_limit_bytes)` inside the stall check.

## [2.19.57] - 2026-12-19
### Fixed
- **Reload & navigation flicker / layout shifts**:
  - **Settings**: removed the `fadeIn` (`opacity: 0`) animation on `.settings-page`, synced `.active` and horizontal scroll centering on `.settings-sidebar` before first paint (plus on `showTab('settings')` / `showSettingsPage()`), and cached disk space cards locally (`omnisym_disk_vols_cache`, `omnisym_disk_status_cache`).
  - **Queue**: restored sort selection (`queue-sort-select`), smart bulk button (`#bulk-smart-ctrl`, when nothing is selected), average speed bar (`#last-download-stat-bar`, keeping the file name hidden), and active `#main-tabs` button before first paint.
  - **HTML cleanup**: removed the obsolete duplicate `#last-download-stat-bar` block in `index.html`.

## [2.19.56] - 2026-12-19
### Fixed
- **Home tab flash on reload**: added a synchronous `<head>` boot script and CSS rules (`data-init-tab` / `data-init-setpage`) to display the active tab and settings sub-page on first paint before `DOMContentLoaded`.

## [2.19.55] - 2026-12-19
### Fixed
- **Tab persistence on page reload**: synced the active tab with the URL `#hash` (via `replaceState`) and `sessionStorage` (`pyrdt_active_tab`) so refreshing keeps the current view (along with the active settings sub-page) and enables direct links (`#settings`, `#scanner`, etc.).

## [2.19.54] - 2026-12-19
### Fixed
- **`opt_cpu_auto` label (FR/EN)**: passed `data-cpu-cores` and `data-auto-cpu-pct` from `index.html` into `t()` inside `setLanguage()` so `{cores}` and `{pct}` are substituted instead of rendered literally.

## [2.19.53] - 2026-12-19
### Fixed
- **Browser cache for CSS/JS**: replaced hardcoded `?v=` strings on the 12 `/static/` assets in `index.html` with `?v=__APP_VERSION__` and added `Cache-Control: no-cache` for `.js`/`.css` files served under `/static/` (ETag/304 revalidation).

## [2.19.52] - 2026-12-19
### Fixed
- **`hint_prot_adaptive` rendering**: removed literal `<b>` tags from `i18n.js` (`data-i18n` is applied via `textContent`).

## [2.19.51] - 2026-12-19
### Changed
- **Generalized resource protection labels (FR/EN)**: removed specific references (`Plex`, `Jellyfin`, `Docker`, `N100`) in favor of generic wording (more demanding processes) and aligned `hint_prot_fadvise` with periodic cache release.

## [2.19.50] - 2026-12-19
### Improved
- **Overhauled adaptive CPU / I/O / RAM throttling**: separated `iowait` from idle in `/proc/stat`, added thread lock, `/proc/pressure/io` (PSI), `loadavg` and `MemAvailable` monitoring, asymmetric hysteresis, dynamic cap (80 → 2 MB/s total), and `fdatasync` before `posix_fadvise`.
- **Mega alignment**: wired `_throttled_stream_slot()`, `posix_fadvise`, and shared pacer.
- **FR/EN localization**: added `opt_cpu_50..90` and updated `hint_prot_adaptive` in `i18n.js`.

## [2.19.49] - 2026-12-15
### Improved
- **Extended FR/EN translations on queue groups, presets, and upload modals**: added missing keys and wired `data-i18n` / `t()` on queue groups, preset dropdowns, and helper messages.

## [2.19.48] - 2026-12-15
### Improved
- **Completed FR/EN translations on stats, delete modals, and Wanted**: added missing keys to `i18n.js` and wired `data-i18n` / `t()` on averages, badges, delete hints, and batch prompts.

## [2.19.47] - 2026-12-15
### Improved
- **Completed English translations on action bar and queue**: added FR/EN keys for `Pause all`, `Stop all`, selection counter, `Mo/s` / `MB/s` unit, and delete options.

## [2.19.46] - 2026-12-15
### Improved
- **FR/EN localization coverage on DDL folder modal and quick actions**: added missing keys to `i18n.js` and wired `data-i18n` / `t()` on buttons, filters, columns, and toasts.

## [2.19.45] - 2026-12-15
### Fixed
- **Telegram slot-wait notification**: displays `En attente de slot` when a batch is `queued` with no copied bytes instead of `Téléchargement en cours`.

## [2.19.44] - 2026-12-15
### Improved
- **DDL folder modal ergonomics**: cleaner wrapping for long filenames, live count on `Exclude selected`, quick `< 1 MB` and `Pending` shortcuts, and refined mobile layout.

## [2.19.43] - 2026-12-15
### Added & Improved
- **Group quick actions & slot-wait indicator**: per-group resume/pause controls in group headers and explicit slot-waiting badge on queued items.
- **Size summary & audit helpers**: estimated size display in delete confirmation, recent audit reader (`get_recent_delete_audits`), and Telegram audit notification method (`notify_delete_audit`).

## [2.19.42] - 2026-12-15
### Fixed
- **`Queued` slot state for multi-file DDL folders**: when all global slots (`max_concurrent_downloads`) are occupied by an active batch, waiting batches now properly display as `queued` until at least one file acquires a slot.

## [2.19.41] - 2026-12-15
### Improved
- **Smart `Pause / Resume / Retry` action button**: merged state controls into a single context-aware button adapting to selection or queue state (active → Pause, paused → Resume, errored → Retry).

## [2.19.40] - 2026-12-15
### Improved
- **Mobile layout polish**: responsive action grid, compact select-all column without text clipping, and concise selection label on narrow screens.

## [2.19.39] - 2026-12-15
### Improved
- **Unified toolbar (duplicate controls merged)**: combined upload buttons (`Magnet / Torrent / DDL`), contextual `Resume` / `Pause` / `Stop` controls (acting on selection or full queue), and a single `Collapse all` / `Expand all` toggle button.

## [2.19.38] - 2026-12-15
### Added & Improved
- **Typed deletion options by item type**: 4 modes for magnets/torrents (`local`, `local_and_magnets`, `omnisym`, `all`) and 3 modes for direct DDL links (`local`, `omnisym`, `both`), with automatic filtering on mixed selections.
- **Strict validation & isolated execution**: HTTP `400` rejection on incompatible modes, step-by-step execution per target (`local`, `magnets`, `omnisym`) with partial status (`207`) reporting.
- **Explicit confirmation & audit trail**: two-step modal confirmation before execution and structured audit logging in `data/delete_audit.jsonl`.

## [2.19.37] — 2026-12-15

### Improved
- **Deletion Choice for Completed Links & Queue**:
  - `Purge completed` ([queue.js](app/static/js/queue.js)) now opens the deletion choice modal (`#del-modal`) instead of silently deleting from OmniSym only.
  - Added `keepInQueue` in `POST /api/v2/torrents/delete` ([qbittorrent.py](app/routers/qbittorrent.py)) to support deleting **local files only** (keeping the link in OmniSym), **OmniSym only**, or **both** ([index.html](app/templates/index.html)).

## [2.19.36] — 2026-12-15

### Fixed
- **Skip Stalled 0 MB/s Files Automatically**:
  - Lowered HTTP read timeout to `25s` and added automatic 30s zero-throughput stall detection (`< 4 KB/s`) in `download_http_file_chunked` ([storage.py](app/storage.py)).
  - On timeout or stall, `_folder_worker` ([worker.py](app/worker.py)) immediately marks the file `skipped` and moves to the next file instead of retrying.
- **Live Telegram Progress Updates for Folders** ([worker.py](app/worker.py)): `_refresh_folder_progress` now calls `tg_tracker.update_progress(...)` so Telegram notifications update dynamically for multi-file folders.

## [2.19.35] — 2026-12-15

### Fixed
- **Folder Speed Display for Small Files** ([worker.py](app/worker.py)): added a 4-second rolling byte window (`recent_bytes`) combined with active in-flight speeds so download speed remains visible even when small files complete in under 0.5s.

## [2.19.34] — 2026-12-15

### Fixed & Optimized
- **Instant Folder Resume (No More Slow AllDebrid Re-scan)**:
  - On folder resume (`worker.py`), files already marked `done` or `excluded` in `folder_files` are skipped immediately (with instant local disk verification via `rel_path`, zero `alldebrid_unlock_link` HTTP calls).
  - Periodic state persistence every 20 completed files so progress is preserved across restarts.
- **Single & Truly Global Speed Limit**:
  - Removed the duplicate preset `<select>` in the queue toolbar in favor of a single input with `<datalist>` presets and an `∞` reset button ([index.html](app/templates/index.html), [queue.js](app/static/js/queue.js)).
  - Shared global `download_speed_limit` across concurrent active streams via `_throttled_stream_slot` in [storage.py](app/storage.py) instead of applying the full cap per file.

## [2.19.33] — 2026-12-15

### Added
- **Quick Start / Pause / Stop Controls & Live Speed Limit (`++`)**:
  - Added `POST /api/v2/torrents/stop` ([qbittorrent.py](app/routers/qbittorrent.py)), `POST /api/queue/global-control` (`resume_all`, `pause_all`, `stop_all`), and `POST /api/queue/speed-limit` ([web.py](app/routers/web.py)).
  - Dynamic real-time speed throttling inside `copy_chunked_with_limit` and `download_http_file_chunked` ([storage.py](app/storage.py)) so speed-limit changes take effect immediately on active downloads.
  - Added **`▶️ Start`**, **`⏸️ Pause`**, **`⏹️ Stop`** buttons (bulk & global `Start / Pause / Stop all`) plus an inline **`⚡ ➖ [MB/s] ➕`** speed-limit stepper & presets in the queue toolbar ([index.html](app/templates/index.html), [queue.js](app/static/js/queue.js), [i18n.js](app/static/js/i18n.js)).

## [2.19.32] — 2026-12-15

### Improved
- **Immediate Pause / Resume for Multi-File Folders & DDL Downloads**:
  - Immediately interrupts active transfers/folder downloads when `state == "pausedDL"` ([worker.py](app/worker.py)), resets interrupted in-progress folder files back to `pending`, and resumes cleanly from the next pending file in `/api/v2/torrents/resume` ([qbittorrent.py](app/routers/qbittorrent.py)).
  - Added a **`⏸️ Pause` / `▶️ Resume`** button directly inside the `#folder-files-modal` header ([index.html](app/templates/index.html), [queue.js](app/static/js/queue.js)).

## [2.19.31] — 2026-12-15

### Added
- **Status Filtering in Folder Files Modal**:
  - Added `status_filter` (`all`, `skipped`/`failed`, `downloading`, `done`, `pending`, `excluded`) to `GET /api/queue/{hash}/files` ([web.py](app/routers/web.py)) while preserving each file's original index.
  - Added status filter dropdown and clickable summary badges (`⚠️ Skipped / Failed`, `⬇️ Downloading`, `✅ Done`, `⏳ Pending`, `🚫 Excluded`) inside `#folder-files-modal` ([index.html](app/templates/index.html), [queue.js](app/static/js/queue.js)).

## [2.19.30] — 2026-12-15

### Improved
- **Automatic Backoff & Retry on Host Concurrency Limits (`Too many concurrent downloads`)**:
  - In `_run_ddl_download` ([worker.py](app/worker.py)), when AllDebrid returns `Too many concurrent downloads for this host` (or HTTP 429), the worker waits automatically (`5s`, up to 6 attempts) instead of skipping valid files.
  - Enforced `max_concurrent_downloads` globally across both standalone links (torrents, DDL) and active files inside multi-file folders (`_total_active_slots`) so total concurrency never exceeds the configured limit.

## [2.19.29] — 2026-12-15

### Added
- **Configurable Parallel File Downloads Inside Folders (`folder_concurrent_files`)**:
  - Added a concurrent worker pool inside `_run_ddl_download` ([worker.py](app/worker.py)) to download multiple files from a folder simultaneously (`1`, `3`, `5`, or `8` in parallel, default `3`) with aggregated speed and progress.
  - Added a **`1 / 3 / 5 / 8` parallel files** selector directly in `#folder-files-modal` ([index.html](app/templates/index.html), [queue.js](app/static/js/queue.js), [web.py](app/routers/web.py)).

## [2.19.28] — 2026-12-15

### Added
- **File & Extension Exclusion Inside the Folder Files Modal**:
  - Added `POST /api/queue/{hash}/files/exclude` ([web.py](app/routers/web.py)) to exclude (or restore) files by index or in bulk by extension (e.g. `txt, nfo, url`), with automatic skip in the download worker ([worker.py](app/worker.py)).
  - Added an **`🧹 Exclure extensions`** input/button, block checkboxes with **`🗑️ Exclure sélectionnés`**, and per-row **`🗑️` / `↩️`** buttons inside `#folder-files-modal` ([index.html](app/templates/index.html), [queue.js](app/static/js/queue.js)).

## [2.19.27] — 2026-12-15

### Added
- **Folder Error Resilience, Block-Paginated File List Modal & Hard Reset 0 Button**:
  - **Resilient multi-file folder downloads** ([worker.py](app/worker.py)): retries transient file errors once and skips individual dead/timed-out files (aborting only after 15 consecutive errors) so a single broken promo file does not fail an entire 1,000+ file folder.
  - **Block-paginated folder files viewer** ([web.py](app/routers/web.py), [queue.js](app/static/js/queue.js), [index.html](app/templates/index.html)): added `GET /api/queue/{hash}/files` and a **`📁 done/total`** button per folder opening a block-paginated modal (`25 / 50 / 100` files per block) with live status counts.
  - **`♻️ Reset 0` button** ([qbittorrent.py](app/routers/qbittorrent.py), [storage.py](app/storage.py), [queue.js](app/static/js/queue.js)): recursively wipes the downloaded local subfolder/files (`clean_local=true`) and restarts debriding + downloading from scratch (per-row and bulk action).

## [2.19.26] — 2026-12-15

### Added
- **AllDebrid Folder & Redirector Expansion (`/link/redirector` -> `/link/unlock`)**:
  - Added `expand_redirector` ([providers/alldebrid.py](app/providers/alldebrid.py), [alldebrid.py](app/alldebrid.py)) calling `POST /v4/link/redirector` to expand folder/redirector URLs (`mega.nz/folder/...`, Google Drive folders, 1fichier directories, etc.) into individual AllDebrid-unlocked links (bypassing Mega IP bandwidth quotas and direct `-16` blocks).
  - Sequential file-by-file download inside `_run_ddl_download` ([worker.py](app/worker.py)) with on-the-fly unlock, resume skipping already-completed files, and native Mega.nz fallback kept only when AllDebrid fails.

## [2.19.25] — 2026-12-15

### Fixed
- **Orphaned DDL Recovery & Mega.nz Batch URL Resolution**:
  - Automatically resumes orphaned DDL items left in `copying` state when not actively copying in `copying_hashes`, and increments `restart_nonce` when re-submitting an existing link via `/api/ddl/upload`.
  - Batched Mega.nz download URL resolution (20 files per API call) in [mega.py](app/mega.py) to speed up large Mega folders with hundreds/thousands of files.

## [2.19.24] — 2026-12-15

### Added
- **Copy Added Source Links from the Queue (Torrents & DDL)**:
  - Exposed `source_link` (`original_url` for DDL/Mega items or `magnet_uri` for torrents) in `/api/ui/queue`.
  - Added a per-row **`📋`** copy-link button (Torrents & DDL tables) and a toolbar **`📋 Copy links`** bulk button (copies one link per line with non-HTTPS local clipboard fallback).

## [2.19.23] — 2026-12-15

### Added
- **Native Mega.nz File & Folder Support (`mega.nz/file/...` & `mega.nz/folder/...`)**:
  - Added [mega.py](app/mega.py) for native Mega.nz resolution and streaming AES-128-CTR decryption via Mega's API and `openssl` (supporting modern and `#!` / `#F!` formats, full recursive folder trees, speed limits, and CPU protection).
  - Direct native resolution for Mega folders (`mega.nz/folder/...`) unsupported by AllDebrid, plus automatic fallback to native Mega download whenever AllDebrid returns host-unsupported or maintenance errors on Mega file links.
  - Masked the URL fragment decryption key from the initial pre-resolution display name in `/api/ddl/upload`.

## [2.19.22] — 2026-12-06

### Added
- **In-Queue Transfer Mode (`Symlink` / `Real DL`) & Service Switch with Clean Reset**:
  - Added `POST /api/v2/torrents/change-mode` endpoint to switch `transfer_mode` (`symlink`, `download`, or `auto`) and destination service/category (recomputing `save_path`), cleaning up existing local artifacts (`remove_local_artifacts` including stale `.part` files) and resetting/restarting the download via shared `_reset_torrent_for_restart` logic.
  - Added graceful mid-transfer cancellation (`TransferAbortedError` + `restart_nonce`) in the background worker so active file copies or DDL streams abort cleanly on mode reset without race conditions or stale completion updates.
  - Queue UI: clickable mode badges (`Symlink ⇄` / `Real DL ⇄` / `DDL ⇄`), per-row `⇄` action button (Torrents & DDL tables), and a toolbar **`⇄ Change type`** bulk button opening a modal to change type/service and reset/restart in one click.

## [2.19.21] — 2026-12-06

### Improved
- **Finder UI: 10-per-Page Pagination, Context-Aware DDL Bar & Personal Source Manager**:
  - Added client-side pagination to Finder results (**10 items per page** by default with `10 / 25 / 50 / All` selector) and raised custom torrent source extraction limit up to 40 pages per search.
  - Automatically hides DDL options (`site:` / RSS bar) when **Magnets & Torrents** mode is selected.
  - Replaced masked input with clear, editable/deletable personal torrent source rows in *Settings > 4. Finder* and interactive edit/delete pills directly in the *Search* tab (stored strictly in local `finder_config.json`).

## [2.19.20] — 2026-12-06

### Added
- **Private Configurable Torrent Sources (`torrent_sources`) in Finder**:
  - Added a masked input field (with `👁️` reveal toggle) under *Settings > 4. Finder* (and `OMNISYM_TORRENT_SOURCES` env var) for private `{query}` search URL templates (stored strictly locally in `finder_config.json`, never sent to public search engines).
  - Added a discreet **`🔒 Private sources`** toggle in the *Search* tab (shown only when configured) with automatic `magnet:` / `.torrent` extraction in **Torrent** and **All** modes via `fetch_custom_torrent_source_pages()`.

## [2.19.19] — 2026-12-06

### Fixed
- **Retry & Resume Timers Reset for Failed/Paused Torrents**:
  - Reset `last_progress_ts`, `last_downloaded_bytes`, `metadata_since`, `deleted_on_ad`, and stale `is_debrided`/`debrid_cached` flags inside `qb_torrents_retry()` and `qb_torrents_resume()`.
  - Fixes immediate `Timeout téléchargement (15 min)` / `Timeout métadonnées` re-triggering right after clicking **Retry** on a failed torrent.

## [2.19.18] — 2026-12-02

### Added
- **Interactive Telegram Dead-Links Notifications**:
  - Always includes an **`[IMDb]`** link for every dead link listed in the alert (direct `/title/tt.../` URL when known, or automatic cleaned-title search `/find/?q=...` fallback).
  - Added direct link to the **OmniSym Media Library** tab (`/?tab=scanner`) with automatic URL detection or optional **`omnisym_public_url`** setting (*Settings > 9. Telegram Notifications*), plus `?tab=` startup routing in the Web UI.
  - Added interactive inline action buttons directly on the notification (**`🗑️ Purge`** / **`🔍 Search (*arr)`** + **`📁 OmniSym Media Library`**) handled in real time via `callback_query` in `run_telegram_listener()`, updating the alert message in place with optional `*arr` cleanup follow-up.

## [2.19.17] — 2026-12-01

### Added
- **Multi-Source (`site:`), Public RSS Feeds & Automated HTML Renderer Fallback in Finder**:
  - Added support for comma-separated target domains in `site_filter` (e.g. `rapidgator.net, 1fichier.com`) with clickable quick-toggle chips below the field (in both **Search** tab and **Settings > 4. Finder**) and default persistence.
  - Added optional **RSS Source Feeds (`rss_feeds`)** setting in Finder & Settings (active in DDL and All modes): queries public XML RSS feeds (page 1 up to `?paged=3`), filters `<item>` entries locally by `<title>` keywords, and extracts thumbnails (`<content:encoded>` / `media:thumbnail`) plus any direct hoster links.
  - **Automated External HTML Renderer Fallback (`trawl_url`)**: automatically falls back to the local HTML rendering service (`http://127.0.0.1:8191/v1` by default, configurable via `TRAWL_URL` / `finder_config.json`, throttled to 2 concurrent requests) whenever direct page access returns HTTP 403/503 or when resolving RSS article URLs to extract hidden hoster links.
  - **Targeted Download Block & Hoster Filtering**: prioritizes `<div id="download">` containers before full-page scanning, adds `filejoker.net` to `DIRECT_HOSTER_DOMAINS`, normalizes `rg.to` short links, and ignores non-downloadable `k2s.cc` / `keep2share.cc` `/preview/` embed URLs.
  - **Graceful Source Page Fallback**: keeps RSS items and inaccessible/protected pages without extractable direct links in the main results list instead of discarding them, showing a distinct `🌐 Source Page` or `📡 RSS` badge, thumbnail preview, snippet, and an **« Open page ↗ »** button.

## [2.19.16] — 2026-12-01

### Improved
- **Extended Disk Monitoring to Media Library & `*arr` Service Paths**:
  - `get_disk_usage_info()` now also monitors distinct storage volumes used by `media_scan_paths` and absolute *Services* subpaths (deduplicated per filesystem `st_dev`).
  - Automatically skips `rclone` cloud mounts (`fuse.rclone` / `rclone_mount_dir`) via `_is_rclone_mount()` to prevent false readings and alerts.

## [2.19.15] — 2026-12-01

### Added
- **Free Disk Space Monitoring & Configurable Threshold Alert**:
  - Real-time display of free space, used space, total capacity, and usage bar for OmniSym storage volumes (DL directory, DDL directory, `/data`) under *Settings > 10. Performance & System* via `GET /api/system/disk` and `get_disk_usage_info()`.
  - Configurable minimum free space alert threshold in GB (`disk_free_threshold_gb` / `DISK_FREE_THRESHOLD_GB`, default: `20` GB, `0` = disabled) with instant live threshold preview.
  - Global top alert banner in the Web UI and inline System warning whenever a monitored volume drops below the threshold.
  - Background periodic monitor (`run_periodic_disk_monitor`) with a dedicated Telegram alert toggle (`telegram_notify_disk_space`) under *Settings > 9. Telegram Notifications*.

## [2.19.14] — 2026-12-01

### Changed
- **Replaced Dead-Links Checker with Periodic Fast Library Scan**:
  - Removed the non-working manual *"Dead links only (0.5s)"* button (`POST /api/scanner/quick_check`), `check_dead_links_fast()`, and the old periodic dead-links checker (`dead_links_check_interval`).
  - Added an automatic periodic incremental fast library scan (`run_periodic_quick_scanner`, every **60 minutes** by default via `AUTO_SCAN_INTERVAL`), with integrated `auto_research_dead_links` handling during scans.
  - Added a configurable minute interval field (default `60`, `0` = disabled) under *Settings > 6. Automation & Cleanup*.
- **Update Check on App Open**:
  - Opening the app now performs a live GitHub version check (`force=true`) whenever automatic update checks are enabled, instead of waiting for the 1-hour server cache to expire.

## [2.19.13] — 2026-12-01

### Improved
- **Update Available Logo Next to OmniSym**:
  - Added a dedicated SVG update logo (circular upgrade arrow icon + glowing indicator dot) next to OmniSym and the version badge whenever a newer release is available, with light/dark theme and sidebar layout support.

## [2.19.12] — 2026-12-01

### Added
- **Option to Disable Automatic Update Checks**:
  - Added an *"Automatically check for OmniSym updates (notification popup)"* checkbox under *Settings > System > About & Version* (backed by `check_updates_enabled` / `CHECK_UPDATES_ENABLED`, enabled by default).
  - When disabled, OmniSym skips automatic startup and periodic GitHub version checks and popups, while still allowing manual checks via the *"Check for updates"* button.

## [2.19.11] — 2026-12-01

### Added
- **Update Notification Popup & In-App Self-Updater (`app/updater.py`)**:
  - Automatic GitHub version check (1h cache + manual *"Check for updates"* button in *Settings > System > About & Version*) with a clickable header badge when a new release is detected.
  - Dedicated update popup modal displaying current vs. available version, detected install environment, and changelog notes extracted from `CHANGELOG(.fr).md`, with *"Ignore this version"* and *"Later"* options.
  - **1-Click Update ("Update and restart")** supporting all setups:
    - **Bare-Metal (Linux `systemd` / `start.sh`, Windows, macOS)**: updates via `git pull --ff-only` (or pure-Python GitHub `main.zip` archive extraction when installed without `.git`), installs updated `requirements.txt` dependencies, and triggers a clean self-restart with automatic UI reload.
    - **Docker**: supports 1-click self-update + automatic container restart when app mounts are writable, and cleanly detects read-only (`:ro`) containers to offer a copy-ready host command (`git pull && docker compose restart`).
- **Docker Compose & Update Guide**:
  - Removed `:ro` mount flags in [docker-compose.yml](docker-compose.yml) (and [README.md](README.md) / [README.fr.md](README.fr.md)) and added an *Updating OmniSym* section covering both Docker and Bare-Metal setups.

## [2.19.10] — 2026-12-01

### Added
- **Dead Links Checkbox Selection & Batch Actions (Library & Links)**:
  - Added individual row checkboxes and a select-all header checkbox (`#dead-chk-all`) in `#dead-links-table`, along with a `☑ Select all` / `☐ Uncheck all` toggle button (`#btn-select-all-dead`).
  - Added targeted batch actions for checked dead links: **Purge selected (N)** (with optional removal in Radarr / Sonarr / Whisparr and orphaned provider magnets cleanup) and **Retrigger selected in *arr & Purge (N)**.
  - Added optional `paths` filtering on `POST /api/scanner/research_all_dead` and guarded `clean_dead_symlinks` against accidental full wipe on empty path lists.
  - Added visual row highlighting (`.dead-row-selected`), selection preservation across refreshes, and full EN/FR translations.

### Improved
- **Clean Vertical Mobile Navigation Menu**:
  - Streamlined smartphone navigation (`<= 820px`): tapping `☰ Menu` expands navigation tabs cleanly in a vertical list directly beneath the topbar without sliding drawers or redundant mobile layout switches (desktop Top/Side layout setting remains dedicated to larger screens).

## [2.19.9] — 2026-11-30

### Added
- **Customizable Navigation Menu Layout (Top bar or Sidebar)**:
  - Added an option in *Settings > Styles & Display* to choose the main menu layout: **Top Menu** (classic header bar) or **Side Menu** (vertical sidebar).
  - Added a quick-toggle button (`🗂️`) in header tools to switch instantaneously between top and side layouts without reloading.
  - In sidebar mode on desktop, navigation displays as an ergonomic sticky sidebar with reinforced active states, logo & status on top, and bottom-pinned utilities (theme, language, layout toggle).
  - Automatic persistence in `config.json` and instant client-side sync via `localStorage`.

### Improved
- **Clean Smartphone Experience with Mobile Hamburger Menu Button (☰)**:
  - On smartphones and small screens (<= 820px), navigation tabs no longer clutter the viewport: header is compact with logo, status, theme button, and dedicated hamburger button (`☰ Menu`).
  - Tapping the hamburger button reveals a clean navigation drawer/dropdown with blurred backdrop:
    - In *Side Menu* mode: smooth slide-in drawer from the left.
    - In *Top Menu* mode: smooth slide-down panel from the topbar.
  - Automatic menu close upon tab selection, backdrop tap, Escape key, or close button `✕`.

## [2.19.8] — 2026-11-30

### Fixed
- **Whisparr Media Page Link in Wanted Tab**:
  - Corrected media card URL target for Whisparr instances (`arr_web_url`): now redirects to `/site/*` instead of `/series/*`.

## [2.19.7] — 2026-11-30

### Improved
- **Dynamic *arr Services Listing in Dead Links Auto-Research Option**:
  - The automation toggle in *Settings > Automation* now dynamically renders your configured *arr services between parentheses (e.g. `(Radarr, Sonarr, Whisparr)`).
  - Real-time client-side synchronization: any instance added, renamed, or removed in the Services tab updates the label immediately without page refresh.
  - Full localization support for both French and English.

## [2.19.6] — 2026-11-30

### Added
- **Discreet, Automatic & Ultra-Fast Library Dead Links Monitoring**:
  - **Lightweight Periodic Background Task (0% CPU)**: Discreet background checks without server load or impacting media servers. Reuses incremental `mtime` folder cache so unchanged directories are never re-scanned.
  - **Zero Unnecessary Network Requests**: Checks symlinks against local `rclone` mount directory in memory (&lt; 0.5s). *arr and AllDebrid APIs are only queried if authentic dead links are found.
  - **Quick Action Button in UI**: Added `⚡ Dead links only (0.5s)` in the Library tab for instant health checks without triggering a heavy metadata scan.
  - **Configurable Interval in Settings**: New control in *Settings > Library & Links* to choose check frequency (Disabled, Every hour, 2h, 6h — recommended, 12h, or 24h).
    - **Full Automation Option for *arr Search**: Added a toggle in *Settings > Automation* to automatically trigger replacement search in Radarr, Sonarr, or Whisparr and purge dead symlinks upon detection without manual intervention.
  - **Targeted Telegram Alerts**: Instant notification when newly broken symlinks are detected.

## [2.19.5] — 2026-11-30

### Changed & Improved
- **Settings Sub-menus Reorganization & Dedicated Search & Finder Page**:
  - **Dedicated "🔍 Search & Finder" Sub-menu**: Added an independent settings sub-page (`#setpage-finder` / `#snav-finder`) housing all unified search settings (default search mode, multi-engine checkboxes, hoster domain `site:` filter, SafeSearch and region options, scrape quotas, and timeout).
  - **Logical Relocation of Wanted Tab Settings**: Moved the default Wanted instance setting (`wanted_default_instance`) from Appearance to **Services (*arr)** where it naturally belongs.
  - **Clean & Focused Appearance Page**: "Styles & Display" is now strictly dedicated to visual options (Dark/Light theme, language switcher, privacy toggle for last download name, and navigation tab visibility checkboxes).
  - **Bidirectional Dynamic Sync**: Default search mode remains seamlessly synchronized across the Finder search bar, Settings page, browser `localStorage`, and server configuration.
  - **Harmonized Navigation & Section Numbering**: All 10 settings sub-pages are now consistently sequenced and numbered from 1 to 10 in both French and English.

## [2.19.4] — 2026-11-30

### Added
- **Default Search Mode Retention in Finder**:
  - **Automatic Instant Persistence**: Selecting any mode in the Finder search bar (🧲 Magnets & Torrents, 🔗 DDL Links, or ⚡ All) is instantly remembered locally (`localStorage`) and saved to the backend (`/api/finder/config`).
  - **Configurable in Settings**: Added a selector in *Settings > Appearance & Navigation Tabs* to pick the permanent default mode.
  - **Non-destructive Contextual DDL Search**: Triggering "Search DDL" from the Wanted tab performs a targeted hoster search without altering your permanent default preference.

## [2.19.3] — 2026-11-30

### Fixed
- **Wanted (*arr) Total Records Count & Pagination**:
  - Fixed total records count in `/api/wanted/items` by extracting the authentic `totalRecords` field from *arr APIs (Whisparr, Radarr, Sonarr...) instead of capping to the current page size (`pageSize`).
  - Whisparr now accurately reports all 264 missing episodes/scenes (instead of falsely displaying 30).
  - Multi-page pagination navigation (Page 1, 2, 3...) is now fully working across all records.

## [2.19.2] — 2026-11-30

### Fixed
- **Critical Wanted Tab Fix**:
  - Removed global variable scope collision (`SyntaxError: Identifier 'esc' has already been declared`) that was causing browsers to silently abort `wanted.js` execution at startup.
  - Streamlined event listeners and added verbose console debugging diagnostics in the browser.
  - Bumped static assets cache strings to `v=2.19.5` forcing browsers to immediately fetch updated scripts.

## [2.19.1] — 2026-11-30

### Fixed
- **Wanted Tab**: Fixed a JavaScript syntax issue in `wanted.js` that was preventing the script from parsing, restoring full functionality to the Wanted tab, refresh, and resync actions.

### Added
- **Queue (Index) — State Grouping & Sorting**:
  - **Distinct Status Segregation**: Clear separation between active local transfer (`📥 Local copy`), queued downloads waiting for slots (`⏳ Queued`), cloud debriding (`☁️ Cloud debriding`), errors, and completed transfers.
  - **Dedicated Queue Filters**: Added `Local copy` and `Queued` filters with real-time live counts in the queue dropdown.
  - **Streamlined Status Grouping**: Polished section hierarchy (Local copy → Queued → Cloud debriding → Failed → Paused → Completed).
  - **Explicit Status Sorting**: Added ascending (`⚡ Status (Copying → Queued → Cloud)`) and descending options to the sort selector.
  - **Cache Busting**: Bumped asset cache versions (`v2.19.4`) ensuring immediate browser adoption.

## [2.19.0] — 2026-11-30

### Added
- **New Unified "Wanted *arr" Tab (`🎯 Wanted *arr`) with Direct & DDL Searches**:
  - **Multi-Instance Centralized View**: Displays missing media (`Missing`) or cutoff unmet items (`Cutoff Unmet`) across all configured instances (Radarr, Sonarr, Whisparr, Lidarr, Readarr).
  - **Direct *arr Search Trigger**: 🔍 **"Search *arr"** button on each media card to instantly trigger automatic indexer searches (`MoviesSearch`, `EpisodeSearch`, etc.) on the target instance with live visual feedback.
  - **Batch Search**: Multi-selection checkboxes with a single-click "Search Selected" button to launch searches across multiple missing items at once.
  - **1-Click Integrated DDL Search**: 🌐 **"Search DDL"** button on each card instantly switches to the Finder tab with the title, year, or season/episode prefilled in DDL mode, running an instant search across direct download hosters (1fichier, Rapidgator, etc.) ready for AllDebrid unmasking.
  - **Integrated Poster Proxy (`/api/wanted/poster`)**: Automatic fallback to local streaming proxy for cover art when direct TMDb / TVDb / ThePornDB links are not directly reachable from client browsers.
  - **Filters & Responsive Pagination**: Instant instance switcher (*All* or specific), status filter (*Missing* / *Cutoff Unmet*), live search filter input, and smooth pagination.
  - **Default Service Selection & State Retention**: Configurable dropdown in *Settings > Appearance* allowing users to define which service is displayed by default when opening Wanted (*All instances*, *Radarr*, *Sonarr*, *Whisparr*...), combined with automated retention of the last active filter.
  - **Live Refresh & *arr Queue Resync**: 🔄 **"Refresh"** button with animated status indicator, along with an ⚡ **"Resync *arr"** action dispatching `RefreshMonitoredDownloads` commands to *arr services to instantly recalculate downloaded and missing media states.
  - **Customizable Navigation Visibility**: Enable or disable the Wanted tab from *Settings > Interface & Appearance*.

## [2.18.1] — 2026-11-30

### Added
- **Application Version Display & Direct GitHub Repository Link**:
  - Added an interactive version badge (`v2.18.1`) in the top navigation header pointing directly to `https://github.com/billouetaudrey/omnisym`.
  - Added a clean application footer with version info and GitHub repository link.
  - Added an "About & Version" diagnostic section in Settings (*Performance & System*).
  - Synchronized static asset cache-busting (`?v=2.18.1`) to ensure browsers automatically receive updated stylesheets and scripts.

## [2.18.0] — 2026-11-29

### Added
- **Timeout Management & Automatic Failure for Stalled Magnets / Torrents**:
  - **Release Title Protection**: Prevents legitimate release names from being overwritten by raw hex hashes when a Debrid provider is still fetching metadata.
  - **Magnet Metadata Timeout (`magnet_timeout`)**: Detects magnet links stuck waiting for metadata (names remaining raw hashes with 0 seeders) and transitions them to error upon timeout expiration (default: 300s = 5 min, configurable or 0 to disable).
  - **Stalled Torrent Timeout (`stalled_timeout`)**: Detects torrents with no progress or 0 seeders on Debrid and transitions them to error (default: 900s = 15 min, configurable or 0 to disable).
  - **Fail Uncached Torrents Option (`fail_uncached`)**: Immediately flags uncached torrents as errors in *arr to force automated searching for cached alternatives (rdtclient behavior).
  - **Accurate qBittorrent State Emulation**: Reports authentic qBittorrent states (`metaDL` for metadata acquisition, `stalledDL` for stalled transfers, `error`, and actual `num_seeds`) instead of disguising dead torrents under a fake `downloading` state with 1 seeder.
  - **Automated Alternative Release Search in Radarr/Sonarr**: By broadcasting `error` status, *arr's *Failed Download Handling* triggers automatically, blacklists the dead release, purges the queue item, and searches for an alternative healthy release.
  - **Automatic Debrid Cloud Cleanup**: Automatically deletes failed torrents from the Debrid provider to prevent queue congestion.
- **Enhanced Media Library Scanner & Direct IMDb / TheTVDB / TMDb Integration**:
  - **Smart Media Matching**: Cross-references broken symlinks and cloud magnets against Radarr, Sonarr, and Whisparr media libraries using file system paths and normalized title (+ year) matching.
  - **Multi-Source Identifier Extraction**: Extracts and caches IMDb IDs (including regex extraction from filenames), TheTVDB, and TMDb IDs.
  - **Clickable Media Badges in Web UI**: Adds direct interactive links to IMDb, TheTVDB, and TMDb on broken symlink cards and cloud magnet groups.
  - **Alternative Release Search Action**: Quick search button for unlinked broken media directly from the scanner dashboard.
  - **Metadata Links in Telegram Notifications**: Embeds clickable `[IMDb]` and `[TVDb]` links next to reported broken items in Telegram scanner alerts.

## [2.17.0] — 2026-11-27

### Added
- **Dynamic CPU Auto-Detection & Intelligent System Resource Throttling**:
  - Added `get_auto_cpu_threshold()` helper detecting available CPU cores (`os.cpu_count()`) to automatically assign the optimal load limit (60% for 1-2 cores, 70% for 4 cores like Intel N100, 75% for 6-8 cores, 80% for 12+ cores).
  - Default `Auto` mode (`0`) dynamically adapts to machine specifications out-of-the-box.
  - Relocated system protection controls to the dedicated **9. Performance & System** sub-page (`setpage-system`).
  - Added user-friendly dropdown selector indicating real-time CPU core count and auto-calculated threshold, with manual override presets (50%, 60%, 65%, 70%, 75%, 80%, 90%).

## [2.16.0] — 2026-11-27

### Added
- **System Resource Protection During Transfers (CPU, RAM & I/O)**:
  - **Zero RAM Bloat**: Active, continuous Linux Page Cache eviction via `os.posix_fadvise(..., POSIX_FADV_DONTNEED)` every 4MB of data written to disk, preventing artificial RAM ballooning and dirty buffer exhaustion.
  - **Disk I/O Freeze Prevention**: Sequential hardware readahead (`POSIX_FADV_SEQUENTIAL`) and smoothed write buffers eliminating kernel dirty writeback storms that stall media players (Plex, Jellyfin).
  - **75% Syscall & CPU Reduction**: Upgraded chunk transfer size from 256KB to 1MB, slashing context switches and syscall overhead during multi-gigabit transfers.
  - **Lowered Scheduling Priority (`nice +10`)**: Transfer threads yield CPU cycles to critical system processes (Plex transcoding, Docker daemons, OS).
  - **Adaptive CPU Load Throttling**: Lightweight `/proc/stat` reader (`CPULoadMonitor`) triggering gentle progressive micro-pauses (5ms to 25ms) when system-wide CPU utilization exceeds the configured threshold.

## [2.15.0] — 2026-11-27

### Added
- **Lifecycle Download Size Display (*Before, During, After*)**:
  - **Before** (*Queued, Resolving, Rclone checking*): Shows total expected payload size badge next to release title and under progress bar (`📦 X.XX GB`).
  - **During** (*Downloading, Copying*): Displays live transferred bytes against total payload with real-time percentage (`📥 X.XX GB / Y.YY GB (ZZ%)`).
  - **After** (*Completed, Paused*): Displays saved final size with dedicated status indicators (`💾 X.XX GB`).
  - Full SSR (Server-Side Rendering) integration and unified support in the Direct Download (DDL) table.
  - Localized binary units (`B, KB, MB, GB, TB` in English, `o, Ko, Mo, Go, To` in French).
- **Live Updating Telegram Progress Notifications (`editMessageText`)**:
  - Real-time download monitoring directly in Telegram without notification alert buzzer spam.
  - Dynamic ASCII progress bar: `[██████░░░░] 60%` showing downloaded size, live speed, elapsed time, and ETA.
  - Throttled update rate (every 4-5 seconds or upon >= 10% progress jump) fully compliant with Telegram Bot API limits.
  - In-place completion editing: Seamlessly updates the existing progress message into `✅ OmniSym — Transfer Completed` with final statistics.
  - Configurable `telegram_notify_progress` toggle in Settings > Telegram.

## [2.14.0] — 2026-11-27

### Added
- **Subfolder Download Organization (Automatic & Manual)**:
  - Option to automatically download torrents, magnets, and DDL links into subfolders matching release names (`subfolder_mode: auto`) or custom subfolders (`subfolder_mode: manual`).
  - Integrated into manual upload modal, DDL dedicated view, Settings default profiles, and qBittorrent WebAPI (`/api/v2/torrents/add`).

## [2.13.0] — 2026-11-26

### Added
- **Bilingual *arr API Error Diagnostics & Robustness**:
  - Full English and French localization for all *arr connection diagnostics, connectivity testing, and error descriptions (Radarr, Sonarr, Whisparr, Lidarr, Readarr).

## [2.12.0] — 2026-11-25

### Added
- **Interactive *arr API Connection Testing (`/api/settings/test-arr`)**:
  - Added dedicated test button `🧪 Test API Keys` directly in Settings > Services > *arr Connections.
  - Interactively verifies connectivity and authentication with all configured instances (Radarr, Sonarr, Whisparr, Lidarr, Readarr) and reports application name and version.
  - Provides clear diagnostic feedback per instance (Success with app version, connection error, or invalid API key).

## [2.11.0] — 2026-11-25

### Added
- **Dynamic *arr Services Management (`arr_instances`)**:
  - Replaced hardcoded Radarr/Sonarr/Whisparr settings with a fully dynamic *arr instance list in Settings and Onboarding.
  - Users can dynamically add (`+ Add *arr Service`) and remove instances (`✕`), supporting multiple instances of the same service (e.g. Radarr 4K, Sonarr Anime, Radarr 1080p, Whisparr, Lidarr, Readarr).
  - Configurable properties per instance: Service Type, Custom Name/Label, Instance URL, and API Key.
  - The Media Library scanner dynamically queries all registered instances, maps broken symlinks with instance labels, and directs automated re-trigger searches to the exact corresponding *arr instance.
  - Retained full backward compatibility with legacy `radarr_url`, `radarr_api_key`, `sonarr_url`, `sonarr_api_key`, `whisparr_url`, `whisparr_api_key`.

## [2.10.0] — 2026-11-25

### Added
- **Configurable Ignored File Extensions (`ignored_exts`)**:
  - Added new configuration setting `ignored_exts` (default: `.nfo,.jpg,.jpeg,.png,.txt,.exe,.html,.url,.lnk,.website`) allowing users to exclude unwanted file formats from physical copies and symlinking.
  - Files matching ignored extensions are filtered out during folder mount discovery, single-file checks, and final materialization, preventing unwanted clutter (metadata, samples, trackers, image thumbnails) in media directories.
  - Added configuration field in Settings and Onboarding modal with English and French translations.
  - Persisted in `state.json` and configurable via environment variable `IGNORED_EXTS`.

## [2.9.2] — 2026-11-25

### Added
- **Live Elapsed Time and Estimated Remaining Time (ETA) Display**:
  - Dynamically calculates and displays elapsed time (`⏱️ Elapsed: Xm Ys`) and estimated remaining time (`⏳ Remaining: Xh Ym`) under progress bars for active local copies and cloud downloads.
  - Added cumulative elapsed time and remaining time badges directly in the queue group header rows (`Téléchargements / Transferts en cours`, `Débridage cloud en cours`).
  - Added global live remaining ETA inside the topbar status indicator (`#api-sub`).
  - Formats durations adaptively with day, hour, minute, and second units (`d`, `h`, `m`, `s`).
  - Integrates session storage persistence to preserve elapsed time tracking across page reloads.
- **Progressive Auto-Retries for Rclone Mounted Releases**:
  - Implemented an escalating backoff retry schedule (10s, 20s, 30s, 60s, 120s, 180s — 7 minutes total) when a torrent is completed on the debrid provider (`statusCode == 4`) but not yet indexed in the local rclone VFS mount (`/mnt/alldebrid/magnets`).
  - Eliminates premature error states and false timeouts previously caused by rigid 60s static timeouts.
  - **Proactive Rclone VFS Cache Invalidation**: Automatic calls to the rclone Remote Control (RC) API (`POST /vfs/refresh`) for the `magnets` directory before each scheduled retry and on manual resumption, forcing rclone to refresh its WebDAV directory cache without delay.
  - **Interactive Countdown & Progress Badges in Queue**: Displays the live retry attempt and remaining seconds countdown inside the status badge (`⏳ Waiting for rclone (attempt X/6 • in Ys)`).
  - **Fuzzy & Resilient Folder Matching**: Added normalized release name matching (`simplify_name`) ignoring minor punctuation, dot/space differences, and bracket variations between the torrent metadata and the mounted filesystem.
  - **Instant Reset on Manual Resume/Retry**: Resuming or retrying an item resets retry attempts and immediately triggers a VFS refresh in the background.
  - **Rclone RC API Configuration**: Added configurable `rclone_rc_url` setting with live status feedback during the connection test.

### Fixed
- **Worker Coroutine Crash on Startup**:
  - Fixed missing `Optional` import in `app/worker.py` that caused a silent `NameError` crash inside `background_worker` on Python 3.12.
  - Added robust task done callbacks in `main.py` lifespan to log any unhandled background task exceptions.
- **Queue Status Text for Cached/Ready Debrided Torrents**:
  - Added `st_init_transfer` status label ("Initialisation transfert...") preventing fallback to "Débridage en cours..." when a debrided release is queued for transfer.
- **Resilient UI Auto-Refresh & PWA Cache Invalidation**:
  - Implemented an `AbortController` 8-second request timeout in `refreshQueue` preventing `isFetching` lockups on slow or pending requests.
  - Wrapped queue row rendering and header status updates in protective `try...catch` blocks.
  - Fixed variable scope reference error in DDL table rendering.
  - Bumped PWA service worker cache name to `omnisym-pwa-v2` and asset query versioning to `?v=2.8` to force clean cache updates.
- **Fix upload crash for manual .torrent files**:
  - Resolved `cannot access local variable 'raw_url' where it is not associated with a value` error occurring when uploading standalone `.torrent` files in the web UI without accompanying magnet links.
  - Automatically generates a synthetic magnet URI (`magnet:?xt=urn:btih:...`) allowing future retries of uploaded torrents.
- **Concurrent Transfers and Multi-Part Torrents (Part 1, Part 2) Handling**:
  - **Support for AllDebrid ID-Suffixed Mount Folders**: Automatically matches folders named `<title> (<ad_id>)` created by AllDebrid when multiple torrents share the exact same release title.
  - **Hash-Isolated Temporary Files**: Names temporary `.part` files using the torrent's short hash (`.<name>.<hash>.part`), preventing accidental overwrites or file deletions when concurrent torrents share the same folder or release name.
  - **Destination Path Concurrency Lock**: Automatically queues transfers targeting the exact same destination directory to serialize execution and eliminate write collisions.
  - **Deduplication of Already Completed Files**: Skips re-copying existing files that already match the source file size, allowing smooth merging of complementary multi-part releases into a single target directory.
  - **Recursive Parent Directory Creation**: Added `dst.parent.mkdir(parents=True, exist_ok=True)` preventing `[Errno 2] No such file or directory` errors.

## [2.9.1] — 2026-11-23

### Added
- **Remember Choice in Deletion Options**:
  - Added "Remember my choice" checkbox in the deletion confirmation modal (`#del-modal`).
  - Persistent `localStorage` storage for the user's deletion preferences ("Also delete local files / symlinks" and "Also delete magnet on AllDebrid").
  - Automatically pre-selects the saved choices whenever the deletion dialog is opened.
- **Alternative Finder Search for Errored Magnets and Downloads**:
  - Added dedicated `🔍 Search` action button and inline clickable magnifying glass next to the filename for any torrent or DDL download in `error` state in the queue.
  - Automatically switches to the Multi-Engine Finder tab, pre-fills the cleaned release title, and initiates a search with one click to find replacements.
  - Also integrated into the Media Library & Links tab for dead/errored provider magnets (`statusCode > 4`) and unlinked dead symlinks.

### Fixed
- **Smart Media Library Filtering & Exclusion of In-Progress or Non-Scanned Downloads**:
  - **In-Progress Download Exclusion**: Magnets with AllDebrid status `< 4` (0 = processing, 1 = downloading, 2 = compressing, 3 = uploading) or active local transfers are no longer displayed in the Media Library tab. They remain strictly in the Queue tab and are no longer mistakenly tagged as "Not Symlinked".
  - **Strict Adherence to Configured Media Library Scan Folders (`media_scan_paths`)**: Torrents associated with services/categories outside the media library (e.g. Whisparr, Torrent-Direct, direct download folders outside the scanned paths) are excluded from media library magnets and duplicates analysis.
  - **Accurate Statistics & Badges for "Not Symlinked" Items**: Only completed (`statusCode == 4`) and valid magnets missing from local media storage receive the "Not Symlinked" badge and count. Provider errors/expired items are cleanly isolated under "Dead API".
  - **Interactive Filter Cleanliness**: The "Not Symlinked" filter button now solely displays valid unlinked items, preventing dead/expired provider items from cluttering the view.

## [2.9.0] — 2026-11-22

### Added
- **Live Search Bar in Queue**:
  - Real-time text search input with quick clear button (`✕`) integrated directly into the queue controls bar.
  - Multi-attribute filtering (filename, category, hash, AllDebrid ID, save path).
  - Seamlessly integrates with status filters, sorting, and collapsible groups (only groups with matching items remain visible).
  - Retains input focus and state across background 2-second polling cycles without cursor interruptions.
- **Search Alternative Button for Items Under Cloud Debriding**:
  - Dedicated `🔍 Search` button in action column and inline magnifying glass icon next to the title for files currently undergoing cloud debriding or DDL.
  - Automatically switches to the Multi-Engine Finder tab, pre-fills the cleaned title, and triggers an immediate multi-engine search to find alternative releases or direct links in one click.
- **Mobile & Desktop Sort Dropdown Menu**:
  - Added dedicated `Sort:` select menu in the queue controls bar (Status & Speed, Speed fastest/slowest, Name A-Z / Z-A, ID newest/oldest, Category A-Z / Z-A).
  - Enables full sorting capability on mobile/touch screens where table column headers are hidden in favor of responsive cards.
  - Automatically and bidirectionally synchronized with desktop column header clicks and persisted in `localStorage`.
- **Interactive Click-to-Sort Table Headers (ID, Name, Category, Speed, Status)**:
  - Clickable column headers with active sort direction indicators (`▲` ascending / `▼` descending) and one-click toggle.
  - Multi-criteria sorting: by **Status** (combined with progress), by **Speed / Rate** (highest throughput first), by **Name** (alphabetical A-Z / Z-A), by **ID** (AllDebrid numeric / hash), and by **Service / Category**.
  - Persistent sorting preferences saved in `localStorage` across 2-second background polling cycles and page reloads.
  - Sorting seamlessly applied both inside individual collapsible accordion groups and in flat table view.
- **Real-Time Speed Metrics (Per-Debrid Item & Global Totals)**:
  - **Individual Debrid Speed Badge**: displays real-time speed badges directly beside the category tag (`☁️ X.X MB/s` for cloud debriding on AllDebrid, `📥 Y.Y MB/s` for local disk downloads).
  - **Cumulative Speed per Category & Group**: displays live aggregate speed inside each collapsible category header (`📁 Category: tv-whisparr [41] [⚡ 75.9 KB/s]`) and status group.
  - **Global Bandwidth Indicators**: dual real-time indicators in the toolbar tracking total AllDebrid cloud debrid bandwidth and total local download throughput.
  - **Live Speed Forwarding to *Arr Suite**: real-time download speeds are now reported via the qBittorrent API router to Radarr, Sonarr, and Whisparr.
- **Force Refresh Button (Arr / Debrid)**:
  - Added dedicated `🔄 Refresh (Arr / Debrid)` button in the queue toolbar.
  - Triggers immediate status queries to the Debrid provider for all active torrents without waiting for the background worker polling interval.
  - Automatically sends `RefreshMonitoredDownloads` commands to configured Radarr, Sonarr, and Whisparr instances for immediate completed-download import scans.
- **Full Whisparr Integration in Settings**:
  - Added dedicated Whisparr URL and API key fields in the settings *Arr integration section.

### Changed
- **Strict Separation Between "Downloading" and "Debriding in Progress"**:
  - Torrents still undergoing cloud debrid conversion or BitTorrent caching on provider servers (`is_debrided: false`) are strictly confined to the "Debriding" status and filter, regardless of their configured destination mode.
  - The "Downloading" filter now exclusively contains already-debrided items undergoing active local disk download or transfer.

### Fixed
- **TV Series Duplicate Detection (Season 01 vs Season 02)**:
  - **Priority Season & Episode Preservation**: fixed filename normalization (`normalize_filename`) which previously truncated release names prematurely at the first detected year token (e.g. *One Piece 2023 S01* and *One Piece 2023 S02* were both reduced to *One Piece 2023*, generating a false duplicate).
  - **Multi-Format Standardization**: added robust detection and canonicalization for television patterns (`S01`, `S1`, `Saison 1`, `Season 01`, `S01E02`, `S01-S03`), ensuring distinct seasons and episodes are never incorrectly grouped as duplicates.
- **Retrigger Dead Links in Radarr, Sonarr & Whisparr**:
  - **Fixed Click Unresponsiveness**: resolved JavaScript SyntaxErrors caused by unescaped single quotes/apostrophes in media filenames (e.g. *Guy Ritchie's*, *Marvel's*) by referencing items safely by index instead of inlined paths.
  - **Effective Dead File Deletion Before Search**: explicitly deleted dead file references via Radarr (`DELETE /api/v3/moviefile/{id}`) and Sonarr (`DELETE /api/v3/episodefile/{id}`) prior to sending `MoviesSearch` or `SeriesSearch`, ensuring *Arr registers the media as missing and immediately downloads a replacement.
  - **Whisparr Retrigger Support**: added full Whisparr support for single and bulk dead link retriggering.
  - **Immediate Cache Purge**: automatically removed retriggered dead links from memory and cache upon successful search trigger.
- **Label Typography and Colon Line-Wrapping (`Filter:`, `Group:`, `Sort:`)**:
  - Fixed unwanted colon line-breaks on narrow mobile screens using non-breaking spaces and strict CSS rules (`white-space: nowrap`, `flex-shrink: 0`).
- **Persistent Group Collapsing During Automatic Polling**:
  - Resolved an issue where collapsed accordion groups automatically re-expanded every 2 seconds during the background UI polling cycle.
  - Group collapse state is now strictly preserved in `localStorage` and maintained across re-renders.

---

## [2.8.0] — 2026-11-22

### Added
- **Queue Status Filters in Sleek Dropdown**:
  - Replaced bulky buttons with an elegant, compact dropdown filter menu (**All**, **Downloading**, **Debriding in progress**, **Failed & Errors**, **Completed**, and **Paused**) with real-time counter badges.
- **Collapsible & Expandable Groups (Accordions)**:
  - Foldable sections with animated chevrons and counter badges, grouping items by **Status / Type** (default), **Category**, or **Transfer Mode**.
  - Quick action buttons to **Expand All** and **Collapse All**.
  - One-click group selection button (`☑️`) to select or deselect all items within a specific group.
  - Persistent fold/unfold states across page reloads and polling cycles stored in `localStorage`.
  - Fully responsive mobile layout transforming groups and rows into clean touch-friendly cards.

### Fixed
- **State Dictionary In-Place Mutation on Startup**:
  - Fixed an issue where `torrents_db` was reassigned upon `load_state()`, breaking imported dictionary references in worker and router modules, causing downloads to disappear after container restart.
  - Successfully recovered and synchronized active cloud downloads with Whisparr and AllDebrid.

---

## [2.7.1] — 2026-11-22

### Fixed
- **Automatic Provider Cleanup for Blocklisted or Incomplete Torrents**:
  - Fixed an issue where Sonarr/Radarr's "Blocklist and search" action or deletion of incomplete/un-cached torrents left dead magnets active on the provider account (AllDebrid, RealDebrid, etc.).
  - `/api/v2/torrents/delete` now automatically distinguishes between completed & imported media (preserved to keep active rclone symlinks valid) and incomplete, stalled, errored, or un-imported torrents (immediately deleted on the provider to free up cloud download slots).

---

## [2.7.0] — 2026-11-21

### Added
- **Project Rebranding**: Officially renamed to **OmniSym** (*Omni* = universal all-in-one media orchestrator, *Sym* = instant symlinks & storage symbiosis) to accurately reflect its capabilities beyond mere debriding.
- **Browser Integrations (1-Click & Right-Click)**:
  - **Google Chrome / Chromium Extension (Manifest V3)**:
    - Native browser right-click context menu integration for links and selected text.
    - Quick actions for Default, Symlink (Instant), and Download (Local) modes.
    - Status popup with live server ping, category selection, and instant web app launcher.
    - Native desktop notifications on successful uploads or errors.
    - Direct `.zip` download package available from settings.
  - **Tampermonkey / Violentmonkey Userscript**:
    - Right-click context popup on magnets, torrents, and direct download links (1fichier, Rapidgator, etc.).
    - Automatic `⚡` quick-download badges injected next to magnet links.
    - `Alt + Left Click` instant-send shortcut.
- **Full Progressive Web App (PWA) Support**:
  - Web App Manifest (`manifest.json`) enabling installability as a standalone application on Android, iOS, Windows, macOS, and Linux.
  - Dedicated high-resolution application icons (192x192 and 512x512 PNG, including adaptive `maskable` variants for Android launchers).
  - Lightweight and resilient Service Worker (`sw.js`) with Network-First strategy and App Shell offline caching.
  - Root endpoints `/manifest.json`, `/sw.js`, and `/favicon.ico` mounted with `Service-Worker-Allowed: /` header and bypassed from authentication blocking.
  - **Native Android Web Share Target**: Integrates directly into Android's native "Share" sheet to receive DDL links, magnets, or `.torrent` files from any app (full MyJDownloader mobile replacement).
  - **Magnet Protocol Handler**: Tapping `magnet:` links opens OmniSym automatically.
  - **Home Screen App Shortcuts**: Quick launcher actions on Android.
- **Bidirectional Telegram Bot Controller**:
  - Background listener allowing remote download submissions directly via Telegram chat.
  - Send or share magnets, DDL links, or `.torrent` files to your private bot from anywhere (works on 4G/5G without VPN or port forwarding); OmniSym queues the download and replies with confirmation.

---

## [2.6.0] — 2026-11-21

### Added
- **Real-Time Debrid Status Indicator**:
  - Displays instant cloud cache status directly in the queue table and mobile cards.
  - `⚡ Cached (Instant)`: Torrent was already cached 100% on provider servers when added.
  - `⚡ Debrided`: File has finished downloading on the provider cloud and is ready.
  - `⏳ Not Cached (Cloud X% • Y sources)`: File is downloading on the provider from BitTorrent peers; displays live progress and active seeders.
  - DDL links automatically display `⚡ Debrided` upon link unlocking.
- **Modular Frontend Architecture**:
  - Split the monolithic `app.js` (3,500+ lines) into 8 clean, specialized functional modules:
    - `i18n.js`: Multilingual dictionaries (EN/FR), provider metadata, language & theme switchers.
    - `queue.js`: Queue rendering, DDL management, formatting utilities, batch actions, and modals.
    - `settings.js`: Sub-navigation, API connection diagnostics, custom directories, and Telegram notifications.
    - `onboarding.js`: Step-by-step interactive setup wizard (steps 1 to 4).
    - `scanner.js`: Media library scanning, broken symlink detection, cloud magnet management, and \*arr auto-search.
    - `finder.js`: Multi-engine web search (Brave, DuckDuckGo, etc.), filters, and 1-click debrid injection.
    - `speedtest.js`: Latency benchmarks and real-time bandwidth tests.
    - `app.js`: Lightweight application entry point, lifecycle events, and polling loops.
- **FastAPI StaticFiles Mount**: Native high-performance serving of all static assets (`/static/`) with HTTP caching and ETags.

### Changed
- Refactored `index.html` to load modular scripts in deterministic order.
- Updated AllDebrid and Real-Debrid provider adapters to return `ready` flags on upload and during status polling.

---

## [2.5.0] — 2026-11-20

### Added
- **Integrated Speedtest & Network Diagnostics**:
  - Measure latency (ping) to AllDebrid datacenters and global DNS nodes directly from the host.
  - Benchmark real download and upload bandwidth in both Mbps and MB/s via `/api/speedtest/run`.
- **Comprehensive Bilingual Documentation**:
  - English `README.md` as primary landing page for open-source community.
  - Dedicated French `README.fr.md`.
  - Added project badges including official Google Gemini attribution badge.
- **Official MIT License**: Created `LICENSE` file.

### Changed
- **Rebranding**: Renamed project across all files and docker services from `PyRDT` to **OmniSym**.
- Improved torrent retry flow: automatically removes stale/failed IDs and re-uploads magnets cleanly to restart resolution.

---

## [2.0.0] — 2026-11-19

### Added
- **Direct Download (DDL) Manager**:
  - Unlock and download files from major hosters (1fichier, Rapidgator, Turbobit, Uptobox, etc.).
  - Dedicated DDL queue and customizable local destination directories.
- **Multi-Engine Finder**:
  - Unified search querying DuckDuckGo, Brave, Google, Bing, Yandex, and Mojeek simultaneously.
  - Filter by magnets, torrents, or direct hoster links with 1-click queue injection.
- **Smart Media Library & Broken Link Scanner**:
  - Sub-2 second incremental cache using file modification timestamps (`mtime`).
  - Automatic broken symlink detection for purged cloud files.
  - Direct integration with Radarr and Sonarr APIs to auto-retrigger missing media searches.
  - Cloud magnet manager to clean up duplicate or orphan cloud torrents.
- **Telegram Notifications**:
  - Instant notifications for completed downloads (with average speed and file size).
  - Alerts for library scan results and provider errors.
- **Modern Responsive Web UI**:
  - Mobile, tablet, and desktop responsive layout.
  - Dark and Light themes.
  - Instant English / French language toggle.
  - Interactive onboarding assistant for first-time setup.

---

## [1.0.0] — 2026-11-15

### Added
- **qBittorrent WebAPI v2 Emulation**: Seamless integration with Sonarr, Radarr, Whisparr, Lidarr, and Prowlarr.
- **Dual Processing Modes**:
  - Instant zero-storage symbolic links (via rclone cloud mount).
  - Real physical local disk downloads with rate-limiting.
- **Multi-Provider Support**: AllDebrid, Real-Debrid, Premiumize.me, Debrid-Link, TorBox, and High-Way.me.
- **Docker & Bare-Metal Setup**: Automated `install.sh` and `docker-compose.yml` support.
