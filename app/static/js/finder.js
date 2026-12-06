// ==========================================
// RECHERCHE MULTI-MOTEURS (FINDER)
// ==========================================
let finderLastResults = [];
let finderLastRejected = [];
const PRESET_FINDER_SOURCES = ['rapidgator.net', '1fichier.com', 'turbobit.net', 'nitroflare.com', 'katfile.com'];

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
  input.value = '';
  renderSourceChipsFor(inputId, containerId);
}
window.clearFinderSourceChips = clearFinderSourceChips;

async function loadFinderSettings() {
  try {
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
    if (modeSel) {
      if (localPref && ['torrent', 'hoster', 'both'].includes(localPref)) {
        modeSel.value = localPref;
      } else if (cfg.search_mode && ['torrent', 'hoster', 'both'].includes(cfg.search_mode)) {
        modeSel.value = cfg.search_mode;
      }
    }

    const siteInput = document.getElementById('finder_site_filter');
    if (siteInput && cfg.site_filter !== undefined) siteInput.value = cfg.site_filter;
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

    const privWrap = document.getElementById('finder-private-sources-wrap');
    if (privWrap) {
      privWrap.style.display = cfg.has_torrent_sources ? 'inline-flex' : 'none';
    }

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

function toggleSecretInputVisibility(inputId, btn) {
  const inp = document.getElementById(inputId);
  if (!inp) return;
  const hidden = inp.type === 'password';
  inp.type = hidden ? 'text' : 'password';
  if (btn) btn.textContent = hidden ? '🙈' : '👁️';
}
window.toggleSecretInputVisibility = toggleSecretInputVisibility;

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
  if (!container) return;

  if (!results || results.length === 0) {
    container.innerHTML = `<div style="text-align:center; padding:30px; color:var(--text-muted); background:var(--bg-subpanel); border-radius:8px;">${currentLang === 'en' ? 'No valid results matching your criteria.' : 'Aucun résultat valide correspondant à vos critères.'}</div>`;
    return;
  }

  container.innerHTML = results.map((item, idx) => renderFinderItemCard(item, idx, false)).join('');
}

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
    return;
  }
  if (!val || !['torrent', 'hoster', 'both'].includes(val)) return;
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
});

