// ==========================================
// SCANNER & GESTIONNAIRE DE LIENS MORTS
// ==========================================
let scannerData = null;
let currentMagnetsFilter = 'all';
let isScanning = false;
let allMagnetsExpanded = false;
let scannerPollTimer = null;
let selectedDeadPaths = new Set();

function setScanButtonScanning(scanning, percent = 0, stage = '') {
  const btn = document.getElementById('btn-start-scan');
  const btnForce = document.getElementById('btn-force-scan');
  const btnStop = document.getElementById('btn-stop-scan');
  const spinner = document.getElementById('scan-btn-spinner');
  const text = document.getElementById('scan-btn-text');
  const progContainer = document.getElementById('scanner-progress-container');
  const progStage = document.getElementById('scanner-progress-stage');
  const progPercent = document.getElementById('scanner-progress-percent');
  const progFill = document.getElementById('scanner-progress-fill');

  if (btn) btn.disabled = scanning;
  if (btnForce) btnForce.disabled = scanning;
  if (btnStop) btnStop.style.display = scanning ? 'inline-block' : 'none';
  if (spinner) spinner.style.display = scanning ? 'inline' : 'none';
  if (text) text.textContent = scanning ? (percent > 0 ? (currentLang === 'en' ? `Scanning... (${percent}%)` : `Scan en cours... (${percent}%)`) : (currentLang === 'en' ? 'Scanning...' : 'Scan en cours...')) : t('btn_scan_now');

  if (progContainer) {
    if (scanning) {
      progContainer.style.display = 'block';
      if (progStage) progStage.textContent = stage || (currentLang === 'en' ? 'Starting scan...' : 'Démarrage du scan...');
      if (progPercent) progPercent.textContent = (percent || 0) + '%';
      if (progFill) progFill.style.width = (percent || 0) + '%';
    } else {
      if (progPercent) progPercent.textContent = '100%';
      if (progFill) progFill.style.width = '100%';
      if (progStage) progStage.textContent = t('scan_finished_success');
      setTimeout(() => {
        if (!isScanning) progContainer.style.display = 'none';
      }, 1500);
    }
  }
}

async function triggerQuickDeadCheck() {
  const btn = document.getElementById('btn-quick-dead-check');
  const spinner = document.getElementById('quick-dead-spinner');
  if (btn) btn.disabled = true;
  if (spinner) spinner.style.display = 'inline';

  try {
    const res = await fetch('/api/scanner/quick_check', { method: 'POST' });
    const data = await res.json();
    if (res.ok && data.status === 'success') {
      const count = data.dead_found || 0;
      const elapsed = data.elapsed_seconds || 0;
      const msg = currentLang === 'en'
        ? `Quick check completed in ${elapsed}s: ${count} dead link(s) found.`
        : `Vérification terminée en ${elapsed}s : ${count} lien(s) mort(s) trouvé(s).`;
      await loadScannerData();
      alert(msg);
    } else {
      alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + (data.message || 'Quick check failed'));
    }
  } catch (err) {
    alert((currentLang === 'en' ? 'Network error: ' : 'Erreur réseau : ') + err);
  } finally {
    if (btn) btn.disabled = false;
    if (spinner) spinner.style.display = 'none';
  }
}
window.triggerQuickDeadCheck = triggerQuickDeadCheck;

async function triggerScannerScan(forceFull = false) {
  setScanButtonScanning(true, 5, forceFull ? (currentLang === 'en' ? 'Starting full scan...' : 'Démarrage du scan complet...') : (currentLang === 'en' ? 'Starting scan...' : 'Démarrage du scan...'));
  try {
    const url = forceFull ? '/api/scanner/start?force=true&force_full=true' : '/api/scanner/start?force=true';
    await fetch(url, { method: 'POST' });
    isScanning = true;
    pollScannerStatus();
  } catch (err) {
    alert((currentLang === 'en' ? 'Error starting scan: ' : 'Erreur lors du lancement du scan : ') + err);
    setScanButtonScanning(false);
  }
}

async function stopScannerScan() {
  const btnStop = document.getElementById('btn-stop-scan');
  if (btnStop) {
    btnStop.disabled = true;
    btnStop.innerHTML = '<span>⏳ </span>' + t('btn_scan_stop');
  }
  try {
    await fetch('/api/scanner/stop', { method: 'POST' });
    isScanning = false;
    setScanButtonScanning(false);
    if (scannerPollTimer) clearTimeout(scannerPollTimer);
    const progStage = document.getElementById('scanner-progress-stage');
    if (progStage) progStage.textContent = t('scan_interrupted_user');
    const progContainer = document.getElementById('scanner-progress-container');
    setTimeout(() => {
      if (!isScanning && progContainer) progContainer.style.display = 'none';
    }, 2000);
    await loadScannerData();
  } catch (err) {
    alert((currentLang === 'en' ? 'Error interrupting scan: ' : 'Erreur lors de l\'interruption du scan : ') + err);
  } finally {
    if (btnStop) {
      btnStop.disabled = false;
      btnStop.innerHTML = '<span>⏹️ </span>' + t('btn_scan_stop');
    }
  }
}

async function pollScannerStatus() {
  if (scannerPollTimer) clearTimeout(scannerPollTimer);
  try {
    const res = await fetch('/api/scanner/status');
    const data = await res.json();
    if (data.status === 'scanning') {
      isScanning = true;
      const prog = data.progress || {};
      const pct = prog.percent || 0;
      const stage = prog.stage || (currentLang === 'en' ? 'Scanning...' : 'Scan en cours...');
      setScanButtonScanning(true, pct, stage);
      scannerPollTimer = setTimeout(pollScannerStatus, 1000);
    } else {
      isScanning = false;
      setScanButtonScanning(false);
      await loadScannerData();
    }
  } catch (e) {
    scannerPollTimer = setTimeout(pollScannerStatus, 2000);
  }
}

