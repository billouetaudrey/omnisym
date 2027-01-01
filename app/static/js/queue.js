
function esc(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function showTab(tab, options = {}) {
  if (typeof closeMobileMenu === 'function') {
    closeMobileMenu();
  }

  const btnTarget = document.getElementById('btn-' + tab);
  if (tab !== 'settings' && btnTarget && (btnTarget.style.display === 'none' || getComputedStyle(btnTarget).display === 'none')) {
    const candidateTabs = ['queue', 'ddl', 'finder', 'wanted', 'scanner', 'settings'];
    for (const c of candidateTabs) {
      const b = document.getElementById('btn-' + c);
      if (b && b.style.display !== 'none' && getComputedStyle(b).display !== 'none') {
        tab = c;
        break;
      }
    }
  }

  currentTab = tab;
  const tabQueue = document.getElementById('tab-queue');
  if (tabQueue) tabQueue.style.display = tab === 'queue' ? 'block' : 'none';
  const tabDdl = document.getElementById('tab-ddl');
  if (tabDdl) tabDdl.style.display = tab === 'ddl' ? 'block' : 'none';
  const tabFinder = document.getElementById('tab-finder');
  if (tabFinder) tabFinder.style.display = tab === 'finder' ? 'block' : 'none';
  const tabWanted = document.getElementById('tab-wanted');
  if (tabWanted) tabWanted.style.display = tab === 'wanted' ? 'block' : 'none';
  const tabScanner = document.getElementById('tab-scanner');
  if (tabScanner) tabScanner.style.display = tab === 'scanner' ? 'block' : 'none';
  const tabSettings = document.getElementById('tab-settings');
  if (tabSettings) tabSettings.style.display = tab === 'settings' ? 'block' : 'none';

  const btnQueue = document.getElementById('btn-queue');
  if (btnQueue) btnQueue.classList.toggle('active', tab === 'queue');
  const btnDdl = document.getElementById('btn-ddl');
  if (btnDdl) btnDdl.classList.toggle('active', tab === 'ddl');
  const btnFinder = document.getElementById('btn-finder');
  if (btnFinder) btnFinder.classList.toggle('active', tab === 'finder');
  const btnWanted = document.getElementById('btn-wanted');
  if (btnWanted) btnWanted.classList.toggle('active', tab === 'wanted');
  const btnScanner = document.getElementById('btn-scanner');
  if (btnScanner) btnScanner.classList.toggle('active', tab === 'scanner');
  const btnSettings = document.getElementById('btn-settings');
  if (btnSettings) btnSettings.classList.toggle('active', tab === 'settings');

  const validTabs = ['queue', 'ddl', 'finder', 'wanted', 'scanner', 'settings'];
  if (validTabs.includes(tab)) {
    try { sessionStorage.setItem('pyrdt_active_tab', tab); } catch (e) {}
    const targetHash = tab === 'queue' ? '' : '#' + tab;
    if (window.location.search || window.location.hash !== targetHash) {
      try {
        window.history.replaceState({}, document.title, window.location.pathname + targetHash);
      } catch (e) {}
    }
  } else if (window.location.search) {
    try {
      window.history.replaceState({}, document.title, window.location.pathname + window.location.hash);
    } catch (e) {}
  }

  if (tab === 'queue' || tab === 'ddl') refreshQueue();
  if (tab === 'finder') {
    const forcedMode = (options && ['torrent', 'hoster', 'both'].includes(options.forcedMode))
      ? options.forcedMode
      : (['torrent', 'hoster', 'both'].includes(window._forcedFinderMode) ? window._forcedFinderMode : null);
    if (forcedMode) {
      const modeSel = document.getElementById('finder_search_mode');
      if (modeSel) {
        modeSel.value = forcedMode;
      }
      if (typeof updateFinderModeUI === 'function') {
        updateFinderModeUI();
      }
      window._forcedFinderMode = null;
      loadFinderSettings(true);
    } else {
      loadFinderSettings(false);
    }
  }
  if (tab === 'wanted') {
    if (typeof initWantedTab === 'function') initWantedTab();
  }
  if (tab === 'scanner') {
    loadScannerData();
    checkScannerStatusOnLoad();
  }
  if (tab === 'settings') {
    requestAnimationFrame(() => {
      const activeNav = document.querySelector('.settings-sidebar .settings-nav-item.active');
      const sb = activeNav ? activeNav.closest('.settings-sidebar') : null;
      if (activeNav && sb && sb.scrollWidth > sb.clientWidth + 2) {
        const br = activeNav.getBoundingClientRect();
        const sr = sb.getBoundingClientRect();
        sb.scrollLeft = Math.max(0, sb.scrollLeft + (br.left - sr.left) - (sr.width - br.width) / 2);
      }
    });
  }
}

function goHome() {
  showTab('queue');
  if (window.location.search) {
    try {
      window.history.replaceState({}, document.title, window.location.pathname);
    } catch (e) {}
  }
}


function formatSize(bytes) {
  if (!bytes || bytes <= 0) return (typeof currentLang !== 'undefined' && currentLang === 'en') ? '0 B' : '0 o';
  const units = (typeof currentLang !== 'undefined' && currentLang === 'en')
    ? ['B', 'KB', 'MB', 'GB', 'TB', 'PB']
    : ['o', 'Ko', 'Mo', 'Go', 'To', 'Po'];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  const safeI = Math.min(units.length - 1, Math.max(0, i));
  return (bytes / Math.pow(1024, safeI)).toFixed(2) + ' ' + units[safeI];
}

function getSizeProgressHtml(item, state) {
  try {
    const total = Number(item.size) || 0;
    const prog = Math.max(0, Math.min(1, Number(item.progress) || 0));
    const downloaded = Math.round(total * prog);
    const pct = Math.round(prog * 100);
    const isDebrided = isItemDebrided(item);
    const isDl = item.transfer_mode === 'download';
    const isTransferActive = state === 'copying' || (state === 'downloading' && (isDl || !isDebrided));

    // Après (Terminé)
    if (state === 'pausedUP' || state === 'stalledUP' || state === 'completed') {
      const finalSize = total > 0 ? formatSize(total) : '--';
      return `<div class="queue-size-line" style="display:inline-flex;align-items:center;gap:4px;font-size:11px;color:#3fb950;font-weight:500;" title="${esc(t('lbl_size_final') || 'Taille finale')}">
        <span>💾</span> <span>${finalSize}</span>
      </div>`;
    }

    // Pendant (Transfert actif : copie, téléchargement ou débridage cloud)
    if (isTransferActive) {
      const dlStr = total > 0 ? formatSize(downloaded) : '--';
      const totStr = total > 0 ? formatSize(total) : '--';
      return `<div class="queue-size-line" style="display:inline-flex;align-items:center;gap:4px;font-size:11px;color:#58a6ff;font-weight:500;" title="${esc(t('lbl_size_progress') || 'Progression')}">
        <span>📥</span> <span>${dlStr} / ${totStr} (${pct}%)</span>
      </div>`;
    }

    // En pause
    if (state === 'pausedDL') {
      const dlStr = total > 0 ? formatSize(downloaded) : '--';
      const totStr = total > 0 ? formatSize(total) : '--';
      return `<div class="queue-size-line" style="display:inline-flex;align-items:center;gap:4px;font-size:11px;color:#d29922;font-weight:500;">
        <span>⏸️</span> <span>${dlStr} / ${totStr} (${pct}%)</span>
      </div>`;
    }

    // Erreur
    if (state === 'error') {
      const totStr = total > 0 ? formatSize(total) : '--';
      return `<div class="queue-size-line" style="display:inline-flex;align-items:center;gap:4px;font-size:11px;color:#f85149;font-weight:500;">
        <span>⚠️</span> <span>${totStr}</span>
      </div>`;
    }

    // Avant (En attente, Résolution, Vérification DL, etc.)
    const expStr = total > 0 ? formatSize(total) : '--';
    return `<div class="queue-size-line" style="display:inline-flex;align-items:center;gap:4px;font-size:11px;color:#8b949e;" title="${esc(t('lbl_size_total') || 'Taille totale')}">
      <span>📦</span> <span>${expStr}</span>
    </div>`;
  } catch (e) {
    return '';
  }
}

const itemStartTimes = {};
try {
  const saved = sessionStorage.getItem('omnisym_item_start_times');
  if (saved) Object.assign(itemStartTimes, JSON.parse(saved));
} catch (e) {}

function saveItemStartTimes() {
  try {
    sessionStorage.setItem('omnisym_item_start_times', JSON.stringify(itemStartTimes));
  } catch (e) {}
}

function formatDuration(totalSeconds) {
  if (totalSeconds == null || isNaN(totalSeconds) || totalSeconds < 0) return '--';
  const sec = Math.floor(totalSeconds);
  const dayUnit = (typeof currentLang !== 'undefined' && currentLang === 'en') ? 'd' : 'j';
  if (sec < 60) return `${sec}s`;
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  if (m < 60) return `${m}m ${s < 10 ? '0' : ''}${s}s`;
  const h = Math.floor(m / 60);
  const remM = m % 60;
  if (h < 24) return `${h}h ${remM < 10 ? '0' : ''}${remM}m`;
  const d = Math.floor(h / 24);
  const remH = h % 24;
  return `${d}${dayUnit} ${remH < 10 ? '0' : ''}${remH}h`;
}

function getTimeInfoHtml(item, state) {
  try {
    const isDl = item.transfer_mode === 'download';
    const isDebrided = isItemDebrided(item);
    const isTransferActive = state === 'copying' || (state === 'downloading' && (isDl || !isDebrided));
    if (!isTransferActive || !item.size || item.size <= 0) return '';

    const nowSec = Math.floor(Date.now() / 1000);
    let startTs = Number(item.ready_since) || 0;
    if (!startTs && itemStartTimes[item.hash]) {
      startTs = itemStartTimes[item.hash];
    } else if (!startTs) {
      itemStartTimes[item.hash] = nowSec;
      startTs = nowSec;
      saveItemStartTimes();
    }

    const elapsedSec = Math.max(0, nowSec - startTs);
    const elapsedStr = formatDuration(elapsedSec);

    let etaSec = Number(item.eta) || 0;
    const currentSpeed = (isDebrided ? (Number(item.dlspeed) || 0) : (Number(item.cloud_speed) || 0));
    if (etaSec <= 0 && currentSpeed > 0) {
      const remainingBytes = Math.max(0, item.size * (1 - (Number(item.progress) || 0)));
      etaSec = Math.floor(remainingBytes / currentSpeed);
    }
    const etaStr = etaSec > 0 ? formatDuration(etaSec) : (currentSpeed > 0 ? '...' : '--');

    const lblElapsed = (typeof t === 'function' ? t('lbl_elapsed') : null) || 'Écoulé :';
    const lblEta = (typeof t === 'function' ? t('lbl_eta') : null) || 'Restant :';
    const tipElapsed = (typeof t === 'function' ? t('tip_elapsed_time') : null) || 'Temps écoulé';
    const tipEta = (typeof t === 'function' ? t('tip_eta_time') : null) || 'Temps restant estimé';

    return `<div class="queue-time-info" style="display:flex;align-items:center;justify-content:flex-start;flex-wrap:wrap;gap:4px 12px;font-size:10.5px;color:#8b949e;margin-top:4px;max-width:100%;">
      <span style="white-space:nowrap;" title="${esc(tipElapsed)}">⏱️ ${esc(lblElapsed)} ${elapsedStr}</span>
      <span style="white-space:nowrap;" title="${esc(tipEta)}">⏳ ${esc(lblEta)} ${etaStr}</span>
    </div>`;
  } catch (e) {
    return '';
  }
}
function updateHeaderStatus(items, apiHealth) {
  const orb = document.getElementById('status-orb');
  const sub = document.getElementById('api-sub');
  if (!orb || !sub) return;

  const copyingItems = (items || []).filter(t => getItemTypeGroup(t) === 'copying');
  const activeDl = copyingItems.filter(t => t.transfer_mode === 'download');
  const activeCloud = (items || []).filter(t => getItemTypeGroup(t) === 'debriding');
  const activeSym = copyingItems.filter(t => t.transfer_mode !== 'download');

  const totalCloudSpeed = activeCloud.reduce((acc, it) => acc + (Number(it.cloud_speed) || 0), 0);
  const totalLocalSpeed = copyingItems.reduce((acc, it) => acc + getActiveItemSpeed(it), 0);

  const apiOk = Boolean(apiHealth && apiHealth.ok);
  const rawApiLabel = apiHealth && apiHealth.label;
  const apiBaseLabel = (apiOk && rawApiLabel === 'Test API OK')
    ? t('api_test_ok')
    : (rawApiLabel || (apiOk ? t('api_test_ok') : t('api_test_err')));
  const apiDetail = (apiHealth && apiHealth.detail) || '';

  orb.className = 'status-orb';
  sub.className = 'api-sub';
  orb.title = apiDetail;
  sub.title = apiDetail;

  if (activeDl.length > 0 || totalLocalSpeed > 0) {
    orb.classList.add('dl');
    sub.classList.add('dl');
    const spdTxt = totalLocalSpeed > 0 ? ` (${formatSpeed(totalLocalSpeed)})` : '';
    let etaTxt = '';
    if (totalLocalSpeed > 0) {
      const remBytes = activeDl.reduce((acc, it) => acc + Math.max(0, (Number(it.size) || 0) * (1 - (Number(it.progress) || 0))), 0);
      if (remBytes > 0) {
        const etaSec = Math.floor(remBytes / totalLocalSpeed);
        if (etaSec > 0) etaTxt = ` • ⏳ ${formatDuration(etaSec)}`;
      }
    }
    sub.textContent = t('status_dl', { n: activeDl.length }) + spdTxt + etaTxt + ' — ' + apiBaseLabel;
  } else if (activeCloud.length > 0 || totalCloudSpeed > 0) {
    orb.classList.add('sym');
    sub.classList.add('sym');
    const spdTxt = totalCloudSpeed > 0 ? ` (${formatSpeed(totalCloudSpeed)})` : '';
    let etaTxt = '';
    if (totalCloudSpeed > 0) {
      const remBytes = activeCloud.reduce((acc, it) => acc + Math.max(0, (Number(it.size) || 0) * (1 - (Number(it.progress) || 0))), 0);
      if (remBytes > 0) {
        const etaSec = Math.floor(remBytes / totalCloudSpeed);
        if (etaSec > 0) etaTxt = ` • ⏳ ${formatDuration(etaSec)}`;
      }
    }
    sub.textContent = `☁️ Débridage cloud : ${activeCloud.length}${spdTxt}${etaTxt} — ` + apiBaseLabel;
  } else if (activeSym.length > 0) {
    orb.classList.add('sym');
    sub.classList.add('sym');
    sub.textContent = t('status_sym', { n: activeSym.length }) + ' — ' + apiBaseLabel;
  } else if (apiOk) {
    orb.classList.add('ok');
    sub.classList.add('ok');
    sub.textContent = apiBaseLabel;
  } else {
    orb.classList.add('err');
    sub.classList.add('err');
    sub.textContent = apiBaseLabel;
  }
}

let currentQueueFilter = 'all';
let currentQueueGrouping = 'status';
let collapsedGroupsSet = new Set();
let currentQueueSortField = 'added';
let currentQueueSortOrder = 'desc';
let currentQueueSearchQuery = '';

const VALID_FILTERS = new Set(['all', 'copying', 'queued', 'waiting_rclone', 'downloading', 'debriding', 'failed', 'completed', 'paused']);
const VALID_GROUPINGS = new Set(['status', 'category', 'mode', 'none']);
const VALID_SORT_FIELDS = new Set(['id', 'name', 'category', 'speed', 'status', 'added']);

try {
  let sf = localStorage.getItem('omnisym_queue_filter');
  if (sf === 'download') sf = 'downloading';
  if (sf === 'error') sf = 'failed';
  if (sf && VALID_FILTERS.has(sf)) {
    currentQueueFilter = sf;
  } else {
    currentQueueFilter = 'all';
  }

  const sg = localStorage.getItem('omnisym_queue_grouping');
  if (sg && VALID_GROUPINGS.has(sg)) {
    currentQueueGrouping = sg;
  } else {
    currentQueueGrouping = 'status';
  }

  const sc = localStorage.getItem('omnisym_collapsed_groups');
  if (sc) collapsedGroupsSet = new Set(JSON.parse(sc));

  const sfield = localStorage.getItem('omnisym_queue_sort_field');
  if (sfield && VALID_SORT_FIELDS.has(sfield)) currentQueueSortField = sfield;

  const sorder = localStorage.getItem('omnisym_queue_sort_order');
  if (sorder === 'asc' || sorder === 'desc') currentQueueSortOrder = sorder;
} catch (e) {
  currentQueueFilter = 'all';
  currentQueueGrouping = 'status';
}

function setQueueSort(field) {
  if (!VALID_SORT_FIELDS.has(field)) return;
  if (currentQueueSortField === field) {
    currentQueueSortOrder = currentQueueSortOrder === 'asc' ? 'desc' : 'asc';
  } else {
    currentQueueSortField = field;
    currentQueueSortOrder = (field === 'speed' || field === 'id') ? 'desc' : 'asc';
  }
  try {
    localStorage.setItem('omnisym_queue_sort_field', currentQueueSortField);
    localStorage.setItem('omnisym_queue_sort_order', currentQueueSortOrder);
  } catch (e) {}
  updateSortHeaderIcons();
  updateSortSelect();
  if (window.currentQueueItems) {
    renderQueue(window.currentQueueItems);
  }
}

function onSortSelectChange(val) {
  if (!val) return;
  const parts = val.split('_');
  const field = parts[0];
  const order = parts[1] || 'desc';
  if (!VALID_SORT_FIELDS.has(field)) return;
  currentQueueSortField = field;
  currentQueueSortOrder = (order === 'asc' || order === 'desc') ? order : 'desc';
  try {
    localStorage.setItem('omnisym_queue_sort_field', currentQueueSortField);
    localStorage.setItem('omnisym_queue_sort_order', currentQueueSortOrder);
  } catch (e) {}
  updateSortHeaderIcons();
  updateSortSelect();
  if (window.currentQueueItems) {
    renderQueue(window.currentQueueItems);
  }
}

function onQueueSearchInput(val) {
  currentQueueSearchQuery = (val || '').trim();
  const clearBtn = document.getElementById('queue-search-clear');
  if (clearBtn) clearBtn.style.display = currentQueueSearchQuery ? 'inline-block' : 'none';
  if (window.currentQueueItems) {
    renderQueue(window.currentQueueItems);
  }
}

function clearQueueSearch() {
  const input = document.getElementById('queue-search-input');
  if (input) {
    input.value = '';
    input.focus();
  }
  onQueueSearchInput('');
}

function searchAlternative(hashOrName, forcedMode = null) {
  let name = '';
  const item = (window.currentQueueItems || []).find(it => it.hash === hashOrName);
  if (item) {
    name = item.name || '';
  } else {
    name = hashOrName || '';
  }
  if (!name) return;
  let q = name;
  for (const ext of ['.mkv', '.mp4', '.avi', '.ts', '.wmv', '.m4v', '.mov', '.iso', '.rar', '.zip', '.tar', '.gz']) {
    if (q.toLowerCase().endsWith(ext)) {
      q = q.slice(0, -ext.length);
      break;
    }
  }
  q = q.replace(/[._\-]/g, ' ').replace(/\s+/g, ' ').trim();

  if (forcedMode && ['torrent', 'hoster', 'both'].includes(forcedMode)) {
    showTab('finder', { forcedMode });
  } else {
    showTab('finder');
  }
  const input = document.getElementById('finder_query');
  if (input) {
    input.value = q;
    input.focus();
  }
  if (typeof runFinderSearch === 'function') {
    runFinderSearch();
  }
}
window.searchAlternative = searchAlternative;

function updateSortSelect() {
  const sel = document.getElementById('queue-sort-select');
  if (!sel) return;
  let targetField = currentQueueSortField;
  if (targetField === 'added') targetField = 'id';
  const val = `${targetField}_${currentQueueSortOrder}`;
  if (sel.value !== val) {
    const opt = sel.querySelector(`option[value="${val}"]`);
    if (opt) {
      sel.value = val;
    }
  }
}

function updateSortHeaderIcons() {
  const fields = ['id', 'name', 'category', 'speed', 'status'];
  fields.forEach(f => {
    const th = document.getElementById('th-sort-' + f);
    const icon = document.getElementById('sort-icon-' + f);
    if (!th || !icon) return;
    if (currentQueueSortField === f) {
      th.classList.add('active-sort');
      icon.textContent = currentQueueSortOrder === 'asc' ? '▲' : '▼';
    } else {
      th.classList.remove('active-sort');
      icon.textContent = '↕';
    }
  });
}

function sortQueueItemList(itemsList) {
  if (!itemsList || itemsList.length <= 1) return itemsList;
  const list = itemsList.slice();
  const mult = currentQueueSortOrder === 'desc' ? -1 : 1;

  list.sort((a, b) => {
    if (currentQueueSortField === 'name') {
      const na = (a.name || '').toLowerCase();
      const nb = (b.name || '').toLowerCase();
      return na.localeCompare(nb) * mult;
    }
    if (currentQueueSortField === 'id') {
      const ida = Number(a.ad_id) || 0;
      const idb = Number(b.ad_id) || 0;
      if (ida !== idb) return (ida - idb) * mult;
      return String(a.hash || '').localeCompare(String(b.hash || '')) * mult;
    }
    if (currentQueueSortField === 'speed') {
      const spdA = isItemDebrided(a) ? (Number(a.dlspeed) || 0) : (Number(a.cloud_speed) || 0);
      const spdB = isItemDebrided(b) ? (Number(b.dlspeed) || 0) : (Number(b.cloud_speed) || 0);
      if (spdA !== spdB) return (spdA - spdB) * mult;
      return (Number(a.progress || 0) - Number(b.progress || 0)) * mult;
    }
    if (currentQueueSortField === 'status') {
      const grpOrder = { 'copying': 1, 'queued': 2, 'waiting_rclone': 3, 'debriding': 4, 'failed': 5, 'paused': 6, 'completed': 7, 'other': 8 };
      const ga = grpOrder[getItemTypeGroup(a)] || 9;
      const gb = grpOrder[getItemTypeGroup(b)] || 9;
      if (ga !== gb) return (ga - gb) * mult;
      return (Number(a.progress || 0) - Number(b.progress || 0)) * mult;
    }
    if (currentQueueSortField === 'category') {
      const ca = (a.category || '').toLowerCase();
      const cb = (b.category || '').toLowerCase();
      return ca.localeCompare(cb) * mult;
    }
    const ta = Number(a.added_on) || 0;
    const tb = Number(b.added_on) || 0;
    return (ta - tb) * mult;
  });

  return list;
}

function saveCollapsedGroups() {
  try {
    localStorage.setItem('omnisym_collapsed_groups', JSON.stringify(Array.from(collapsedGroupsSet)));
  } catch (e) {}
}

function isGroupCollapsed(groupId) {
  if (!groupId) return false;
  return collapsedGroupsSet.has(groupId);
}

function isItemDebrided(item) {
  const state = item.state || 'downloading';
  if (state === 'copying' || state === 'checkingDL' || state === 'pausedUP' || state === 'stalledUP' || state === 'completed') {
    return true;
  }
  if (item.is_ddl) {
    return Boolean(item.download_url) && state !== 'resolving';
  }
  return Boolean(item.is_debrided);
}

function matchesQueueFilter(item, filter) {
  if (!filter || filter === 'all') return true;
  const state = item.state || 'downloading';
  const isCompleted = state === 'pausedUP' || state === 'stalledUP' || state === 'completed' || (Number(item.progress) >= 1.0 && state !== 'error');
  const isError = state === 'error' || Boolean(item.error_msg && !isCompleted);
  const isPaused = state === 'pausedDL';

  if (filter === 'failed') {
    return isError;
  }
  if (filter === 'paused') {
    return isPaused;
  }
  if (filter === 'completed') {
    return isCompleted;
  }
  if (filter === 'waiting_rclone') {
    return getItemTypeGroup(item) === 'waiting_rclone';
  }
  if (filter === 'queued') {
    return getItemTypeGroup(item) === 'queued';
  }

  const isDebrided = isItemDebrided(item);

  if (filter === 'debriding') {
    // Débridage en cours : aligné sur getItemTypeGroup
    return getItemTypeGroup(item) === 'debriding';
  }
  if (filter === 'copying') {
    // Copie locale active : aligné sur getItemTypeGroup (exclut queued et waiting_rclone)
    return getItemTypeGroup(item) === 'copying';
  }
  if (filter === 'downloading') {
    // Tous transferts débridés (copie ou queued)
    return !isCompleted && !isError && !isPaused && isDebrided;
  }
  return true;
}

function getItemTypeGroup(item) {
  const state = item.state || 'downloading';
  const isCompleted = state === 'pausedUP' || state === 'stalledUP' || state === 'completed' || (Number(item.progress) >= 1.0 && state !== 'error');
  if (isCompleted) {
    return 'completed';
  }
  const isError = state === 'error' || Boolean(item.error_msg);
  if (isError) {
    return 'failed';
  }
  const isPaused = state === 'pausedDL' || state === 'conflict';
  if (isPaused) {
    return 'paused';
  }
  if (
    state === 'waiting_rclone' ||
    state === 'rclone_wait' ||
    Boolean(item.rclone_waiting) ||
    (Number(item.retry_attempt) > 0 && !isCompleted)
  ) {
    return 'waiting_rclone';
  }
  if (state === 'queued') {
    return 'queued';
  }
  if (state === 'checkingDL' || state === 'resolving') {
    return 'waiting_rclone';
  }

  const isDebrided = isItemDebrided(item);

  // Si pas encore débridé => Débridage cloud en cours
  if (!isDebrided) {
    return 'debriding';
  }

  // Si déjà débridé => Copie locale en cours
  return 'copying';
}

function setQueueFilter(filter) {
  if (!VALID_FILTERS.has(filter)) filter = 'all';
  currentQueueFilter = filter;
  try { localStorage.setItem('omnisym_queue_filter', filter); } catch (e) {}
  const sel = document.getElementById('queue-filter-select');
  if (sel && sel.value !== filter) sel.value = filter;
  if (filter !== 'all') {
    collapsedGroupsSet.delete(filter);
    saveCollapsedGroups();
  }
  if (window.currentQueueItems) {
    renderQueue(window.currentQueueItems);
  }
}

function setQueueGrouping(grouping) {
  if (!VALID_GROUPINGS.has(grouping)) grouping = 'status';
  currentQueueGrouping = grouping;
  try { localStorage.setItem('omnisym_queue_grouping', grouping); } catch (e) {}
  const sel = document.getElementById('queue-group-select');
  if (sel && sel.value !== grouping) sel.value = grouping;
  if (window.currentQueueItems) {
    renderQueue(window.currentQueueItems);
  }
}

function toggleQueueGroup(groupId) {
  if (!groupId) return;
  const isCollapsed = collapsedGroupsSet.has(groupId);
  if (isCollapsed) {
    // Si actuellement replié, on déplie
    collapsedGroupsSet.delete(groupId);
  } else {
    // Si actuellement déplié, on replie
    collapsedGroupsSet.add(groupId);
  }
  saveCollapsedGroups();

  const header = document.querySelector(`.queue-group-row[data-group-id="${groupId}"]`);
  if (header) {
    header.classList.toggle('open', isCollapsed);
  }
  document.querySelectorAll(`.group-row-${groupId}`).forEach(el => {
    el.classList.toggle('group-collapsed', !isCollapsed);
  });
  updateSelection();
}

function toggleSelectGroup(groupId) {
  const rows = document.querySelectorAll(`.group-row-${groupId} .row-chk`);
  if (!rows.length) return;
  const anyUnchecked = Array.from(rows).some(r => !r.checked);
  rows.forEach(r => r.checked = anyUnchecked);
  updateSelection();
}

function updateToggleGroupsButton() {
  const btn = document.getElementById('btn-q-toggle-groups');
  const iconEl = document.getElementById('q-toggle-groups-icon');
  const textEl = document.getElementById('q-toggle-groups-text');
  if (!btn || !iconEl || !textEl) return;
  const groupRows = Array.from(document.querySelectorAll('.queue-group-row'));
  btn.disabled = groupRows.length === 0;
  const anyOpen = groupRows.some(el => el.classList.contains('open'));
  if (anyOpen) {
    iconEl.textContent = '📁';
    textEl.textContent = t('q_collapse_all') || 'Tout replier';
    btn.title = t('q_collapse_all') || 'Tout replier';
  } else {
    iconEl.textContent = '📂';
    textEl.textContent = t('q_expand_all') || 'Tout déplier';
    btn.title = t('q_expand_all') || 'Tout déplier';
  }
}

function expandAllQueueGroups() {
  collapsedGroupsSet.clear();
  saveCollapsedGroups();
  document.querySelectorAll('.queue-group-row').forEach(el => el.classList.add('open'));
  document.querySelectorAll('.queue-item-row').forEach(el => el.classList.remove('group-collapsed'));
  updateToggleGroupsButton();
}

function collapseAllQueueGroups() {
  const groupRows = document.querySelectorAll('.queue-group-row');
  groupRows.forEach(el => {
    el.classList.remove('open');
    const gid = el.dataset.groupId;
    if (gid) collapsedGroupsSet.add(gid);
  });
  saveCollapsedGroups();
  document.querySelectorAll('.queue-item-row').forEach(el => el.classList.add('group-collapsed'));
  updateToggleGroupsButton();
}

function toggleAllQueueGroups() {
  const anyOpen = Array.from(document.querySelectorAll('.queue-group-row')).some(el => el.classList.contains('open'));
  if (anyOpen) {
    collapseAllQueueGroups();
  } else {
    expandAllQueueGroups();
  }
}

function formatBytesSafe(bytes) {
  const n = Number(bytes) || 0;
  if (n <= 0) return '0 o';
  if (typeof formatSize === 'function') return formatSize(n);
  const units = ['o', 'Ko', 'Mo', 'Go', 'To'];
  const i = Math.min(units.length - 1, Math.floor(Math.log(n) / Math.log(1024)));
  return `${(n / Math.pow(1024, i)).toFixed(i === 0 ? 0 : 2)} ${units[i]}`;
}

function pauseOrResumeGroup(groupId, action, ev) {
  if (ev) ev.stopPropagation();
  const items = Array.isArray(window.currentQueueItems) ? window.currentQueueItems : [];
  let hashes = [];
  if (groupId === 'queued') {
    hashes = items.filter(it => it.state === 'queued').map(it => it.hash);
  } else if (groupId === 'downloading') {
    hashes = items.filter(it => ['downloading', 'resolving', 'copying'].includes(it.state)).map(it => it.hash);
  } else if (groupId === 'paused') {
    hashes = items.filter(it => it.state === 'pausedDL').map(it => it.hash);
  } else if (groupId.startsWith('cat_')) {
    const cat = groupId.slice(4);
    hashes = items.filter(it => (it.category || '-') === cat).map(it => it.hash);
  } else if (groupId.startsWith('mode_')) {
    const m = groupId.slice(5);
    hashes = items.filter(it => (it.transfer_mode || 'symlink') === m).map(it => it.hash);
  }
  hashes = hashes.filter(Boolean);
  if (!hashes.length) return;
  if (typeof batchAction === 'function') {
    batchAction(action, hashes);
  }
}

function renderGroupHeaderRow(groupId, groupIcon, groupTitle, count, badgeClass = 'tag', groupSpeed = 0, itemsList = []) {
  const isCollapsed = isGroupCollapsed(groupId);
  const openClass = isCollapsed ? '' : 'open';
  const speedBadge = groupSpeed > 0
    ? `<span class="badge-group-speed" title="${esc(t('tip_group_speed') || 'Débit cumulé de ce groupe')}">⚡ ${formatSpeed(groupSpeed)}</span>`
    : '';

  let timeBadges = '';
  if (itemsList && itemsList.length > 0) {
    const isTransferGroup = groupId === 'downloading' || groupId === 'debriding' || (groupId.startsWith('mode_') && (groupId.includes('download') || groupId.includes('ddl'))) || (groupId.startsWith('cat_'));
    const activeTransfers = (groupId === 'queued' || groupId === 'waiting_rclone')
      ? []
      : itemsList.filter(it => {
          const grp = getItemTypeGroup(it);
          return grp === 'copying' || grp === 'debriding';
        });

    if (activeTransfers.length > 0) {
      const nowSec = Math.floor(Date.now() / 1000);
      let earliestStart = Infinity;
      for (const it of activeTransfers) {
        const st = Number(it.ready_since) || itemStartTimes[it.hash] || nowSec;
        if (st < earliestStart) earliestStart = st;
      }
      if (earliestStart !== Infinity && earliestStart <= nowSec) {
        const elapsedSec = Math.max(0, nowSec - earliestStart);
        if (elapsedSec > 0) {
          const lblElapsed = (typeof t === 'function' ? t('lbl_elapsed') : null) || 'Écoulé :';
          timeBadges += `<span class="badge-group-time" title="${esc(t('tip_elapsed_time') || 'Temps écoulé')}">⏱️ ${esc(lblElapsed)} ${formatDuration(elapsedSec)}</span>`;
        }
      }

      let totalRemainingBytes = 0;
      for (const it of activeTransfers) {
        const sz = Number(it.size) || 0;
        const prog = Number(it.progress) || 0;
        if (sz > 0) {
          totalRemainingBytes += Math.max(0, sz * (1 - prog));
        }
      }
      if (groupSpeed > 0 && totalRemainingBytes > 0) {
        const etaSec = Math.floor(totalRemainingBytes / groupSpeed);
        if (etaSec > 0) {
          const lblEta = (typeof t === 'function' ? t('lbl_eta') : null) || 'Restant :';
          timeBadges += `<span class="badge-group-eta" title="${esc(t('tip_eta_time') || 'Temps restant estimé pour ce groupe')}">⏳ ${esc(lblEta)} ${formatDuration(etaSec)}</span>`;
        }
      }
    }
  }

  return `<tr class="queue-group-row ${openClass}" onclick="toggleQueueGroup('${groupId}')" data-group-id="${groupId}">
    <td colspan="7" class="queue-group-cell">
      <div class="queue-group-header-content">
        <div class="queue-group-title">
          <span class="queue-chevron">▶</span>
          <span>${groupIcon}</span>
          <span class="queue-group-label">${esc(groupTitle)}</span>
          <span class="badge ${badgeClass}">${count}</span>
          ${speedBadge}
          ${timeBadges}
        </div>
        <div class="queue-group-tools" onclick="event.stopPropagation()">
          <button type="button" class="btn-sec q-grp-sel-btn" onclick="toggleSelectGroup('${groupId}')" title="${esc(t('select_all') || 'Sélectionner ce groupe')}">
            ☑️
          </button>
        </div>
      </div>
    </td>
  </tr>`;
}

function renderQueueRow(item, checkedSet, groupId = '') {
  const pct = Math.round((Number(item.progress) || 0) * 100);
  const state = item.state || 'downloading';
  const isDl = item.transfer_mode === 'download';
  const isDdl = Boolean(item.is_ddl);
  const fullId = esc(item.hash);
  const shortId = esc(String(item.hash).slice(0, 8));
  const adId = isDdl ? 'DDL' : esc(item.ad_id);
  const modeTip = esc(t('tip_change_mode') || 'Modifier le type (Symlink / DL réel) ou le service et redémarrer');
  const modeBadge = isDdl
    ? `<span class="tag dl" role="button" tabindex="0" onclick="openChangeModeModal(['${fullId}'])" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();openChangeModeModal(['${fullId}']);}" title="${modeTip}" style="background:#8957e5;color:#fff;cursor:pointer;display:inline-flex;align-items:center;gap:3px;">${esc(t('tag_ddl') || 'DDL')} <span style="opacity:0.8;font-size:10px;">⇄</span></span>`
    : `<span class="tag ${isDl ? 'dl' : 'sym'}" role="button" tabindex="0" onclick="openChangeModeModal(['${fullId}'])" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();openChangeModeModal(['${fullId}']);}" title="${modeTip}" style="cursor:pointer;display:inline-flex;align-items:center;gap:3px;">${esc(isDl ? t('tag_dl') : t('tag_sym'))} <span style="opacity:0.8;font-size:10px;">⇄</span></span>`;

  const isDebrided = isItemDebrided(item);
  const isCached = Boolean(item.debrid_cached);
  let debridBadge = '';
  if (isDebrided) {
    if (isCached) {
      debridBadge = `<span class="tag debrid-cache" title="${esc(t('tip_debrided_cache'))}">⚡ ${esc(t('tag_debrided_cache'))}</span>`;
    } else {
      debridBadge = `<span class="tag debrid-ready" title="${esc(t('tip_debrided_ready'))}">⚡ ${esc(t('tag_debrided_ready'))}</span>`;
    }
  } else {
    const seedersTxt = item.seeders ? ` • ${item.seeders} src` : '';
    debridBadge = `<span class="tag debrid-pending" title="${esc(t('tip_debrided_pending'))}">⏳ ${esc(t('tag_debrided_pending'))}${seedersTxt}</span>`;
  }

  // Badge de vitesse individuelle à côté de la catégorie
  let speedTag = '';
  if (!isDebrided && (state === 'downloading' || state === 'queued')) {
    const spd = Number(item.cloud_speed) || 0;
    speedTag = `<span class="speed-tag cloud" title="${esc(t('tip_cloud_speed') || 'Débit de débridage cloud')}">☁️ ${formatSpeed(spd)}</span>`;
  } else if (isDebrided && state === 'copying') {
    const spd = Number(item.dlspeed) || 0;
    speedTag = `<span class="speed-tag local" title="${esc(t('tip_local_speed') || 'Débit téléchargement local')}">📥 ${formatSpeed(spd)}</span>`;
  }

  let badgeCls = 'run';
  let stateTxt = pct > 0 ? `${esc(t('st_downloading'))} (${pct}%)` : `${esc(t('st_in_progress'))}`;

  if (state === 'pausedUP' || state === 'stalledUP') {
    badgeCls = 'ok';
    stateTxt = `${esc(t('st_completed'))} (${pct}%)`;
  } else if (state === 'conflict') {
    badgeCls = 'pause';
    stateTxt = `⚠️ ${esc(t('st_conflict') || 'Conflit : fichier existant')}`;
  } else if (state === 'pausedDL') {
    badgeCls = 'pause';
    stateTxt = `${esc(t('st_paused'))} (${pct}%)`;
  } else if (state === 'error') {
    badgeCls = 'err';
    stateTxt = `${esc(t('st_error'))} — ${esc(item.error_msg)}`;
  } else if (state === 'resolving') {
    badgeCls = 'run';
    stateTxt = `⏳ ${esc(t('st_debriding') || 'Débridage en cours')}`;
  } else if (!isDebrided) {
    badgeCls = 'run';
    stateTxt = `${esc(t('st_cloud_dl'))} (${pct}%)`;
    if (item.seeders && item.seeders > 0) {
      stateTxt += ` • ${item.seeders} src`;
    }
    if (item.cloud_speed && item.cloud_speed > 0) {
      stateTxt += ` • ${formatSpeed(item.cloud_speed)}`;
    }
  } else if (isDebrided && state === 'downloading') {
    badgeCls = 'run';
    stateTxt = `⏳ ${esc(t('st_init_transfer') || 'Initialisation transfert...')}`;
  } else if (state === 'queued') {
    badgeCls = 'pause';
    stateTxt = `${esc(t('st_queued') || 'En attente (slot DL)')}`;
  } else if (state === 'checkingDL') {
    badgeCls = 'run';
    if (item.retry_attempt && item.retry_total && item.retry_remaining != null) {
      stateTxt = `⏳ ${esc(t('st_rclone_retry', { attempt: item.retry_attempt, total: item.retry_total, sec: Math.max(0, item.retry_remaining) }))}`;
    } else if (item.retry_status) {
      stateTxt = `⏳ ${esc(item.retry_status)}`;
    } else {
      stateTxt = `${esc(t('st_rclone_wait'))} (${pct}%)`;
    }
  } else if (state === 'copying') {
    badgeCls = 'run';
    stateTxt = `${esc(t('st_copying'))} (${pct}%)`;
    if (item.dlspeed && item.dlspeed > 0) {
      stateTxt += ` • ${formatSpeed(item.dlspeed)}`;
    }
    if (item.retry_status) {
      stateTxt += ` • ${esc(item.retry_status)}`;
    }
  } else if (isDl && item.dlspeed && item.dlspeed > 0) {
    stateTxt += ` • ${formatSpeed(item.dlspeed)}`;
  }

  const isChecked = checkedSet.has(item.hash) ? 'checked' : '';
  const forceStartBtn = state === 'queued'
    ? `<button type="button" class="btn-sec btn-force-start" onclick="forceStartItem('${fullId}', this)" ${item.force_start ? 'disabled' : ''} title="${esc(t('tip_force_start') || 'Forcer le démarrage immédiat (ignorer la limite de slots)')}">${esc(t('btn_force_start') || '⚡ Forcer')}</button>`
    : '';
  const pauseBtn = state === 'pausedDL'
    ? `<button class="btn-sec" onclick="batchAction('resume', ['${fullId}'])">${esc(t('btn_resume'))}</button>`
    : `<button class="btn-warn" onclick="batchAction('pause', ['${fullId}'])">${esc(t('btn_pause'))}</button>`;

  const retryBtn = state === 'error'
    ? `<button class="btn-main" onclick="batchAction('retry', ['${fullId}'])" style="font-size:11px;padding:4px 8px;display:inline-flex;align-items:center;gap:4px;"><span>🔄</span> <span>${esc(t('btn_retry'))}</span></button>`
    : `<button class="btn-sec" onclick="batchAction('retry', ['${fullId}'])">${esc(t('btn_retry'))}</button>`;

  const isDebriding = getItemTypeGroup(item) === 'debriding';
  const isFailed = getItemTypeGroup(item) === 'failed' || state === 'error' || Boolean(item.error_msg);
  const canSearch = isDebriding || isFailed || state === 'checkingDL';

  const searchBtn = canSearch
    ? `<button type="button" class="btn-sec q-btn-search" onclick="searchAlternative('${fullId}')" style="font-size:11px;padding:4px 8px;display:inline-flex;align-items:center;gap:4px;color:#58a6ff;border-color:rgba(88,166,255,0.4);" title="${esc(t('tip_search_alternative'))}"><span>🔍</span> <span>${esc(t('btn_search'))}</span></button>`
    : '';

  const groupClass = groupId ? `group-row-${groupId}` : '';
  const isCollapsed = isGroupCollapsed(groupId);
  const collapsedClass = isCollapsed ? 'group-collapsed' : '';

  const totalSize = Number(item.size) || 0;
  const sizeBadge = totalSize > 0
    ? `<span class="tag-size" style="font-size:10.5px;padding:1px 5px;border-radius:4px;background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.1);color:#c9d1d9;" title="${esc(t('lbl_size_total') || 'Taille totale')}">${formatSize(totalSize)}</span>`
    : '';
  const folderTotal = Number(item.folder_total_files) || 0;
  const folderDone = Number(item.folder_done_files) || 0;
  const packFiles = Array.isArray(item.files) ? item.files : [];
  const isPackExpanded = expandedPackHashes.has(item.hash);
  const packToggleBtn = (folderTotal > 1 || packFiles.length > 1)
    ? `<button type="button" class="btn-sec pack-files-toggle" onclick="togglePackFiles('${fullId}')" title="${esc(t('tip_toggle_pack_files') || 'Afficher / masquer la liste des fichiers')}">${isPackExpanded ? '📂' : '📁'} ${folderDone} / ${folderTotal || packFiles.length} ${esc(t('lbl_files_count') || 'fichiers')} ${isPackExpanded ? '▴' : '▾'}</button>`
    : '';
  const filesBtn = folderTotal > 0
    ? `<button type="button" class="btn-sec" onclick="openFolderFilesModal('${fullId}')" style="font-size:10.5px;padding:1px 6px;border-radius:4px;" title="${esc(t('btn_folder_files') || 'Afficher la liste des fichiers par bloc')}">🗂️</button>`
    : '';
  const packPanelHtml = (isPackExpanded && packFiles.length > 0)
    ? `<div class="pack-files-panel">${renderPackFilesHtml(packFiles)}</div>`
    : '';
  const conflictHtml = state === 'conflict' ? renderConflictBoxHtml(fullId, item.conflict_info) : '';

  return `<tr class="queue-item-row ${groupClass} ${collapsedClass}" data-hash="${fullId}" data-group-id="${groupId}">
    <td class="col-chk"><input type="checkbox" class="row-chk" value="${fullId}" ${isChecked} onchange="updateSelection()"></td>
    <td class="mono col-id"><div>#${adId}</div><small title="${fullId}" onclick="copyId('${fullId}')" style="cursor:pointer;color:#8b949e">${shortId} 📋</small></td>
    <td class="col-name">
      <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
        <span style="font-weight:500;">${esc(item.name)}</span>
        ${sizeBadge}
        ${packToggleBtn}
        ${filesBtn}
        ${canSearch ? ` <a href="javascript:void(0)" onclick="searchAlternative('${fullId}')" title="${esc(t('tip_search_alternative'))}" style="text-decoration:none;font-size:12px;opacity:0.85;">🔍</a>` : ''}
      </div>
      <div style="color:#8b949e;font-size:11px;margin-top:2px;">${esc(item.save_path)}</div>
      ${conflictHtml}
      ${packPanelHtml}
    </td>
    <td class="col-cat">
      <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
        <span class="tag">${esc(item.category)}</span>
        ${modeBadge}
      </div>
    </td>
    <td class="col-speed">${speedTag || '<span style="color:#8b949e;font-size:11px;">--</span>'}</td>
    <td class="col-status">
      <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:4px;">
        <span class="badge ${badgeCls}">${stateTxt}</span>
        ${debridBadge}
      </div>
      <div class="pbar"><div class="pbar-fill ${badgeCls}" style="width:${pct}%"></div></div>
      <div class="queue-size-info" style="margin-top:3px;font-size:11px;">
        ${getSizeProgressHtml(item, state)}
      </div>
      ${getTimeInfoHtml(item, state)}
    </td>
    <td class="actions col-actions">
      ${searchBtn}
      <button type="button" class="btn-sec" onclick="copyItemLink('${fullId}', this)" title="${esc(t('tip_copy_link') || 'Copier le lien')}" style="padding:4px 7px;">📋</button>
      <button type="button" class="btn-sec" onclick="openChangeModeModal(['${fullId}'])" title="${modeTip}" style="padding:4px 7px;">⇄</button>
      <button type="button" class="btn-warn" onclick="hardResetItems(['${fullId}'])" title="${esc(t('tip_hard_reset') || 'Effacer le sous-dossier et recommencer à 0')}" style="padding:4px 7px;">♻️</button>
      ${retryBtn}
      ${forceStartBtn}
      ${pauseBtn}
      <button class="btn-del" onclick="openDeleteModal(['${fullId}'])">${esc(t('btn_delete'))}</button>
    </td>
  </tr>`;
}

function getSelectedHashes() {
  return Array.from(document.querySelectorAll('.row-chk:checked')).map(c => c.value);
}

function updateSmartBulkButton(selected, allItems) {
  const btn = document.getElementById('bulk-smart-ctrl');
  if (!btn) return;
  const hasSel = selected.length > 0;
  const items = Array.isArray(allItems) ? allItems : [];
  const itemsMap = new Map(items.map(it => [String(it.hash || '').toLowerCase(), it]));
  const targets = hasSel
    ? selected.map(h => itemsMap.get(String(h || '').toLowerCase())).filter(Boolean)
    : items;

  if (!targets.length) {
    btn.disabled = true;
    btn.dataset.smartAction = 'resume';
    btn.className = 'btn-sec';
    btn.textContent = '▶️ Tout démarrer';
    return;
  }

  btn.disabled = false;
  const completedStates = new Set(['pausedUP', 'stalledUP', 'completed', 'uploading']);
  const actionable = targets.filter(it => !completedStates.has(it.state));
  const pool = actionable.length > 0 ? actionable : targets;

  const activeStates = new Set(['downloading', 'resolving', 'copying', 'queued', 'checkingDL', 'metaDL', 'allocating']);
  const errorStates = new Set(['error', 'missingFiles', 'stalledDL']);

  const hasActive = pool.some(it => activeStates.has(it.state));
  const hasPaused = pool.some(it => it.state === 'pausedDL');
  const hasError = pool.some(it => errorStates.has(it.state) || Boolean(it.error_msg));

  if (hasActive) {
    btn.dataset.smartAction = 'pause';
    btn.className = 'btn-warn';
    btn.textContent = hasSel
      ? `⏸️ ${t('btn_pause') || 'Pauser'} (${selected.length})`
      : `⏸️ ${t('btn_pause_all') || 'Tout pauser'}`;
  } else if (hasPaused) {
    btn.dataset.smartAction = 'resume';
    btn.className = 'btn-sec';
    btn.textContent = hasSel
      ? `▶️ ${t('btn_resume') || 'Démarrer'} (${selected.length})`
      : '▶️ Tout démarrer';
  } else if (hasError) {
    btn.dataset.smartAction = 'retry';
    btn.className = 'btn-sec';
    btn.textContent = hasSel
      ? `🔄 ${t('btn_retry') || 'Relancer'} (${selected.length})`
      : '🔄 Tout relancer';
  } else {
    btn.dataset.smartAction = 'resume';
    btn.className = 'btn-sec';
    btn.textContent = hasSel
      ? `▶️ ${t('btn_resume') || 'Démarrer'} (${selected.length})`
      : '▶️ Tout démarrer';
  }
  if (!hasSel && btn.className) {
    try {
      localStorage.setItem('omnisym_bulk_smart_cache', JSON.stringify({
        lang: typeof currentLang !== 'undefined' ? currentLang : 'fr',
        cls: btn.className,
        action: btn.dataset.smartAction || '',
        text: btn.textContent || '',
      }));
    } catch (e) {}
  }
}

function triggerSmartBulkAction() {
  const btn = document.getElementById('bulk-smart-ctrl');
  const action = (btn && btn.dataset.smartAction) || 'resume';
  return batchSelected(action);
}

function updateSelection() {
  const selected = getSelectedHashes();
  const hasSel = selected.length > 0;
  const allItems = Array.isArray(window.currentQueueItems) ? window.currentQueueItems : [];
  const hasAnyItems = allItems.length > 0;
  const visibleChks = document.querySelectorAll('.queue-item-row:not(.group-collapsed) .row-chk');
  const total = visibleChks.length;
  const selEl = document.getElementById('sel-count');
  if (selEl) {
    selEl.textContent = window.innerWidth <= 480
      ? (t('q_selected_count') || '{n} sél.').replace('{n}', String(selected.length))
      : t('sel_count', { n: selected.length });
  }

  updateSmartBulkButton(selected, allItems);

  const bulkStop = document.getElementById('bulk-stop');
  if (bulkStop) {
    bulkStop.disabled = !hasSel && !hasAnyItems;
    bulkStop.textContent = hasSel
      ? `⏹️ ${t('btn_stop') || 'Stop'} (${selected.length})`
      : `⏹️ ${t('btn_stop_all') || 'Tout stopper'}`;
  }

  const bulkMode = document.getElementById('bulk-mode');
  if (bulkMode) bulkMode.disabled = !hasSel;
  const bulkCopy = document.getElementById('bulk-copy');
  if (bulkCopy) bulkCopy.disabled = !hasSel;
  const bulkReset = document.getElementById('bulk-reset');
  if (bulkReset) bulkReset.disabled = !hasSel;
  const bulkDel = document.getElementById('bulk-del');
  if (bulkDel) bulkDel.disabled = !hasSel;
  const chkAll = document.getElementById('chk-all');
  if (chkAll) chkAll.checked = total > 0 && Array.from(visibleChks).every(c => c.checked);
  updateToggleGroupsButton();
}

function toggleAll(master) {
  document.querySelectorAll('.queue-item-row:not(.group-collapsed) .row-chk').forEach(c => c.checked = master.checked);
  updateSelection();
}

function copyTextToClipboard(txt) {
  if (!txt) return Promise.resolve(false);
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(txt).then(() => true).catch(() => false);
  }
  try {
    const ta = document.createElement('textarea');
    ta.value = txt;
    ta.style.position = 'fixed';
    ta.style.left = '-9999px';
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(ta);
    return Promise.resolve(ok);
  } catch (e) {
    return Promise.resolve(false);
  }
}

