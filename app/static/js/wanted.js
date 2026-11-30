// ==========================================
// OMNISYM - MODULE WANTED (*ARR & DDL)
// ==========================================

let wantedCurrentPage = 1;
let wantedPageSize = 30;
let wantedLastRecords = [];
let wantedSelectedIds = new Set();
let wantedInstancesLoaded = false;
let wantedSearchDebounce = null;

async function initWantedTab() {
  if (!wantedInstancesLoaded) {
    await loadWantedInstances();
  }
  await loadWantedItems();
}

async function loadWantedInstances() {
  const sel = document.getElementById('wanted-instance-filter');
  const savedPref = localStorage.getItem('omnisym_wanted_preferred_instance');

  try {
    const res = await fetch('/api/wanted/instances');
    if (!res.ok) return;
    const data = await res.json();
    const instances = data.instances || [];
    const serverDefault = data.default_instance || 'all';

    if (sel) {
      // Si le select n'avait pas encore d'options pré-rendues, on les construit
      if (sel.options.length <= 1) {
        sel.innerHTML = `<option value="all" data-i18n="wanted_opt_all_instances">🌐 Toutes les instances</option>`;
        instances.forEach(inst => {
          const icon = inst.type === 'radarr' ? '🎬' : (inst.type === 'sonarr' ? '📺' : (inst.type === 'whisparr' ? '🔞' : (inst.type === 'lidarr' ? '🎵' : '📚')));
          const opt = document.createElement('option');
          opt.value = inst.name;
          opt.textContent = `${icon} ${inst.name} (${inst.type})`;
          sel.appendChild(opt);
        });
      }

      // Détermine la valeur initiale : préférence mémorisée locale ou défaut serveur
      let targetVal = sel.value || 'all';
      if (savedPref && (savedPref === 'all' || Array.from(sel.options).some(o => o.value.toLowerCase() === savedPref.toLowerCase()))) {
        targetVal = savedPref;
      } else if (serverDefault && serverDefault !== 'all') {
        const match = Array.from(sel.options).find(o => o.value.toLowerCase() === serverDefault.toLowerCase());
        if (match) targetVal = match.value;
      }
      sel.value = targetVal;
    }
    wantedInstancesLoaded = true;
  } catch (err) {
    console.warn("Erreur chargement instances wanted:", err);
  }
}

async function loadWantedItems(resetPage = false) {
  if (resetPage) wantedCurrentPage = 1;

  const instance = document.getElementById('wanted-instance-filter')?.value || 'all';
  const filterType = document.getElementById('wanted-status-filter')?.value || 'missing';
  const query = (document.getElementById('wanted-search-input')?.value || '').trim();

  const container = document.getElementById('wanted-grid');
  const loader = document.getElementById('wanted-loader');
  const emptyBox = document.getElementById('wanted-empty');
  const statsBox = document.getElementById('wanted-stats-bar');
  const refreshSpinner = document.getElementById('wanted-refresh-spinner');

  if (loader) loader.style.display = 'flex';
  if (emptyBox) emptyBox.style.display = 'none';
  if (refreshSpinner) refreshSpinner.style.display = 'inline-block';

  const params = new URLSearchParams({
    instance: instance,
    filter_type: filterType,
    page: wantedCurrentPage,
    page_size: wantedPageSize,
  });
  if (query) params.set('search', query);

  try {
    const res = await fetch(`/api/wanted/items?${params.toString()}`);
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    const data = await res.json();
    wantedLastRecords = data.records || [];
    const totalRecords = data.total_records || 0;
    const totalPages = Math.max(1, Math.ceil(totalRecords / wantedPageSize));

    if (loader) loader.style.display = 'none';

    renderWantedCards(wantedLastRecords);
    updateWantedPagination(wantedCurrentPage, totalPages, totalRecords);

    if (statsBox) {
      const isFr = (typeof currentLang === 'undefined' || currentLang === 'fr');
      const countLabel = isFr ? `${totalRecords} média(s) trouvé(s)` : `${totalRecords} media item(s) found`;
      statsBox.innerHTML = `<span><strong>${countLabel}</strong></span>`;
    }

    if (wantedLastRecords.length === 0) {
      if (emptyBox) emptyBox.style.display = 'block';
    } else {
      if (emptyBox) emptyBox.style.display = 'none';
    }
  } catch (err) {
    if (loader) loader.style.display = 'none';
    if (container) {
      container.innerHTML = `<div style="grid-column:1/-1;padding:30px;text-align:center;color:#f85149;">❌ Erreur lors du chargement des médias manquants : ${esc(err.message || err)}</div>`;
    }
  } finally {
    if (refreshSpinner) refreshSpinner.style.display = 'none';
  }
}
      throw new Error(`HTTP ${res.status}`);
    }
    const data = await res.json();
    wantedLastRecords = data.records || [];
    const totalRecords = data.total_records || 0;
    const totalPages = Math.max(1, Math.ceil(totalRecords / wantedPageSize));

    if (loader) loader.style.display = 'none';

    renderWantedCards(wantedLastRecords);
    updateWantedPagination(wantedCurrentPage, totalPages, totalRecords);

    if (statsBox) {
      const isFr = (typeof currentLang === 'undefined' || currentLang === 'fr');
      const countLabel = isFr ? `${totalRecords} média(s) trouvé(s)` : `${totalRecords} media item(s) found`;
      statsBox.innerHTML = `<span><strong>${countLabel}</strong></span>`;
    }

    if (wantedLastRecords.length === 0) {
      if (emptyBox) emptyBox.style.display = 'block';
    } else {
      if (emptyBox) emptyBox.style.display = 'none';
    }
  } catch (err) {
    if (loader) loader.style.display = 'none';
    if (container) {
      container.innerHTML = `<div style="grid-column:1/-1;padding:30px;text-align:center;color:#f85149;">❌ Erreur lors du chargement des médias manquants : ${esc(err.message || err)}</div>`;
    }
  }
}

