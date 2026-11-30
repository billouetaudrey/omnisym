// Initialisation au chargement du DOM
document.addEventListener('DOMContentLoaded', () => {
  const serverLang = document.documentElement.lang || localStorage.getItem('pyrdt_lang') || 'fr';
  setLanguage(serverLang);

  const serverTheme = document.documentElement.getAttribute('data-theme') || localStorage.getItem('pyrdt_theme') || 'dark';
  applyTheme(serverTheme);

  const serverMenuLayout = document.documentElement.getAttribute('data-menu-layout') || localStorage.getItem('omnisym_menu_layout') || 'top';
  if (typeof applyMenuLayout === 'function') {
    applyMenuLayout(serverMenuLayout);
  }

  const urlParams = new URLSearchParams(window.location.search);
  const activeSubPage = sessionStorage.getItem('pyrdt_settings_page') || 'alldebrid';
  showSettingsPage(activeSubPage);

  const defMode = (window.OMNISYM_DEFAULT_SUBFOLDER_MODE || 'none').toLowerCase();
  const defCustom = window.OMNISYM_DEFAULT_SUBFOLDER_CUSTOM || '';
  const ddlPageModeEl = document.getElementById('ddl-page-subfolder-mode');
  if (ddlPageModeEl) ddlPageModeEl.value = defMode;
  const ddlPageCustomEl = document.getElementById('ddl-page-subfolder-custom');
  if (ddlPageCustomEl) ddlPageCustomEl.value = defCustom;
  if (typeof onDdlPageSubfolderChange === 'function') onDdlPageSubfolderChange();

  if (urlParams.has('saved')) {
    showTab('settings');
    try {
      window.history.replaceState({}, document.title, window.location.pathname);
    } catch (e) {}

    const alertEl = document.querySelector('.alert');
    if (alertEl) {
      setTimeout(() => {
        alertEl.style.transition = 'opacity 0.6s ease';
        alertEl.style.opacity = '0';
        setTimeout(() => {
          alertEl.style.display = 'none';
        }, 600);
      }, 4000);
    }
  }

  // Notification d'élément reçu via le partage Android PWA
  if (urlParams.has('shared')) {
    const itemName = urlParams.get('name') || '';
    const alertMsg = itemName ? `⚡ Nouveau téléchargement reçu via Android : ${decodeURIComponent(itemName)}` : '⚡ Téléchargement partagé reçu avec succès !';
    const banner = document.createElement('div');
    banner.style.cssText = 'position:fixed;top:20px;right:20px;z-index:99999;padding:12px 20px;background:#238636;color:#ffffff;border:1px solid #2ea043;border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,0.6);font-weight:600;font-size:13px;display:flex;align-items:center;gap:8px;';
    banner.innerHTML = `<span>⚡</span> <span>${alertMsg}</span>`;
    document.body.appendChild(banner);
    setTimeout(() => {
      banner.style.transition = 'opacity 0.6s ease';
      banner.style.opacity = '0';
      setTimeout(() => banner.remove(), 600);
    }, 4500);
    try {
      window.history.replaceState({}, document.title, window.location.pathname);
    } catch (e) {}
  }

  // Ajout automatique si lien magnet ouvert directement via PWA Protocol Handler
  if (urlParams.has('magnet')) {
    const rawMag = urlParams.get('magnet');
    if (rawMag && rawMag.startsWith('magnet:')) {
      const formData = new FormData();
      formData.append('magnet', rawMag);
      formData.append('category', 'torrent-direct');
      formData.append('transfer_mode', 'download');
      fetch('/api/torrents/upload', { method: 'POST', body: formData })
        .then(r => r.json())
        .then(() => {
          refreshQueue();
          try { window.history.replaceState({}, document.title, window.location.pathname); } catch (e) {}
        })
        .catch(err => console.error('Erreur auto-ajout magnet:', err));
    }
  }

  const autoOb = (document.body.dataset.onboardingAuto === 'true' && !localStorage.getItem('pyrdt_onboarding_completed')) || urlParams.has('onboarding');
  if (autoOb && !urlParams.has('saved')) {
    openOnboarding(false);
    if (urlParams.has('onboarding')) {
      try {
        window.history.replaceState({}, document.title, window.location.pathname);
      } catch (e) {}
    }
  }

  const dropzone = document.getElementById('torrent-dropzone');
  if (dropzone) {
    ['dragenter', 'dragover'].forEach(eventName => {
      dropzone.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropzone.classList.add('dragover');
      });
    });
    ['dragleave', 'drop'].forEach(eventName => {
      dropzone.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropzone.classList.remove('dragover');
      });
    });
    dropzone.addEventListener('drop', (e) => {
      const dt = e.dataTransfer;
      if (dt && dt.files && dt.files.length > 0) {
        selectedTorrentFiles = Array.from(dt.files).filter(f => f.name.endsWith('.torrent') || f.size > 0);
        updateDropzoneFileList();
      }
    });
  }

  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (typeof closeMobileMenu === 'function') closeMobileMenu();
      if (modalOpen) {
        closeUploadModal();
        closeDeleteModal();
      }
    }
  });

  const finderQueryInput = document.getElementById('finder_query');
  if (finderQueryInput) {
    finderQueryInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        runFinderSearch();
      }
    });
  }

  initMobileMenuSwipe();

  setInterval(refreshQueue, 2000);
  setInterval(() => {
    if (currentTab === 'scanner') {
      checkScannerStatusOnLoad();
    }
  }, 4000);
});