function copyId(txt) {
  copyTextToClipboard(txt);
}

function _flashCopiedBtn(btnEl) {
  if (!btnEl) return;
  const orig = btnEl.textContent;
  btnEl.textContent = '✅';
  setTimeout(() => { btnEl.textContent = orig; }, 1200);
}

function copyItemLink(hashId, btnEl) {
  const it = (window.currentQueueItems || []).find(x => x.hash === hashId);
  if (!it) return;
  const link = it.source_link || it.download_url || '';
  if (!link) return;
  copyTextToClipboard(link).then(ok => {
    if (ok) _flashCopiedBtn(btnEl);
  });
}

function copySelectedLinks(btnEl) {
  const selected = new Set(getSelectedHashes());
  if (!selected.size || !window.currentQueueItems) return;
  const links = window.currentQueueItems
    .filter(it => selected.has(it.hash))
    .map(it => it.source_link || it.download_url || '')
    .filter(Boolean);
  if (!links.length) return;
  copyTextToClipboard(links.join('\n')).then(ok => {
    if (ok) _flashCopiedBtn(btnEl);
  });
}

const INACTIVE_SPEED_STATES = new Set(['queued', 'waiting_rclone', 'rclone_wait', 'pausedDL', 'conflict', 'error', 'pausedUP', 'stalledUP', 'checkingDL', 'resolving']);
function getActiveItemSpeed(it) {
  if (!it || INACTIVE_SPEED_STATES.has(it.state)) return 0;
  const grp = getItemTypeGroup(it);
  if (grp !== 'copying' && grp !== 'debriding') return 0;
  return isItemDebrided(it) ? (Number(it.dlspeed) || 0) : (Number(it.cloud_speed) || 0);
}

