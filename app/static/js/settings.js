function toggleDefaultSubfolderCustom() {
  const sel = document.getElementById('default_subfolder_mode');
  const wrap = document.getElementById('default_subfolder_custom_wrap');
  if (sel && wrap) {
    wrap.style.display = sel.value === 'manual' ? 'block' : 'none';
  }
}

function onFinderDefaultSearchModeChange(val) {
  if (!val || !['torrent', 'hoster', 'both'].includes(val)) return;
  try {
    localStorage.setItem('omnisym_finder_search_mode', val);
    const mainSel = document.getElementById('finder_search_mode');
    if (mainSel && mainSel.value !== val) {
      mainSel.value = val;
    }
    if (typeof updateFinderModeUI === 'function') updateFinderModeUI();
  } catch (e) {}
}
window.onFinderDefaultSearchModeChange = onFinderDefaultSearchModeChange;

function updateArrServicesLabel() {
  const lbl = document.getElementById('lbl-auto-research-dead');
  if (!lbl) return;
  const nameInputs = document.querySelectorAll('#arr-instances-list input[name="arr_names"]');
  const names = [];
  nameInputs.forEach(inp => {
    const v = (inp.value || '').trim();
    if (v && !names.includes(v)) names.push(v);
  });
  const svcs = names.length > 0 ? names.join(', ') : (window.OMNISYM_ARR_SERVICES_STR || (currentLang === 'en' ? 'no configured services' : 'aucun service configuré'));
  window.OMNISYM_ARR_SERVICES_STR = svcs;
  lbl.textContent = t('lbl_auto_research_dead', { services: svcs });
}
window.updateArrServicesLabel = updateArrServicesLabel;

function showSettingsPage(pageId) {
  const pages = ['alldebrid', 'storage', 'services', 'finder', 'scanner', 'automation', 'security', 'appearance', 'notifications', 'system'];
  if (!pages.includes(pageId)) pageId = 'alldebrid';
  sessionStorage.setItem('pyrdt_settings_page', pageId);

  pages.forEach(p => {
    const pageEl = document.getElementById('setpage-' + p);
    if (pageEl) pageEl.style.display = p === pageId ? 'block' : 'none';
    const navBtn = document.getElementById('snav-' + p);
    if (navBtn) navBtn.classList.toggle('active', p === pageId);
  });

  const activeNavBtn = document.getElementById('snav-' + pageId);
  const settingsSb = activeNavBtn ? activeNavBtn.closest('.settings-sidebar') : null;
  if (activeNavBtn && settingsSb && settingsSb.scrollWidth > settingsSb.clientWidth + 2) {
    const br = activeNavBtn.getBoundingClientRect();
    const sr = settingsSb.getBoundingClientRect();
    settingsSb.scrollLeft = Math.max(0, settingsSb.scrollLeft + (br.left - sr.left) - (sr.width - br.width) / 2);
  }

  const whEl = document.getElementById('webhook-url-display');
  if (whEl) whEl.textContent = window.location.origin + '/api/scanner/webhook';

  const tgChk = document.getElementById('telegram_enabled');
  if (tgChk) toggleTelegramOptions(tgChk.checked);

  toggleDefaultSubfolderCustom();
  toggleResourceProtField();

  const themeSel = document.getElementById('theme-select');
  if (themeSel) themeSel.value = currentTheme;

  const langSel = document.getElementById('lang-select');
  if (langSel) langSel.value = currentLang;

  updateArrServicesLabel();

  if (pageId === 'system') {
    if (!window.OMNISYM_DISK_STATUS) {
      try {
        const rawDisk = localStorage.getItem('omnisym_disk_status_cache');
        if (rawDisk) window.OMNISYM_DISK_STATUS = JSON.parse(rawDisk);
      } catch (e) {}
    }
    if (window.OMNISYM_DISK_STATUS) {
      renderSystemDiskSpace(window.OMNISYM_DISK_STATUS);
    }
    fetchSystemDiskSpace(false);
  }
}

