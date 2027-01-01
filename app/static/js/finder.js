// ==========================================
// RECHERCHE MULTI-MOTEURS (FINDER)
// ==========================================
let finderLastResults = [];
let finderLastRejected = [];
let finderCurrentPage = 1;
let finderPageSize = 10;
let finderTorrentSources = [];
let finderTorrentSourcesLoaded = false;
window._lastFinderSiteFilter = window._lastFinderSiteFilter || '';
window._lastFinderTorrentSources = Array.isArray(window._lastFinderTorrentSources) ? window._lastFinderTorrentSources : [];
const PRESET_FINDER_SOURCES = ['rapidgator.net', '1fichier.com', 'turbobit.net', 'nitroflare.com', 'katfile.com'];

function hasTorrentQueryPlaceholder(url) {
  return /\{(raw_)?query\}/i.test(String(url || ''));
}

function getTorrentQueryMissingWarning() {
  return currentLang === 'en'
    ? 'Missing {query} or {raw_query} placeholder (fallback ?s= will be used).'
    : 'Placeholder {query} ou {raw_query} absent (le fallback ?s= sera utilisé).';
}

function parseFinderDomains(raw) {
  return String(raw || '')
    .split(/[,;\s]+/)
    .map(s => s.trim().toLowerCase().replace(/^site:/i, '').replace(/^https?:\/\//i, '').split('/')[0].replace(/^\.+/, '').replace(/^www\./, ''))
    .filter((v, i, arr) => v && arr.indexOf(v) === i);
}

function renderSourceChipsFor(inputId, containerId) {
  const input = document.getElementById(inputId);
  const container = document.getElementById(containerId);
  if (!input || !container) return;

  const active = parseFinderDomains(input.value);
  const allSources = [...PRESET_FINDER_SOURCES];
  active.forEach(d => {
    if (!allSources.includes(d)) allSources.push(d);
  });

  const chipsHtml = allSources.map(dom => {
    const isAct = active.includes(dom);
    return `<button type="button" class="source-chip ${isAct ? 'active' : ''}" onclick="toggleFinderSourceChip('${esc(dom)}', '${esc(inputId)}', '${esc(containerId)}')">${isAct ? '✓ ' : '+ '}${esc(dom)}</button>`;
  }).join('');

  const clearBtn = active.length > 0
    ? `<button type="button" class="source-chip-clear" onclick="clearFinderSourceChips('${esc(inputId)}', '${esc(containerId)}')" title="${esc(currentLang === 'en' ? 'Clear all sources' : 'Vider les sources')}">✕</button>`
    : '';

  const lbl = typeof t === 'function' ? t('finder_sources_presets_lbl') : 'Sources rapides :';
  container.innerHTML = `<span style="font-size:11px;color:var(--text-muted);margin-right:2px;">${esc(lbl)}</span>${chipsHtml}${clearBtn}`;
}
window.renderSourceChipsFor = renderSourceChipsFor;

function toggleFinderSourceChip(domain, inputId, containerId) {
  const input = document.getElementById(inputId);
  if (!input) return;
  const active = parseFinderDomains(input.value);
  const idx = active.indexOf(domain);
  if (idx >= 0) active.splice(idx, 1);
  else active.push(domain);
  input.value = active.join(', ');
  renderSourceChipsFor(inputId, containerId);

  if (inputId === 'finder_site_filter' && active.length > 0) {
    const modeSel = document.getElementById('finder_search_mode');
    if (modeSel && modeSel.value === 'torrent') {
      modeSel.value = 'hoster';
    }
  }
}
window.toggleFinderSourceChip = toggleFinderSourceChip;

function clearFinderSourceChips(inputId, containerId) {
  const input = document.getElementById(inputId);
  if (!input) return;
  if ((inputId === 'finder_site_filter' || inputId === 'finder_site_filter_setting') && input.value.trim()) {
    window._lastFinderSiteFilter = input.value.trim();
  }
  input.value = '';
  renderSourceChipsFor(inputId, containerId);
}
window.clearFinderSourceChips = clearFinderSourceChips;

async function restoreFinderSiteFilter(targetInputId = 'finder_site_filter') {
  const input = document.getElementById(targetInputId);
  const chipsContainerId = targetInputId === 'finder_site_filter_setting'
    ? 'finder-setting-source-chips'
    : 'finder-source-chips';
  const currentVal = (input?.value || '').trim();

  // 1. Annuler instantané depuis le cache en mémoire si différent
  if (window._lastFinderSiteFilter && currentVal !== window._lastFinderSiteFilter) {
    if (input) input.value = window._lastFinderSiteFilter;
    renderSourceChipsFor(targetInputId, chipsContainerId);
    return;
  }

  // 2. Recharger la dernière valeur sauvegardée côté serveur (GET /api/finder/config)
  try {
    const res = await fetch('/api/finder/config');
    if (res.ok) {
      const data = await res.json();
      const serverVal = String(data?.config?.site_filter || '').trim();
      if (serverVal && serverVal !== currentVal) {
        window._lastFinderSiteFilter = serverVal;
        if (input) input.value = serverVal;
        renderSourceChipsFor(targetInputId, chipsContainerId);
        return;
      }
    }
  } catch (err) {
    console.debug('[Finder] Erreur lecture config lors de la restauration:', err);
  }

  // 3. Proposer la restauration depuis finder_config.json.bak
  const confirmMsg = currentLang === 'en'
    ? 'Restore Finder configuration (sources & domains) from finder_config.json.bak? Recent saved changes will be reverted.'
    : 'Restaurer la configuration Finder (sources & domaines) depuis finder_config.json.bak ? Vos modifications récentes seront annulées.';
  if (!confirm(confirmMsg)) return;

  try {
    const res = await fetch('/api/finder/restore', { method: 'POST' });
    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      alert(errData.detail || (currentLang === 'en' ? 'No valid backup found.' : 'Aucune sauvegarde valide trouvée.'));
      return;
    }
    const data = await res.json();
    const cfg = data.config || {};
    const restoredSite = String(cfg.site_filter || '').trim();
    if (restoredSite) window._lastFinderSiteFilter = restoredSite;
    const mainInput = document.getElementById('finder_site_filter');
    const settingInput = document.getElementById('finder_site_filter_setting');
    if (mainInput) mainInput.value = restoredSite;
    if (settingInput) settingInput.value = restoredSite;
    renderSourceChipsFor('finder_site_filter', 'finder-source-chips');
    renderSourceChipsFor('finder_site_filter_setting', 'finder-setting-source-chips');
    if (cfg.torrent_sources !== undefined) {
      setTorrentSourcesList(parseTorrentSourcesList(cfg.torrent_sources), false);
    }
  } catch (err) {
    alert((currentLang === 'en' ? 'Restore error: ' : 'Erreur de restauration : ') + err);
  }
}
window.restoreFinderSiteFilter = restoreFinderSiteFilter;

async function loadFinderSettings(skipModeOverride = false) {
  try {
    const forcedMode = ['torrent', 'hoster', 'both'].includes(window._forcedFinderMode)
      ? window._forcedFinderMode
      : null;
    if (forcedMode) {
      window._forcedFinderMode = null;
      skipModeOverride = true;
      const modeSel = document.getElementById('finder_search_mode');
      if (modeSel) {
        modeSel.value = forcedMode;
      }
      updateFinderModeUI();
    }

    const res = await fetch('/api/finder/config');
    if (!res.ok) return;
    const data = await res.json();
    const cfg = data.config || {};

    const engines = cfg.engines || ['brave', 'yandex', 'yahoo', 'lite'];
    document.querySelectorAll('.finder-engine-cb').forEach(cb => {
      cb.checked = engines.includes(cb.value);
    });

    const modeSel = document.getElementById('finder_search_mode');
    const localPref = localStorage.getItem('omnisym_finder_search_mode');
    if (modeSel && !skipModeOverride) {
      if (localPref && ['torrent', 'hoster', 'both'].includes(localPref)) {
        modeSel.value = localPref;
      } else if (cfg.search_mode && ['torrent', 'hoster', 'both'].includes(cfg.search_mode)) {
        modeSel.value = cfg.search_mode;
      }
    }

    const siteInput = document.getElementById('finder_site_filter');
    if (siteInput && cfg.site_filter !== undefined) {
      siteInput.value = cfg.site_filter;
      if (String(cfg.site_filter || '').trim()) {
        window._lastFinderSiteFilter = String(cfg.site_filter).trim();
      }
    }
    const rssInput = document.getElementById('finder_rss_feeds');
    if (rssInput && cfg.rss_feeds !== undefined) rssInput.value = cfg.rss_feeds;
    renderSourceChipsFor('finder_site_filter', 'finder-source-chips');
    renderSourceChipsFor('finder_site_filter_setting', 'finder-setting-source-chips');

    const regSel = document.getElementById('finder_region');
    if (regSel && cfg.region) regSel.value = cfg.region;

    const safeSel = document.getElementById('finder_safesearch');
    if (safeSel && cfg.safesearch) safeSel.value = cfg.safesearch;

    const maxRes = document.getElementById('finder_max_results');
    if (maxRes && cfg.max_results) maxRes.value = cfg.max_results;

    const maxScrape = document.getElementById('finder_max_scrape');
    if (maxScrape && cfg.max_pages_to_scrape) maxScrape.value = cfg.max_pages_to_scrape;

    const minSim = document.getElementById('finder_min_sim');
    if (minSim && cfg.min_similarity !== undefined) minSim.value = cfg.min_similarity;

    const timeoutInput = document.getElementById('finder_timeout');
    if (timeoutInput && cfg.timeout) timeoutInput.value = cfg.timeout;

    const verifyCb = document.getElementById('finder_verify_links');
    if (verifyCb && cfg.verify_links !== undefined) verifyCb.checked = !!cfg.verify_links;

    if (cfg.torrent_sources !== undefined) {
      const parsedSources = parseTorrentSourcesList(cfg.torrent_sources);
      if (parsedSources.length > 0) {
        window._lastFinderTorrentSources = [...parsedSources];
      }
      setTorrentSourcesList(parsedSources, false);
    } else {
      initTorrentSourcesFromSettingInput();
    }
    updateFinderModeUI();

  } catch (err) {
    console.error('Erreur chargement config finder:', err);
  }
}

function getFinderParams() {
  const selectedEngines = [];
  document.querySelectorAll('.finder-engine-cb:checked').forEach(cb => {
    selectedEngines.push(cb.value);
  });

  return {
    query: (document.getElementById('finder_query')?.value || '').trim(),
    search_mode: document.getElementById('finder_search_mode')?.value || 'torrent',
    site_filter: (document.getElementById('finder_site_filter')?.value || '').trim(),
    rss_feeds: (document.getElementById('finder_rss_feeds')?.value || '').trim(),
    region: document.getElementById('finder_region')?.value || 'fr-fr',
    safesearch: document.getElementById('finder_safesearch')?.value || 'off',
    max_results: parseInt(document.getElementById('finder_max_results')?.value || '25', 10),
    max_pages_to_scrape: parseInt(document.getElementById('finder_max_scrape')?.value || '18', 10),
    min_similarity: parseInt(document.getElementById('finder_min_sim')?.value || '10', 10),
    timeout: parseInt(document.getElementById('finder_timeout')?.value || '8', 10),
    verify_links: !!document.getElementById('finder_verify_links')?.checked,
    use_private_sources: document.getElementById('finder_use_private_sources') ? !!document.getElementById('finder_use_private_sources').checked : true,
    engines: selectedEngines
  };
}

function parseTorrentSourcesList(raw) {
  return String(raw || '')
    .split(/[,\r\n;]+/)
    .map(s => s.trim())
    .filter((v, i, arr) => v && /^https?:\/\//i.test(v) && arr.indexOf(v) === i);
}

function initTorrentSourcesFromSettingInput() {
  const hidden = document.getElementById('finder_torrent_sources_setting');
  if (hidden && hidden.value !== '__FINDER_CFG_TORRENT_SOURCES__') {
    finderTorrentSources = parseTorrentSourcesList(hidden.value);
    finderTorrentSourcesLoaded = true;
    if (finderTorrentSources.length > 0) {
      window._lastFinderTorrentSources = [...finderTorrentSources];
    }
  }
  renderTorrentSourcesUI();
}

function setTorrentSourcesList(list, persist = false) {
  finderTorrentSources = (list || [])
    .map(s => String(s || '').trim())
    .filter((v, i, arr) => v && /^https?:\/\//i.test(v) && arr.indexOf(v) === i);
  finderTorrentSourcesLoaded = true;
  const hidden = document.getElementById('finder_torrent_sources_setting');
  if (hidden) hidden.value = finderTorrentSources.join(', ');
  renderTorrentSourcesUI();
  if (persist) {
    fetch('/api/finder/config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ torrent_sources: finderTorrentSources.join(', ') })
    }).catch(err => console.debug('[Finder] Erreur sauvegarde sources perso:', err));
  }
}

function renderFinderTorrentSourcePills() {
  const pillsEl = document.getElementById('finder-torrent-sources-pills');
  if (!pillsEl) return;
  if (finderTorrentSources.length === 0) {
    const emptyTxt = typeof t === 'function' ? t('finder_no_torrent_sources') : 'Aucune source personnelle configurée. Cliquez sur « + Ajouter une source ».';
    pillsEl.innerHTML = `<span style="font-size:11.5px; color:var(--text-muted);">${esc(emptyTxt)}</span>`;
    return;
  }
  const missingWarn = getTorrentQueryMissingWarning();
  let hasMissingPlaceholder = false;
  const pillsHtml = finderTorrentSources.map((srcUrl, idx) => {
    let shortLbl = srcUrl;
    try {
      const u = new URL(srcUrl.replace(/\{(raw_)?query\}/gi, 'test'));
      shortLbl = u.hostname + (u.pathname && u.pathname !== '/' ? u.pathname.replace('test', '{query}') : '');
    } catch (e) {}
    const hasPlaceholder = hasTorrentQueryPlaceholder(srcUrl);
    if (!hasPlaceholder) hasMissingPlaceholder = true;
    const warnBadge = hasPlaceholder
      ? ''
      : `<span title="${esc(missingWarn)}" style="color:#f59e0b; font-size:11px; margin-left:2px;">⚠️</span>`;
    return `
      <span class="finder-priv-chip" title="${esc(srcUrl)}${hasPlaceholder ? '' : ' — ' + esc(missingWarn)}">
        <span>🧲 ${esc(shortLbl)}</span>${warnBadge}
        <button type="button" class="finder-priv-chip-btn" onclick="editTorrentSourceAt(${idx})" title="${esc(currentLang === 'en' ? 'Edit' : 'Modifier')}">✏️</button>
        <button type="button" class="finder-priv-chip-btn del" onclick="removeTorrentSourceAt(${idx})" title="${esc(currentLang === 'en' ? 'Delete' : 'Supprimer')}">✕</button>
      </span>
    `;
  }).join('');
  const warnHtml = hasMissingPlaceholder
    ? `<div style="width:100%; margin-top:4px; font-size:11px; color:#f59e0b;">⚠️ ${esc(missingWarn)}</div>`
    : '';
  pillsEl.innerHTML = pillsHtml + warnHtml;
}

function updateTorrentSourcesSettingsWarning() {
  const rowsEl = document.getElementById('torrent-sources-rows');
  if (!rowsEl) return;
  let warnEl = document.getElementById('torrent-sources-rows-warning');
  const inputs = rowsEl.querySelectorAll('.torrent-src-input');
  const hasMissing = Array.from(inputs).some(i => {
    const v = i.value.trim();
    return v && /^https?:\/\//i.test(v) && !hasTorrentQueryPlaceholder(v);
  });
  if (hasMissing) {
    if (!warnEl) {
      warnEl = document.createElement('div');
      warnEl.id = 'torrent-sources-rows-warning';
      warnEl.style.cssText = 'margin-top:4px; font-size:11.5px; color:#f59e0b;';
      rowsEl.insertAdjacentElement('afterend', warnEl);
    }
    warnEl.textContent = '⚠️ ' + getTorrentQueryMissingWarning();
  } else if (warnEl) {
    warnEl.remove();
  }
}

function renderTorrentSourcesUI() {
  renderFinderTorrentSourcePills();

  // Paramètres > 4. Finder : lignes éditables en clair
  const rowsEl = document.getElementById('torrent-sources-rows');
  if (rowsEl) {
    const ph = typeof t === 'function' ? t('ph_finder_torrent_sources') : 'Ex: https://exemple.tld/s/{query}';
    if (finderTorrentSources.length === 0) {
      rowsEl.innerHTML = '';
    } else {
      rowsEl.innerHTML = finderTorrentSources.map(srcUrl => `
        <div class="torrent-src-row">
          <input type="text" class="torrent-src-input" value="${esc(srcUrl)}" placeholder="${esc(ph)}" oninput="syncTorrentSourcesFromSettingsRows()" style="flex:1;">
          <button type="button" class="btn-del" onclick="removeTorrentSourceSettingRow(this)" style="padding:7px 12px;" title="${esc(currentLang === 'en' ? 'Remove' : 'Supprimer')}">✕</button>
        </div>
      `).join('');
    }
    updateTorrentSourcesSettingsWarning();
  }
}

function addTorrentSourceSettingRow(val = '') {
  const rowsEl = document.getElementById('torrent-sources-rows');
  if (!rowsEl) return;
  const ph = typeof t === 'function' ? t('ph_finder_torrent_sources') : 'Ex: https://exemple.tld/s/{query}';
  const row = document.createElement('div');
  row.className = 'torrent-src-row';
  row.innerHTML = `
    <input type="text" class="torrent-src-input" value="${esc(val)}" placeholder="${esc(ph)}" oninput="syncTorrentSourcesFromSettingsRows()" style="flex:1;">
    <button type="button" class="btn-del" onclick="removeTorrentSourceSettingRow(this)" style="padding:7px 12px;" title="${esc(currentLang === 'en' ? 'Remove' : 'Supprimer')}">✕</button>
  `;
  rowsEl.appendChild(row);
  const inp = row.querySelector('input');
  if (inp && !val) inp.focus();
  syncTorrentSourcesFromSettingsRows();
}
window.addTorrentSourceSettingRow = addTorrentSourceSettingRow;

function removeTorrentSourceSettingRow(btn) {
  if (finderTorrentSources.length > 0) {
    window._lastFinderTorrentSources = [...finderTorrentSources];
  }
  const row = btn ? btn.closest('.torrent-src-row') : null;
  if (row) row.remove();
  syncTorrentSourcesFromSettingsRows();
}
window.removeTorrentSourceSettingRow = removeTorrentSourceSettingRow;

function syncTorrentSourcesFromSettingsRows() {
  const rowsEl = document.getElementById('torrent-sources-rows');
  if (!rowsEl) return;
  const inputs = rowsEl.querySelectorAll('.torrent-src-input');
  const vals = Array.from(inputs).map(i => i.value.trim()).filter(Boolean);
  finderTorrentSources = vals.filter((v, i, arr) => /^https?:\/\//i.test(v) && arr.indexOf(v) === i);
  finderTorrentSourcesLoaded = true;
  const hidden = document.getElementById('finder_torrent_sources_setting');
  if (hidden) hidden.value = vals.join(', ');
  renderFinderTorrentSourcePills();
  updateTorrentSourcesSettingsWarning();
}
window.syncTorrentSourcesFromSettingsRows = syncTorrentSourcesFromSettingsRows;

function addTorrentSourceFromFinder() {
  const msg = currentLang === 'en'
    ? 'Enter personal torrent search URL (use {query} for search term):\nExample: https://example.tld/s/{query}'
    : 'Saisissez l\'URL de recherche torrent (utilisez {query} pour les mots-clés) :\nExemple : https://exemple.tld/s/{query}';
  const val = prompt(msg, 'https://');
  if (!val) return;
  const trimmed = val.trim();
  if (!/^https?:\/\//i.test(trimmed)) {
    alert(currentLang === 'en' ? 'URL must start with http:// or https://' : 'L\'URL doit commencer par http:// ou https://');
    return;
  }
  const next = [...finderTorrentSources];
  if (!next.includes(trimmed)) next.push(trimmed);
  setTorrentSourcesList(next, true);
}
window.addTorrentSourceFromFinder = addTorrentSourceFromFinder;

function editTorrentSourceAt(idx) {
  const cur = finderTorrentSources[idx];
  if (!cur) return;
  const msg = currentLang === 'en' ? 'Edit torrent source URL:' : 'Modifier l\'URL de la source torrent :';
  const updated = prompt(msg, cur);
  if (updated === null) return;
  const trimmed = updated.trim();
  if (!trimmed) {
    removeTorrentSourceAt(idx);
    return;
  }
  if (!/^https?:\/\//i.test(trimmed)) {
    alert(currentLang === 'en' ? 'URL must start with http:// or https://' : 'L\'URL doit commencer par http:// ou https://');
    return;
  }
  const next = [...finderTorrentSources];
  next[idx] = trimmed;
  setTorrentSourcesList(next, true);
}
window.editTorrentSourceAt = editTorrentSourceAt;

function removeTorrentSourceAt(idx) {
  if (finderTorrentSources.length > 0) {
    window._lastFinderTorrentSources = [...finderTorrentSources];
  }
  const next = finderTorrentSources.filter((_, i) => i !== idx);
  setTorrentSourcesList(next, true);
}
window.removeTorrentSourceAt = removeTorrentSourceAt;

async function restoreTorrentSources() {
  const currentStr = finderTorrentSources.join(', ');
  const cached = Array.isArray(window._lastFinderTorrentSources) ? window._lastFinderTorrentSources : [];
  const cachedStr = cached.join(', ');

  // 1. Annuler instantané depuis le cache en mémoire si différent
  if (cached.length > 0 && currentStr !== cachedStr) {
    setTorrentSourcesList(cached, true);
    return;
  }

  // 2. Recharger la dernière valeur sauvegardée côté serveur (GET /api/finder/config)
  try {
    const res = await fetch('/api/finder/config');
    if (res.ok) {
      const data = await res.json();
      const serverList = parseTorrentSourcesList(data?.config?.torrent_sources || '');
      if (serverList.length > 0 && serverList.join(', ') !== currentStr) {
        window._lastFinderTorrentSources = [...serverList];
        setTorrentSourcesList(serverList, false);
        return;
      }
    }
  } catch (err) {
    console.debug('[Finder] Erreur lecture config lors de la restauration des sources torrent:', err);
  }

  // 3. Proposer la restauration depuis finder_config.json.bak
  const confirmMsg = currentLang === 'en'
    ? 'Restore Finder configuration (personal torrent sources & domains) from finder_config.json.bak? Recent saved changes will be reverted.'
    : 'Restaurer la configuration Finder (sources torrent personnelles & domaines) depuis finder_config.json.bak ? Vos modifications récentes seront annulées.';
  if (!confirm(confirmMsg)) return;

  try {
    const res = await fetch('/api/finder/restore', { method: 'POST' });
    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      alert(errData.detail || (currentLang === 'en' ? 'No valid backup found.' : 'Aucune sauvegarde valide trouvée.'));
      return;
    }
    const data = await res.json();
    const cfg = data.config || {};
    const restoredSite = String(cfg.site_filter || '').trim();
    if (restoredSite) window._lastFinderSiteFilter = restoredSite;
    const mainInput = document.getElementById('finder_site_filter');
    const settingInput = document.getElementById('finder_site_filter_setting');
    if (mainInput) mainInput.value = restoredSite;
    if (settingInput) settingInput.value = restoredSite;
    renderSourceChipsFor('finder_site_filter', 'finder-source-chips');
    renderSourceChipsFor('finder_site_filter_setting', 'finder-setting-source-chips');

    const restoredSources = parseTorrentSourcesList(cfg.torrent_sources || '');
    if (restoredSources.length > 0) {
      window._lastFinderTorrentSources = [...restoredSources];
    }
    setTorrentSourcesList(restoredSources, false);
  } catch (err) {
    alert((currentLang === 'en' ? 'Restore error: ' : 'Erreur de restauration : ') + err);
  }
}
window.restoreTorrentSources = restoreTorrentSources;

function updateFinderModeUI() {
  const mode = document.getElementById('finder_search_mode')?.value || 'torrent';
  const ddlBar = document.getElementById('finder-sources-bar');
  const torrentBar = document.getElementById('finder-torrent-sources-bar');
  if (ddlBar) {
    ddlBar.style.display = (mode === 'hoster' || mode === 'both') ? 'block' : 'none';
  }
  if (torrentBar) {
    torrentBar.style.display = (mode === 'torrent' || mode === 'both') ? 'block' : 'none';
  }
}
window.updateFinderModeUI = updateFinderModeUI;

async function saveFinderDefaultSettings() {
  const p = getFinderParams();
  const payload = {
    search_mode: p.search_mode,
    site_filter: p.site_filter,
    rss_feeds: p.rss_feeds,
    region: p.region,
    safesearch: p.safesearch,
    max_results: p.max_results,
    max_pages_to_scrape: p.max_pages_to_scrape,
    min_similarity: p.min_similarity,
    timeout: p.timeout,
    verify_links: p.verify_links,
    engines: p.engines
  };
  if (finderTorrentSourcesLoaded) {
    payload.torrent_sources = finderTorrentSources.join(', ');
  }

  const msgEl = document.getElementById('finder-save-msg');
  if (msgEl) msgEl.textContent = 'Enregistrement...';

  try {
    const res = await fetch('/api/finder/config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (res.ok) {
      const settingSiteInput = document.getElementById('finder_site_filter_setting');
      if (settingSiteInput) {
        settingSiteInput.value = p.site_filter;
        renderSourceChipsFor('finder_site_filter_setting', 'finder-setting-source-chips');
      }
      const settingRssInput = document.getElementById('finder_rss_feeds_setting');
      if (settingRssInput) {
        settingRssInput.value = p.rss_feeds;
      }
      if (msgEl) {
        msgEl.textContent = '✓ ' + (currentLang === 'en' ? 'Saved as default!' : 'Enregistré comme défaut !');
        setTimeout(() => { if (msgEl) msgEl.textContent = ''; }, 3000);
      }
    } else {
      if (msgEl) msgEl.textContent = '❌ Erreur';
    }
  } catch (err) {
    if (msgEl) msgEl.textContent = '❌ ' + err;
  }
}

async function runFinderSearch() {
  const params = getFinderParams();
  if (!params.query) {
    alert(currentLang === 'en' ? 'Please enter a search query' : 'Veuillez saisir un terme de recherche');
    document.getElementById('finder_query')?.focus();
    return;
  }
  if (!params.engines || params.engines.length === 0) {
    alert(currentLang === 'en' ? 'Please select at least one search engine' : 'Veuillez cocher au moins un moteur de recherche');
    return;
  }

  const btn = document.getElementById('btn-finder-search');
  const spinner = document.getElementById('finder-spinner');
  const loader = document.getElementById('finder-loader');
  const resultsCard = document.getElementById('finder-results-card');

  if (btn) btn.disabled = true;
  if (spinner) spinner.style.display = 'inline-block';
  if (loader) loader.style.display = 'block';
  if (resultsCard) resultsCard.style.display = 'none';

  const startTime = Date.now();

  try {
    const res = await fetch('/api/finder/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params)
    });

    const data = await res.json();
    const elapsed = ((Date.now() - startTime) / 1000).toFixed(1);

    if (!res.ok) {
      alert((currentLang === 'en' ? 'Search error: ' : 'Erreur de recherche : ') + (data.error || res.statusText));
      return;
    }

    finderLastResults = data.results || [];
    finderLastRejected = data.rejected || [];
    finderCurrentPage = 1;

    const statsEl = document.getElementById('finder-stats');
    if (statsEl) {
      const okCount = finderLastResults.length;
      const rejCount = finderLastRejected.length;
      const pagesCount = data.pages_scanned || 0;
      statsEl.innerHTML = `<span>🎯 <strong>${okCount}</strong> ${currentLang === 'en' ? 'valid results' : 'résultat(s) valide(s)'}</span> &nbsp;|&nbsp; <span>⚠️ ${rejCount} ${currentLang === 'en' ? 'rejected' : 'écarté(s)'}</span> &nbsp;|&nbsp; <span>📄 ${pagesCount} ${currentLang === 'en' ? 'pages analyzed' : 'pages analysées'}</span> &nbsp;|&nbsp; <span style="color:var(--text-muted);">${elapsed}s</span>`;
    }

    const warnBanner = document.getElementById('finder-warn-banner');
    if (warnBanner) {
      const errs = Object.entries(data.engine_errors || {});
      if (errs.length > 0) {
        warnBanner.style.display = 'block';
        warnBanner.innerHTML = '⚠️ ' + errs.map(([eng, msg]) => `<strong>${esc(eng)}:</strong> ${esc(msg)}`).join(' ; ');
      } else {
        warnBanner.style.display = 'none';
        warnBanner.textContent = '';
      }
    }

    const toggleRejBtn = document.getElementById('btn-finder-toggle-rejected');
    if (toggleRejBtn) {
      if (finderLastRejected.length > 0) {
        toggleRejBtn.style.display = 'inline-block';
        toggleRejBtn.textContent = (currentLang === 'en' ? 'Show rejected (' : 'Voir écartés (') + finderLastRejected.length + ')';
      } else {
        toggleRejBtn.style.display = 'none';
      }
    }

    const rejBox = document.getElementById('finder-rejected-box');
    if (rejBox) rejBox.style.display = 'none';

    renderFinderResultsList(finderLastResults);
    renderFinderRejectedList(finderLastRejected);

    if (resultsCard) resultsCard.style.display = 'block';

  } catch (err) {
    alert((currentLang === 'en' ? 'Search failed: ' : 'Échec de la recherche : ') + err);
  } finally {
    if (btn) btn.disabled = false;
    if (spinner) spinner.style.display = 'none';
    if (loader) loader.style.display = 'none';
  }
}

function renderFinderItemCard(item, index, isRejected = false) {
  const kind = (item.kind || 'hoster').toLowerCase();
  const isSourcePage = Boolean(item.is_source_page) || kind === 'source_page';
  const isRss = (item.source_origin || '').toLowerCase() === 'rss';
  let kindBadge = '';
  if (isSourcePage) {
    if (isRss) {
      const rssLbl = typeof t === 'function' ? t('finder_badge_rss') : '📡 RSS';
      kindBadge = `<span class="finder-badge badge-rss">${esc(rssLbl)}</span>`;
    } else {
      const srcLbl = typeof t === 'function' ? t('finder_badge_source_page') : '🌐 Page source';
      kindBadge = `<span class="finder-badge badge-source">${esc(srcLbl)}</span>`;
    }
  } else if (kind === 'magnet') kindBadge = `<span class="finder-badge badge-magnet">🧲 Magnet</span>`;
  else if (kind === 'torrent') kindBadge = `<span class="finder-badge badge-torrent">📦 Torrent</span>`;
  else kindBadge = `<span class="finder-badge badge-hoster">🔗 DDL</span>`;

  const score = item.similarity || 0;
  const scoreBadge = `<span class="finder-badge badge-score">${score}%</span>`;

  const engines = (item.engines || []).map(e => `<span class="finder-badge badge-engine">${esc(e)}</span>`).join(' ');

  let statusBadge = '';
  if (item.verified) {
    const stLower = (item.status || '').toLowerCase();
    const isOk = !isSourcePage && (stLower.includes('ok') || stLower.includes('200') || item.status === 'Valide');
    statusBadge = `<span class="finder-badge ${isOk ? 'badge-status-ok' : 'badge-status-warn'}">● ${esc(item.status || 'Vérifié')}</span>`;
  }

  const rejectBadge = isRejected && item.reject_reason ? `<span class="finder-badge badge-status-err">❌ ${esc(item.reject_reason)}</span>` : '';

  const rawUrl = item.url || '';
  const safeUrl = esc(rawUrl);
  const isMagnet = rawUrl.startsWith('magnet:?');
  const displayLink = isMagnet ? `${rawUrl.substring(0, 75)}...` : safeUrl;

  const rawThumb = String(item.thumbnail || '').trim();
  const thumbHtml = /^https?:\/\//i.test(rawThumb)
    ? `<img src="${esc(rawThumb)}" class="finder-card-thumb" loading="lazy" alt="" onerror="this.style.display='none'">`
    : '';

  const title = esc(item.display_name || rawUrl || 'Lien trouvé');
  const snippet = item.snippet ? `<div class="finder-card-snippet">${esc(item.snippet)}</div>` : '';
  const openPageTxt = typeof t === 'function' ? t('btn_open_source_page') : 'Ouvrir la page ↗';

  const actionsHtml = isSourcePage
    ? `
        <button type="button" class="btn-sec" onclick="copyFinderByIndex(${index}, ${isRejected})" title="${currentLang === 'en' ? 'Copy link' : 'Copier le lien'}" style="padding:6px 10px; font-size:12px;">📋</button>
        <a href="${safeUrl}" target="_blank" rel="noopener noreferrer" class="btn-main finder-open-page-btn">
          <span>🌐</span> <span>${esc(openPageTxt)}</span>
        </a>
      `
    : `
        <button type="button" class="btn-sec" onclick="copyFinderByIndex(${index}, ${isRejected})" title="${currentLang === 'en' ? 'Copy link' : 'Copier le lien'}" style="padding:6px 10px; font-size:12px;">📋</button>
        <button type="button" class="btn-main" onclick="downloadFinderByIndex(${index}, this, ${isRejected})" style="padding:6px 12px; font-size:12px; display:inline-flex; align-items:center; gap:4px;">
          <span>⚡</span> <span>${currentLang === 'en' ? 'Download' : 'Télécharger'}</span>
        </button>
      `;

  return `
    <div class="finder-card-item ${isRejected ? 'rejected' : ''} ${isSourcePage ? 'source-page' : ''} ${isRss ? 'rss-source' : ''}">
      ${!isRejected && !isSourcePage ? `<input type="checkbox" class="finder-card-cb finder-item-chk" data-idx="${index}">` : ''}
      ${thumbHtml}
      <div class="finder-card-body">
        <div class="finder-card-header">
          ${kindBadge}
          ${scoreBadge}
          ${engines}
          ${statusBadge}
          ${rejectBadge}
        </div>
        <div class="finder-card-title">${title}</div>
        <a href="${safeUrl}" target="_blank" rel="noopener noreferrer" class="finder-card-url" title="${safeUrl}">${displayLink}</a>
        ${snippet}
      </div>
      <div class="finder-card-actions">
        ${actionsHtml}
      </div>
    </div>
  `;
}

function renderFinderResultsList(results) {
  const container = document.getElementById('finder-results-list');
  const pagEl = document.getElementById('finder-pagination');
  if (!container) return;

  if (!results || results.length === 0) {
    container.innerHTML = `<div style="text-align:center; padding:30px; color:var(--text-muted); background:var(--bg-subpanel); border-radius:8px;">${currentLang === 'en' ? 'No valid results matching your criteria.' : 'Aucun résultat valide correspondant à vos critères.'}</div>`;
    if (pagEl) {
      pagEl.style.display = 'none';
      pagEl.innerHTML = '';
    }
    return;
  }

  const total = results.length;
  const pageSize = Math.max(1, Number(finderPageSize) || 10);
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  if (finderCurrentPage > totalPages) finderCurrentPage = totalPages;
  if (finderCurrentPage < 1) finderCurrentPage = 1;

  const startIdx = (finderCurrentPage - 1) * pageSize;
  const pageItems = results.slice(startIdx, startIdx + pageSize);

  container.innerHTML = pageItems.map((item, localIdx) => renderFinderItemCard(item, startIdx + localIdx, false)).join('');

  if (pagEl) {
    if (totalPages > 1) {
      const isFr = (typeof currentLang === 'undefined' || currentLang === 'fr');
      const prevDisabled = finderCurrentPage <= 1 ? 'disabled' : '';
      const nextDisabled = finderCurrentPage >= totalPages ? 'disabled' : '';
      pagEl.style.display = 'flex';
      pagEl.innerHTML = `
        <button type="button" class="btn-nav" ${prevDisabled} onclick="changeFinderPage(${finderCurrentPage - 1})">◀ ${isFr ? 'Précédent' : 'Previous'}</button>
        <span class="wanted-page-indicator">${isFr ? `Page <strong>${finderCurrentPage}</strong> / <strong>${totalPages}</strong> (${total} résultats)` : `Page <strong>${finderCurrentPage}</strong> of <strong>${totalPages}</strong> (${total} results)`}</span>
        <button type="button" class="btn-nav" ${nextDisabled} onclick="changeFinderPage(${finderCurrentPage + 1})">${isFr ? 'Suivant' : 'Next'} ▶</button>
      `;
    } else {
      pagEl.style.display = 'none';
      pagEl.innerHTML = '';
    }
  }
}

function changeFinderPage(newPage) {
  if (newPage < 1) return;
  finderCurrentPage = newPage;
  renderFinderResultsList(finderLastResults);
  const card = document.getElementById('finder-results-card');
  if (card) card.scrollIntoView({ behavior: 'smooth', block: 'start' });
}
window.changeFinderPage = changeFinderPage;

function onFinderPageSizeChange(val) {
  const parsed = parseInt(val, 10);
  finderPageSize = (!Number.isNaN(parsed) && parsed > 0) ? parsed : 10;
  finderCurrentPage = 1;
  renderFinderResultsList(finderLastResults);
}
window.onFinderPageSizeChange = onFinderPageSizeChange;

function renderFinderRejectedList(rejected) {
  const container = document.getElementById('finder-rejected-list');
  if (!container) return;

  container.innerHTML = rejected.map((item, idx) => renderFinderItemCard(item, idx, true)).join('');
}

function setFinderSelection(mode) {
  const checkboxes = document.querySelectorAll('.finder-item-chk');
  checkboxes.forEach(cb => {
    const idx = parseInt(cb.dataset.idx, 10);
    const item = finderLastResults[idx];
    if (!item) return;

    if (mode === 'all') cb.checked = true;
    else if (mode === 'none') cb.checked = false;
    else if (mode === 'magnet') cb.checked = (item.kind === 'magnet' || item.kind === 'torrent');
    else if (mode === 'ddl') cb.checked = (item.kind === 'hoster');
  });
}

function toggleFinderRejected() {
  const box = document.getElementById('finder-rejected-box');
  const btn = document.getElementById('btn-finder-toggle-rejected');
  if (!box) return;

  if (box.style.display === 'none' || !box.style.display) {
    box.style.display = 'block';
    if (btn) btn.textContent = (currentLang === 'en' ? 'Hide rejected' : 'Masquer écartés');
  } else {
    box.style.display = 'none';
    if (btn) btn.textContent = (currentLang === 'en' ? 'Show rejected (' : 'Voir écartés (') + (finderLastRejected.length) + ')';
  }
}

function copyFinderByIndex(index, isRejected = false) {
  const item = isRejected ? finderLastRejected[index] : finderLastResults[index];
  if (!item || !item.url) return;

  navigator.clipboard.writeText(item.url).then(() => {
    alert(currentLang === 'en' ? 'Link copied to clipboard!' : 'Lien copié dans le presse-papiers !');
  }).catch(() => {
    prompt(currentLang === 'en' ? 'Copy link:' : 'Copiez le lien :', item.url);
  });
}

function copyFinderSelected() {
  const checked = document.querySelectorAll('.finder-item-chk:checked');
  if (checked.length === 0) {
    alert(currentLang === 'en' ? 'Please select at least one item' : 'Veuillez cocher au moins un élément');
    return;
  }
  const urls = Array.from(checked).map(cb => {
    const idx = parseInt(cb.dataset.idx, 10);
    return finderLastResults[idx]?.url;
  }).filter(Boolean);

  navigator.clipboard.writeText(urls.join('\n')).then(() => {
    alert(currentLang === 'en' ? `${urls.length} link(s) copied!` : `${urls.length} lien(s) copié(s) dans le presse-papiers !`);
  }).catch(() => {
    prompt(currentLang === 'en' ? 'Copy links:' : 'Copiez les liens :', urls.join('\n'));
  });
}

async function downloadFinderByIndex(index, btn, isRejected = false) {
  const item = isRejected ? finderLastRejected[index] : finderLastResults[index];
  if (!item || !item.url) return;

  const catSel = document.getElementById('finder-dest-category');
  const category = catSel ? catSel.value : 'torrent-direct';

  const origText = btn ? btn.innerHTML : '';
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<span>⏳</span> ' + (currentLang === 'en' ? 'Adding...' : 'Ajout...');
  }

  try {
    const res = await fetch('/api/finder/download', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        category: category,
        items: [{ url: item.url, kind: item.kind, name: item.display_name }]
      })
    });
    const data = await res.json();
    if (res.ok && data.status === 'ok') {
      if (btn) {
        btn.innerHTML = '<span>✓</span> ' + (currentLang === 'en' ? 'Added!' : 'Ajouté !');
        btn.classList.remove('btn-main');
        btn.classList.add('btn-sec');
      }
      refreshQueue();
    } else {
      alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + (data.message || data.detail || 'Failed'));
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = origText;
      }
    }
  } catch (err) {
    alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + err);
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origText;
    }
  }
}