function formatSpeed(bytesPerSec) {
  if (!bytesPerSec || bytesPerSec <= 0) return currentLang === 'en' ? '0 MB/s' : '0 Mo/s';
  const mbs = bytesPerSec / (1024 * 1024);
  const uMB = currentLang === 'en' ? 'MB/s' : 'Mo/s';
  const uKB = currentLang === 'en' ? 'KB/s' : 'Ko/s';
  if (mbs < 1) {
    const kbs = bytesPerSec / 1024;
    return kbs.toFixed(1) + ' ' + uKB;
  }
  return mbs.toFixed(2) + ' ' + uMB;
}

let lastDlNameRevealed = null;
let serverHideLastDlName = true;

async function resetGlobalDownloadStats() {
  try {
    await fetch('/api/stats/reset', { method: 'POST' });
    if (typeof fetchQueue === 'function') fetchQueue();
  } catch (e) {}
}

function updateLastDlDisplay() {
  const isRevealed = lastDlNameRevealed !== null ? lastDlNameRevealed : !serverHideLastDlName;
  const infoEl = document.getElementById('last-dl-info-revealed');
  const iconEl = document.getElementById('last-dl-toggle-icon');
  const textEl = document.getElementById('last-dl-toggle-text');
  if (infoEl) infoEl.style.display = isRevealed ? 'inline-flex' : 'none';
  if (iconEl) iconEl.textContent = isRevealed ? '🙈' : '👁️';
  if (textEl) textEl.textContent = isRevealed ? t('lbl_hide_last_dl') : t('lbl_show_last_dl');
}

function toggleLastDlName() {
  const currentRevealed = lastDlNameRevealed !== null ? lastDlNameRevealed : !serverHideLastDlName;
  lastDlNameRevealed = !currentRevealed;
  updateLastDlDisplay();
}

function updateOptionText(id, text) {
  const el = document.getElementById(id);
  if (el && el.textContent !== text) {
    el.textContent = text;
  }
}