async function checkScannerStatusOnLoad() {
  try {
    const res = await fetch('/api/scanner/status');
    const data = await res.json();
    if (data.status === 'scanning') {
      isScanning = true;
      const prog = data.progress || {};
      setScanButtonScanning(true, prog.percent || 0, prog.stage || '');
      pollScannerStatus();
    } else {
      if (isScanning) {
        isScanning = false;
        setScanButtonScanning(false);
        await loadScannerData();
      }
    }
  } catch (e) {}
}

async function loadScannerData() {
  try {
    const res = await fetch('/api/scanner/data');
    scannerData = await res.json();
    renderScannerView();
  } catch (err) {
    console.error('Erreur chargement données scanner :', err);
  }
}

function renderScannerView() {
  if (!scannerData) return;
  const stats = scannerData.stats || {};

  // Compteurs statistiques
  const deadCount = (scannerData.dead_symlinks || []).length;
  const elDead = document.getElementById('sc-val-dead');
  if (elDead) elDead.textContent = deadCount;
  const elMags = document.getElementById('sc-val-magnets');
  if (elMags) elMags.textContent = stats.total_magnets || 0;
  const elDups = document.getElementById('sc-val-duplicates');
  if (elDups) elDups.textContent = stats.duplicates || 0;
  const elUnlinked = document.getElementById('sc-val-unlinked');
  if (elUnlinked) elUnlinked.textContent = stats.unlinked || 0;
  const elLinks = document.getElementById('sc-val-links');
  if (elLinks) elLinks.textContent = stats.local_links || 0;

  const elBadgeCount = document.getElementById('dead-links-badge-count');
  if (elBadgeCount) elBadgeCount.textContent = deadCount;

  // Date du dernier scan
  const lastTimeEl = document.getElementById('scan-last-time');
  if (lastTimeEl && scannerData.last_update) {
    const d = new Date(scannerData.last_update * 1000);
    lastTimeEl.textContent = `${t('last_scan_prefix')}${d.toLocaleDateString()} ${d.toLocaleTimeString()}`;
  }

  // Rendu des Liens Morts
  renderDeadLinks(scannerData.dead_symlinks || []);

  // Rendu de la liste des Magnets
  renderMagnetsList(scannerData.grouped_magnets || {});
}

function cleanTitleForSearch(name) {
  if (!name) return '';
  let q = name;
  for (const ext of ['.mkv', '.mp4', '.avi', '.ts', '.wmv', '.m4v', '.mov', '.iso', '.rar', '.zip']) {
    if (q.toLowerCase().endsWith(ext)) {
      q = q.slice(0, -ext.length);
      break;
    }
  }
  q = q.replace(/[._\-]/g, ' ');
  const mYear = q.match(/^(.*?)\b(19\d{2}|20\d{2})\b/i);
  if (mYear) {
    q = `${mYear[1].trim()} ${mYear[2]}`;
  } else {
    const mSeason = q.match(/^(.*?)\b(?:s\d{1,2}|saison|season)\b/i);
    if (mSeason) {
      q = mSeason[1].trim();
    }
  }
  return q.replace(/[^\w\s]/g, ' ').replace(/\s+/g, ' ').trim();
}

function buildMediaLinksHtml(item, { isSmall = false, stopPropagation = false } = {}) {
  const links = [];
  const stopPropAttr = stopPropagation ? ' onclick="event.stopPropagation()"' : '';
  const sizeStyle = isSmall ? 'font-size:10px;padding:1px 5px;' : '';

  const imdbId = (item.imdb_id || '').trim();
  const tvdbId = (item.tvdb_id || '').toString().trim();

  // 1. Lien direct IMDb si imdb_id présent
  if (imdbId) {
    const fullImdb = imdbId.toLowerCase().startsWith('tt') ? imdbId : `tt${imdbId}`;
    const imdbUrl = `https://www.imdb.com/title/${encodeURIComponent(fullImdb)}/`;
    links.push(`<a href="${imdbUrl}" target="_blank" rel="noopener noreferrer" class="badge-tag imdb" style="${sizeStyle}" title="${esc(t('tip_view_imdb') || 'Voir sur IMDb')}"${stopPropAttr}>IMDb ↗</a>`);
  }

  // 2. Lien direct TheTVDB si tvdb_id présent
  if (tvdbId) {
    const tvdbUrl = `https://thetvdb.com/dereferrer/series/${encodeURIComponent(tvdbId)}`;
    links.push(`<a href="${tvdbUrl}" target="_blank" rel="noopener noreferrer" class="badge-tag tvdb" style="${sizeStyle}" title="${esc(t('tip_view_tvdb') || 'Voir sur TheTVDB')}"${stopPropAttr}>TVDb ↗</a>`);
  }

  // 3. Si aucun ID direct n'est disponible, lien de recherche ciblé
  if (!imdbId && !tvdbId) {
    const rawTitle = item.media_title || item.normTitle || item.name || item.filename || '';
    const cleanQuery = cleanTitleForSearch(rawTitle);
    if (cleanQuery) {
      const isSeries = item.media_type === 'sonarr' || /\b(s\d{1,2}|saison|season)\b/i.test(rawTitle);
      if (isSeries) {
        const tvdbSearchUrl = `https://thetvdb.com/search?query=${encodeURIComponent(cleanQuery)}`;
        links.push(`<a href="${tvdbSearchUrl}" target="_blank" rel="noopener noreferrer" class="badge-tag tvdb" style="${sizeStyle}" title="${esc(t('tip_search_tvdb') || 'Rechercher sur TheTVDB')}"${stopPropAttr}>TVDb 🔍</a>`);
      } else {
        const imdbSearchUrl = `https://www.imdb.com/find/?q=${encodeURIComponent(cleanQuery)}`;
        links.push(`<a href="${imdbSearchUrl}" target="_blank" rel="noopener noreferrer" class="badge-tag imdb" style="${sizeStyle}" title="${esc(t('tip_search_imdb') || 'Rechercher sur IMDb')}"${stopPropAttr}>IMDb 🔍</a>`);
      }
    }
  }

  return links.join(' ');
}