async function downloadFinderSelected() {
  const checked = document.querySelectorAll('.finder-item-chk:checked');
  if (checked.length === 0) {
    alert(currentLang === 'en' ? 'Please select at least one item' : 'Veuillez sélectionner au moins un élément');
    return;
  }

  const items = Array.from(checked).map(cb => {
    const idx = parseInt(cb.dataset.idx, 10);
    const it = finderLastResults[idx];
    return it ? { url: it.url, kind: it.kind, name: it.display_name } : null;
  }).filter(Boolean);

  const catSel = document.getElementById('finder-dest-category');
  const category = catSel ? catSel.value : 'torrent-direct';

  const btn = document.getElementById('btn-finder-bulk-dl');
  const origText = btn ? btn.innerHTML : '';
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<span>⏳</span> ' + (currentLang === 'en' ? 'Adding to OmniSym...' : 'Ajout en cours...');
  }

  try {
    const res = await fetch('/api/finder/download', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        category: category,
        items: items
      })
    });
    const data = await res.json();
    if (res.ok && data.status === 'ok') {
      alert(data.message || (currentLang === 'en' ? 'Downloads added to OmniSym!' : 'Téléchargements ajoutés à OmniSym !'));
      refreshQueue();
    } else {
      alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + (data.message || data.detail || 'Failed'));
    }
  } catch (err) {
    alert((currentLang === 'en' ? 'Error: ' : 'Erreur : ') + err);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origText;
    }
  }
}