function renderQueue(items) {
  const tbody = document.getElementById('queue-tbody');
  const checkedSet = new Set(getSelectedHashes());

  updateSortHeaderIcons();
  updateSortSelect();

  const searchInput = document.getElementById('queue-search-input');
  if (searchInput && document.activeElement !== searchInput && searchInput.value !== currentQueueSearchQuery) {
    searchInput.value = currentQueueSearchQuery;
  }
  const clearBtn = document.getElementById('queue-search-clear');
  if (clearBtn) clearBtn.style.display = currentQueueSearchQuery ? 'inline-block' : 'none';

  const filterSelect = document.getElementById('queue-filter-select');
  if (filterSelect && document.activeElement !== filterSelect && filterSelect.value !== currentQueueFilter) {
    filterSelect.value = currentQueueFilter;
  }
  const groupSelect = document.getElementById('queue-group-select');
  if (groupSelect && document.activeElement !== groupSelect && groupSelect.value !== currentQueueGrouping) {
    groupSelect.value = currentQueueGrouping;
  }

  // Calcul dynamique des compteurs de chaque filtre
  const allItems = items || [];
  const counts = {
    all: allItems.length,
    copying: allItems.filter(it => matchesQueueFilter(it, 'copying')).length,
    queued: allItems.filter(it => matchesQueueFilter(it, 'queued')).length,
    downloading: allItems.filter(it => matchesQueueFilter(it, 'downloading')).length,
    debriding: allItems.filter(it => matchesQueueFilter(it, 'debriding')).length,
    failed: allItems.filter(it => matchesQueueFilter(it, 'failed')).length,
    completed: allItems.filter(it => matchesQueueFilter(it, 'completed')).length,
    paused: allItems.filter(it => matchesQueueFilter(it, 'paused')).length,
  };

  // Calcul et mise à jour des débits globaux en temps réel
  const totalCloudSpeed = allItems.reduce((acc, it) => acc + (getItemTypeGroup(it) === 'debriding' ? (Number(it.cloud_speed) || 0) : 0), 0);
  const totalLocalSpeed = allItems.reduce((acc, it) => acc + (getItemTypeGroup(it) === 'copying' ? getActiveItemSpeed(it) : 0), 0);
  window._omnisymHasActiveSpeed = (totalLocalSpeed > 0 || totalCloudSpeed > 0);

  const elCloud = document.getElementById('global-cloud-speed-val');
  if (elCloud) elCloud.textContent = formatSpeed(totalCloudSpeed);
  const elLocal = document.getElementById('global-local-speed-val');
  if (elLocal) elLocal.textContent = formatSpeed(totalLocalSpeed);

  const pillCloud = document.getElementById('pill-global-cloud');
  if (pillCloud) pillCloud.classList.toggle('is-active', totalCloudSpeed > 0);
  const pillLocal = document.getElementById('pill-global-local');
  if (pillLocal) pillLocal.classList.toggle('is-active', totalLocalSpeed > 0);

  // Mise à jour des options du menu déroulant avec les compteurs
  updateOptionText('opt-filter-all', `${t('q_filter_all') || 'Tous'} (${counts.all})`);
  updateOptionText('opt-filter-copying', `📥 ${t('q_filter_copying') || 'Copie locale'} (${counts.copying})`);
  updateOptionText('opt-filter-queued', `⏳ ${t('q_filter_queued') || 'En attente'} (${counts.queued})`);
  updateOptionText('opt-filter-downloading', `⚡ ${t('q_filter_downloading') || 'Tous transferts'} (${counts.downloading})`);
  updateOptionText('opt-filter-debriding', `☁️ ${t('q_filter_debriding') || 'Débridage cloud'} (${counts.debriding})`);
  updateOptionText('opt-filter-failed', `❌ ${t('q_filter_failed') || 'En échec'} (${counts.failed})`);
  updateOptionText('opt-filter-completed', `✅ ${t('q_filter_completed') || 'Terminés'} (${counts.completed})`);
  updateOptionText('opt-filter-paused', `⏸️ ${t('q_filter_paused') || 'En pause'} (${counts.paused})`);

  if (!items || items.length === 0) {
    tbody.innerHTML = `<tr><td colspan='7' style='color:#8b949e;text-align:center'>${esc(t('no_torrents'))}</td></tr>`;
    updateSelection();
    return;
  }

  // Filtrage selon le filtre actif
  let filteredItems = items;
  if (currentQueueFilter && currentQueueFilter !== 'all') {
    filteredItems = items.filter(it => matchesQueueFilter(it, currentQueueFilter));
  }

  // Filtrage textuel par la barre de recherche
  if (currentQueueSearchQuery) {
    const q = currentQueueSearchQuery.toLowerCase();
    filteredItems = filteredItems.filter(it => {
      const name = (it.name || '').toLowerCase();
      const cat = (it.category || '').toLowerCase();
      const hash = (it.hash || '').toLowerCase();
      const adId = String(it.ad_id || '').toLowerCase();
      const savePath = (it.save_path || '').toLowerCase();
      return name.includes(q) || cat.includes(q) || hash.includes(q) || adId.includes(q) || savePath.includes(q);
    });
  }

  // Application du tri interactif sélectionné par l'utilisateur
  filteredItems = sortQueueItemList(filteredItems);

  if (filteredItems.length === 0) {
    const emptyMsg = currentQueueSearchQuery
      ? `${esc(t('q_no_search_results', { query: currentQueueSearchQuery }) || `Aucun résultat pour « ${currentQueueSearchQuery} »`)}`
      : `${esc(t('q_no_filtered_torrents') || 'Aucun élément ne correspond au filtre sélectionné')}`;
    tbody.innerHTML = `<tr><td colspan='7' style='color:#8b949e;text-align:center;padding:24px 12px;'>${emptyMsg}</td></tr>`;
    updateSelection();
    return;
  }

  // Rendu selon le mode de regroupement sélectionné
  if (currentQueueGrouping === 'none') {
    tbody.innerHTML = filteredItems.map(it => renderQueueRow(it, checkedSet, '')).join('');
  } else if (currentQueueGrouping === 'category') {
    const catMap = new Map();
    for (const it of filteredItems) {
      const cat = (it.category || 'default').trim();
      if (!catMap.has(cat)) catMap.set(cat, []);
      catMap.get(cat).push(it);
    }
    let html = '';
    for (const [cat, catItems] of catMap.entries()) {
      const gId = 'cat_' + cat.replace(/[^a-zA-Z0-9_-]/g, '_');
      const gTitle = `${t('q_grp_cat_prefix') || 'Catégorie :'} ${cat}`;
      const groupSpeed = catItems.reduce((sum, it) => sum + getActiveItemSpeed(it), 0);
      html += renderGroupHeaderRow(gId, '📁', gTitle, catItems.length, 'run', groupSpeed, catItems);
      html += catItems.map(it => renderQueueRow(it, checkedSet, gId)).join('');
    }
    tbody.innerHTML = html;
  } else if (currentQueueGrouping === 'mode') {
    const modeMap = {
      symlink: { icon: '⚡', title: t('q_grp_mode_symlink') || 'Mode Symlink (Instantané)', items: [] },
      download: { icon: '📥', title: t('q_grp_mode_download') || 'Mode Téléchargement réel (Local)', items: [] },
      ddl: { icon: '🔗', title: t('q_grp_mode_ddl') || 'Téléchargement Direct (DDL)', items: [] },
    };
    for (const it of filteredItems) {
      const m = it.is_ddl ? 'ddl' : (it.transfer_mode === 'download' ? 'download' : 'symlink');
      if (modeMap[m]) modeMap[m].items.push(it);
    }
    let html = '';
    for (const [mKey, mData] of Object.entries(modeMap)) {
      if (mData.items.length === 0) continue;
      const gId = 'mode_' + mKey;
      const groupSpeed = mData.items.reduce((sum, it) => sum + getActiveItemSpeed(it), 0);
      html += renderGroupHeaderRow(gId, mData.icon, mData.title, mData.items.length, 'run', groupSpeed, mData.items);
      html += mData.items.map(it => renderQueueRow(it, checkedSet, gId)).join('');
    }
    tbody.innerHTML = html;
  } else {
    // Mode par défaut : Par Statut / Type
    const statusGroupsDef = [
      { id: 'copying', icon: '📥', labelKey: 'q_grp_copying', badgeCls: 'run', defaultLabel: t('q_grp_copying') || 'Copie locale en cours' },
      { id: 'queued', icon: '⏳', labelKey: 'q_grp_queued', badgeCls: 'pause', defaultLabel: t('q_grp_queued') || 'En attente de slot' },
      { id: 'waiting_rclone', icon: '☁️', labelKey: 'q_grp_waiting_rclone', badgeCls: 'pause', defaultLabel: t('q_grp_waiting_rclone') || 'Attente rclone' },
      { id: 'debriding', icon: '☁️', labelKey: 'q_grp_debriding', badgeCls: 'run', defaultLabel: t('q_grp_debriding') || 'Débridage cloud en cours' },
      { id: 'failed', icon: '❌', labelKey: 'q_grp_failed', badgeCls: 'err', defaultLabel: t('q_grp_failed') || 'En échec / Erreurs' },
      { id: 'paused', icon: '⏸️', labelKey: 'q_grp_paused', badgeCls: 'pause', defaultLabel: 'En pause' },
      { id: 'completed', icon: '✅', labelKey: 'q_grp_completed', badgeCls: 'ok', defaultLabel: t('q_grp_completed') || 'Terminés' },
      { id: 'other', icon: '📦', labelKey: 'q_grp_other', badgeCls: 'pause', defaultLabel: 'Autres' },
    ];

    const groupBuckets = {};
    for (const def of statusGroupsDef) {
      groupBuckets[def.id] = [];
    }
    for (const it of filteredItems) {
      const grp = getItemTypeGroup(it);
      if (groupBuckets[grp]) {
        groupBuckets[grp].push(it);
      } else {
        groupBuckets.other.push(it);
      }
    }

    let html = '';
    for (const def of statusGroupsDef) {
      const list = groupBuckets[def.id] || [];
      if (list.length === 0) continue;
      const gTitle = t(def.labelKey) || def.defaultLabel;
      const groupSpeed = list.reduce((sum, it) => sum + getActiveItemSpeed(it), 0);
      html += renderGroupHeaderRow(def.id, def.icon, gTitle, list.length, def.badgeCls, groupSpeed, list);
      html += list.map(it => renderQueueRow(it, checkedSet, def.id)).join('');
    }
    tbody.innerHTML = html;
  }

  // Rendu dans le tableau dédié DDL
  const ddlTbody = document.getElementById('ddl-queue-tbody');
  if (ddlTbody) {
    const ddlItems = items.filter(it => it.is_ddl);
    if (ddlItems.length === 0) {
      ddlTbody.innerHTML = `<tr><td colspan='4' style='color:#8b949e;text-align:center;'>${esc(t('q_no_ddl') || 'Aucun téléchargement DDL')}</td></tr>`;
    } else {
      ddlTbody.innerHTML = ddlItems.map(item => {
        const pct = Math.round((Number(item.progress) || 0) * 100);
        const state = item.state || 'downloading';
        let badgeCls = 'run';
        let stateTxt = pct > 0 ? `${esc(t('st_downloading'))} (${pct}%)` : `${esc(t('st_in_progress'))}`;

        if (state === 'pausedUP' || state === 'stalledUP') {
          badgeCls = 'ok';
          stateTxt = `${esc(t('st_completed'))} (${pct}%)`;
        } else if (state === 'pausedDL') {
          badgeCls = 'pause';
          stateTxt = `${esc(t('st_paused'))} (${pct}%)`;
        } else if (state === 'error') {
          badgeCls = 'err';
          stateTxt = `${esc(t('st_error'))} — ${esc(item.error_msg)}`;
        } else if (state === 'resolving') {
          badgeCls = 'run';
          stateTxt = `${esc(t('st_in_progress'))}`;
        } else if (state === 'queued') {
          badgeCls = 'pause';
          stateTxt = `${esc(t('st_queued') || 'En attente (slot DL)')}`;
        } else if (state === 'copying' || (state === 'downloading' && item.dlspeed > 0)) {
          badgeCls = 'run';
          stateTxt = `${esc(t('st_downloading'))} (${pct}%)`;
          if (item.dlspeed > 0) stateTxt += ` • ${formatSpeed(item.dlspeed)}`;
        }

        const fullId = esc(item.hash);
        const ddlForceStartBtn = state === 'queued'
          ? `<button type="button" class="btn-sec btn-force-start" onclick="forceStartItem('${fullId}', this)" ${item.force_start ? 'disabled' : ''} title="${esc(t('tip_force_start') || 'Forcer le démarrage immédiat (ignorer la limite de slots)')}">${esc(t('btn_force_start') || '⚡ Forcer')}</button>`
          : '';
        const pauseBtn = state === 'pausedDL'
          ? `<button class="btn-sec" onclick="batchAction('resume', ['${fullId}'])">${esc(t('btn_resume'))}</button>`
          : `<button class="btn-warn" onclick="batchAction('pause', ['${fullId}'])">${esc(t('btn_pause'))}</button>`;

        const ddlRetryBtn = state === 'error'
          ? `<button class="btn-main" onclick="batchAction('retry', ['${fullId}'])" style="font-size:11px;padding:4px 8px;display:inline-flex;align-items:center;gap:4px;"><span>🔄</span> <span>${esc(t('btn_retry'))}</span></button>`
          : `<button class="btn-sec" onclick="batchAction('retry', ['${fullId}'])">${esc(t('btn_retry'))}</button>`;

        const isDdlError = state === 'error' || Boolean(item.error_msg);
        const isDdlDebriding = state === 'resolving' || (!item.is_debrided && state !== 'error' && state !== 'completed');
        const canDdlSearch = isDdlDebriding || isDdlError;
        const ddlSearchBtn = canDdlSearch
          ? `<button type="button" class="btn-sec q-btn-search" onclick="searchAlternative('${fullId}')" style="font-size:11px;padding:4px 8px;display:inline-flex;align-items:center;gap:4px;color:#58a6ff;border-color:rgba(88,166,255,0.4);" title="${esc(t('tip_search_alternative'))}"><span>🔍</span> <span>${esc(t('btn_search'))}</span></button>`
          : '';

        const totalSize = Number(item.size) || 0;
        const sizeBadge = totalSize > 0
          ? `<span class="tag-size" style="font-size:10.5px;padding:1px 5px;border-radius:4px;background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.1);color:#c9d1d9;" title="${esc(t('lbl_size_total') || 'Taille totale')}">${formatSize(totalSize)}</span>`
          : '';
        const folderTotal = Number(item.folder_total_files) || 0;
        const folderDone = Number(item.folder_done_files) || 0;
        const packFiles = Array.isArray(item.files) ? item.files : [];
        const isPackExpanded = expandedPackHashes.has(item.hash);
        const ddlPackToggleBtn = (folderTotal > 1 || packFiles.length > 1)
          ? `<button type="button" class="btn-sec pack-files-toggle" onclick="togglePackFiles('${fullId}')">${isPackExpanded ? '📂' : '📁'} ${folderDone} / ${folderTotal || packFiles.length} ${esc(t('lbl_files_count') || 'fichiers')} ${isPackExpanded ? '▴' : '▾'}</button>`
          : '';
        const ddlFilesBtn = folderTotal > 0
          ? `<button type="button" class="btn-sec" onclick="openFolderFilesModal('${fullId}')" style="font-size:10.5px;padding:1px 6px;border-radius:4px;">🗂️</button>`
          : '';
        const ddlPackPanel = (isPackExpanded && packFiles.length > 0)
          ? `<div class="pack-files-panel">${renderPackFilesHtml(packFiles)}</div>`
          : '';
        const ddlConflictHtml = state === 'conflict' ? renderConflictBoxHtml(fullId, item.conflict_info) : '';

        return `<tr>
          <td class="col-name">
            <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
              <strong>${esc(item.name)}</strong>
              ${sizeBadge}
              ${ddlPackToggleBtn}
              ${ddlFilesBtn}
              ${canDdlSearch ? ` <a href="javascript:void(0)" onclick="searchAlternative('${fullId}')" title="${esc(t('tip_search_alternative'))}" style="text-decoration:none;font-size:12px;opacity:0.85;">🔍</a>` : ''}
            </div>
            <div style="color:#8b949e;font-size:11px;margin-top:2px;">${esc(item.save_path)}</div>
            ${ddlConflictHtml}
            ${ddlPackPanel}
          </td>
          <td class="col-cat"><span class="tag">${esc(item.category)}</span><div style="color:#8b949e;font-size:11px;margin-top:2px;">${esc(item.save_path)}</div></td>
          <td class="col-status">
            <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:4px;">
              <span class="badge ${badgeCls}">${stateTxt}</span>
              <span class="tag debrid-cache" title="${esc(t('tip_debrided_ready'))}">⚡ ${esc(t('tag_debrided_ready'))}</span>
            </div>
            <div class="pbar"><div class="pbar-fill ${badgeCls}" style="width:${pct}%"></div></div>
            <div class="queue-size-info" style="margin-top:3px;font-size:11px;">
              ${getSizeProgressHtml(item, state)}
            </div>
            ${getTimeInfoHtml(item, state)}
          </td>
          <td class="actions col-actions" style="text-align:right;">
            ${ddlSearchBtn}
            <button type="button" class="btn-sec" onclick="copyItemLink('${fullId}', this)" title="${esc(t('tip_copy_link') || 'Copier le lien')}" style="padding:4px 7px;">📋</button>
            <button type="button" class="btn-sec" onclick="openChangeModeModal(['${fullId}'])" title="${esc(t('tip_change_mode') || 'Modifier le type / service et redémarrer')}" style="padding:4px 7px;">⇄</button>
            <button type="button" class="btn-warn" onclick="hardResetItems(['${fullId}'])" title="${esc(t('tip_hard_reset') || 'Effacer le sous-dossier et recommencer à 0')}" style="padding:4px 7px;">♻️</button>
            ${ddlRetryBtn}
            ${ddlForceStartBtn}
            ${pauseBtn}
            <button class="btn-del" onclick="openDeleteModal(['${fullId}'])">${esc(t('btn_delete'))}</button>
          </td>
        </tr>`;
      }).join('');
    }
  }

  updateSelection();
}

function formatSpeedLimitMb(mb) {
  const n = Number(mb) || 0;
  if (n <= 0) return '0';
  return Number.isInteger(n) ? String(n) : n.toFixed(1).replace(/\.0$/, '');
}

function updateHeaderSpeedLimitBadge(status, fallbackManualMb) {
  const el = document.getElementById('header-speed-limit-badge');
  if (!el) return;
  const lang = typeof currentLang !== 'undefined' ? currentLang : (document.documentElement.lang || 'fr');
  const isEn = lang === 'en';
  const unit = isEn ? 'MB/s' : 'Mo/s';

  let mode = 'none';
  let manualMb = Number(fallbackManualMb) || 0;
  let adaptiveMb = 0;
  let effMb = 0;
  let pressure = 0;
  let streams = 0;

  if (status && typeof status === 'object') {
    mode = status.mode || 'none';
    manualMb = Number(status.manual_mb) || 0;
    adaptiveMb = Number(status.adaptive_mb) || 0;
    effMb = Number(status.effective_mb) || 0;
    pressure = Number(status.pressure) || 0;
    streams = Number(status.streams) || 0;
  } else if (manualMb > 0) {
    mode = 'manual';
    effMb = manualMb;
  }

  if (mode === 'none' || mode === 'adaptive' || effMb <= 0) {
    el.style.display = 'none';
    el.className = 'header-speed-limit-badge';
    el.textContent = '';
    el.title = '';
    try { localStorage.removeItem('omnisym_speed_limit_badge_cache'); } catch (e) {}
    return;
  }

  const effStr = `${formatSpeedLimitMb(effMb)} ${unit}`;
  const manStr = `${formatSpeedLimitMb(manualMb)} ${unit}`;
  const adaptStr = `${formatSpeedLimitMb(adaptiveMb)} ${unit}`;
  let cls = 'is-manual';
  let text = '';
  let title = '';

  if (mode === 'both') {
    cls = 'is-both';
    text = isEn ? `🛡️ Limited: ${effStr}` : `🛡️ Limité : ${effStr}`;
    title = isEn
      ? `Adaptive throttling (${adaptStr}, p=${pressure.toFixed(2)}, ${streams} stream${streams > 1 ? 's' : ''}) below manual limit (${manStr})`
      : `Régulation système (${adaptStr}, p=${pressure.toFixed(2)}, ${streams} flux) sous la limite manuelle (${manStr})`;
  } else {
    cls = 'is-manual';
    text = isEn ? `🐢 Limited: ${effStr}` : `🐢 Limité : ${effStr}`;
    title = isEn
      ? `Manual download speed limit active: ${manStr}`
      : `Limite manuelle de vitesse active : ${manStr}`;
  }

  el.className = `header-speed-limit-badge ${cls}`;
  el.textContent = text;
  el.title = title;
  el.style.display = 'inline-flex';
  try {
    localStorage.setItem('omnisym_speed_limit_badge_cache', JSON.stringify({
      ts: Date.now(),
      lang,
      mode,
      cls,
      text,
      title,
    }));
  } catch (e) {}
}