function isDeadItemArrMatched(item) {
  return Boolean(item && item.media_id && (item.media_type === 'radarr' || item.media_type === 'sonarr' || item.media_type === 'whisparr'));
}

function updateDeadLinksSelectionUI() {
  const deadList = (scannerData && scannerData.dead_symlinks) || [];
  const total = deadList.length;
  const selectedItems = deadList.filter(d => selectedDeadPaths.has(d.path));
  const selectedCount = selectedItems.length;
  const matchedArrCount = selectedItems.filter(isDeadItemArrMatched).length;

  const chkAll = document.getElementById('dead-chk-all');
  if (chkAll) {
    chkAll.checked = total > 0 && selectedCount === total;
    chkAll.indeterminate = selectedCount > 0 && selectedCount < total;
  }

  const btnSelectAll = document.getElementById('btn-select-all-dead');
  if (btnSelectAll) {
    btnSelectAll.style.display = total > 0 ? 'inline-block' : 'none';
    btnSelectAll.textContent = (total > 0 && selectedCount === total)
      ? t('btn_uncheck_all')
      : t('btn_select_all_dead');
  }

  const arrCountEl = document.getElementById('dead-selected-arr-count');
  if (arrCountEl) arrCountEl.textContent = matchedArrCount;

  const selCountEl = document.getElementById('dead-selected-count');
  if (selCountEl) selCountEl.textContent = selectedCount;

  const btnResearchSel = document.getElementById('btn-research-selected');
  const btnCleanSel = document.getElementById('btn-clean-selected-dead');
  const btnResearchAll = document.getElementById('btn-research-all');
  const btnCleanAll = document.getElementById('btn-clean-all-dead');

  if (total === 0) {
    if (btnResearchSel) btnResearchSel.style.display = 'none';
    if (btnCleanSel) btnCleanSel.style.display = 'none';
    if (btnResearchAll) btnResearchAll.style.display = 'none';
    if (btnCleanAll) btnCleanAll.style.display = 'none';
  } else if (selectedCount > 0) {
    if (btnResearchSel) btnResearchSel.style.display = 'inline-block';
    if (btnCleanSel) btnCleanSel.style.display = 'inline-block';
    if (btnResearchAll) btnResearchAll.style.display = 'none';
    if (btnCleanAll) btnCleanAll.style.display = 'none';
  } else {
    if (btnResearchSel) btnResearchSel.style.display = 'none';
    if (btnCleanSel) btnCleanSel.style.display = 'none';
    if (btnResearchAll) btnResearchAll.style.display = 'inline-block';
    if (btnCleanAll) btnCleanAll.style.display = 'inline-block';
  }
}

function onDeadLinkCheckChange(chk, idx) {
  const item = ((scannerData && scannerData.dead_symlinks) || [])[idx];
  if (!item) return;
  if (chk.checked) {
    selectedDeadPaths.add(item.path);
  } else {
    selectedDeadPaths.delete(item.path);
  }
  const row = chk.closest('tr');
  if (row) row.classList.toggle('dead-row-selected', chk.checked);
  updateDeadLinksSelectionUI();
}

function syncDeadCheckboxesUI(deadList) {
  document.querySelectorAll('.sc-dead-chk').forEach(chk => {
    const idx = parseInt(chk.dataset.idx, 10);
    const item = deadList[idx];
    const isChecked = Boolean(item && selectedDeadPaths.has(item.path));
    chk.checked = isChecked;
    const row = chk.closest('tr');
    if (row) row.classList.toggle('dead-row-selected', isChecked);
  });
  updateDeadLinksSelectionUI();
}

function toggleAllDeadLinks(masterChk) {
  const deadList = (scannerData && scannerData.dead_symlinks) || [];
  if (masterChk && masterChk.checked) {
    deadList.forEach(d => selectedDeadPaths.add(d.path));
  } else {
    selectedDeadPaths.clear();
  }
  syncDeadCheckboxesUI(deadList);
}

function toggleSelectAllDeadLinks() {
  const deadList = (scannerData && scannerData.dead_symlinks) || [];
  if (deadList.length === 0) return;
  const allChecked = deadList.every(d => selectedDeadPaths.has(d.path));
  if (allChecked) {
    selectedDeadPaths.clear();
  } else {
    deadList.forEach(d => selectedDeadPaths.add(d.path));
  }
  syncDeadCheckboxesUI(deadList);
}