function addServiceRow(svcName = '', svcMode = 'download', svcSubpath = '') {
  const container = document.getElementById('services-list');
  const row = document.createElement('div');
  row.className = 'svc-row';
  const selSym = svcMode !== 'download' ? 'selected' : '';
  const selDl = svcMode === 'download' ? 'selected' : '';

  row.innerHTML = `
    <input type="text" name="service_names" value="${esc(svcName)}" placeholder="${esc(t('th_svc_cat'))}" oninput="if(!this.dataset.edited) this.parentElement.querySelector('[name=service_subpaths]').value = this.value" required>
    <select name="service_modes_list">
      <option value="symlink" ${selSym}>${esc(t('opt_mode_symlink'))}</option>
      <option value="download" ${selDl}>${esc(t('opt_mode_download'))}</option>
    </select>
    <input type="text" name="service_subpaths" value="${esc(svcSubpath)}" placeholder="${esc(t('th_svc_subpath'))}" oninput="this.dataset.edited='1'">
    <button type="button" class="btn-del" onclick="this.parentElement.remove()">${esc(t('btn_remove'))}</button>
  `;
  container.appendChild(row);
}

function addScanPathRow(path = '') {
  const container = document.getElementById('scan-paths-list');
  if (!container) return;
  const row = document.createElement('div');
  row.className = 'scan-path-row';
  row.innerHTML = `
    <input type="text" name="media_scan_paths" value="${esc(path)}" placeholder="${esc(t('ph_scan_path_single'))}" style="flex:1;" required>
    <button type="button" class="btn-del" onclick="this.parentElement.remove()" style="padding:7px 12px;" title="${esc(t('btn_remove'))}">✕</button>
  `;
  container.appendChild(row);
  const input = row.querySelector('input');
  if (input && !path) input.focus();
}

function addArrInstanceRow(type = 'radarr', name = '', url = '', apiKey = '') {
  const container = document.getElementById('arr-instances-list');
  if (!container) return;
  const row = document.createElement('div');
  row.className = 'arr-row';

  const defaults = {
    radarr: { name: 'Radarr', url: 'http://127.0.0.1:7878' },
    sonarr: { name: 'Sonarr', url: 'http://127.0.0.1:8989' },
    whisparr: { name: 'Whisparr', url: 'http://127.0.0.1:6969' },
    lidarr: { name: 'Lidarr', url: 'http://127.0.0.1:8686' },
    readarr: { name: 'Readarr', url: 'http://127.0.0.1:8787' }
  };

  const curType = (type || 'radarr').toLowerCase();
  const curName = name || (defaults[curType] ? defaults[curType].name : 'Radarr');
  const curUrl = url || (defaults[curType] ? defaults[curType].url : 'http://127.0.0.1:7878');

  row.innerHTML = `
    <select name="arr_types" onchange="onArrTypeChange(this)">
      <option value="radarr" ${curType === 'radarr' ? 'selected' : ''}>🎬 Radarr</option>
      <option value="sonarr" ${curType === 'sonarr' ? 'selected' : ''}>📺 Sonarr</option>
      <option value="whisparr" ${curType === 'whisparr' ? 'selected' : ''}>🔞 Whisparr</option>
      <option value="lidarr" ${curType === 'lidarr' ? 'selected' : ''}>🎵 Lidarr</option>
      <option value="readarr" ${curType === 'readarr' ? 'selected' : ''}>📚 Readarr</option>
    </select>
    <input type="text" name="arr_names" value="${esc(curName)}" placeholder="${esc(t('th_arr_name'))}" required data-edited="1" oninput="updateArrServicesLabel()">
    <input type="text" name="arr_urls" value="${esc(curUrl)}" placeholder="${esc(t('th_arr_url'))}" required data-edited="1">
    <input type="password" name="arr_api_keys" value="${esc(apiKey)}" placeholder="${esc(t('th_arr_key'))}">
    <button type="button" class="btn-del" onclick="this.parentElement.remove(); updateArrServicesLabel();" style="padding:7px 10px;" title="${esc(t('btn_remove'))}">✕</button>
  `;
  container.appendChild(row);
}

function onArrTypeChange(selectEl) {
  const row = selectEl.parentElement;
  const nameInput = row.querySelector('[name="arr_names"]');
  const urlInput = row.querySelector('[name="arr_urls"]');
  const type = selectEl.value;
  const defaults = {
    radarr: { name: 'Radarr', url: 'http://127.0.0.1:7878' },
    sonarr: { name: 'Sonarr', url: 'http://127.0.0.1:8989' },
    whisparr: { name: 'Whisparr', url: 'http://127.0.0.1:6969' },
    lidarr: { name: 'Lidarr', url: 'http://127.0.0.1:8686' },
    readarr: { name: 'Readarr', url: 'http://127.0.0.1:8787' }
  };
  if (defaults[type]) {
    if (!nameInput.dataset.edited || !nameInput.value) nameInput.value = defaults[type].name;
    if (!urlInput.dataset.edited || !urlInput.value) urlInput.value = defaults[type].url;
  }
}

