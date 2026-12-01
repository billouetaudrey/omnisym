// Module de vérification et d'installation des mises à jour OmniSym
let latestUpdateInfo = null;
let updateModalOpen = false;
let updateInProgress = false;

function formatChangelogMarkdown(mdText) {
  if (!mdText) return '';
  const safe = typeof esc === 'function'
    ? esc(mdText)
    : String(mdText).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

  const lines = safe.split(/\r?\n/);
  let htmlOut = '';
  let inList = false;

  const formatInline = (txt) => txt
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>');

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) {
      if (inList) {
        htmlOut += '</ul>';
        inList = false;
      }
      continue;
    }
    if (line.startsWith('### ')) {
      if (inList) {
        htmlOut += '</ul>';
        inList = false;
      }
      htmlOut += `<h4>${formatInline(line.slice(4))}</h4>`;
    } else if (line.startsWith('- ') || line.startsWith('* ')) {
      if (!inList) {
        htmlOut += '<ul>';
        inList = true;
      }
      htmlOut += `<li>${formatInline(line.slice(2))}</li>`;
    } else {
      if (inList) {
        htmlOut += '</ul>';
        inList = false;
      }
      htmlOut += `<p style="margin:4px 0;">${formatInline(line)}</p>`;
    }
  }
  if (inList) htmlOut += '</ul>';
  return htmlOut;
}

function getEnvModeLabel(env) {
  if (!env) return '';
  const mode = env.install_mode || '';
  if (mode === 'docker_rw') return t('upd_env_docker_rw');
  if (mode === 'docker_ro') return t('upd_env_docker_ro');
  if (mode === 'bare_metal_git') return t('upd_env_bare_git');
  if (mode === 'bare_metal_zip') return t('upd_env_bare_zip');
  return t('upd_env_readonly');
}

function refreshUpdateIndicators() {
  const info = latestUpdateInfo;
  if (!info) return;

  const hdrBadge = document.getElementById('header-update-badge');
  const hdrVer = document.getElementById('header-update-ver');
  const aboutStatus = document.getElementById('about-update-status');
  const aboutBtn = document.getElementById('btn-open-update-from-about');

  if (info.disabled) {
    if (hdrBadge) hdrBadge.style.display = 'none';
    if (aboutBtn) aboutBtn.style.display = 'none';
    if (aboutStatus) {
      aboutStatus.style.color = 'var(--text-muted)';
      aboutStatus.textContent = `⏸️ ${t('upd_auto_disabled')}`;
    }
    return;
  }

  if (info.update_available) {
    if (hdrBadge) hdrBadge.style.display = 'inline-flex';
    if (hdrVer) hdrVer.textContent = `v${info.latest_version}`;
    if (aboutStatus) {
      aboutStatus.style.color = '#3fb950';
      aboutStatus.textContent = `🚀 ${t('upd_avail_short', { ver: info.latest_version })}`;
    }
    if (aboutBtn) aboutBtn.style.display = 'inline-flex';
  } else {
    if (hdrBadge) hdrBadge.style.display = 'none';
    if (aboutBtn) aboutBtn.style.display = 'none';
    if (aboutStatus) {
      if (info.ok) {
        aboutStatus.style.color = '#3fb950';
        aboutStatus.textContent = `✅ ${t('upd_up_to_date')}`;
      } else {
        aboutStatus.style.color = 'var(--text-muted)';
        aboutStatus.textContent = `⚠️ ${t('upd_check_failed')}`;
      }
    }
  }
}