function renderDeadLinks(deadList) {
  const table = document.getElementById('dead-links-table');
  const tbody = document.getElementById('dead-links-tbody');
  const emptyMsg = document.getElementById('no-dead-links-msg');

  const validPaths = new Set((deadList || []).map(d => d.path));
  for (const p of Array.from(selectedDeadPaths)) {
    if (!validPaths.has(p)) selectedDeadPaths.delete(p);
  }

  if (!deadList || deadList.length === 0) {
    selectedDeadPaths.clear();
    if (table) table.style.display = 'none';
    if (emptyMsg) emptyMsg.style.display = 'block';
    updateDeadLinksSelectionUI();
    return;
  }

  if (table) table.style.display = 'table';
  if (emptyMsg) emptyMsg.style.display = 'none';

  tbody.innerHTML = deadList.map((item, idx) => {
    const isChecked = selectedDeadPaths.has(item.path);
    let mediaBadge = `<span class="badge-tag unlinked">${esc(t('media_unknown'))}</span>`;
    let researchBtn = '';
    const mediaLinks = buildMediaLinksHtml(item);

    if (item.media_type === 'radarr' && item.media_id) {
      const instName = item.media_instance || 'Radarr';
      mediaBadge = `<div style="display:flex;flex-direction:column;gap:4px;">
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
          <span class="badge-tag radarr">🎬 ${esc(instName)}</span>
          <strong style="font-size:13px;">${esc(item.media_title || item.filename)}</strong>
        </div>
        ${mediaLinks ? `<div style="display:flex;align-items:center;gap:5px;">${mediaLinks}</div>` : ''}
      </div>`;
      researchBtn = `<button type="button" class="btn-sec" style="color:#f5a623;border-color:#f5a623;" onclick="onResearchDeadLinkClick(${idx})">${esc(t('btn_retrigger_radarr'))}</button>`;
    } else if (item.media_type === 'sonarr' && item.media_id) {
      const instName = item.media_instance || 'Sonarr';
      mediaBadge = `<div style="display:flex;flex-direction:column;gap:4px;">
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
          <span class="badge-tag sonarr">📺 ${esc(instName)}</span>
          <strong style="font-size:13px;">${esc(item.media_title || item.filename)}</strong>
        </div>
        ${mediaLinks ? `<div style="display:flex;align-items:center;gap:5px;">${mediaLinks}</div>` : ''}
      </div>`;
      researchBtn = `<button type="button" class="btn-sec" style="color:#58a6ff;border-color:#58a6ff;" onclick="onResearchDeadLinkClick(${idx})">${esc(t('btn_retrigger_sonarr'))}</button>`;
    } else if (item.media_type === 'whisparr' && item.media_id) {
      const instName = item.media_instance || 'Whisparr';
      mediaBadge = `<div style="display:flex;flex-direction:column;gap:4px;">
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
          <span class="badge-tag whisparr">🔞 ${esc(instName)}</span>
          <strong style="font-size:13px;">${esc(item.media_title || item.filename)}</strong>
        </div>
        ${mediaLinks ? `<div style="display:flex;align-items:center;gap:5px;">${mediaLinks}</div>` : ''}
      </div>`;
      researchBtn = `<button type="button" class="btn-sec" style="color:#e066ff;border-color:#e066ff;" onclick="onResearchDeadLinkClick(${idx})">${esc(t('btn_retrigger_whisparr'))}</button>`;
    } else {
      mediaBadge = `<div style="display:flex;flex-direction:column;gap:4px;">
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
          <span class="badge-tag unlinked">${esc(t('media_unknown'))}</span>
          <strong style="font-size:13px;">${esc(item.filename)}</strong>
        </div>
        ${mediaLinks ? `<div style="display:flex;align-items:center;gap:5px;">${mediaLinks}</div>` : ''}
      </div>`;
      researchBtn = `<button type="button" class="btn-sec" style="color:#58a6ff;border-color:#58a6ff;font-size:11px;padding:4px 8px;display:inline-flex;align-items:center;gap:4px;" onclick="onSearchDeadLinkAlternative(${idx})" title="${esc(t('tip_search_alternative'))}"><span>🔍</span> <span>${esc(t('btn_search'))}</span></button>`;
    }

    return `<tr class="${isChecked ? 'dead-row-selected' : ''}">
      <td style="text-align:center;vertical-align:middle;"><input type="checkbox" class="sc-dead-chk" data-idx="${idx}" ${isChecked ? 'checked' : ''} onchange="onDeadLinkCheckChange(this, ${idx})"></td>
      <td>${mediaBadge}</td>
      <td style="font-family:monospace;font-size:12px;word-break:break-all;">${esc(item.path)}</td>
      <td style="font-family:monospace;font-size:11px;color:#f85149;word-break:break-all;">${esc(item.target || t('missing_target'))}</td>
      <td style="display:flex;gap:6px;align-items:center;">
        ${researchBtn}
        <button type="button" class="btn-del" onclick="onCleanDeadSymlinkClick(${idx})">${esc(t('btn_purge'))}</button>
      </td>
    </tr>`;
  }).join('');

  updateDeadLinksSelectionUI();
}

function onResearchDeadLinkClick(idx) {
  const item = (scannerData.dead_symlinks || [])[idx];
  if (!item) return;
  researchDeadLink(item.media_type, item.media_id, item.path, item.media_instance);
}

function onCleanDeadSymlinkClick(idx) {
  const item = (scannerData.dead_symlinks || [])[idx];
  if (!item) return;
  cleanDeadSymlink(item.path);
}