async function testArrConnections() {
  const btn = document.getElementById('btn-test-arr');
  const box = document.getElementById('arr-test-results');
  if (!btn || !box) return;

  btn.disabled = true;
  const originalTxt = btn.textContent;
  btn.textContent = t('testing_arr');

  box.style.display = 'block';
  box.style.background = 'var(--bg-card)';
  box.style.borderColor = 'var(--border-muted)';
  box.innerHTML = `<span style="color:var(--text-muted);">${esc(t('testing_arr'))}</span>`;

  try {
    const fd = new FormData();
    const rows = document.querySelectorAll('#arr-instances-list .arr-row');
    if (rows.length === 0) {
      box.innerHTML = `<span style="color:#f85149;">${esc(t('no_arr_to_test'))}</span>`;
      box.style.borderColor = '#f85149';
      return;
    }

    rows.forEach(r => {
      const type = r.querySelector('[name="arr_types"]');
      const name = r.querySelector('[name="arr_names"]');
      const url = r.querySelector('[name="arr_urls"]');
      const key = r.querySelector('[name="arr_api_keys"]');
      if (type) fd.append('arr_types', type.value);
      if (name) fd.append('arr_names', name.value);
      if (url) fd.append('arr_urls', url.value);
      if (key) fd.append('arr_api_keys', key.value);
    });

    const res = await fetch('/api/settings/test-arr', { method: 'POST', body: fd });
    const data = await res.json();

    if (data.results && data.results.length > 0) {
      const itemsHtml = data.results.map(r => {
        const icon = r.ok ? '✅' : '❌';
        const color = r.ok ? '#3fb950' : '#f85149';
        let msg = r.message || '';
        if (r.ok) {
          msg = r.version
            ? t('arr_test_connected', { name: r.app_name || r.name, version: r.version })
            : t('arr_test_connected_no_ver', { name: r.app_name || r.name });
        } else if (r.code === 'missing_url') {
          msg = t('arr_test_missing_url');
        } else if (r.code === 'missing_key') {
          msg = t('arr_test_missing_key');
        } else if (r.code === 'invalid_key') {
          msg = t('arr_test_invalid_key');
        } else if (r.code === 'conn_refused') {
          msg = t('arr_test_conn_refused', { url: r.url || '' });
        } else if (r.code === 'timeout') {
          msg = t('arr_test_timeout', { url: r.url || '' });
        } else if (r.code === 'not_found') {
          msg = t('arr_test_not_found');
        } else if (r.code === 'net_error') {
          msg = t('arr_test_net_error', { error: r.detail || r.message || '' });
        }
        return `
          <div style="display:flex;align-items:center;justify-content:space-between;padding:5px 0;border-bottom:1px solid rgba(255,255,255,0.06);">
            <div>
              <strong>${esc(r.name)}</strong> <span style="color:var(--text-muted);font-size:11px;">(${esc(r.type)})</span>
            </div>
            <div style="color:${color};font-weight:500;">
              ${icon} ${esc(msg)}
            </div>
          </div>
        `;
      }).join('');

      box.style.borderColor = data.all_ok ? '#3fb950' : '#d29922';
      box.style.background = data.all_ok ? 'rgba(63, 185, 80, 0.1)' : 'rgba(210, 153, 34, 0.1)';
      box.innerHTML = itemsHtml;
    } else {
      box.innerHTML = `<span style="color:var(--text-muted);">${esc(data.message || t('no_arr_to_test'))}</span>`;
    }
  } catch (e) {
    box.style.borderColor = '#f85149';
    box.style.background = 'rgba(248, 81, 73, 0.1)';
    box.innerHTML = `<span style="color:#f85149;">${esc(t('arr_test_network_err'))}${esc(String(e))}</span>`;
  } finally {
    btn.disabled = false;
    btn.textContent = originalTxt;
  }
}