function onFinderSearchModeChange(val) {
  const modeSel = document.getElementById('finder_search_mode');
  if (modeSel && modeSel.dataset.oneTime === 'true') {
    delete modeSel.dataset.oneTime;
    updateFinderModeUI();
    return;
  }
  if (!val || !['torrent', 'hoster', 'both'].includes(val)) return;
  updateFinderModeUI();
  try {
    localStorage.setItem('omnisym_finder_search_mode', val);
    const defModeSel = document.getElementById('finder_default_search_mode');
    if (defModeSel && defModeSel.value !== val) {
      defModeSel.value = val;
    }
  } catch (e) {}

  fetch('/api/finder/config', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ search_mode: val })
  }).catch(err => console.debug("[Finder] Erreur persistance search_mode:", err));
}
window.onFinderSearchModeChange = onFinderSearchModeChange;

document.addEventListener('DOMContentLoaded', () => {
  try {
    const localPref = localStorage.getItem('omnisym_finder_search_mode');
    const modeSel = document.getElementById('finder_search_mode');
    const defModeSel = document.getElementById('finder_default_search_mode');
    if (localPref && ['torrent', 'hoster', 'both'].includes(localPref)) {
      if (modeSel) modeSel.value = localPref;
      if (defModeSel) defModeSel.value = localPref;
    }
  } catch (e) {}
  renderSourceChipsFor('finder_site_filter', 'finder-source-chips');
  renderSourceChipsFor('finder_site_filter_setting', 'finder-setting-source-chips');
  const initialSiteVal = (
    document.getElementById('finder_site_filter_setting')?.value ||
    document.getElementById('finder_site_filter')?.value ||
    ''
  ).trim();
  if (initialSiteVal && initialSiteVal !== '__FINDER_CFG_SITE_FILTER__' && !window._lastFinderSiteFilter) {
    window._lastFinderSiteFilter = initialSiteVal;
  }
  initTorrentSourcesFromSettingInput();
  updateFinderModeUI();
});