function onSearchDeadLinkAlternative(idx) {
  const item = (scannerData.dead_symlinks || [])[idx];
  if (!item) return;
  const name = item.media_title || item.filename || '';
  if (!name) return;
  if (typeof searchAlternative === 'function') {
    searchAlternative(name);
  } else {
    showTab('finder');
    const input = document.getElementById('finder_query');
    if (input) {
      input.value = name;
      input.focus();
    }
    if (typeof runFinderSearch === 'function') {
      runFinderSearch();
    }
  }
}

function searchScannerMagnetAlternative(magId) {
  let magName = '';
  if (scannerData && scannerData.grouped_magnets) {
    for (const mags of Object.values(scannerData.grouped_magnets)) {
      const found = mags.find(m => m.id === magId);
      if (found) {
        magName = found.name;
        break;
      }
    }
  }
  if (!magName) return;
  if (typeof searchAlternative === 'function') {
    searchAlternative(magName);
  } else {
    showTab('finder');
    const input = document.getElementById('finder_query');
    if (input) {
      input.value = magName;
      input.focus();
    }
    if (typeof runFinderSearch === 'function') {
      runFinderSearch();
    }
  }
}

async function researchDeadLink(mediaType, mediaId, path, mediaInstance = null) {
  const targetLabel = (mediaInstance || mediaType || 'ARR').toUpperCase();
  if (!confirm(t('confirm_research_dead', { mediaType: targetLabel }))) return;
  try {
    const res = await fetch('/api/scanner/research', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        media_type: mediaType,
        media_id: mediaId,
        dead_path: path,
        media_instance: mediaInstance,
      })
    });
    const data = await res.json();
    if (data.status === 'success') {
      alert(currentLang === 'en' ? `Search successfully retriggered in ${mediaType.toUpperCase()}!` : `Recherche relancée avec succès dans ${mediaType.toUpperCase()} !`);
      loadScannerData();
    } else {
      alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + data.message);
    }
  } catch (e) {
    alert((currentLang === 'en' ? 'Network error during search: ' : 'Erreur réseau lors de la relance : ') + e);
  }
}

async function cleanDeadSymlink(path) {
  const item = (scannerData.dead_symlinks || []).find(d => d.path === path);
  const mediaType = item && item.media_type && item.media_type !== 'unknown' ? item.media_type.toUpperCase() : null;
  const mediaTitle = item && item.media_title ? ` (${item.media_title})` : '';

  if (!confirm(t('confirm_clean_single_dead'))) return;

  let deleteFromArr = false;
  if (mediaType) {
    deleteFromArr = confirm(
      t('confirm_delete_media_arr', { mediaType: mediaType, mediaTitle: mediaTitle })
    );
  }

  try {
    const res = await fetch('/api/scanner/clean_dead_symlinks', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ paths: [path], delete_from_arr: deleteFromArr })
    });
    const data = await res.json();
    let msg = currentLang === 'en' ? `${data.deleted} link(s) deleted on disk.` : `${data.deleted} lien(s) supprimé(s) sur le disque.`;
    if (data.deleted_ad > 0) {
      msg += currentLang === 'en' ? `\n${data.deleted_ad} orphaned magnet(s) purged on provider.` : `\n${data.deleted_ad} magnet(s) orphelin(s) purgé(s) sur le fournisseur.`;
    }
    if (data.deleted_arr > 0) {
      msg += currentLang === 'en' ? `\n${data.deleted_arr} item(s) deleted in ${mediaType || 'Radarr/Sonarr'}.` : `\n${data.deleted_arr} élément(s) supprimé(s) dans ${mediaType || 'Radarr/Sonarr'}.`;
    }
    alert(msg);
    loadScannerData();
  } catch (e) {
    alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + e);
  }
}

async function executeBatchResearchDeadLinks(paths, btnId) {
  const btn = document.getElementById(btnId);
  const origHtml = btn ? btn.innerHTML : '';
  if (btn) {
    btn.disabled = true;
    btn.textContent = currentLang === 'en' ? 'Processing...' : 'Traitement en cours...';
  }

  try {
    const fetchOpts = paths
      ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ paths }) }
      : { method: 'POST' };
    const res = await fetch('/api/scanner/research_all_dead', fetchOpts);
    const data = await res.json();
    if (paths) {
      paths.forEach(p => selectedDeadPaths.delete(p));
    } else {
      selectedDeadPaths.clear();
    }
    alert(data.message || (currentLang === 'en' ? `${data.count} search(es) retriggered!` : `${data.count} recherche(s) relancée(s) !`));
    await loadScannerData();
  } catch (e) {
    alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + e);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origHtml;
    }
    updateDeadLinksSelectionUI();
  }
}

async function executeBatchCleanDeadSymlinks(paths, arrItemsCount, btnId) {
  let deleteFromArr = false;
  if (arrItemsCount > 0) {
    deleteFromArr = confirm(t('confirm_delete_from_arr', { n: arrItemsCount }));
  }

  const btn = document.getElementById(btnId);
  const origHtml = btn ? btn.innerHTML : '';
  if (btn) {
    btn.disabled = true;
    btn.textContent = currentLang === 'en' ? 'Purging...' : 'Purge en cours...';
  }

  try {
    const body = paths ? { paths, delete_from_arr: deleteFromArr } : { delete_from_arr: deleteFromArr };
    const res = await fetch('/api/scanner/clean_dead_symlinks', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    });
    const data = await res.json();
    if (paths) {
      paths.forEach(p => selectedDeadPaths.delete(p));
    } else {
      selectedDeadPaths.clear();
    }
    let msg = currentLang === 'en' ? `${data.deleted} dead link(s) purged on disk!` : `${data.deleted} lien(s) mort(s) purgé(s) sur le disque !`;
    if (data.deleted_ad > 0) {
      msg += currentLang === 'en' ? `\n${data.deleted_ad} orphaned magnet(s) purged on provider.` : `\n${data.deleted_ad} magnet(s) orphelin(s) purgé(s) sur le fournisseur.`;
    }
    if (data.deleted_arr > 0) {
      msg += currentLang === 'en' ? `\n${data.deleted_arr} media deleted in Radarr / Sonarr.` : `\n${data.deleted_arr} média(s) supprimé(s) dans Radarr / Sonarr.`;
    }
    alert(msg);
    await loadScannerData();
  } catch (e) {
    alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + e);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origHtml;
    }
    updateDeadLinksSelectionUI();
  }
}