function updateHeaderSystemMetrics(metrics) {
  const el = document.getElementById('header-sys-metrics-badge');
  if (!el) return;
  const lang = typeof currentLang !== 'undefined' ? currentLang : (document.documentElement.lang || 'fr');
  const isEn = lang === 'en';
  const unit = isEn ? 'MB/s' : 'Mo/s';

  if (!metrics || typeof metrics !== 'object') {
    el.className = 'header-sys-metrics-badge';
    const rgFallback = document.createElement('span');
    rgFallback.className = 'rg-state rg-idle';
    rgFallback.textContent = isEn ? 'ResourceGuard: —' : 'ResourceGuard : —';
    el.replaceChildren(document.createTextNode('CPU — · I/O — · '), rgFallback);
    el.title = (typeof t === 'function' ? t('sys_metrics_unavailable') : '') || (isEn ? 'System metrics unavailable' : 'Métriques système indisponibles');
    return;
  }

  const hasCpu = metrics.cpu_percent !== null && metrics.cpu_percent !== undefined && Number.isFinite(Number(metrics.cpu_percent));
  const hasIo = metrics.io_wait_percent !== null && metrics.io_wait_percent !== undefined && Number.isFinite(Number(metrics.io_wait_percent));
  const cpuVal = hasCpu ? Math.round(Number(metrics.cpu_percent)) : null;
  const ioVal = hasIo ? Math.round(Number(metrics.io_wait_percent)) : null;

  const cpuTxt = cpuVal !== null ? `${cpuVal}%` : '—';
  const ioTxt = ioVal !== null ? `${ioVal}%` : '—';

  const rg = metrics.resource_guard && typeof metrics.resource_guard === 'object' ? metrics.resource_guard : null;
  const rgEnabled = !(rg && rg.enabled === false);
  const rgActive = rgEnabled && Boolean(rg && rg.active);
  const rgCapRaw = rg && rg.cap_mb_s !== null && rg.cap_mb_s !== undefined ? Number(rg.cap_mb_s) : 0;
  const rgCap = Number.isFinite(rgCapRaw) && rgCapRaw > 0 ? rgCapRaw : 0;
  const rgThrottling = rgEnabled && (rgActive || rgCap > 0);
  const rgPressureRaw = rgThrottling && rg && rg.pressure !== undefined && rg.pressure !== null ? Number(rg.pressure) : 0;
  const rgPressure = Number.isFinite(rgPressureRaw) ? rgPressureRaw : 0;

  const rgIdleLabel = (typeof t === 'function' ? t('sys_metrics_rg_idle') : '') || (isEn ? 'ResourceGuard: free' : 'ResourceGuard : libre');
  const rgOffLabel = (typeof t === 'function' ? t('sys_metrics_rg_off') : '') || (isEn ? 'ResourceGuard: off' : 'ResourceGuard : off');
  let rgText = rgEnabled ? rgIdleLabel : rgOffLabel;
  if (rgThrottling && rgCap > 0) {
    rgText = `ResourceGuard: ${formatSpeedLimitMb(rgCap)} ${unit}`;
  } else if (rgActive) {
    rgText = isEn ? 'ResourceGuard: active' : 'ResourceGuard : actif';
  }

  let levelCls = '';
  if ((cpuVal !== null && cpuVal >= 90) || (ioVal !== null && ioVal >= 40) || (rgThrottling && rgPressure >= 0.6)) {
    levelCls = 'is-crit';
  } else if ((cpuVal !== null && cpuVal >= 70) || (ioVal !== null && ioVal >= 20) || rgThrottling) {
    levelCls = 'is-warn';
  }

  const titleParts = [
    `CPU: ${hasCpu ? Number(metrics.cpu_percent).toFixed(1) + '%' : '—'}`,
    `I/O wait: ${hasIo ? Number(metrics.io_wait_percent).toFixed(1) + '%' : '—'}`,
  ];
  if (metrics.load !== null && metrics.load !== undefined && Number.isFinite(Number(metrics.load))) {
    const coresStr = metrics.cores ? ` / ${metrics.cores}` : '';
    titleParts.push(`Load: ${Number(metrics.load).toFixed(2)}${coresStr}`);
  }
  if (metrics.psi_io_some !== null && metrics.psi_io_some !== undefined && Number.isFinite(Number(metrics.psi_io_some)) && Number(metrics.psi_io_some) > 0) {
    titleParts.push(`PSI IO: ${Number(metrics.psi_io_some).toFixed(1)}%`);
  }
  if (!rgEnabled) {
    const rgOffTitle = typeof t === 'function' ? t('sys_metrics_rg_title_off') : '';
    titleParts.push(rgOffTitle || (isEn ? 'ResourceGuard: disabled' : 'ResourceGuard : désactivé'));
  } else if (rgThrottling) {
    const capStr = rgCap > 0 ? `${formatSpeedLimitMb(rgCap)} ${unit}` : (isEn ? 'active' : 'actif');
    const rgTitleTpl = typeof t === 'function' ? t('sys_metrics_rg_title_active') : '';
    titleParts.push(rgTitleTpl ? rgTitleTpl.replace('{cap}', capStr) : `ResourceGuard: ${capStr}`);
  } else {
    const rgIdleTitle = typeof t === 'function' ? t('sys_metrics_rg_title_idle') : '';
    titleParts.push(rgIdleTitle || (isEn ? 'ResourceGuard: free (no throttling)' : 'ResourceGuard : libre (aucun bridage)'));
  }

  const rgSpan = document.createElement('span');
  rgSpan.className = !rgEnabled ? 'rg-state rg-off' : (rgThrottling ? 'rg-state rg-active' : 'rg-state rg-idle');
  rgSpan.textContent = rgText;

  el.className = levelCls ? `header-sys-metrics-badge ${levelCls}` : 'header-sys-metrics-badge';
  el.replaceChildren(document.createTextNode(`CPU ${cpuTxt} · I/O ${ioTxt} · `), rgSpan);
  el.title = titleParts.join(' | ');
}

async function refreshQueue() {
  if (isFetching || modalOpen) return;
  isFetching = true;
  let abortTimer = null;
  try {
    const controller = new AbortController();
    abortTimer = setTimeout(() => controller.abort(), 8000);
    const res = await fetch('/api/ui/queue', { cache: 'no-store', signal: controller.signal });
    if (abortTimer) clearTimeout(abortTimer);
    if (res.ok) {
      const data = await res.json();
      const items = data.items || [];
      window.currentQueueItems = items;
      try {
        updateHeaderStatus(items, data.api_health);
      } catch (errHeader) {
        console.warn('[OmniSym] Header status error:', errHeader);
      }
      if (currentTab === 'queue' || currentTab === 'ddl') {
        try {
          renderQueue(items);
        } catch (errRender) {
          console.warn('[OmniSym] Render error:', errRender);
        }
      }
      const activeCountEl = document.getElementById('ddl-active-count-txt');
      if (activeCountEl && data.max_concurrent_downloads !== undefined) {
        const act = data.active_downloads_count || 0;
        const maxDl = data.max_concurrent_downloads || 3;
        activeCountEl.textContent = `Téléchargements simultanés actifs : ${act} / ${maxDl}`;
      }
      if (data.hide_last_download_name !== undefined) {
        serverHideLastDlName = Boolean(data.hide_last_download_name);
      }
      if (data.download_speed_limit !== undefined) {
        syncQueueSpeedLimitUi(data.download_speed_limit);
      }
      if (data.system_resource_protection !== undefined) {
        syncQueueResourceProtectionUi(Boolean(data.system_resource_protection));
      }
      if (typeof updateHeaderSpeedLimitBadge === 'function') {
        updateHeaderSpeedLimitBadge(data.speed_limit_status, data.download_speed_limit);
      }
      if (typeof updateHeaderSystemMetrics === 'function') {
        updateHeaderSystemMetrics(data.system_metrics);
      }
      if (data.disk_status) {
        if (typeof updateDiskAlertBanner === 'function') {
          updateDiskAlertBanner(data.disk_status);
        }
        if (currentTab === 'settings' && typeof renderSystemDiskSpace === 'function') {
          renderSystemDiskSpace(data.disk_status, true);
        }
      }
      const lastStat = data.last_download_stat;
      const globalStat = data.global_download_stat;
      const statBar = document.getElementById('last-download-stat-bar');
      if (statBar) {
        const hasGlobal = Boolean(globalStat && Number(globalStat.count) > 1 && Number(globalStat.avg_speed) > 0);
        const hasLast = Boolean(lastStat && lastStat.name && Number(lastStat.avg_speed) > 0);
        const hasAnyStat = hasGlobal || hasLast;
        statBar.style.display = 'flex';
        const gGroupEl = document.getElementById('global-dl-stat-group');
        if (gGroupEl) gGroupEl.style.display = hasGlobal ? 'inline-flex' : 'none';
        const lGroupEl = document.getElementById('last-dl-stat-group');
        if (lGroupEl) lGroupEl.style.display = hasAnyStat ? 'inline-flex' : 'none';
        if (hasAnyStat) {
          const gLblEl = document.getElementById('global-dl-avg-label');
          const gSpdEl = document.getElementById('global-dl-avg-speed');
          if (hasGlobal && gLblEl && gSpdEl) {
            const cnt = Number(globalStat.count);
            gLblEl.textContent = currentLang === 'en'
              ? `Global average (${cnt} files):`
              : (t('q_avg_global_n') || 'Moyenne globale ({n} fichiers) :').replace('{n}', String(cnt));
            gSpdEl.textContent = formatSpeed(globalStat.avg_speed);
          }

          const lLblEl = document.getElementById('last-dl-avg-label');
          if (lLblEl) {
            lLblEl.textContent = t('q_avg_last_file') || 'Moyenne dernier fichier :';
          }
          const nameEl = document.getElementById('last-dl-name');
          const detailsEl = document.getElementById('last-dl-details');
          const speedEl = document.getElementById('last-dl-speed');
          if (hasLast) {
            if (nameEl) nameEl.textContent = lastStat.name;
            if (detailsEl) {
              const sizeStr = formatSize(lastStat.size || 0);
              const durStr = lastStat.duration ? `${lastStat.duration}s` : '';
              detailsEl.textContent = `(${sizeStr}${durStr ? (currentLang === 'en' ? ' in ' : ' en ') + durStr : ''})`;
            }
            if (speedEl) speedEl.textContent = formatSpeed(lastStat.avg_speed);
          } else {
            if (speedEl) speedEl.textContent = '--';
          }
          updateLastDlDisplay();
          try {
            localStorage.setItem('omnisym_last_dl_bar_cache', JSON.stringify({
              lang: typeof currentLang !== 'undefined' ? currentLang : 'fr',
              visible: true,
              gShow: hasGlobal,
              gLabel: (hasGlobal && gLblEl) ? gLblEl.textContent : '',
              gSpeed: (hasGlobal && gSpdEl) ? gSpdEl.textContent : '',
              lLabel: lLblEl ? lLblEl.textContent : '',
              lSpeed: hasLast ? formatSpeed(lastStat.avg_speed) : '--',
            }));
          } catch (e) {}
        } else {
          try {
            localStorage.setItem('omnisym_last_dl_bar_cache', JSON.stringify({ visible: false }));
          } catch (e) {}
        }
      }
    }
  } catch (e) {
    if (abortTimer) clearTimeout(abortTimer);
    try {
      updateHeaderStatus([], { ok: false, label: t('api_test_err'), detail: t('status_unreachable') });
      if (typeof updateHeaderSystemMetrics === 'function') {
        updateHeaderSystemMetrics(null);
      }
    } catch (_) {}
  } finally {
    if (abortTimer) clearTimeout(abortTimer);
    isFetching = false;
  }
}

async function globalQueueControl(action) {
  const fd = new FormData();
  fd.append('action', action);
  await fetch('/api/queue/global-control', { method: 'POST', body: fd });
  await refreshQueue();
}

function updateQueueSpeedLimitIndicator(limitMb) {
  const inp = document.getElementById('queue-speed-limit-input');
  const unitEl = document.getElementById('queue-speed-unit');
  const unlimEl = document.getElementById('queue-speed-unlimited-badge');
  const val = Math.max(0, Number(limitMb !== undefined ? limitMb : (inp ? inp.value : 0)) || 0);
  const isEditing = Boolean(inp && document.activeElement === inp);
  const showUnlimited = (val === 0 && !isEditing);
  if (inp) {
    inp.placeholder = (typeof t === 'function' ? t('ph_speed_max') : '') || 'Max';
  }
  if (unitEl) unitEl.style.display = showUnlimited ? 'none' : '';
  if (unlimEl) {
    unlimEl.style.display = showUnlimited ? 'inline-flex' : 'none';
    if (typeof t === 'function') {
      unlimEl.textContent = t('q_speed_unlimited') || 'Illimité';
    }
  }
}

function onQueueSpeedLimitFocus() {
  updateQueueSpeedLimitIndicator();
}

function onQueueSpeedLimitBlur() {
  const inp = document.getElementById('queue-speed-limit-input');
  if (inp && (inp.value === '' || Number(inp.value) <= 0)) {
    inp.value = '';
  }
  updateQueueSpeedLimitIndicator();
}

function syncQueueSpeedLimitUi(limitMb) {
  const val = Math.max(0, Number(limitMb) || 0);
  const inp = document.getElementById('queue-speed-limit-input');
  if (inp && document.activeElement !== inp) {
    inp.value = val > 0 ? String(val) : '';
  }
  updateQueueSpeedLimitIndicator(val);
}

async function applyQueueSpeedLimit(limitVal) {
  const val = Math.max(0, Number(limitVal) || 0);
  syncQueueSpeedLimitUi(val);
  const fd = new FormData();
  fd.append('limit_mb', String(val));
  await fetch('/api/queue/speed-limit', { method: 'POST', body: fd });
}

function stepQueueSpeedLimit(delta) {
  const inp = document.getElementById('queue-speed-limit-input');
  const cur = inp ? (Number(inp.value) || 0) : 0;
  const step = Math.abs(delta) * (cur >= 50 || (delta > 0 && cur >= 20) ? 2 : 1);
  const next = Math.max(0, cur + (delta >= 0 ? step : -step));
  applyQueueSpeedLimit(next);
}

function syncQueueResourceProtectionUi(enabled) {
  const isOn = Boolean(enabled);
  const btn = document.getElementById('queue-resource-prot-toggle');
  if (btn) {
    btn.classList.toggle('is-active', isOn);
    btn.classList.toggle('is-off', !isOn);
    btn.setAttribute('aria-pressed', isOn ? 'true' : 'false');
  }
  const stEl = document.getElementById('queue-resource-prot-state');
  if (stEl) {
    stEl.textContent = isOn ? 'ON' : 'OFF';
  }
  const chk = document.getElementById('system_resource_protection');
  if (chk && chk.checked !== isOn) {
    chk.checked = isOn;
    if (typeof toggleResourceProtField === 'function') {
      toggleResourceProtField();
    }
  }
}

async function toggleQueueResourceProtection() {
  const btn = document.getElementById('queue-resource-prot-toggle');
  const prev = btn ? btn.getAttribute('aria-pressed') === 'true' : true;
  const next = !prev;
  syncQueueResourceProtectionUi(next);
  try {
    const fd = new FormData();
    fd.append('system_resource_protection', next ? 'true' : 'false');
    const res = await fetch('/api/queue/speed-limit', { method: 'POST', body: fd });
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    const data = await res.json();
    if (data && data.system_resource_protection !== undefined) {
      syncQueueResourceProtectionUi(Boolean(data.system_resource_protection));
    }
    await refreshQueue();
  } catch (err) {
    console.warn('[OmniSym] Toggle resource protection error:', err);
    syncQueueResourceProtectionUi(prev);
  }
}

async function batchAction(action, hashes) {
  if (!hashes.length) return;
  if (action === 'retry' && window.currentQueueItems) {
    const hashSet = new Set(hashes);
    window.currentQueueItems.forEach(it => {
      if (hashSet.has(it.hash)) {
        it.state = it.is_ddl ? 'resolving' : 'downloading';
        it.progress = 0;
        it.error_msg = '';
      }
    });
    renderQueue(window.currentQueueItems);
  }
  const fd = new FormData();
  fd.append('hashes', hashes.join('|'));
  await fetch('/api/v2/torrents/' + action, { method: 'POST', body: fd });
  await refreshQueue();
}

function batchSelected(action) {
  const selected = getSelectedHashes();
  if (!selected.length && (action === 'resume' || action === 'pause' || action === 'stop' || action === 'retry')) {
    if (action !== 'retry' && typeof globalQueueControl === 'function') {
      return globalQueueControl(action + '_all');
    }
    const allItems = Array.isArray(window.currentQueueItems) ? window.currentQueueItems : [];
    const errorStates = new Set(['error', 'missingFiles', 'stalledDL']);
    const targetList = action === 'retry'
      ? allItems.filter(it => errorStates.has(it.state) || Boolean(it.error_msg))
      : allItems;
    const hashes = (targetList.length ? targetList : allItems).map(it => it.hash).filter(Boolean);
    return batchAction(action, hashes);
  }
  return batchAction(action, selected);
}

async function hardResetItems(hashes) {
  if (!hashes || !hashes.length) return;
  const msg = t('confirm_hard_reset') || 'Effacer les fichiers / sous-dossier téléchargés et recommencer le débridage + téléchargement à 0 ?';
  if (!confirm(msg)) return;
  if (window.currentQueueItems) {
    const hashSet = new Set(hashes);
    window.currentQueueItems.forEach(it => {
      if (hashSet.has(it.hash)) {
        it.state = it.is_ddl ? 'resolving' : 'downloading';
        it.progress = 0;
        it.error_msg = '';
        it.retry_status = '';
      }
    });
    renderQueue(window.currentQueueItems);
  }
  const fd = new FormData();
  fd.append('hashes', hashes.join('|'));
  fd.append('clean_local', 'true');
  await fetch('/api/v2/torrents/retry', { method: 'POST', body: fd });
  await refreshQueue();
}

function hardResetSelected() {
  hardResetItems(getSelectedHashes());
}

let ffCurrentHash = '';
let ffCurrentOffset = 0;
let ffCurrentLimit = 50;
let ffCurrentTotal = 0;
let ffCurrentFilter = 'all';
let ffCurrentKeywords = '';
let ffProtectedMatches = 0;
let ffLastLoadedFiles = [];
let ffKeywordsDebounceTimer = null;
const FF_KW_STORAGE_KEY = 'omnisym_ff_keywords';

const expandedPackHashes = new Set();

function togglePackFiles(hashId) {
  if (!hashId) return;
  if (expandedPackHashes.has(hashId)) {
    expandedPackHashes.delete(hashId);
  } else {
    expandedPackHashes.add(hashId);
  }
  if (window.currentQueueItems) {
    renderQueue(window.currentQueueItems);
  }
}

function renderPackFilesHtml(files) {
  return files.map((f, idx) => {
    const st = String(f.status || 'pending');
    let icon = '⏳';
    if (st === 'done') icon = '✅';
    else if (st === 'downloading') icon = '⬇️';
    else if (st === 'skipped' || st === 'error') icon = '⚠️';
    else if (st === 'excluded') icon = '🚫';
    const sz = Number(f.size) > 0 ? formatSize(Number(f.size)) : '--';
    return `<div class="pack-file-row">
      <span style="color:#8b949e;font-size:10px;min-width:22px;">#${idx + 1}</span>
      <span class="pack-file-name" title="${esc(f.name)}">${esc(f.name)}</span>
      <span class="mono" style="color:#8b949e;font-size:10.5px;">${sz}</span>
      <span>${icon}</span>
    </div>`;
  }).join('');
}

function renderConflictBoxHtml(hashId, conflictInfo) {
  const files = (conflictInfo && Array.isArray(conflictInfo.files)) ? conflictInfo.files : [];
  const total = (conflictInfo && conflictInfo.total) || files.length || 1;
  const preview = files.slice(0, 3).map(f => esc(f.name || f.dst || '')).filter(Boolean).join(', ');
  const more = total > 3 ? ` (+${total - 3})` : '';
  return `<div class="conflict-box">
    <div style="color:#d29922;font-weight:600;">⚠️ ${esc(t('conflict_detected') || 'Fichier identique déjà existant')} : <span style="color:var(--text-bright,#e6edf3);font-weight:400;">${preview}${more}</span></div>
    <div class="conflict-actions">
      <button type="button" class="btn-sec" onclick="resolveConflict('${hashId}', 'rename')">📝 ${esc(t('btn_conflict_rename') || 'Renommer')}</button>
      <button type="button" class="btn-warn" onclick="resolveConflict('${hashId}', 'skip')">⏭️ ${esc(t('btn_conflict_skip') || 'Ignorer')}</button>
      <button type="button" class="btn-del" onclick="resolveConflict('${hashId}', 'overwrite')">♻️ ${esc(t('btn_conflict_overwrite') || 'Écraser')}</button>
    </div>
  </div>`;
}