async function testApi() {
  const btn = document.getElementById('btn-test-api');
  const box = document.getElementById('test-result');
  btn.disabled = true;
  btn.textContent = t('testing_api');
  box.className = 'test-box';
  try {
    const fd = new FormData(document.getElementById('settings-form'));
    const res = await fetch('/api/test', { method: 'POST', body: fd });
    const data = await res.json();
    box.textContent = data.message;
    box.className = 'test-box ' + (data.ok ? 'ok' : 'err');
    await refreshQueue();
  } catch (e) {
    box.textContent = t('status_unreachable') + ' : ' + e;
    box.className = 'test-box err';
  } finally {
    btn.disabled = false;
    const provSelect = document.getElementById('provider-select');
    const pId = provSelect ? provSelect.value : 'alldebrid';
    const meta = PROVIDER_METAS[pId] || PROVIDER_METAS['alldebrid'];
    btn.textContent = (currentLang === 'en' ? 'Test API ' : "Tester l'API ") + meta.name;
  }
}

function toggleTelegramOptions(enabled) {
  const container = document.getElementById('tg-details-container');
  if (container) {
    container.style.opacity = enabled ? '1' : '0.4';
    container.style.pointerEvents = enabled ? 'auto' : 'none';
  }
}

async function testTelegramNotification() {
  const btn = document.getElementById('btn-test-tg');
  const box = document.getElementById('tg-test-result');
  const botToken = (document.getElementById('telegram_bot_token')?.value || '').trim();
  const chatId = (document.getElementById('telegram_chat_id')?.value || '').trim();

  if (!botToken || !chatId) {
    if (box) {
      box.style.display = 'block';
      box.style.background = 'rgba(248, 81, 73, 0.15)';
      box.style.color = '#f85149';
      box.style.border = '1px solid rgba(248, 81, 73, 0.4)';
      box.textContent = currentLang === 'en' ? 'Please fill in Bot Token and Chat ID.' : 'Veuillez renseigner le Token du Bot et le Chat ID.';
    }
    return;
  }

  if (btn) {
    btn.disabled = true;
    btn.textContent = t('testing_tg');
  }
  if (box) box.style.display = 'none';

  try {
    const fd = new FormData();
    fd.append('bot_token', botToken);
    fd.append('chat_id', chatId);
    const res = await fetch('/api/settings/test-telegram', { method: 'POST', body: fd });
    const data = await res.json();
    if (box) {
      box.style.display = 'block';
      if (data.ok) {
        box.style.background = 'rgba(63, 185, 80, 0.15)';
        box.style.color = '#3fb950';
        box.style.border = '1px solid rgba(63, 185, 80, 0.4)';
        box.textContent = data.message || t('tg_test_ok');
      } else {
        box.style.background = 'rgba(248, 81, 73, 0.15)';
        box.style.color = '#f85149';
        box.style.border = '1px solid rgba(248, 81, 73, 0.4)';
        box.textContent = data.error || t('tg_test_err');
      }
    }
  } catch (err) {
    if (box) {
      box.style.display = 'block';
      box.style.background = 'rgba(248, 81, 73, 0.15)';
      box.style.color = '#f85149';
      box.style.border = '1px solid rgba(248, 81, 73, 0.4)';
      box.textContent = t('tg_test_err') + ' : ' + err;
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = t('btn_test_tg');
    }
  }
}

function toggleResourceProtField() {
  const chk = document.getElementById('system_resource_protection');
  const field = document.getElementById('field_throttle_cpu_threshold');
  if (chk && field) {
    field.style.opacity = chk.checked ? '1' : '0.4';
    const el = field.querySelector('select, input');
    if (el) el.disabled = !chk.checked;
  }
  if (chk && typeof syncQueueResourceProtectionUi === 'function') {
    const btn = document.getElementById('queue-resource-prot-toggle');
    if (btn && (btn.getAttribute('aria-pressed') === 'true') !== chk.checked) {
      syncQueueResourceProtectionUi(chk.checked);
    }
  }
}

function getEffectiveDiskThresholdGb(fallbackVal = 20) {
  const inp = document.getElementById('disk_free_threshold_gb');
  if (inp && inp.value !== '') {
    const parsed = parseFloat(inp.value);
    if (!Number.isNaN(parsed) && parsed >= 0) return parsed;
  }
  const fb = parseFloat(fallbackVal);
  return Number.isNaN(fb) || fb < 0 ? 20 : fb;
}