async function researchSelectedDeadLinks() {
  const deadList = (scannerData && scannerData.dead_symlinks) || [];
  const selectedItems = deadList.filter(d => selectedDeadPaths.has(d.path));
  if (selectedItems.length === 0) return alert(t('no_dead_selected'));

  const matched = selectedItems.filter(isDeadItemArrMatched);
  if (matched.length === 0) return alert(t('no_selected_dead_arr'));
  if (!confirm(t('confirm_research_selected_dead', { n: matched.length }))) return;

  await executeBatchResearchDeadLinks(matched.map(d => d.path), 'btn-research-selected');
}

async function cleanSelectedDeadSymlinks() {
  const deadList = (scannerData && scannerData.dead_symlinks) || [];
  const selectedItems = deadList.filter(d => selectedDeadPaths.has(d.path));
  if (selectedItems.length === 0) return alert(t('no_dead_selected'));
  if (!confirm(t('confirm_clean_selected_dead', { n: selectedItems.length }))) return;

  const arrItemsCount = selectedItems.filter(isDeadItemArrMatched).length;
  await executeBatchCleanDeadSymlinks(selectedItems.map(d => d.path), arrItemsCount, 'btn-clean-selected-dead');
}

async function researchAllDeadLinks() {
  const matched = (scannerData.dead_symlinks || []).filter(isDeadItemArrMatched);
  if (matched.length === 0) return alert(t('no_dead_arr'));
  if (!confirm(t('confirm_research_all_dead', { n: matched.length }))) return;

  await executeBatchResearchDeadLinks(null, 'btn-research-all');
}

async function cleanAllDeadSymlinks() {
  const deadList = scannerData.dead_symlinks || [];
  if (deadList.length === 0) return alert(t('no_dead_to_delete'));
  if (!confirm(t('confirm_clean_all_dead', { n: deadList.length }))) return;

  const arrItemsCount = deadList.filter(isDeadItemArrMatched).length;
  await executeBatchCleanDeadSymlinks(null, arrItemsCount, 'btn-clean-all-dead');
}