async function resolveConflict(hashId, action) {
  if (!hashId || !action) return;
  const fd = new FormData();
  fd.append('action', action);
  try {
    const res = await fetch(`/api/queue/${encodeURIComponent(hashId)}/conflict`, { method: 'POST', body: fd });
    if (res.ok && typeof refreshQueue === 'function') {
      refreshQueue();
    }
  } catch (e) {}
}

async function forceStartItem(hashId, btn) {
  if (!hashId) return;
  if (btn) btn.disabled = true;
  try {
    const res = await fetch(`/api/queue/${encodeURIComponent(hashId)}/force-start`, { method: 'POST' });
    if (res.ok) {
      if (typeof refreshQueue === 'function') refreshQueue();
      return;
    }
  } catch (e) {}
  if (btn) btn.disabled = false;
}

function parseFolderKeywords(raw) {
  const seen = new Set();
  const out = [];
  String(raw || '').split(/[\s,;]+/).forEach(part => {
    const kw = part.trim().toLowerCase();
    if (kw && !seen.has(kw)) {
      seen.add(kw);
      out.push(kw);
    }
  });
  return out;
}

function _syncFolderKeywordInputUI() {
  const inp = document.getElementById('ff-kw-input');
  const clearBtn = document.getElementById('ff-kw-clear-btn');
  if (inp && inp.value !== ffCurrentKeywords) {
    inp.value = ffCurrentKeywords;
  }
  if (clearBtn) {
    clearBtn.style.display = parseFolderKeywords(ffCurrentKeywords).length ? '' : 'none';
  }
}

function updateFolderKeywordButtons() {
  const kws = parseFolderKeywords(ffCurrentKeywords);
  const hasKw = kws.length > 0;
  const selBtn = document.getElementById('ff-kw-select-btn');
  const excBtn = document.getElementById('ff-kw-exclude-btn');
  if (selBtn) {
    selBtn.disabled = !hasKw || ffLastLoadedFiles.length === 0;
    selBtn.textContent = `☑️ ${t('ff_kw_select') || 'Sélectionner mots-clés'}`;
  }
  if (excBtn) {
    excBtn.disabled = !hasKw || ffCurrentTotal === 0;
    excBtn.textContent = hasKw
      ? `🚫 ${(t('ff_kw_exclude_count') || 'Exclure mots-clés ({n})').replace('{n}', String(ffCurrentTotal))}`
      : `🚫 ${t('ff_kw_exclude') || 'Exclure mots-clés'}`;
  }
}

function openFolderFilesModal(hashId) {
  if (!hashId) return;
  ffCurrentHash = hashId;
  ffCurrentOffset = 0;
  ffCurrentFilter = 'all';
  ffProtectedMatches = 0;
  ffLastLoadedFiles = [];
  try {
    ffCurrentKeywords = localStorage.getItem(FF_KW_STORAGE_KEY) || '';
  } catch (e) {
    ffCurrentKeywords = '';
  }
  const fltSel = document.getElementById('ff-status-filter');
  if (fltSel) fltSel.value = 'all';
  _syncFolderKeywordInputUI();
  updateFolderKeywordButtons();
  modalOpen = true;
  const modal = document.getElementById('folder-files-modal');
  if (modal) modal.style.display = 'flex';
  loadFolderFilesBlock();
}

function closeFolderFilesModal() {
  modalOpen = false;
  ffCurrentHash = '';
  const modal = document.getElementById('folder-files-modal');
  if (modal) modal.style.display = 'none';
}

function stepFolderFilesBlock(delta) {
  const next = Math.max(0, ffCurrentOffset + delta * ffCurrentLimit);
  if (next >= ffCurrentTotal && delta > 0) return;
  ffCurrentOffset = next;
  loadFolderFilesBlock();
}

function jumpFolderFilesBlock(offsetVal) {
  ffCurrentOffset = Math.max(0, Number(offsetVal) || 0);
  loadFolderFilesBlock();
}

function changeFolderFilesLimit(limitVal) {
  ffCurrentLimit = Math.max(1, Number(limitVal) || 50);
  ffCurrentOffset = 0;
  loadFolderFilesBlock();
}

function setFolderFilesFilter(fltVal) {
  ffCurrentFilter = fltVal || 'all';
  ffCurrentOffset = 0;
  const fltSel = document.getElementById('ff-status-filter');
  if (fltSel) fltSel.value = ffCurrentFilter;
  loadFolderFilesBlock();
}

async function loadFolderFilesBlock() {
  if (!ffCurrentHash) return;
  const tbody = document.getElementById('ff-tbody');
  if (tbody) tbody.innerHTML = '<tr><td colspan="6" style="padding:12px;text-align:center;color:#8b949e;">⏳ Chargement...</td></tr>';
  try {
    const kwParam = ffCurrentKeywords ? `&keywords=${encodeURIComponent(ffCurrentKeywords)}` : '';
    const res = await fetch(`/api/queue/${encodeURIComponent(ffCurrentHash)}/files?offset=${ffCurrentOffset}&limit=${ffCurrentLimit}&status_filter=${encodeURIComponent(ffCurrentFilter)}${kwParam}`, { cache: 'no-store' });
    if (!res.ok) return;
    const data = await res.json();
    ffCurrentTotal = Number(data.total) || 0;
    ffProtectedMatches = Number(data.protected_matches) || 0;

    const titleEl = document.getElementById('ff-modal-title');
    if (titleEl) titleEl.textContent = `📁 ${data.name || ''} (${ffCurrentTotal})`;
    _syncFolderPauseBtn();

    const concSel = document.getElementById('ff-concurrency-select');
    if (concSel && data.folder_concurrent_files) {
      concSel.value = String(data.folder_concurrent_files);
    }

    const sum = data.summary || {};
    const sumEl = document.getElementById('ff-summary-bar');
    if (sumEl) {
      sumEl.innerHTML = `
        <span class="badge pause" style="cursor:pointer;" onclick="setFolderFilesFilter('all')" title="Tout afficher">📋 ${data.total_all ?? ffCurrentTotal} total</span>
        <span class="badge ok" style="cursor:pointer;" onclick="setFolderFilesFilter('done')" title="${esc(t('ff_tip_filter_done') || 'Filtrer : terminés')}">✅ ${sum.done || 0} terminé(s)</span>
        <span class="badge run" style="cursor:pointer;" onclick="setFolderFilesFilter('downloading')" title="${esc(t('ff_tip_filter_downloading') || 'Filtrer : en cours')}">⬇️ ${sum.downloading || 0} en cours</span>
        <span class="badge pause" style="cursor:pointer;" onclick="setFolderFilesFilter('pending')" title="${esc(t('ff_tip_filter_pending') || 'Filtrer : en attente')}">⏳ ${sum.pending || 0} en attente</span>
        ${sum.skipped ? `<span class="badge err" style="cursor:pointer;" onclick="setFolderFilesFilter('skipped')" title="${esc(t('ff_tip_filter_skipped') || 'Filtrer : ignorés / échecs')}">⚠️ ${sum.skipped} ignoré(s)</span>` : ''}
        ${sum.excluded ? `<span class="badge pause" style="opacity:0.75;cursor:pointer;" onclick="setFolderFilesFilter('excluded')" title="${esc(t('ff_tip_filter_excluded') || 'Filtrer : exclus')}">🚫 ${sum.excluded} exclu(s)</span>` : ''}
      `;
    }

    const sel = document.getElementById('ff-block-select');
    if (sel) {
      const blocks = Math.max(1, Math.ceil(ffCurrentTotal / ffCurrentLimit));
      let opts = '';
      for (let b = 0; b < blocks; b++) {
        const start = b * ffCurrentLimit;
        const end = Math.min(ffCurrentTotal, start + ffCurrentLimit);
        const isSel = start === ffCurrentOffset ? 'selected' : '';
        opts += `<option value="${start}" ${isSel}>Bloc ${b + 1} (${start + 1}–${end})</option>`;
      }
      sel.innerHTML = opts;
    }

    const prevBtn = document.getElementById('ff-prev-btn');
    const nextBtn = document.getElementById('ff-next-btn');
    if (prevBtn) prevBtn.disabled = ffCurrentOffset <= 0;
    if (nextBtn) nextBtn.disabled = ffCurrentOffset + ffCurrentLimit >= ffCurrentTotal;

    const chkAll = document.getElementById('ff-chk-all');
    if (chkAll) chkAll.checked = false;

    const files = data.files || [];
    ffLastLoadedFiles = files;
    if (tbody) {
      if (!files.length) {
        tbody.innerHTML = `<tr><td colspan="6" style="padding:12px;text-align:center;color:#8b949e;">${esc(t('ff_no_files') || 'Aucun fichier')}</td></tr>`;
      } else {
        tbody.innerHTML = files.map(f => {
          let stBadge = `<span class="badge pause">⏳ ${esc(t('ff_badge_pending') || 'En attente')}</span>`;
          let rowStyle = 'border-top:1px solid var(--border-muted);';
          if (f.status === 'done') stBadge = `<span class="badge ok">✅ ${esc(t('ff_badge_done') || 'Terminé')}</span>`;
          else if (f.status === 'downloading') stBadge = `<span class="badge run">⬇️ ${esc(t('ff_badge_downloading') || 'En cours')}</span>`;
          else if (f.status === 'excluded') {
            stBadge = '<span class="badge pause" style="opacity:0.7;">🚫 Exclu</span>';
            rowStyle += 'opacity:0.55;';
          } else if (f.status === 'skipped' || f.status === 'error') {
            stBadge = `<span class="badge err" title="${esc(f.error || '')}">⚠️ Ignoré</span>`;
          }
          const sz = Number(f.size) > 0 ? formatSize(Number(f.size)) : '--';
          const fullTitle = f.rel_path || f.path || f.name || '';
          const actBtn = f.status === 'excluded'
            ? `<button type="button" class="btn-sec" onclick="toggleExcludeFolderFile(${f.index}, false)" title="Restaurer" style="padding:2px 6px;font-size:11px;">↩️</button>`
            : `<button type="button" class="btn-del" onclick="toggleExcludeFolderFile(${f.index}, true)" title="${esc(t('ff_tip_exclude_file') || 'Exclure ce fichier')}" style="padding:2px 6px;font-size:11px;">🗑️</button>`;
          return `<tr style="${rowStyle}">
            <td style="padding:6px 8px;"><input type="checkbox" class="ff-row-chk" value="${f.index}" onchange="updateFolderFilesSel()"></td>
            <td class="mono" style="padding:6px 8px;color:#8b949e;">${f.index}</td>
            <td style="padding:6px 8px;word-break:break-word;" title="${esc(fullTitle)}">${esc(f.name)}</td>
            <td class="mono" style="padding:6px 8px;">${sz}</td>
            <td style="padding:6px 8px;">${stBadge}</td>
            <td style="padding:6px 8px;text-align:right;">${actBtn}</td>
          </tr>`;
        }).join('');
      }
    }
    updateFolderFilesSel();
    updateFolderKeywordButtons();
  } catch (e) {
    ffLastLoadedFiles = [];
    updateFolderKeywordButtons();
    if (tbody) tbody.innerHTML = `<tr><td colspan="6" style="padding:12px;text-align:center;color:#f85149;">${esc(t('ff_load_error') || 'Erreur de chargement')}</td></tr>`;
  }
}

function toggleAllFolderFiles(master) {
  document.querySelectorAll('.ff-row-chk').forEach(c => { c.checked = master.checked; });
  updateFolderFilesSel();
}

function updateFolderFilesSel() {
  const checked = document.querySelectorAll('.ff-row-chk:checked').length;
  const btn = document.getElementById('ff-exclude-sel-btn');
  if (btn) btn.disabled = checked === 0;
}

async function toggleExcludeFolderFile(indexVal, doExclude) {
  if (!ffCurrentHash) return;
  const fd = new FormData();
  fd.append('indices', String(indexVal));
  fd.append('action', doExclude ? 'exclude' : 'restore');
  await fetch(`/api/queue/${encodeURIComponent(ffCurrentHash)}/files/exclude`, { method: 'POST', body: fd });
  await loadFolderFilesBlock();
  updateFolderExcludeBtnLabel();
}


let ffMaxSizeFilterBytes = 0;

function updateFolderExcludeBtnLabel() {
  const btn = document.getElementById('ff-exclude-sel-btn');
  if (!btn) return;
  const checkedCount = document.querySelectorAll('.ff-row-chk:checked').length;
  btn.disabled = checkedCount === 0;
  btn.textContent = checkedCount > 0
    ? `🗑️ ${(t('ff_exclude_selected_count') || 'Exclure sélectionnés ({n})').replace('{n}', String(checkedCount))}`
    : `🗑️ ${t('ff_exclude_selected') || 'Exclure sélectionnés'}`;
}

function filterSmallFolderFiles() {
  ffMaxSizeFilterBytes = ffMaxSizeFilterBytes > 0 ? 0 : (1024 * 1024);
  const rows = Array.from(document.querySelectorAll('#ff-tbody tr'));
  let matched = 0;
  rows.forEach(tr => {
    const sizeCell = tr.children[3];
    const txt = (sizeCell ? sizeCell.textContent : '').trim().toLowerCase();
    const isSmall = txt.endsWith(' o') || txt.endsWith(' ko') || txt.endsWith(' b') || txt.endsWith(' kb');
    if (ffMaxSizeFilterBytes > 0) {
      tr.style.display = isSmall ? '' : 'none';
      if (isSmall) matched += 1;
    } else {
      tr.style.display = '';
    }
  });
  if (typeof showToast === 'function') {
    showToast(
      ffMaxSizeFilterBytes > 0
        ? (t('ff_toast_lt_1mb_on') || 'Filtre < 1 Mo actif ({n} fichier(s) visible(s) sur ce bloc)').replace('{n}', String(matched))
        : (t('ff_toast_lt_1mb_off') || 'Filtre < 1 Mo d\u00e9sactiv\u00e9'),
      'info'
    );
  }
}

function jumpToPendingFolderFiles() {
  ffMaxSizeFilterBytes = 0;
  const fltSel = document.getElementById('ff-status-filter');
  if (fltSel) {
    fltSel.value = 'pending';
  }
  if (typeof setFolderFilesFilter === 'function') {
    setFolderFilesFilter('pending');
  } else {
    ffCurrentFilter = 'pending';
    ffCurrentOffset = 0;
    loadFolderFilesBlock();
  }
}

document.addEventListener('change', function(ev) {
  if (ev.target && (ev.target.classList.contains('ff-row-chk') || ev.target.id === 'ff-chk-all')) {
    updateFolderExcludeBtnLabel();
  }
});

async function excludeSelectedFolderFiles() {
  if (!ffCurrentHash) return;
  const ids = Array.from(document.querySelectorAll('.ff-row-chk:checked')).map(c => c.value);
  if (!ids.length) return;
  const fd = new FormData();
  fd.append('indices', ids.join(','));
  fd.append('action', 'exclude');
  await fetch(`/api/queue/${encodeURIComponent(ffCurrentHash)}/files/exclude`, { method: 'POST', body: fd });
  await loadFolderFilesBlock();
}

async function changeFolderConcurrency(val) {
  const fd = new FormData();
  fd.append('concurrency', String(val || 3));
  await fetch('/api/queue/folder-concurrency', { method: 'POST', body: fd });
}

function _syncFolderPauseBtn() {
  const btn = document.getElementById('ff-pause-btn');
  if (!btn || !ffCurrentHash) return;
  const it = (window.currentQueueItems || []).find(x => x.hash === ffCurrentHash);
  const isPaused = it && it.state === 'pausedDL';
  btn.textContent = isPaused ? `▶️ ${t('btn_resume') || 'Reprendre'}` : `⏸️ ${t('btn_pause') || 'Pause'}`;
  btn.className = isPaused ? 'btn-sec' : 'btn-warn';
}

async function toggleFolderPause() {
  if (!ffCurrentHash) return;
  const it = (window.currentQueueItems || []).find(x => x.hash === ffCurrentHash);
  const isPaused = it && it.state === 'pausedDL';
  const action = isPaused ? 'resume' : 'pause';
  const fd = new FormData();
  fd.append('hashes', ffCurrentHash);
  await fetch('/api/v2/torrents/' + action, { method: 'POST', body: fd });
  if (it) it.state = isPaused ? 'queued' : 'pausedDL';
  _syncFolderPauseBtn();
  await loadFolderFilesBlock();
}

async function excludeFolderExtensions() {
  if (!ffCurrentHash) return;
  const inp = document.getElementById('ff-ext-input');
  const exts = inp ? inp.value.trim() : '';
  if (!exts) return;
  const fd = new FormData();
  fd.append('extensions', exts);
  fd.append('action', 'exclude');
  await fetch(`/api/queue/${encodeURIComponent(ffCurrentHash)}/files/exclude`, { method: 'POST', body: fd });
  await loadFolderFilesBlock();
}

function onFolderKeywordsInput() {
  const inp = document.getElementById('ff-kw-input');
  ffCurrentKeywords = inp ? inp.value : '';
  try {
    if (ffCurrentKeywords.trim()) localStorage.setItem(FF_KW_STORAGE_KEY, ffCurrentKeywords);
    else localStorage.removeItem(FF_KW_STORAGE_KEY);
  } catch (e) {}
  _syncFolderKeywordInputUI();
  updateFolderKeywordButtons();
  if (ffKeywordsDebounceTimer) clearTimeout(ffKeywordsDebounceTimer);
  ffKeywordsDebounceTimer = setTimeout(() => {
    ffCurrentOffset = 0;
    loadFolderFilesBlock();
  }, 220);
}

function applyFolderKeywordsNow() {
  if (ffKeywordsDebounceTimer) clearTimeout(ffKeywordsDebounceTimer);
  const inp = document.getElementById('ff-kw-input');
  ffCurrentKeywords = inp ? inp.value : '';
  ffCurrentOffset = 0;
  _syncFolderKeywordInputUI();
  loadFolderFilesBlock();
}

function clearFolderKeywords() {
  if (ffKeywordsDebounceTimer) clearTimeout(ffKeywordsDebounceTimer);
  ffCurrentKeywords = '';
  ffCurrentOffset = 0;
  try { localStorage.removeItem(FF_KW_STORAGE_KEY); } catch (e) {}
  _syncFolderKeywordInputUI();
  loadFolderFilesBlock();
}

function selectKeywordFolderFiles() {
  const kws = parseFolderKeywords(ffCurrentKeywords);
  if (!kws.length) return;
  const matchIdxSet = new Set();
  ffLastLoadedFiles.forEach(f => {
    const candidates = [f.name, f.path, f.rel_path]
      .filter(Boolean)
      .map(s => String(s).toLowerCase());
    if (kws.some(kw => candidates.some(txt => txt.includes(kw)))) {
      matchIdxSet.add(String(f.index));
    }
  });
  document.querySelectorAll('.ff-row-chk').forEach(chk => {
    chk.checked = matchIdxSet.has(String(chk.value));
  });
  updateFolderFilesSel();
  updateFolderExcludeBtnLabel();
}