function getDiskRoleLabel(vol) {
  const roleKey = 'disk_role_' + (vol.role || 'download_base');
  const translated = typeof t === 'function' ? t(roleKey) : '';
  return (translated && translated !== roleKey) ? translated : (vol.label || vol.path || 'Volume');
}

function updateDiskAlertBanner(diskData) {
  if (!diskData) return;
  window.OMNISYM_DISK_STATUS = diskData;
  const banner = document.getElementById('disk-space-alert-banner');
  if (!banner) return;

  const thresh = Number(diskData.threshold_gb || 0);
  const alerts = (diskData.volumes || []).filter(v => thresh > 0 && Number(v.free_gb || 0) < thresh);
  if (alerts.length === 0) {
    banner.style.display = 'none';
    banner.innerHTML = '';
    return;
  }

  const unitGb = currentLang === 'en' ? 'GB' : 'Go';
  const threshTxt = Number.isInteger(thresh) ? String(thresh) : thresh.toFixed(1);
  const itemsTxt = alerts.map(v => {
    const freeStr = typeof formatSize === 'function' ? formatSize(v.free_bytes || 0) : `${v.free_gb} ${unitGb}`;
    return `<strong>${esc(getDiskRoleLabel(v))}</strong> (<code>${esc(v.path || '')}</code> : <strong>${esc(freeStr)}</strong>)`;
  }).join(' &bull; ');

  const titleTxt = typeof t === 'function' ? t('disk_alert_banner_title', { thresh: threshTxt }) : `⚠️ Alerte espace disque faible (seuil : ${threshTxt} ${unitGb}) :`;
  const btnTxt = typeof t === 'function' ? t('disk_alert_manage_btn') : 'Configurer dans Système';

  banner.style.display = 'flex';
  banner.innerHTML = `
    <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;line-height:1.45;">
      <span style="font-weight:700;color:#f85149;">${esc(titleTxt)}</span>
      <span>${itemsTxt}</span>
    </div>
    <button type="button" class="btn-sec" onclick="openSystemDiskSettings()" style="padding:5px 10px;font-size:12px;">
      <span>💾</span> <span>${esc(btnTxt)}</span>
    </button>
  `;
}
window.updateDiskAlertBanner = updateDiskAlertBanner;

function openSystemDiskSettings() {
  if (typeof showTab === 'function') showTab('settings');
  showSettingsPage('system');
}
window.openSystemDiskSettings = openSystemDiskSettings;