function renderWantedCards(records) {
  const container = document.getElementById('wanted-grid');
  if (!container) return;
  container.innerHTML = '';

  const isFr = (typeof currentLang === 'undefined' || currentLang === 'fr');

  records.forEach(item => {
    const card = document.createElement('div');
    card.className = 'wanted-card';
    card.dataset.itemId = item.id;
    card.dataset.instName = item.instance_name;

    const posterSrc = item.poster_url || '/static/icons/icon-192.png';
    const fallbackPoster = '/static/icons/icon-192.png';

    const typeBadgeClass = (item.instance_type || 'radarr').toLowerCase();
    const typeIcon = typeBadgeClass === 'radarr' ? '🎬' : (typeBadgeClass === 'sonarr' ? '📺' : (typeBadgeClass === 'whisparr' ? '🔞' : (typeBadgeClass === 'lidarr' ? '🎵' : '📚')));

    const isChecked = wantedSelectedIds.has(`${item.instance_name}_${item.id}`);

    const airDateStr = item.air_date ? `<span class="wanted-date">📅 ${esc(item.air_date.substring(0, 10))}</span>` : '';
    const statusLabel = item.status_type === 'cutoff'
      ? (isFr ? '⚠️ Qualité non atteinte' : '⚠️ Cutoff Unmet')
      : (isFr ? '❌ Manquant' : '❌ Missing');

    card.innerHTML = `
      <div class="wanted-card-header">
        <label class="wanted-select-label" title="${isFr ? 'Sélectionner' : 'Select'}">
          <input type="checkbox" class="wanted-item-cb" ${isChecked ? 'checked' : ''} onchange="onWantedItemCheck(this, '${esc(item.instance_name)}', ${item.id})">
        </label>
        <span class="badge-tag ${typeBadgeClass}">${typeIcon} ${esc(item.instance_name)}</span>
        <span class="wanted-status-tag ${item.status_type}">${statusLabel}</span>
      </div>

      <div class="wanted-card-body">
        <div class="wanted-poster-box">
          <img src="${esc(posterSrc)}" alt="Poster" class="wanted-poster" onerror="this.onerror=null;this.src='${fallbackPoster}';">
        </div>
        <div class="wanted-info">
          <div class="wanted-title" title="${esc(item.title)}">${esc(item.title)}</div>
          ${item.sub_title ? `<div class="wanted-subtitle" title="${esc(item.sub_title)}">${esc(item.sub_title)}</div>` : ''}
          <div class="wanted-meta">
            ${airDateStr}
            ${item.year ? `<span class="wanted-year">(${esc(item.year)})</span>` : ''}
          </div>
          ${item.overview ? `<div class="wanted-overview" title="${esc(item.overview)}">${esc(item.overview)}</div>` : ''}
        </div>
      </div>

      <div class="wanted-card-actions">
        <button type="button" class="btn-wanted-search" title="${isFr ? 'Lancer la recherche automatique dans ' + item.instance_name : 'Trigger automatic search in ' + item.instance_name}">
          <span>🔍</span> <span>${isFr ? 'Chercher *arr' : 'Search *arr'}</span>
        </button>
        <button type="button" class="btn-wanted-ddl" title="${isFr ? 'Rechercher en DDL dans le Finder' : 'Search DDL in Finder'}">
          <span>🌐</span> <span>${isFr ? 'Chercher DDL' : 'Search DDL'}</span>
        </button>
        ${item.arr_web_url ? `<a href="${esc(item.arr_web_url)}" target="_blank" rel="noopener noreferrer" class="btn-wanted-link" title="${isFr ? 'Ouvrir la fiche dans ' + item.instance_name : 'Open in ' + item.instance_name}">🔗</a>` : ''}
      </div>
    `;

    // Attachement des gestionnaires d'événements (sans soucis d'échappement de guillemets)
    const cb = card.querySelector('.wanted-item-cb');
    if (cb) {
      cb.addEventListener('change', () => onWantedItemCheck(cb, item.instance_name, item.id));
    }

    const btnSearch = card.querySelector('.btn-wanted-search');
    if (btnSearch) {
      btnSearch.addEventListener('click', (e) => {
        e.stopPropagation();
        triggerWantedSingleSearch(btnSearch, item.instance_name, item.instance_type, item.id, item.search_type || '');
      });
    }

    const btnDdl = card.querySelector('.btn-wanted-ddl');
    if (btnDdl) {
      btnDdl.addEventListener('click', (e) => {
        e.stopPropagation();
        searchWantedInDDL(item.title, item.ddl_query || item.title);
      });
    }

    container.appendChild(card);
  });
}