async function checkAppUpdates(force = false, isManual = false) {
  const btn = document.getElementById('btn-check-updates');
  if (btn && isManual) {
    btn.disabled = true;
    btn.dataset.origHtml = btn.innerHTML;
    btn.innerHTML = `<span>⏳</span> <span>${esc(t('upd_checking'))}</span>`;
  }

  try {
    const lang = typeof currentLang !== 'undefined' ? currentLang : 'fr';
    const res = await fetch(`/api/version/check?force=${force ? 'true' : 'false'}&lang=${encodeURIComponent(lang)}`);
    const data = await res.json();
    latestUpdateInfo = data;
    refreshUpdateIndicators();

    if (data.update_available) {
      const dismissedVer = localStorage.getItem('omnisym_dismissed_update_ver');
      const sessionPrompted = sessionStorage.getItem('omnisym_update_prompted');
      const onboardingEl = document.getElementById('onboarding-modal');
      const onboardingOpen = onboardingEl && onboardingEl.style.display === 'flex';

      if (isManual) {
        openUpdateModal();
      } else if (!onboardingOpen && dismissedVer !== data.latest_version && sessionPrompted !== data.latest_version) {
        sessionStorage.setItem('omnisym_update_prompted', data.latest_version);
        openUpdateModal();
      }
    } else if (isManual && !data.ok) {
      const aboutStatus = document.getElementById('about-update-status');
      if (aboutStatus) {
        aboutStatus.style.color = '#f85149';
        aboutStatus.textContent = `⚠️ ${t('upd_check_failed')}`;
      }
    }
  } catch (e) {
    console.warn('Update check failed:', e);
  } finally {
    if (btn && btn.dataset.origHtml) {
      btn.disabled = false;
      btn.innerHTML = btn.dataset.origHtml;
      delete btn.dataset.origHtml;
    }
  }
}

function openUpdateModal() {
  const modal = document.getElementById('update-modal');
  if (!modal) return;
  const info = latestUpdateInfo || {
    ok: true,
    current_version: '',
    latest_version: '',
    update_available: false,
    changelog: '',
    env: {},
  };

  const titleEl = document.getElementById('update-modal-title');
  const iconEl = document.getElementById('update-modal-icon');
  const curEl = document.getElementById('upd-current-ver');
  const latEl = document.getElementById('upd-latest-ver');
  const linkEl = document.getElementById('upd-changelog-link');
  const envEl = document.getElementById('upd-env-badge');
  const clWrap = document.getElementById('upd-changelog-wrap');
  const clBox = document.getElementById('upd-changelog-box');
  const roBox = document.getElementById('upd-docker-ro-box');
  const progBox = document.getElementById('upd-progress-box');
  const installBtn = document.getElementById('btn-install-update');
  const dismissBtn = document.getElementById('btn-dismiss-update');

  if (curEl && info.current_version) curEl.textContent = `v${info.current_version}`;
  if (latEl && info.latest_version) latEl.textContent = `v${info.latest_version}`;
  if (linkEl && (info.changelog_url || info.github_url)) {
    linkEl.href = info.changelog_url || info.github_url;
  }
  if (envEl) {
    const lbl = getEnvModeLabel(info.env);
    envEl.textContent = lbl ? `${t('upd_env_prefix')} ${lbl}` : '';
  }

  if (info.update_available) {
    if (iconEl) iconEl.textContent = '🚀';
    if (titleEl) titleEl.textContent = t('upd_modal_title');
    if (clWrap && clBox) {
      if (info.changelog) {
        clBox.innerHTML = formatChangelogMarkdown(info.changelog);
        clWrap.style.display = 'block';
      } else {
        clWrap.style.display = 'none';
      }
    }
    const canSelf = Boolean(info.env && info.env.can_self_update);
    if (installBtn) installBtn.style.display = canSelf ? 'inline-flex' : 'none';
    if (roBox) roBox.style.display = canSelf ? 'none' : 'block';
    if (dismissBtn) dismissBtn.style.display = 'inline-block';
  } else {
    if (iconEl) iconEl.textContent = '✅';
    if (titleEl) titleEl.textContent = t('upd_up_to_date');
    if (clWrap) clWrap.style.display = 'none';
    if (installBtn) installBtn.style.display = 'none';
    if (roBox) roBox.style.display = 'none';
    if (dismissBtn) dismissBtn.style.display = 'none';
  }

  if (!updateInProgress && progBox) {
    progBox.style.display = 'none';
    progBox.className = 'update-progress-box';
    progBox.textContent = '';
  }

  updateModalOpen = true;
  modal.style.display = 'flex';
}

function closeUpdateModal() {
  if (updateInProgress) return;
  const modal = document.getElementById('update-modal');
  if (modal) modal.style.display = 'none';
  updateModalOpen = false;
}

function dismissUpdateVersion() {
  if (latestUpdateInfo && latestUpdateInfo.latest_version) {
    try {
      localStorage.setItem('omnisym_dismissed_update_ver', latestUpdateInfo.latest_version);
    } catch (e) {}
  }
  closeUpdateModal();
}