function renderMagnetsList(grouped) {
  const container = document.getElementById('magnets-list-container');
  const groupKeys = Object.keys(grouped);

  if (groupKeys.length === 0) {
    container.innerHTML = `<div style="color:var(--text-muted);text-align:center;padding:25px;">${esc(t('msg_no_magnets'))}</div>`;
    return;
  }

  let html = '';
  groupKeys.forEach((normTitle, gIdx) => {
    const mags = grouped[normTitle];
    const isSingle = mags.length === 1;
    const groupId = 'group-' + gIdx;

    if (isSingle) {
      const mag = mags[0];
      const localBadge = mag.is_local
        ? `<span class="badge-tag local">${esc(t('tag_symlinked'))}</span>`
        : (mag.is_dead
            ? `<span class="badge-tag dead">${esc(t('tag_dead_api'))}</span>`
            : `<span class="badge-tag unlinked">${esc(t('tag_not_symlinked'))}</span>`);
      const deadBadge = (mag.is_dead && mag.is_local) ? `<span class="badge-tag dead">${esc(t('tag_dead_api'))}</span>` : '';
      const linksHtml = buildMediaLinksHtml({ ...mag, normTitle });

      html += `<div class="mag-group sc-mag-card" id="mag-single-${mag.id}" data-title="${esc(normTitle.toLowerCase())} ${esc(mag.name.toLowerCase())}" data-dead="${mag.is_dead ? '1':'0'}" data-local="${mag.is_local ? '1':'0'}" data-dup="0">
        <div class="mag-item" data-dead="${mag.is_dead ? '1':'0'}" data-local="${mag.is_local ? '1':'0'}">
          <div class="mag-info-left">
            <input type="checkbox" class="sc-mag-chk" value="${mag.id}" data-name="${esc(mag.name)}">
            <div>
              <div style="font-weight:600;font-size:13px;word-break:break-word;overflow-wrap:anywhere;">${esc(mag.name)} <a href="javascript:void(0)" onclick="searchScannerMagnetAlternative(${mag.id})" title="${esc(t('tip_search_alternative'))}" style="text-decoration:none;font-size:12px;opacity:0.85;">🔍</a></div>
              <div class="mag-meta">
                <span>ID: #${mag.id}</span>
                <span>${esc(t('meta_size'))} ${formatSize(mag.size)}</span>
                <span>${esc(t('meta_status'))} ${mag.statusCode}</span>
                ${localBadge} ${deadBadge}
                ${linksHtml}
              </div>
            </div>
          </div>
          <div class="mag-actions">
            <button type="button" class="btn-sec" onclick="searchScannerMagnetAlternative(${mag.id})" style="font-size:11px;padding:4px 8px;display:inline-flex;align-items:center;gap:4px;color:#58a6ff;border-color:rgba(88,166,255,0.4);" title="${esc(t('tip_search_alternative'))}"><span>🔍</span> <span>${esc(t('btn_search'))}</span></button>
            <button type="button" class="btn-sec" onclick="downloadScannerMagnet(${mag.id}, '${esc(mag.name)}', '${esc(mag.hash || '')}', ${mag.size || 0})" style="font-size:11px;padding:4px 8px;display:inline-flex;align-items:center;gap:4px;" title="Basculer en téléchargement réel sur le serveur"><span>📥</span> <span>${esc(t('btn_download') || 'Télécharger')}</span></button>
            <button type="button" class="btn-del" onclick="deleteSingleMagnet(${mag.id}, '${esc(mag.name)}')">${esc(t('btn_delete'))}</button>
          </div>
        </div>
      </div>`;
    } else {
      const groupRep = mags.find(m => m.imdb_id || m.tvdb_id) || mags[0] || {};
      const groupLinksHtml = buildMediaLinksHtml({ ...groupRep, normTitle }, { isSmall: true, stopPropagation: true });
      let childrenHtml = '';
      mags.forEach((mag, idx) => {
        const isBest = idx === 0 ? `<span style="color:#58a6ff;font-size:11px;">${esc(t('tag_kept_default'))}</span>` : '';
        const localBadge = mag.is_local
          ? `<span class="badge-tag local">${esc(t('tag_symlinked'))}</span>`
          : (mag.is_dead
              ? `<span class="badge-tag dead">${esc(t('tag_dead_api'))}</span>`
              : `<span class="badge-tag unlinked">${esc(t('tag_not_symlinked'))}</span>`);
        const deadBadge = (mag.is_dead && mag.is_local) ? `<span class="badge-tag dead">${esc(t('tag_dead_api'))}</span>` : '';
        const childLinksHtml = buildMediaLinksHtml({ ...mag, normTitle });

        childrenHtml += `<div class="mag-item sc-mag-child" id="mag-child-${mag.id}" data-dead="${mag.is_dead ? '1':'0'}" data-local="${mag.is_local ? '1':'0'}">
          <div class="mag-info-left">
            <input type="checkbox" class="sc-mag-chk" value="${mag.id}" data-name="${esc(mag.name)}" ${idx > 0 ? 'data-isdup="1"' : ''}>
            <div>
              <div style="font-weight:500;font-size:13px;word-break:break-word;overflow-wrap:anywhere;">${esc(mag.name)} ${isBest} <a href="javascript:void(0)" onclick="searchScannerMagnetAlternative(${mag.id})" title="${esc(t('tip_search_alternative'))}" style="text-decoration:none;font-size:12px;opacity:0.85;">🔍</a></div>
              <div class="mag-meta">
                <span>ID: #${mag.id}</span>
                <span>${esc(t('meta_size'))} ${formatSize(mag.size)}</span>
                <span>${esc(t('meta_status'))} ${mag.statusCode}</span>
                ${localBadge} ${deadBadge}
                ${childLinksHtml}
              </div>
            </div>
          </div>
          <div class="mag-actions">
            <button type="button" class="btn-sec" onclick="searchScannerMagnetAlternative(${mag.id})" style="font-size:11px;padding:4px 8px;display:inline-flex;align-items:center;gap:4px;color:#58a6ff;border-color:rgba(88,166,255,0.4);" title="${esc(t('tip_search_alternative'))}"><span>🔍</span> <span>${esc(t('btn_search'))}</span></button>
            <button type="button" class="btn-sec" onclick="downloadScannerMagnet(${mag.id}, '${esc(mag.name)}', '${esc(mag.hash || '')}', ${mag.size || 0})" style="font-size:11px;padding:4px 8px;display:inline-flex;align-items:center;gap:4px;" title="Basculer en téléchargement réel sur le serveur"><span>📥</span> <span>${esc(t('btn_download') || 'Télécharger')}</span></button>
            <button type="button" class="btn-del" onclick="deleteSingleMagnet(${mag.id}, '${esc(mag.name)}')">${esc(t('btn_delete'))}</button>
          </div>
        </div>`;
      });

      html += `<div class="mag-group sc-mag-card" id="${groupId}" data-title="${esc(normTitle.toLowerCase())}" data-dup="1">
        <div class="mag-group-header" onclick="document.getElementById('${groupId}').classList.toggle('open')">
          <div class="mag-group-title">
            <span class="mag-chevron">▶</span>
            <span>${esc(normTitle)}</span>
            <span class="badge" style="background:#d29922;color:#121212;">${mags.length} versions</span>
            ${groupLinksHtml}
          </div>
        </div>
        <div class="mag-children">${childrenHtml}</div>
      </div>`;
    }
  });

  container.innerHTML = html;
  filterMagnetsDisplay();
}

async function downloadScannerMagnet(id, name, hash, size) {
  try {
    const res = await fetch('/api/scanner/download_magnet', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, name, hash, size })
    });
    const data = await res.json();
    if (res.ok && data.status === 'success') {
      alert(data.message || `'${name}' basculé dans les téléchargements !`);
      refreshQueue();
    } else {
      alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + (data.message || 'Échec du transfert'));
    }
  } catch (e) {
    alert((currentLang === 'en' ? 'Network error: ' : 'Erreur réseau : ') + e.message);
  }
}