function renderSystemDiskSpace(diskData, useInputThreshold = true) {
  const container = document.getElementById('sys-disk-volumes');
  const alertBox = document.getElementById('sys-disk-alert-box');
  if (!container) return;

  if (!diskData || !Array.isArray(diskData.volumes) || diskData.volumes.length === 0) {
    container.style.minHeight = '';
    try { localStorage.removeItem('omnisym_disk_vols_cache'); } catch (e) {}
    container.innerHTML = `<div style="color:var(--text-muted);font-size:12px;">${esc(currentLang === 'en' ? 'No writable storage volume detected.' : 'Aucun volume de stockage détecté.')}</div>`;
    if (alertBox) alertBox.style.display = 'none';
    return;
  }

  const thresh = useInputThreshold
    ? getEffectiveDiskThresholdGb(diskData.threshold_gb ?? 20)
    : Number(diskData.threshold_gb ?? 20);
  const unitGb = currentLang === 'en' ? 'GB' : 'Go';
  const lowVols = [];

  container.innerHTML = diskData.volumes.map(v => {
    const freeGb = Number(v.free_gb || 0);
    const isLow = thresh > 0 && freeGb < thresh;
    const isWarn = thresh > 0 && !isLow && freeGb < (thresh * 1.25);
    if (isLow) lowVols.push(v);

    const statusCls = isLow ? 'low' : (isWarn ? 'warn' : '');
    const freeStr = typeof formatSize === 'function' ? formatSize(v.free_bytes || 0) : `${v.free_gb} ${unitGb}`;
    const usedStr = typeof formatSize === 'function' ? formatSize(v.used_bytes || 0) : `${v.used_gb} ${unitGb}`;
    const totalStr = typeof formatSize === 'function' ? formatSize(v.total_bytes || 0) : `${v.total_gb} ${unitGb}`;
    const freeBadgeTxt = typeof t === 'function' ? t('disk_free_label', { size: freeStr }) : `${freeStr} libre`;
    const usedTotTxt = typeof t === 'function' ? t('disk_used_total_label', { used: usedStr, total: totalStr }) : `Utilisé : ${usedStr} / ${totalStr}`;
    const allPaths = Array.isArray(v.paths) && v.paths.length > 0 ? v.paths : [v.path || ''];
    const pathsStr = allPaths.length > 2 ? `${allPaths.slice(0, 2).join(' • ')} (+${allPaths.length - 2})` : allPaths.join(' • ');
    const pathsTitle = allPaths.join('\n');
    const pct = Math.max(0, Math.min(100, Number(v.used_pct || 0)));

    return `
      <div class="disk-vol-card ${statusCls}">
        <div class="disk-vol-top">
          <div>
            <div class="disk-vol-title">${esc(getDiskRoleLabel(v))}</div>
            <div class="disk-vol-paths" title="${esc(pathsTitle)}">${esc(pathsStr)}</div>
          </div>
          <span class="disk-vol-badge ${statusCls}">${isLow ? '⚠️ ' : ''}${esc(freeBadgeTxt)}</span>
        </div>
        <div class="disk-vol-bar">
          <div class="disk-vol-bar-fill ${statusCls}" style="width:${pct}%"></div>
        </div>
        <div class="disk-vol-meta">
          <span>${esc(usedTotTxt)}</span>
          <strong>${pct.toFixed(1)}%</strong>
        </div>
      </div>
    `;
  }).join('');
  container.style.minHeight = '';
  try {
    let prevH = 0;
    const rawPrev = localStorage.getItem('omnisym_disk_vols_cache');
    if (rawPrev) {
      const parsedPrev = JSON.parse(rawPrev);
      if (parsedPrev && Number(parsedPrev.h) > 0) prevH = Number(parsedPrev.h);
    }
    const curH = container.offsetHeight || 0;
    localStorage.setItem('omnisym_disk_vols_cache', JSON.stringify({
      lang: currentLang,
      html: container.innerHTML,
      h: curH > 0 ? curH : prevH,
    }));
    localStorage.setItem('omnisym_disk_status_cache', JSON.stringify(diskData));
  } catch (e) {}

  if (alertBox) {
    if (lowVols.length > 0) {
      const threshTxt = Number.isInteger(thresh) ? String(thresh) : thresh.toFixed(1);
      const titleTxt = typeof t === 'function' ? t('disk_alert_banner_title', { thresh: threshTxt }) : `⚠️ Alerte espace disque faible (seuil : ${threshTxt} ${unitGb}) :`;
      const details = lowVols.map(v => {
        const freeStr = typeof formatSize === 'function' ? formatSize(v.free_bytes || 0) : `${v.free_gb} ${unitGb}`;
        return `<strong>${esc(getDiskRoleLabel(v))}</strong> (${esc(freeStr)} &lt; ${esc(threshTxt)} ${unitGb})`;
      }).join(' • ');
      alertBox.style.display = 'block';
      alertBox.innerHTML = `<strong>${esc(titleTxt)}</strong> ${details}`;
    } else {
      alertBox.style.display = 'none';
      alertBox.innerHTML = '';
    }
  }
}
window.renderSystemDiskSpace = renderSystemDiskSpace;

function onDiskThresholdInput() {
  if (window.OMNISYM_DISK_STATUS) {
    renderSystemDiskSpace(window.OMNISYM_DISK_STATUS, true);
  }
}
window.onDiskThresholdInput = onDiskThresholdInput;

async function fetchSystemDiskSpace(forceRefresh = false) {
  const btn = document.getElementById('btn-refresh-disk');
  if (btn && forceRefresh) btn.disabled = true;
  try {
    const res = await fetch('/api/system/disk', { cache: 'no-store' });
    if (res.ok) {
      const data = await res.json();
      window.OMNISYM_DISK_STATUS = data;
      updateDiskAlertBanner(data);
      renderSystemDiskSpace(data, true);
    }
  } catch (e) {
    console.warn('[OmniSym] Disk check error:', e);
  } finally {
    if (btn && forceRefresh) btn.disabled = false;
  }
}
window.fetchSystemDiskSpace = fetchSystemDiskSpace;