async function excludeKeywordFolderFiles() {
  if (!ffCurrentHash) return;
  const kws = parseFolderKeywords(ffCurrentKeywords);
  if (!kws.length) return;
  let includeActive = false;
  if (ffProtectedMatches > 0 && ffProtectedMatches >= ffCurrentTotal) {
    const msg = (t('ff_kw_confirm_active') || 'Les {n} fichier(s) correspondant(s) sont déjà terminés ou en cours. Voulez-vous quand même les exclure ?')
      .replace('{n}', String(ffProtectedMatches));
    if (!window.confirm(msg)) return;
    includeActive = true;
  }
  const fd = new FormData();
  fd.append('keywords', ffCurrentKeywords);
  fd.append('status_filter', ffCurrentFilter || 'all');
  fd.append('include_active', includeActive ? 'true' : 'false');
  fd.append('action', 'exclude');
  const res = await fetch(`/api/queue/${encodeURIComponent(ffCurrentHash)}/files/exclude`, { method: 'POST', body: fd });
  if (res.ok && typeof showToast === 'function') {
    const payload = await res.json().catch(() => ({}));
    const changed = Number(payload.changed) || 0;
    const skippedActive = Number(payload.skipped_active) || 0;
    if (changed > 0 && skippedActive > 0) {
      showToast(
        (t('ff_kw_toast_excluded_protected') || '{n} fichier(s) exclu(s) ({p} terminé(s)/en cours préservé(s))')
          .replace('{n}', String(changed))
          .replace('{p}', String(skippedActive)),
        'info'
      );
    } else if (changed > 0) {
      showToast((t('ff_kw_toast_excluded') || '{n} fichier(s) exclu(s) par mots-clés').replace('{n}', String(changed)), 'ok');
    } else {
      showToast(t('ff_kw_toast_none') || 'Aucun fichier à exclure pour ces mots-clés', 'info');
    }
  }
  await loadFolderFilesBlock();
  if (typeof refreshQueue === 'function') refreshQueue();
}

function getDeleteOptions(group) {
  const map = {
    torrent: [
      {
        value: 'omnisym',
        label: t('del_opt_omnisym_only') || "Supprimer d'OmniSym uniquement",
        hint: t('del_hint_omnisym_only') || 'Retire de la file OmniSym (conserve les fichiers locaux et le magnet)',
        targets: ['OmniSym'],
      },
      {
        value: 'omnisym_magnets',
        label: t('del_opt_omnisym_magnets') || 'Supprimer OmniSym + magnets',
        hint: t('del_hint_omnisym_magnets') || 'Retire de la file OmniSym et supprime les magnets associés (conserve les fichiers locaux)',
        targets: ['OmniSym', 'Magnets'],
      },
      {
        value: 'local',
        label: t('del_opt_local_only') || 'Supprimer en local uniquement',
        hint: t('del_hint_local_only') || 'Supprime les fichiers sur le disque (conserve dans OmniSym et le magnet)',
        targets: ['Local'],
      },
      {
        value: 'local_and_magnets',
        label: t('del_opt_local_magnets') || 'Supprimer local + magnets',
        hint: t('del_hint_local_magnets') || 'Supprime les fichiers locaux et les magnets associés (conserve dans OmniSym)',
        targets: ['Local', 'Magnets'],
      },
      {
        value: 'all',
        label: t('del_label_all_full') || 'Tout supprimer (local + magnets + OmniSym)',
        hint: t('del_hint_all_full') || 'Suppression complète : fichiers locaux, magnets associés et entrée OmniSym',
        targets: ['Local', 'Magnets', 'OmniSym'],
      },
    ],
    direct: [
      {
        value: 'omnisym',
        label: t('del_opt_omnisym_only') || "Supprimer d'OmniSym uniquement",
        hint: t('del_hint_link_omnisym_only') || 'Retire le lien de la file OmniSym (conserve les fichiers locaux)',
        targets: ['OmniSym'],
      },
      {
        value: 'local',
        label: t('del_opt_local_only') || 'Supprimer en local uniquement',
        hint: t('del_hint_link_local_only') || 'Supprime les fichiers sur le disque (conserve le lien dans OmniSym)',
        targets: ['Local'],
      },
      {
        value: 'both',
        label: t('del_opt_both_full') || 'Supprimer les deux (local + OmniSym)',
        hint: t('del_hint_link_both') || "Supprime les fichiers locaux et retire le lien d'OmniSym",
        targets: ['Local', 'OmniSym'],
      },
    ],
    mixed: [
      {
        value: 'omnisym',
        label: t('del_opt_omnisym_only') || "Supprimer d'OmniSym uniquement",
        hint: t('del_hint_multi_omnisym_only') || "Retire les éléments d'OmniSym (conserve les fichiers locaux)",
        targets: ['OmniSym'],
      },
      {
        value: 'local',
        label: t('del_opt_local_only') || 'Supprimer en local uniquement',
        hint: t('del_hint_multi_local_only') || 'Supprime les fichiers locaux (conserve les entrées dans OmniSym)',
        targets: ['Local'],
      },
    ],
  };
  return map[group] || map.torrent;
}

let pendingDeleteTypeGroup = 'torrent';
let pendingDeleteConfirmArmed = false;

function resolveDeleteTypeGroup(hashes) {
  const itemsMap = new Map((window.currentQueueItems || []).map(it => [String(it.hash || '').toLowerCase(), it]));
  const matched = hashes.map(h => itemsMap.get(String(h || '').toLowerCase())).filter(Boolean);
  if (!matched.length) {
    return { group: 'torrent', apiItemType: '' };
  }
  const allDirect = matched.every(it => Boolean(it.is_ddl));
  const anyDirect = matched.some(it => Boolean(it.is_ddl));
  if (allDirect) {
    return { group: 'direct', apiItemType: 'direct' };
  }
  if (anyDirect) {
    return { group: 'mixed', apiItemType: '' };
  }
  return { group: 'torrent', apiItemType: 'magnet' };
}

function getSelectedDeleteMode() {
  const checked = document.querySelector('input[name="opt-del-mode"]:checked');
  return checked ? checked.value : '';
}

function onDeleteModeChange() {
  pendingDeleteConfirmArmed = false;
  const confirmBox = document.getElementById('del-confirm-box');
  if (confirmBox) confirmBox.style.display = 'none';
  const btn = document.getElementById('del-confirm-btn');
  if (btn) btn.textContent = t('btn_confirm_delete') || 'Confirmer la suppression';
  const fb = document.getElementById('del-modal-feedback');
  if (fb) fb.style.display = 'none';
}

function renderDeleteOptions(group) {
  const container = document.getElementById('del-options-container');
  if (!container) return;
  const options = getDeleteOptions(group);
  const storageKey = 'omnisym_del_mode_' + group;
  const isRemembered = localStorage.getItem('omnisym_del_remember_' + group) === '1';
  const savedMode = isRemembered ? localStorage.getItem(storageKey) : null;
  const defaultVal = options.some(o => o.value === savedMode)
    ? savedMode
    : options[options.length - 1].value;

  const remChk = document.getElementById('opt-del-remember');
  if (remChk) remChk.checked = isRemembered;

  container.innerHTML = options.map(opt => {
    const isChecked = opt.value === defaultVal ? 'checked' : '';
    const badges = opt.targets.map(tg =>
      `<span style="font-size:10.5px;padding:1px 6px;border-radius:4px;background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.14);margin-left:4px;">${esc(tg)}</span>`
    ).join('');
    return `
      <label for="opt-del-mode-${esc(opt.value)}" style="display:flex;align-items:flex-start;gap:10px;padding:9px 11px;border-radius:8px;border:1px solid var(--border-muted);cursor:pointer;background:rgba(255,255,255,0.02);">
        <input type="radio" name="opt-del-mode" id="opt-del-mode-${esc(opt.value)}" value="${esc(opt.value)}" ${isChecked} onchange="onDeleteModeChange()" style="margin-top:3px;">
        <div style="flex:1;min-width:0;">
          <div style="font-weight:600;font-size:13px;">${esc(opt.label)} ${badges}</div>
          <div style="font-size:11.5px;color:#8b949e;margin-top:2px;">${esc(opt.hint)}</div>
        </div>
      </label>
    `;
  }).join('');
}

function openDeleteModal(hashes) {
  if (!hashes || !hashes.length) return;
  pendingDeleteHashes = hashes;
  pendingDeleteConfirmArmed = false;
  modalOpen = true;

  const resolved = resolveDeleteTypeGroup(hashes);
  pendingDeleteTypeGroup = resolved.group;

  const badge = document.getElementById('del-type-badge');
  if (badge) {
    if (resolved.group === 'direct') {
      badge.textContent = t('del_type_badge_direct') || 'Lien direct (3 options)';
    } else if (resolved.group === 'mixed') {
      badge.textContent = t('del_type_badge_mixed') || 'Sélection mixte (2 options)';
    } else {
      badge.textContent = t('del_type_badge_torrent') || 'Magnet / Torrent (5 options)';
    }
  }

  const mixedNotice = document.getElementById('del-mixed-notice');
  if (mixedNotice) {
    mixedNotice.style.display = resolved.group === 'mixed' ? 'block' : 'none';
  }

  document.getElementById('del-modal-desc').textContent = t('modal_desc', { n: hashes.length });
  renderDeleteOptions(resolved.group);

  const confirmBox = document.getElementById('del-confirm-box');
  if (confirmBox) confirmBox.style.display = 'none';
  const fb = document.getElementById('del-modal-feedback');
  if (fb) fb.style.display = 'none';
  const btn = document.getElementById('del-confirm-btn');
  if (btn) {
    btn.disabled = false;
    btn.textContent = t('btn_confirm_delete') || 'Confirmer la suppression';
  }

  document.getElementById('del-modal').style.display = 'flex';
}

function deleteSelected() {
  openDeleteModal(getSelectedHashes());
}

function closeDeleteModal() {
  modalOpen = false;
  pendingDeleteHashes = [];
  pendingDeleteConfirmArmed = false;
  document.getElementById('del-modal').style.display = 'none';
}

function showDeleteFeedback(msg, isError) {
  const fb = document.getElementById('del-modal-feedback');
  if (!fb) return;
  fb.style.display = 'block';
  fb.style.background = isError ? 'rgba(248,81,73,0.14)' : 'rgba(210,153,34,0.14)';
  fb.style.border = isError ? '1px solid rgba(248,81,73,0.5)' : '1px solid rgba(210,153,34,0.5)';
  fb.style.color = isError ? '#ff7b72' : '#e3b341';
  fb.textContent = msg;
}

async function confirmDelete() {
  if (!pendingDeleteHashes.length) return;
  const selectedMode = getSelectedDeleteMode();
  const options = getDeleteOptions(pendingDeleteTypeGroup);
  const optMeta = options.find(o => o.value === selectedMode);

  if (!optMeta) {
    showDeleteFeedback(t('del_err_invalid_option') || 'Veuillez sélectionner une option de suppression valide.', true);
    return;
  }

  if (!pendingDeleteConfirmArmed) {
    pendingDeleteConfirmArmed = true;
    const confirmBox = document.getElementById('del-confirm-box');
    const confirmSummary = document.getElementById('del-confirm-summary');
    const validateBtnLabel = t('del_btn_validate_final') || 'Valider définitivement';
    if (confirmSummary) {
      const itemsMap = new Map((window.currentQueueItems || []).map(it => [String(it.hash || '').toLowerCase(), it]));
      const totalBytes = pendingDeleteHashes.reduce((acc, h) => {
        const it = itemsMap.get(String(h || '').toLowerCase());
        return acc + (it ? (Number(it.size) || 0) : 0);
      }, 0);
      const sizeStr = totalBytes > 0 ? (t('del_size_est', { size: formatBytesSafe(totalBytes) }) || ` — volume estimé : ${formatBytesSafe(totalBytes)}`) : '';
      confirmSummary.textContent =
        t('del_confirm_summary', { label: optMeta.label, targets: optMeta.targets.join(' + '), n: pendingDeleteHashes.length, size: sizeStr, btn: validateBtnLabel }) ||
        `Vous allez exécuter "${optMeta.label}" (cibles : ${optMeta.targets.join(' + ')}) sur ${pendingDeleteHashes.length} élément(s)${sizeStr}. Cliquez sur "${validateBtnLabel}" pour lancer.`;
    }
    if (confirmBox) confirmBox.style.display = 'block';
    const btn = document.getElementById('del-confirm-btn');
    if (btn) btn.textContent = validateBtnLabel;
    return;
  }

  const chkRem = document.getElementById('opt-del-remember');
  const remKey = 'omnisym_del_remember_' + pendingDeleteTypeGroup;
  const modeKey = 'omnisym_del_mode_' + pendingDeleteTypeGroup;
  if (chkRem && chkRem.checked) {
    localStorage.setItem(remKey, '1');
    localStorage.setItem(modeKey, selectedMode);
  } else {
    localStorage.removeItem(remKey);
    localStorage.removeItem(modeKey);
  }

  const resolved = resolveDeleteTypeGroup(pendingDeleteHashes);
  const fd = new FormData();
  fd.append('hashes', pendingDeleteHashes.join('|'));
  fd.append('deleteMode', selectedMode);
  if (resolved.apiItemType) {
    fd.append('itemType', resolved.apiItemType);
  }
  fd.append('confirmed', 'true');

  const btn = document.getElementById('del-confirm-btn');
  if (btn) {
    btn.disabled = true;
    btn.textContent = t('msg_deleting') || 'Suppression en cours...';
  }

  try {
    const res = await fetch('/api/v2/torrents/delete', { method: 'POST', body: fd });
    let data = null;
    try {
      data = await res.json();
    } catch (e) {
      data = null;
    }

    if (!res.ok && res.status !== 207) {
      const errMsg = (data && data.message) ? data.message : (t('del_err_server', { status: res.status }) || `Erreur serveur (HTTP ${res.status})`);
      pendingDeleteConfirmArmed = false;
      if (btn) {
        btn.disabled = false;
        btn.textContent = t('btn_confirm_delete') || 'Confirmer la suppression';
      }
      showDeleteFeedback(errMsg, true);
      return;
    }

    if (data && data.status === 'partial') {
      const failedParts = [];
      for (const stepName of ['local', 'magnets', 'omnisym']) {
        const st = data.steps && data.steps[stepName];
        if (st && Array.isArray(st.failed) && st.failed.length > 0) {
          failedParts.push(`${stepName}: ${st.failed.map(x => x.error || x.name).join(', ')}`);
        }
      }
      pendingDeleteConfirmArmed = false;
      if (btn) {
        btn.disabled = false;
        btn.textContent = t('btn_confirm_delete') || 'Confirmer la suppression';
      }
      showDeleteFeedback(
        t('del_partial_msg', { audit: data.audit_id || '-', fails: failedParts.join(' | ') }) ||
        `Suppression partielle (audit ${data.audit_id || '-'}) — Échecs : ${failedParts.join(' | ')}`,
        false
      );
      await refreshQueue();
      return;
    }

    closeDeleteModal();
    await refreshQueue();
  } catch (err) {
    pendingDeleteConfirmArmed = false;
    if (btn) {
      btn.disabled = false;
      btn.textContent = t('btn_confirm_delete') || 'Confirmer la suppression';
    }
    showDeleteFeedback(t('del_err_network', { err: err.message || err }) || `Erreur réseau lors de la suppression : ${err.message || err}`, true);
  }
}

let pendingChangeModeHashes = [];

function updateChangeModeBtnLabel() {
  const chk = document.getElementById('cm-reset-dl');
  const btn = document.getElementById('cm-confirm-btn');
  if (!btn) return;
  const isReset = !chk || chk.checked;
  btn.textContent = isReset
    ? (t('cm_btn_apply') || 'Appliquer & redémarrer')
    : (t('cm_btn_apply_no_reset') || 'Appliquer sans redémarrer');
}

function openChangeModeModal(hashes) {
  if (!hashes || !hashes.length) return;
  pendingChangeModeHashes = hashes;
  modalOpen = true;

  const itemsMap = new Map((window.currentQueueItems || []).map(it => [it.hash, it]));
  const targets = hashes.map(h => itemsMap.get(h)).filter(Boolean);
  const allDdl = targets.length > 0 && targets.every(it => Boolean(it.is_ddl));
  const anyDdl = targets.some(it => Boolean(it.is_ddl));

  const descEl = document.getElementById('cm-modal-desc');
  if (descEl) {
    if (targets.length === 1) {
      const it = targets[0];
      const curModeLbl = it.is_ddl
        ? (t('tag_ddl') || 'DDL')
        : (it.transfer_mode === 'download' ? t('tag_dl') : t('tag_sym'));
      descEl.textContent = t('cm_modal_desc_one', {
        name: it.name || it.hash,
        mode: curModeLbl,
        cat: it.category || '-',
      });
    } else {
      descEl.textContent = t('cm_modal_desc_multi', { n: hashes.length });
    }
  }

  const modeSel = document.getElementById('cm-transfer-mode');
  const ddlNote = document.getElementById('cm-ddl-note');
  if (modeSel) {
    if (allDdl) {
      modeSel.value = 'download';
      modeSel.disabled = true;
    } else {
      modeSel.disabled = false;
      if (targets.length === 1 && !targets[0].is_ddl) {
        // Pré-sélectionner le mode opposé pour permettre un basculement en 1 clic
        modeSel.value = targets[0].transfer_mode === 'download' ? 'symlink' : 'download';
      } else {
        modeSel.value = 'download';
      }
    }
  }
  if (ddlNote) ddlNote.style.display = anyDdl ? 'block' : 'none';

  const catSel = document.getElementById('cm-category');
  if (catSel) {
    if (targets.length === 1 && targets[0].category) {
      const hasOpt = Array.from(catSel.options).some(o => o.value === targets[0].category);
      catSel.value = hasOpt ? targets[0].category : '__keep__';
    } else {
      catSel.value = '__keep__';
    }
  }

  const resetChk = document.getElementById('cm-reset-dl');
  if (resetChk) resetChk.checked = true;
  updateChangeModeBtnLabel();

  const modal = document.getElementById('change-mode-modal');
  if (modal) modal.style.display = 'flex';
}

function openChangeModeSelected() {
  openChangeModeModal(getSelectedHashes());
}

function closeChangeModeModal() {
  modalOpen = false;
  pendingChangeModeHashes = [];
  const modal = document.getElementById('change-mode-modal');
  if (modal) modal.style.display = 'none';
}

async function confirmChangeMode() {
  if (!pendingChangeModeHashes.length) return;
  const modeSel = document.getElementById('cm-transfer-mode');
  const catSel = document.getElementById('cm-category');
  const resetChk = document.getElementById('cm-reset-dl');

  const reqMode = modeSel ? modeSel.value : '';
  const reqCat = catSel ? catSel.value : '__keep__';
  const shouldReset = !resetChk || resetChk.checked;

  const btn = document.getElementById('cm-confirm-btn');
  if (btn) btn.disabled = true;

  try {
    const fd = new FormData();
    fd.append('hashes', pendingChangeModeHashes.join('|'));
    fd.append('transfer_mode', reqMode);
    fd.append('category', reqCat);
    fd.append('reset', shouldReset ? 'true' : 'false');

    const res = await fetch('/api/v2/torrents/change-mode', { method: 'POST', body: fd });
    if (res.ok && shouldReset && window.currentQueueItems) {
      const hashSet = new Set(pendingChangeModeHashes);
      window.currentQueueItems.forEach(it => {
        if (hashSet.has(it.hash)) {
          if (!it.is_ddl && (reqMode === 'download' || reqMode === 'symlink')) {
            it.transfer_mode = reqMode;
          }
          if (reqCat && reqCat !== '__keep__') {
            it.category = reqCat;
          }
          it.state = it.is_ddl ? 'resolving' : 'downloading';
          it.progress = 0;
          it.error_msg = '';
        }
      });
      renderQueue(window.currentQueueItems);
    }
    closeChangeModeModal();
    await refreshQueue();
  } finally {
    if (btn) btn.disabled = false;
  }
}