function setMagnetsFilter(filter) {
  currentMagnetsFilter = filter;
  document.querySelectorAll('.sc-filter-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.filter === filter);
  });
  filterMagnetsDisplay();
}

function filterMagnetsDisplay() {
  const search = (document.getElementById('magnet-search-input')?.value || '').toLowerCase().trim();

  document.querySelectorAll('.sc-mag-card').forEach(card => {
    const title = card.getAttribute('data-title') || '';
    const isDup = card.getAttribute('data-dup') === '1';
    let matchFilter = true;

    if (currentMagnetsFilter === 'duplicates') {
      matchFilter = isDup;
    } else if (currentMagnetsFilter === 'dead') {
      const hasDead = card.getAttribute('data-dead') === '1' || card.querySelector('[data-dead="1"]') !== null;
      matchFilter = hasDead;
    } else if (currentMagnetsFilter === 'unlinked') {
      const hasUnlinked = (card.getAttribute('data-local') === '0' && card.getAttribute('data-dead') !== '1')
        || card.querySelector('[data-local="0"][data-dead="0"]') !== null;
      matchFilter = hasUnlinked;
    }

    const matchSearch = !search || title.includes(search);
    const visible = matchFilter && matchSearch;
    card.style.display = visible ? 'block' : 'none';

    if (visible && isDup && (currentMagnetsFilter === 'dead' || currentMagnetsFilter === 'unlinked')) {
      card.classList.add('open');
    }
  });
}

function toggleExpandAllGroups() {
  allMagnetsExpanded = !allMagnetsExpanded;
  document.querySelectorAll('.mag-group').forEach(g => {
    g.classList.toggle('open', allMagnetsExpanded);
  });
  const btn = document.getElementById('btn-expand-groups');
  if (btn) btn.textContent = allMagnetsExpanded ? t('btn_collapse_all') : t('btn_expand_all');
}

function toggleSelectAllVisibleMagnets() {
  const visibleChks = Array.from(document.querySelectorAll('.sc-mag-chk')).filter(chk => {
    const card = chk.closest('.sc-mag-card');
    return card && card.style.display !== 'none';
  });
  if (visibleChks.length === 0) return;
  const allChecked = visibleChks.every(c => c.checked);
  visibleChks.forEach(c => c.checked = !allChecked);
  const btn = document.getElementById('btn-select-all-mags');
  if (btn) btn.textContent = allChecked ? t('btn_check_visible') : t('btn_uncheck_all');
}

async function deleteSingleMagnet(id, name) {
  if (!confirm(t('confirm_delete_magnet', { name: name }))) return;
  try {
    const res = await fetch('/api/scanner/delete_magnets', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ items: [{ id, name }] })
    });
    const data = await res.json();
    if (data.status === 'success') {
      const singleEl = document.getElementById(`mag-single-${id}`);
      if (singleEl) singleEl.remove();
      const childEl = document.getElementById(`mag-child-${id}`);
      if (childEl) childEl.remove();
      await loadScannerData();
      pollScannerStatus();
    } else {
      alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + (data.message || (currentLang === 'en' ? 'Deletion failed' : 'Échec de la suppression')));
    }
  } catch (e) {
    alert((currentLang === 'en' ? 'Error during deletion: ' : 'Erreur lors de la suppression : ') + e);
  }
}

async function deleteSelectedMagnets() {
  const checked = Array.from(document.querySelectorAll('.sc-mag-chk:checked')).map(c => ({
    id: c.value,
    name: c.dataset.name || ''
  }));
  if (checked.length === 0) return alert(t('no_mags_selected'));
  if (!confirm(t('confirm_delete_checked_mags', { n: checked.length }))) return;

  const btn = document.getElementById('btn-del-selected-mags');
  if (btn) { btn.disabled = true; btn.textContent = currentLang === 'en' ? 'Deleting...' : 'Suppression...'; }

  try {
    const res = await fetch('/api/scanner/delete_magnets', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ items: checked })
    });
    const data = await res.json();
    if (data.status === 'success') {
      checked.forEach(item => {
        const singleEl = document.getElementById(`mag-single-${item.id}`);
        if (singleEl) singleEl.remove();
        const childEl = document.getElementById(`mag-child-${item.id}`);
        if (childEl) childEl.remove();
      });
      await loadScannerData();
      pollScannerStatus();
    } else {
      alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + (data.message || (currentLang === 'en' ? 'Deletion failed' : 'Échec de la suppression')));
    }
  } catch (e) {
    alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + e);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = t('btn_delete_checked'); }
  }
}

async function cleanAllDuplicateMagnets() {
  const duplicates = [];
  document.querySelectorAll('.sc-mag-card[data-dup="1"]').forEach(card => {
    const children = card.querySelectorAll('.sc-mag-child');
    for (let i = 1; i < children.length; i++) {
      const chk = children[i].querySelector('.sc-mag-chk');
      if (chk) duplicates.push({ id: chk.value, name: chk.dataset.name || '' });
    }
  });

  if (duplicates.length === 0) return alert(t('no_dup_mags'));
  if (!confirm(t('confirm_clean_duplicates', { n: duplicates.length }))) return;

  try {
    const res = await fetch('/api/scanner/delete_magnets', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ items: duplicates, delete_local: false })
    });
    const data = await res.json();
    if (data.status === 'success') {
      await loadScannerData();
      pollScannerStatus();
    } else {
      alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + (data.message || (currentLang === 'en' ? 'Cleanup failed' : 'Échec du nettoyage')));
    }
  } catch (e) {
    alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + e);
  }
}