function copyUpdateCommand() {
  const cmdEl = document.getElementById('upd-docker-cmd');
  const btn = document.getElementById('btn-copy-upd-cmd');
  if (!cmdEl) return;
  const text = cmdEl.textContent || 'git pull && docker compose restart';
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(() => {
      if (btn) {
        const orig = btn.textContent;
        btn.textContent = t('btn_copied');
        setTimeout(() => { btn.textContent = orig; }, 1800);
      }
    }).catch(() => {});
  }
}

async function waitForServerRestart(targetVersion) {
  const progBox = document.getElementById('upd-progress-box');
  const startedAt = Date.now();
  const maxWaitMs = 90000;

  while (Date.now() - startedAt < maxWaitMs) {
    await new Promise(r => setTimeout(r, 1500));
    try {
      const res = await fetch(`/api/version/check?force=false&_ts=${Date.now()}`, { cache: 'no-store' });
      if (res.ok) {
        const d = await res.json();
        if (!targetVersion || d.current_version === targetVersion || Date.now() - startedAt > 4000) {
          if (progBox) {
            progBox.className = 'update-progress-box ok';
            progBox.textContent = `✅ ${t('upd_done_reloading', { ver: d.current_version || targetVersion })}`;
          }
          setTimeout(() => {
            window.location.reload();
          }, 800);
          return;
        }
      }
    } catch (e) {
      // Serveur en cours de redémarrage, on continue le polling
    }
  }

  updateInProgress = false;
  if (progBox) {
    progBox.className = 'update-progress-box err';
    progBox.textContent = `⚠️ ${t('upd_restart_timeout')}`;
  }
}

async function startSelfUpdate() {
  if (updateInProgress) return;
  const installBtn = document.getElementById('btn-install-update');
  const laterBtn = document.getElementById('btn-later-update');
  const dismissBtn = document.getElementById('btn-dismiss-update');
  const progBox = document.getElementById('upd-progress-box');

  updateInProgress = true;
  if (installBtn) installBtn.disabled = true;
  if (laterBtn) laterBtn.disabled = true;
  if (dismissBtn) dismissBtn.disabled = true;

  if (progBox) {
    progBox.style.display = 'block';
    progBox.className = 'update-progress-box';
    progBox.textContent = `⏳ ${t('upd_installing')}`;
  }

  try {
    const res = await fetch('/api/version/update', { method: 'POST' });
    const data = await res.json();

    if (!res.ok || !data.ok) {
      updateInProgress = false;
      if (installBtn) installBtn.disabled = false;
      if (laterBtn) laterBtn.disabled = false;
      if (dismissBtn) dismissBtn.disabled = false;
      if (progBox) {
        progBox.className = 'update-progress-box err';
        progBox.textContent = `❌ ${data.error || t('upd_install_failed')}`;
      }
      return;
    }

    if (data.already_up_to_date) {
      updateInProgress = false;
      if (laterBtn) laterBtn.disabled = false;
      if (progBox) {
        progBox.className = 'update-progress-box ok';
        progBox.textContent = `✅ ${t('upd_up_to_date')}`;
      }
      return;
    }

    try {
      localStorage.removeItem('omnisym_dismissed_update_ver');
      sessionStorage.removeItem('omnisym_update_prompted');
    } catch (e) {}

    if (progBox) {
      progBox.className = 'update-progress-box';
      progBox.textContent = `🔄 ${t('upd_restarting', { ver: data.updated_to || '' })}`;
    }

    await waitForServerRestart(data.updated_to || '');
  } catch (e) {
    updateInProgress = false;
    if (installBtn) installBtn.disabled = false;
    if (laterBtn) laterBtn.disabled = false;
    if (dismissBtn) dismissBtn.disabled = false;
    if (progBox) {
      progBox.className = 'update-progress-box err';
      progBox.textContent = `❌ ${e.message || e}`;
    }
  }
}

window.checkAppUpdates = checkAppUpdates;
window.openUpdateModal = openUpdateModal;
window.closeUpdateModal = closeUpdateModal;
window.dismissUpdateVersion = dismissUpdateVersion;
window.copyUpdateCommand = copyUpdateCommand;
window.startSelfUpdate = startSelfUpdate;