function updateWantedPagination(page, totalPages, totalRecords) {
  const pagEl = document.getElementById('wanted-pagination');
  if (!pagEl) return;

  const isFr = (typeof currentLang === 'undefined' || currentLang === 'fr');
  const prevDisabled = page <= 1 ? 'disabled' : '';
  const nextDisabled = page >= totalPages ? 'disabled' : '';

  pagEl.innerHTML = `
    <button type="button" class="btn-nav" ${prevDisabled} onclick="changeWantedPage(${page - 1})">◀ ${isFr ? 'Précédent' : 'Previous'}</button>
    <span class="wanted-page-indicator">${isFr ? `Page <strong>${page}</strong> / <strong>${totalPages}</strong>` : `Page <strong>${page}</strong> of <strong>${totalPages}</strong>`}</span>
    <button type="button" class="btn-nav" ${nextDisabled} onclick="changeWantedPage(${page + 1})">${isFr ? 'Suivant' : 'Next'} ▶</button>
  `;
}

function changeWantedPage(newPage) {
  if (newPage < 1) return;
  wantedCurrentPage = newPage;
  loadWantedItems(false);
  const container = document.getElementById('tab-wanted');
  if (container) container.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function onWantedFilterChange() {
  const sel = document.getElementById('wanted-instance-filter');
  if (sel) {
    localStorage.setItem('omnisym_wanted_preferred_instance', sel.value);
  }
  loadWantedItems(true);
}

async function resyncWantedArr() {
  const isFr = (typeof currentLang === 'undefined' || currentLang === 'fr');
  const sel = document.getElementById('wanted-instance-filter');
  const targetInstance = sel ? sel.value : 'all';
  const spinner = document.getElementById('wanted-resync-spinner');
  const btn = document.getElementById('btn-wanted-resync');

  if (spinner) spinner.style.display = 'inline-block';
  if (btn) btn.disabled = true;

  try {
    const res = await fetch('/api/wanted/resync', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ instance: targetInstance })
    });
    const data = await res.json();
    if (res.ok) {
      if (btn) {
        const origText = btn.innerHTML;
        btn.innerHTML = `<span>✅</span> <span>${isFr ? 'Synchronisé !' : 'Resynced!'}</span>`;
        setTimeout(() => {
          btn.innerHTML = origText;
          btn.disabled = false;
        }, 3000);
      }
      await loadWantedItems(false);
    } else {
      alert((isFr ? 'Erreur resynchronisation : ' : 'Resync error: ') + (data.message || data.detail || res.statusText));
      if (btn) btn.disabled = false;
    }
  } catch (err) {
    alert((isFr ? 'Erreur réseau : ' : 'Network error: ') + err);
    if (btn) btn.disabled = false;
  } finally {
    if (spinner) spinner.style.display = 'none';
  }
}

function onWantedSearchInput() {
  clearTimeout(wantedSearchDebounce);
  wantedSearchDebounce = setTimeout(() => {
    loadWantedItems(true);
  }, 400);
}

function onWantedItemCheck(cb, instName, itemId) {
  const key = `${instName}_${itemId}`;
  if (cb.checked) {
    wantedSelectedIds.add(key);
  } else {
    wantedSelectedIds.delete(key);
  }
  updateWantedBatchButton();
}

function toggleWantedSelectAll(masterCb) {
  const checkboxes = document.querySelectorAll('.wanted-item-cb');
  checkboxes.forEach(cb => {
    cb.checked = masterCb.checked;
    cb.dispatchEvent(new Event('change'));
  });
}