let currentUploadTab = 'magnet';
let selectedTorrentFiles = [];

function openUploadModal(initialTab = 'magnet') {
  modalOpen = true;
  const modal = document.getElementById('upload-modal');
  if (!modal) return;

  const magnetInput = document.getElementById('upload-magnet-text');
  if (magnetInput) magnetInput.value = '';
  const fileInput = document.getElementById('upload-torrent-files');
  if (fileInput) fileInput.value = '';
  const ddlInput = document.getElementById('upload-ddl-text');
  if (ddlInput) ddlInput.value = '';
  const ddlPwd = document.getElementById('upload-ddl-password');
  if (ddlPwd) ddlPwd.value = '';
  selectedTorrentFiles = [];
  updateDropzoneFileList();

  const statusMsg = document.getElementById('upload-status-msg');
  if (statusMsg) {
    statusMsg.style.display = 'none';
    statusMsg.textContent = '';
    statusMsg.className = '';
  }

  const spinner = document.getElementById('upload-spinner');
  if (spinner) spinner.style.display = 'none';
  const submitBtn = document.getElementById('btn-submit-upload');
  if (submitBtn) submitBtn.disabled = false;
  const btnText = document.getElementById('upload-btn-text');
  if (btnText) btnText.textContent = t('btn_send_debrid');

  switchUploadTab(initialTab || 'magnet');
  const defMode = (window.OMNISYM_DEFAULT_SUBFOLDER_MODE || 'none').toLowerCase();
  const defCustom = window.OMNISYM_DEFAULT_SUBFOLDER_CUSTOM || '';

  const subModeEl = document.getElementById('upload-subfolder-mode');
  if (subModeEl) subModeEl.value = defMode;
  const subCustomEl = document.getElementById('upload-subfolder-custom');
  if (subCustomEl) subCustomEl.value = defCustom;
  onUploadSubfolderChange();

  const ddlSubModeEl = document.getElementById('upload-ddl-subfolder-mode');
  if (ddlSubModeEl) ddlSubModeEl.value = defMode;
  const ddlSubCustomEl = document.getElementById('upload-ddl-subfolder-custom');
  if (ddlSubCustomEl) ddlSubCustomEl.value = defCustom;
  onUploadDdlSubfolderChange();

  onUploadCategoryChange();

  modal.style.display = 'flex';
}

function closeUploadModal() {
  modalOpen = false;
  const modal = document.getElementById('upload-modal');
  if (modal) modal.style.display = 'none';
}

function switchUploadTab(tab) {
  currentUploadTab = tab;
  const tabBtnMag = document.getElementById('tab-btn-magnet');
  const tabBtnFile = document.getElementById('tab-btn-file');
  const tabBtnDdl = document.getElementById('tab-btn-ddl');
  const secMag = document.getElementById('upload-sec-magnet');
  const secFile = document.getElementById('upload-sec-file');
  const secDdl = document.getElementById('upload-sec-ddl');
  const optsTorrent = document.getElementById('upload-opts-torrent');
  const optsDdl = document.getElementById('upload-opts-ddl');

  if (tabBtnMag) tabBtnMag.classList.toggle('active', tab === 'magnet');
  if (tabBtnFile) tabBtnFile.classList.toggle('active', tab === 'file');
  if (tabBtnDdl) tabBtnDdl.classList.toggle('active', tab === 'ddl');

  if (secMag) secMag.style.display = tab === 'magnet' ? 'block' : 'none';
  if (secFile) secFile.style.display = tab === 'file' ? 'block' : 'none';
  if (secDdl) secDdl.style.display = tab === 'ddl' ? 'block' : 'none';

  if (optsTorrent) optsTorrent.style.display = tab === 'ddl' ? 'none' : 'block';
  if (optsDdl) optsDdl.style.display = tab === 'ddl' ? 'block' : 'none';

  const modeSel = document.getElementById('upload-transfer-mode');
  if (tab === 'ddl' && modeSel) {
    modeSel.value = 'download';
  }
}

function applyDdlPreset(val, targetInputId) {
  if (!val) return;
  const input = document.getElementById(targetInputId);
  if (!input) return;
  const baseInput = document.getElementById('download_base_dir');
  const baseDir = (baseInput ? baseInput.value.trim() : '') || '/mnt/virtual/Medias/DL';
  const cleanBase = baseDir.replace(/\/+$/, '');

  let sub = val;
  const sel = (typeof event !== 'undefined' && event && event.target) ? event.target : null;
  if (sel && sel.options && sel.selectedIndex >= 0) {
    const opt = sel.options[sel.selectedIndex];
    sub = opt.getAttribute('data-subpath') || val;
  }
  const fullPath = sub.startsWith('/') ? sub : `${cleanBase}/${sub}`;
  input.value = fullPath;
}

function onUploadSubfolderChange() {
  const sel = document.getElementById('upload-subfolder-mode');
  const customField = document.getElementById('upload-subfolder-custom-field');
  if (sel && customField) {
    customField.style.display = sel.value === 'manual' ? 'block' : 'none';
  }
  updateUploadTorrentPreview();
}

function onUploadDdlSubfolderChange() {
  const sel = document.getElementById('upload-ddl-subfolder-mode');
  const customField = document.getElementById('upload-ddl-subfolder-custom-field');
  if (sel && customField) {
    customField.style.display = sel.value === 'manual' ? 'block' : 'none';
  }
}

function onDdlPageSubfolderChange() {
  const sel = document.getElementById('ddl-page-subfolder-mode');
  const customField = document.getElementById('ddl-page-subfolder-custom-field');
  if (sel && customField) {
    customField.style.display = sel.value === 'manual' ? 'block' : 'none';
  }
}

function getCategoryDefaultDestPath() {
  const catSel = document.getElementById('upload-category');
  if (!catSel || catSel.selectedIndex < 0) return '/mnt/virtual/Medias/DL';
  const opt = catSel.options[catSel.selectedIndex];
  if (!opt) return '/mnt/virtual/Medias/DL';
  const sub = opt.getAttribute('data-subpath') || opt.value;
  const baseInput = document.getElementById('download_base_dir');
  const baseDir = (baseInput ? baseInput.value.trim() : '') || '/mnt/virtual/Medias/DL';
  return sub.startsWith('/') ? sub : `${baseDir.replace(/\/+$/, '')}/${sub}`;
}

function onUploadCategoryChange() {
  const destInput = document.getElementById('upload-torrent-dest-path');
  if (destInput) {
    destInput.value = getCategoryDefaultDestPath();
  }
  updateUploadTorrentPreview();
}

function updateUploadTorrentPreview() {
  const catSel = document.getElementById('upload-category');
  const preview = document.getElementById('upload-dest-preview');
  if (!catSel || !preview) return;

  const opt = catSel.options[catSel.selectedIndex];
  if (!opt) return;

  const modeSel = document.getElementById('upload-transfer-mode');
  const selectedMode = modeSel ? modeSel.value : 'auto';
  const mode = (selectedMode === 'download' || selectedMode === 'symlink')
    ? selectedMode
    : (opt.getAttribute('data-mode') || 'download');

  const destInput = document.getElementById('upload-torrent-dest-path');
  let target = (destInput && destInput.value.trim()) ? destInput.value.trim() : getCategoryDefaultDestPath();

  const subModeEl = document.getElementById('upload-subfolder-mode');
  const subMode = subModeEl ? subModeEl.value : 'none';
  const customEl = document.getElementById('upload-subfolder-custom');
  const customVal = customEl ? customEl.value.trim() : '';

  if (subMode === 'auto') {
    target = `${target.replace(/\/+$/, '')}/<${t('preview_subfolder_auto') || 'nom_du_téléchargement'}>`;
  } else if (subMode === 'manual' && customVal) {
    target = `${target.replace(/\/+$/, '')}/${customVal}`;
  }

  const modeTag = mode === 'download' ? `<span class="tag dl">${t('tag_dl')}</span>` : `<span class="tag sym">${t('tag_sym')}</span>`;

  preview.innerHTML = `<span style="font-weight:600;color:var(--text-bright);">${t('lbl_destination')}</span> <code>${esc(target)}</code> <span style="margin-left:6px;">${modeTag}</span>`;
}

function onTorrentFilesSelected(input) {
  if (input && input.files) {
    selectedTorrentFiles = Array.from(input.files);
    updateDropzoneFileList();
  }
}

function updateDropzoneFileList() {
  const listEl = document.getElementById('dropzone-file-list');
  const promptEl = document.getElementById('dropzone-text');
  if (!listEl) return;

  if (selectedTorrentFiles.length > 0) {
    if (promptEl) promptEl.style.display = 'none';
    listEl.innerHTML = `<div style="color:#58a6ff;margin-bottom:4px;">${t('dropzone_files_selected', { n: selectedTorrentFiles.length })}</div>` +
      selectedTorrentFiles.map(f => `<div>📄 ${esc(f.name)} <span style="color:var(--text-muted);font-weight:normal;">(${formatSize(f.size)})</span></div>`).join('');
  } else {
    if (promptEl) promptEl.style.display = 'block';
    listEl.innerHTML = '';
  }
}

async function submitTorrentUpload() {
  const statusMsg = document.getElementById('upload-status-msg');
  const submitBtn = document.getElementById('btn-submit-upload');
  const spinner = document.getElementById('upload-spinner');
  const btnText = document.getElementById('upload-btn-text');

  const catSel = document.getElementById('upload-category');
  const modeSel = document.getElementById('upload-transfer-mode');
  const magnetInput = document.getElementById('upload-magnet-text');
  const ddlInput = document.getElementById('upload-ddl-text');
  const ddlPwd = document.getElementById('upload-ddl-password');

  const category = catSel ? catSel.value : 'torrent-direct';
  const transferMode = modeSel ? modeSel.value : 'auto';
  const magnetVal = magnetInput ? magnetInput.value.trim() : '';
  const ddlVal = ddlInput ? ddlInput.value.trim() : '';

  if (currentUploadTab === 'magnet' && !magnetVal) {
    if (statusMsg) {
      statusMsg.className = 'upload-msg-error';
      statusMsg.textContent = t('err_no_input');
      statusMsg.style.display = 'block';
    }
    return;
  }

  if (currentUploadTab === 'file' && (!selectedTorrentFiles || selectedTorrentFiles.length === 0)) {
    if (statusMsg) {
      statusMsg.className = 'upload-msg-error';
      statusMsg.textContent = t('err_no_input');
      statusMsg.style.display = 'block';
    }
    return;
  }

  if (currentUploadTab === 'ddl' && !ddlVal) {
    if (statusMsg) {
      statusMsg.className = 'upload-msg-error';
      statusMsg.textContent = 'Veuillez saisir au moins un lien direct à débrider.';
      statusMsg.style.display = 'block';
    }
    return;
  }

  const fd = new FormData();
  fd.append('category', category);
  fd.append('transfer_mode', transferMode);

  if (currentUploadTab === 'magnet') {
    fd.append('magnet', magnetVal);
    const torrentDestInput = document.getElementById('upload-torrent-dest-path');
    if (torrentDestInput && torrentDestInput.value.trim()) {
      fd.append('save_path', torrentDestInput.value.trim());
    }
    const subModeEl = document.getElementById('upload-subfolder-mode');
    const customEl = document.getElementById('upload-subfolder-custom');
    if (subModeEl) fd.append('subfolder_mode', subModeEl.value);
    if (customEl && customEl.value.trim()) fd.append('subfolder_custom', customEl.value.trim());
  } else if (currentUploadTab === 'file') {
    for (const file of selectedTorrentFiles) {
      fd.append('torrent_files', file, file.name);
    }
    const torrentDestInput = document.getElementById('upload-torrent-dest-path');
    if (torrentDestInput && torrentDestInput.value.trim()) {
      fd.append('save_path', torrentDestInput.value.trim());
    }
    const subModeEl = document.getElementById('upload-subfolder-mode');
    const customEl = document.getElementById('upload-subfolder-custom');
    if (subModeEl) fd.append('subfolder_mode', subModeEl.value);
    if (customEl && customEl.value.trim()) fd.append('subfolder_custom', customEl.value.trim());
  } else if (currentUploadTab === 'ddl') {
    fd.append('ddl_links', ddlVal);
    if (ddlPwd && ddlPwd.value.trim()) fd.append('ddl_password', ddlPwd.value.trim());
    const ddlDestInput = document.getElementById('upload-ddl-dest-path');
    const ddlRemChk = document.getElementById('upload-ddl-remember-dest');
    if (ddlDestInput && ddlDestInput.value.trim()) {
      fd.append('ddl_destination', ddlDestInput.value.trim());
    }
    if (ddlRemChk && ddlRemChk.checked) {
      fd.append('ddl_remember_default', 'true');
      const pageDest = document.getElementById('ddl-page-dest-path');
      if (pageDest) pageDest.value = ddlDestInput.value.trim();
      const cfgDest = document.getElementById('ddl_download_dir');
      if (cfgDest) cfgDest.value = ddlDestInput.value.trim();
    }
    const ddlSubModeEl = document.getElementById('upload-ddl-subfolder-mode');
    const ddlCustomEl = document.getElementById('upload-ddl-subfolder-custom');
    if (ddlSubModeEl) fd.append('subfolder_mode', ddlSubModeEl.value);
    if (ddlCustomEl && ddlCustomEl.value.trim()) fd.append('subfolder_custom', ddlCustomEl.value.trim());
  }

  if (submitBtn) submitBtn.disabled = true;
  if (spinner) spinner.style.display = 'inline-block';
  if (btnText) btnText.textContent = t('upload_sending');
  if (statusMsg) {
    statusMsg.style.display = 'none';
    statusMsg.textContent = '';
  }

  try {
    const res = await fetch('/api/torrents/upload', {
      method: 'POST',
      body: fd,
    });
    const data = await res.json();
    if (res.ok && (data.status === 'success' || data.status === 'ok')) {
      closeUploadModal();
      await refreshQueue();
    } else {
      const err = data.message || data.detail || t('err_upload_failed');
      if (statusMsg) {
        statusMsg.className = 'upload-msg-error';
        statusMsg.textContent = err;
        statusMsg.style.display = 'block';
      }
    }
  } catch (err) {
    if (statusMsg) {
      statusMsg.className = 'upload-msg-error';
      statusMsg.textContent = `${t('err_upload_failed')} (${err.message || err})`;
      statusMsg.style.display = 'block';
    }
  } finally {
    if (submitBtn) submitBtn.disabled = false;
    if (spinner) spinner.style.display = 'none';
    if (btnText) btnText.textContent = t('btn_send_debrid');
  }
}

async function submitDdlPageUpload() {
  const linksEl = document.getElementById('ddl-page-links');
  const pwdEl = document.getElementById('ddl-page-password');
  const catEl = document.getElementById('ddl-page-category');
  const statusEl = document.getElementById('ddl-page-status-msg');
  const btnEl = document.getElementById('btn-submit-ddl-page');
  const spinnerEl = document.getElementById('ddl-page-spinner');

  const linksVal = linksEl ? linksEl.value.trim() : '';
  if (!linksVal) {
    if (statusEl) {
      statusEl.className = 'upload-msg-error';
      statusEl.textContent = 'Veuillez saisir au moins un lien direct à débrider.';
      statusEl.style.display = 'block';
    }
    return;
  }

  const fd = new FormData();
  fd.append('links', linksVal);
  if (pwdEl && pwdEl.value.trim()) fd.append('password', pwdEl.value.trim());
  if (catEl) fd.append('category', catEl.value);

  const destEl = document.getElementById('ddl-page-dest-path');
  const remEl = document.getElementById('ddl-page-remember-dest');
  if (destEl && destEl.value.trim()) {
    fd.append('destination', destEl.value.trim());
  }
  const ddlPageSubModeEl = document.getElementById('ddl-page-subfolder-mode');
  const ddlPageCustomEl = document.getElementById('ddl-page-subfolder-custom');
  if (ddlPageSubModeEl) fd.append('subfolder_mode', ddlPageSubModeEl.value);
  if (ddlPageCustomEl && ddlPageCustomEl.value.trim()) fd.append('subfolder_custom', ddlPageCustomEl.value.trim());
  if (remEl && remEl.checked) {
    fd.append('remember_default', 'true');
    const modalDest = document.getElementById('upload-ddl-dest-path');
    if (modalDest) modalDest.value = destEl.value.trim();
    const cfgDest = document.getElementById('ddl_download_dir');
    if (cfgDest) cfgDest.value = destEl.value.trim();
  }

  if (btnEl) btnEl.disabled = true;
  if (spinnerEl) spinnerEl.style.display = 'inline-block';
  if (statusEl) statusEl.style.display = 'none';

  try {
    const res = await fetch('/api/ddl/upload', {
      method: 'POST',
      body: fd,
    });
    const data = await res.json();
    if (res.ok && data.status === 'ok') {
      if (statusEl) {
        statusEl.className = 'upload-msg-success';
        statusEl.textContent = data.message || `${data.added} lien(s) DDL ajouté(s) !`;
        statusEl.style.display = 'block';
      }
      if (linksEl) linksEl.value = '';
      if (pwdEl) pwdEl.value = '';
      await refreshQueue();
    } else {
      if (statusEl) {
        statusEl.className = 'upload-msg-error';
        statusEl.textContent = data.message || 'Erreur lors de l\'ajout des liens DDL.';
        statusEl.style.display = 'block';
      }
    }
  } catch (err) {
    if (statusEl) {
      statusEl.className = 'upload-msg-error';
      statusEl.textContent = 'Erreur réseau : ' + err.message;
      statusEl.style.display = 'block';
    }
  } finally {
    if (btnEl) btnEl.disabled = false;
    if (spinnerEl) spinnerEl.style.display = 'none';
  }
}

async function purgeCompleted() {
  const res = await fetch('/api/v2/torrents/info', { cache: 'no-store' });
  const list = await res.json();
  const done = list.filter(t => t.state === 'pausedUP' || t.state === 'stalledUP').map(t => t.hash);
  if (!done.length) return;
  openDeleteModal(done);
}

async function forceSyncQueue() {
  const btn = document.getElementById('btn-force-sync');
  const icon = document.getElementById('force-sync-icon');
  const text = document.getElementById('force-sync-text');
  if (btn) btn.disabled = true;
  if (icon) icon.classList.add('spinning');
  if (text) text.textContent = t('syncing') || 'Synchronisation...';

  try {
    const res = await fetch('/api/queue/force-sync', { method: 'POST' });
    if (res.ok) {
      const data = await res.json();
      let msg = t('sync_success') || 'Synchronisé !';
      if (data.arr_synced && data.arr_synced.length > 0) {
        msg += ` (${data.arr_synced.join(', ')})`;
      }
      if (text) text.textContent = '✅ ' + msg;
    } else {
      if (text) text.textContent = '⚠️ Erreur';
    }
  } catch (e) {
    if (text) text.textContent = '⚠️ Erreur réseau';
  } finally {
    await refreshQueue();
    if (icon) icon.classList.remove('spinning');
    setTimeout(() => {
      if (btn) btn.disabled = false;
      if (text) text.textContent = t('btn_force_refresh') || 'Rafraîchir (Arr / Débrideur / rclone)';
    }, 2500);
  }
}