// Enregistrement du Service Worker PWA
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js')
      .then((reg) => {
        console.log('[OmniSym PWA] Service Worker actif (scope:', reg.scope, ')');
      })
      .catch((err) => {
        console.warn('[OmniSym PWA] Échec enregistrement Service Worker:', err);
      });
  });
}

/**
 * Gestion du geste tactile swipe-to-close sur le menu mobile
 * En mode 'top' : glissement vers le haut pour fermer
 * En mode 'side' : glissement vers la gauche pour fermer
 */
function initMobileMenuSwipe() {
  const controls = document.getElementById('header-controls');
  if (!controls) return;

  let startX = 0;
  let startY = 0;
  let currentDeltaX = 0;
  let currentDeltaY = 0;
  let isSwiping = false;

  controls.addEventListener('touchstart', (e) => {
    if (!controls.classList.contains('mobile-open') || e.touches.length !== 1) return;
    const touch = e.touches[0];
    startX = touch.clientX;
    startY = touch.clientY;
    currentDeltaX = 0;
    currentDeltaY = 0;
    isSwiping = false;
  }, { passive: true });

  controls.addEventListener('touchmove', (e) => {
    if (!controls.classList.contains('mobile-open') || e.touches.length !== 1) return;
    const touch = e.touches[0];
    const deltaX = touch.clientX - startX;
    const deltaY = touch.clientY - startY;
    const layout = document.documentElement.getAttribute('data-menu-layout') || 'top';

    if (layout === 'side') {
      // Glissement vers la gauche pour fermer le tiroir latéral
      if (deltaX < 0) {
        if (Math.abs(deltaX) > Math.abs(deltaY) || isSwiping) {
          isSwiping = true;
          currentDeltaX = deltaX;
          controls.style.transition = 'none';
          controls.style.transform = `translateX(${deltaX}px)`;
          if (e.cancelable) e.preventDefault();
        }
      }
    } else {
      // Glissement vers le haut pour fermer le menu déroulant haut
      if (deltaY < 0 && controls.scrollTop <= 0) {
        if (Math.abs(deltaY) > Math.abs(deltaX) || isSwiping) {
          isSwiping = true;
          currentDeltaY = deltaY;
          controls.style.transition = 'none';
          controls.style.transform = `translateY(${deltaY}px)`;
          if (e.cancelable) e.preventDefault();
        }
      }
    }
  }, { passive: false });

  controls.addEventListener('touchend', () => {
    if (!isSwiping) return;
    isSwiping = false;
    const layout = document.documentElement.getAttribute('data-menu-layout') || 'top';

    if (layout === 'side') {
      if (currentDeltaX < -50) {
        if (typeof closeMobileMenu === 'function') {
          closeMobileMenu();
        }
      } else {
        controls.style.transition = 'transform 0.2s cubic-bezier(0.16, 1, 0.3, 1)';
        controls.style.transform = 'translateX(0)';
        setTimeout(() => {
          controls.style.transition = '';
          controls.style.transform = '';
        }, 200);
      }
    } else {
      if (currentDeltaY < -50) {
        if (typeof closeMobileMenu === 'function') {
          closeMobileMenu();
        }
      } else {
        controls.style.transition = 'transform 0.2s cubic-bezier(0.16, 1, 0.3, 1)';
        controls.style.transform = 'translateY(0)';
        setTimeout(() => {
          controls.style.transition = '';
          controls.style.transform = '';
        }, 200);
      }
    }
  });

  controls.addEventListener('touchcancel', () => {
    if (isSwiping) {
      isSwiping = false;
      controls.style.transition = '';
      controls.style.transform = '';
    }
  });
}