function updateWantedBatchButton() {
  const btnBatch = document.getElementById('btn-wanted-batch-search');
  const countSpan = document.getElementById('wanted-selected-count');
  if (!btnBatch || !countSpan) return;

  const count = wantedSelectedIds.size;
  countSpan.textContent = count;
  btnBatch.style.display = count > 0 ? 'inline-flex' : 'none';
}

async function triggerWantedSingleSearch(btn, instanceName, instanceType, itemId, searchType) {
  if (!btn) return;
  const originalHtml = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = `<span>⏳</span> <span>...</span>`;

  try {
    const res = await fetch('/api/wanted/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        instance_name: instanceName,
        instance_type: instanceType,
        item_id: itemId,
        search_type: searchType,
      })
    });
    const data = await res.json();
    if (res.ok && data.status === 'ok') {
      btn.classList.add('search-success');
      btn.innerHTML = `<span>✅</span> <span>${(typeof currentLang === 'undefined' || currentLang === 'fr') ? 'Lancée !' : 'Started!'}</span>`;
      setTimeout(() => {
        btn.classList.remove('search-success');
        btn.innerHTML = originalHtml;
        btn.disabled = false;
      }, 4000);
    } else {
      alert((typeof currentLang === 'undefined' || currentLang === 'fr' ? 'Erreur : ' : 'Error: ') + (data.message || res.statusText));
      btn.innerHTML = originalHtml;
      btn.disabled = false;
    }
  } catch (err) {
    alert("Erreur réseau: " + err);
    btn.innerHTML = originalHtml;
    btn.disabled = false;
  }
}

async function triggerWantedBatchSearch() {
  if (wantedSelectedIds.size === 0) return;

  const isFr = (typeof currentLang === 'undefined' || currentLang === 'fr');
  const confirmMsg = isFr
    ? `Voulez-vous déclencher la recherche pour les ${wantedSelectedIds.size} médias sélectionnés ?`
    : `Do you want to trigger search for the ${wantedSelectedIds.size} selected items?`;

  if (!confirm(confirmMsg)) return;

  const btnBatch = document.getElementById('btn-wanted-batch-search');
  if (btnBatch) btnBatch.disabled = true;

  const items = [];
  wantedSelectedIds.forEach(key => {
    const [instName, itemId] = key.split('_');
    const rec = wantedLastRecords.find(r => r.instance_name === instName && String(r.id) === String(itemId));
    items.push({
      instance_name: instName,
      instance_type: rec ? rec.instance_type : '',
      item_id: parseInt(itemId, 10),
      search_type: rec ? rec.search_type : '',
    });
  });

  try {
    const res = await fetch('/api/wanted/search-batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ items: items })
    });
    const data = await res.json();
    if (res.ok) {
      alert(isFr ? `✅ ${data.launched} recherche(s) déclenchée(s) avec succès !` : `✅ ${data.launched} search(es) successfully launched!`);
      wantedSelectedIds.clear();
      updateWantedBatchButton();
      loadWantedItems(false);
    } else {
      alert((isFr ? 'Erreur : ' : 'Error: ') + (data.detail || res.statusText));
    }
  } catch (err) {
    alert("Erreur réseau: " + err);
  } finally {
    if (btnBatch) btnBatch.disabled = false;
  }
}

/**
 * Bascule instantanément sur l'onglet Recherche / Finder avec la requête DDL préremplie
 */
function searchWantedInDDL(title, ddlQuery) {
  // 1. Basculer sur l'onglet Recherche / Finder
  if (typeof showTab === 'function') {
    showTab('finder');
  }

  // 2. Définir le mode de recherche sur Liens DDL ("hoster")
  const modeSelect = document.getElementById('finder_search_mode');
  if (modeSelect) {
    modeSelect.value = 'hoster';
    modeSelect.dispatchEvent(new Event('change'));
  }

  // 3. Préremplir le champ de recherche
  const queryInput = document.getElementById('finder_query');
  if (queryInput) {
    queryInput.value = ddlQuery || title;
    queryInput.focus();
  }

  // 4. Remonter en haut de page pour visualiser la recherche
  window.scrollTo({ top: 0, behavior: 'smooth' });

  // 5. Lancer immédiatement la recherche Finder
  if (typeof runFinderSearch === 'function') {
    runFinderSearch();
  }
}

// Initialisation automatique au chargement
document.addEventListener('DOMContentLoaded', () => {
  const tabWanted = document.getElementById('tab-wanted');
  if (tabWanted && tabWanted.style.display !== 'none') {
    initWantedTab();
  }
});
