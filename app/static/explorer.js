(() => {
  const FAV_STORAGE_KEY = "omnisym_favorite_dirs";
  let state = { current: "", parent: null, dl_base: "", sym_base: "", roots: [], input: null, isSubpath: false, baseDir: "" };
  let favorites = loadLocalFavorites();
  let serverSynced = false;

  function tr(key, fallback) {
    if (typeof window.t === "function") {
      const res = window.t(key);
      if (res && res !== key) return res;
    }
    return fallback;
  }

  function normalizePath(p) {
    if (typeof p !== "string") return "";
    let s = p.trim();
    if (!s.startsWith("/")) return "";
    if (s.length > 1) s = s.replace(/\/+$/, "") || "/";
    return s;
  }

  function dedupePaths(list) {
    if (!Array.isArray(list)) return [];
    const out = [];
    const seen = new Set();
    for (const item of list) {
      const norm = normalizePath(item);
      if (norm && !seen.has(norm)) {
        seen.add(norm);
        out.push(norm);
      }
      if (out.length >= 50) break;
    }
    return out;
  }

  function loadLocalFavorites() {
    try {
      const raw = localStorage.getItem(FAV_STORAGE_KEY);
      if (!raw) return [];
      return dedupePaths(JSON.parse(raw));
    } catch {
      return [];
    }
  }

  function saveLocalFavorites(list) {
    favorites = dedupePaths(list);
    try {
      localStorage.setItem(FAV_STORAGE_KEY, JSON.stringify(favorites));
    } catch {
      // Ignore storage quota / private mode errors
    }
  }

  async function pushFavoritesToServer(list) {
    try {
      await fetch("/api/fs/favorites", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ favorites: list }),
      });
    } catch {
      // Non-blocking: localStorage remains the fast local source of truth
    }
  }

  async function syncFavoritesWithServer() {
    if (serverSynced) return;
    serverSynced = true;
    try {
      const res = await fetch("/api/fs/favorites");
      if (!res.ok) return;
      const data = await res.json();
      const serverFavs = dedupePaths(data && data.favorites);
      if (favorites.length === 0 && serverFavs.length > 0) {
        saveLocalFavorites(serverFavs);
        renderRootsAndFavorites();
        updateFavoriteButton();
      } else if (favorites.length > 0 && serverFavs.length === 0) {
        pushFavoritesToServer(favorites);
      }
    } catch {
      // Ignore network errors
    }
  }

  function getShortFavLabel(path, allFavs) {
    if (path === "/") return "/";
    const parts = path.split("/").filter(Boolean);
    const last = parts[parts.length - 1] || path;
    const hasDup = allFavs.some(other => {
      if (other === path) return false;
      const oParts = other.split("/").filter(Boolean);
      return (oParts[oParts.length - 1] || other) === last;
    });
    if (hasDup && parts.length >= 2) {
      return parts[parts.length - 2] + "/" + last;
    }
    return last;
  }

  function isFavorite(path) {
    const norm = normalizePath(path);
    return !!norm && favorites.includes(norm);
  }

  function toggleFavorite(path) {
    const norm = normalizePath(path);
    if (!norm) return;
    const next = isFavorite(norm)
      ? favorites.filter(p => p !== norm)
      : [...favorites, norm];
    saveLocalFavorites(next);
    renderRootsAndFavorites();
    updateFavoriteButton();
    pushFavoritesToServer(favorites);
  }

  function removeFavorite(path) {
    const norm = normalizePath(path);
    if (!norm || !isFavorite(norm)) return;
    saveLocalFavorites(favorites.filter(p => p !== norm));
    renderRootsAndFavorites();
    updateFavoriteButton();
    pushFavoritesToServer(favorites);
  }

  function updateFavoriteButton() {
    const btn = document.getElementById("dex-fav");
    if (!btn) return;
    const active = isFavorite(state.current);
    const label = tr("explorer_fav_label", "Favori");
    btn.textContent = (active ? "★ " : "☆ ") + label;
    btn.title = active
      ? tr("explorer_fav_remove_title", "Retirer ce dossier des favoris")
      : tr("explorer_fav_add_title", "Ajouter ce dossier aux favoris");
    btn.style.borderColor = active ? "#f59e0b" : "#374151";
    btn.style.background = active ? "rgba(245, 158, 11, 0.16)" : "#1f2937";
    btn.style.color = active ? "#fbbf24" : "#d1d5db";
    btn.disabled = !state.current;
  }

  function renderRootsAndFavorites() {
    const rootsEl = document.getElementById("dex-roots");
    if (!rootsEl) return;
    rootsEl.innerHTML = "";

    (state.roots || []).forEach(r => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = r.label;
      b.title = r.path;
      b.style.cssText = "padding:4px 9px;border-radius:6px;border:1px solid #374151;background:#1f2937;color:#93c5fd;font-size:12px;cursor:pointer;";
      b.onclick = () => loadDir(r.path);
      rootsEl.appendChild(b);
    });

    favorites.forEach(favPath => {
      const isCurrent = normalizePath(state.current) === favPath;
      const chip = document.createElement("div");
      chip.style.cssText = `display:inline-flex;align-items:center;gap:4px;border-radius:6px;border:1px solid ${isCurrent ? "#f59e0b" : "#4b5563"};background:${isCurrent ? "rgba(245, 158, 11, 0.18)" : "#1f242d"};padding:2px 6px 2px 8px;max-width:220px;`;
      chip.oncontextmenu = (e) => {
        e.preventDefault();
        removeFavorite(favPath);
      };

      const navBtn = document.createElement("button");
      navBtn.type = "button";
      navBtn.textContent = "★ " + getShortFavLabel(favPath, favorites);
      navBtn.title = favPath;
      navBtn.style.cssText = `background:none;border:none;padding:2px 0;color:${isCurrent ? "#fde68a" : "#fbbf24"};font-size:12px;cursor:pointer;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;`;
      navBtn.onclick = () => loadDir(favPath);

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.textContent = "×";
      delBtn.title = tr("explorer_fav_delete_title", "Supprimer ce favori (ou clic droit)");
      delBtn.setAttribute("aria-label", delBtn.title);
      delBtn.style.cssText = "background:none;border:none;padding:0 3px;color:#9ca3af;font-size:14px;line-height:1;cursor:pointer;";
      delBtn.onmouseenter = () => { delBtn.style.color = "#f87171"; };
      delBtn.onmouseleave = () => { delBtn.style.color = "#9ca3af"; };
      delBtn.onclick = (e) => {
        e.stopPropagation();
        removeFavorite(favPath);
      };

      chip.appendChild(navBtn);
      chip.appendChild(delBtn);
      rootsEl.appendChild(chip);
    });
  }

  function applyModalTranslations() {
    const titleEl = document.getElementById("dex-title");
    if (titleEl) titleEl.textContent = tr("explorer_title", "📁 Explorateur de dossiers");
    const upEl = document.getElementById("dex-up");
    if (upEl) upEl.textContent = tr("explorer_parent", "⬆️ Parent");
    const mkdirEl = document.getElementById("dex-mkdir");
    if (mkdirEl) {
      mkdirEl.textContent = tr("explorer_new_folder", "+ Dossier");
      mkdirEl.title = tr("explorer_new_folder_title", "Nouveau dossier");
    }
    const cancelEl = document.getElementById("dex-cancel");
    if (cancelEl) cancelEl.textContent = tr("explorer_cancel", "Annuler");
    const selectEl = document.getElementById("dex-select");
    if (selectEl) selectEl.textContent = tr("explorer_select", "✅ Sélectionner ce dossier");
    updateFavoriteButton();
  }

  function ensureModal() {
    if (document.getElementById("dir-explorer-modal")) {
      applyModalTranslations();
      return;
    }
    const div = document.createElement("div");
    div.id = "dir-explorer-modal";
    div.style.cssText = "display:none;position:fixed;inset:0;z-index:99999;background:rgba(0,0,0,.78);align-items:center;justify-content:center;padding:12px;";
    div.innerHTML = `
      <div style="background:#181b20;color:#f3f4f6;border:1px solid #2e3440;border-radius:14px;width:100%;max-width:560px;max-height:86vh;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,.6);">
        <div style="padding:12px 14px;border-bottom:1px solid #2b303b;display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <strong id="dex-title" style="font-size:15px;">📁 Explorateur de dossiers</strong>
          <button type="button" id="dex-close" style="background:none;border:none;color:#9ca3af;font-size:20px;cursor:pointer;padding:2px 6px;">✕</button>
        </div>
        <div id="dex-roots" style="padding:8px 14px;display:flex;flex-wrap:wrap;gap:6px;align-items:center;border-bottom:1px solid #2b303b;background:#13161a;"></div>
        <div style="padding:8px 14px;background:#111317;border-bottom:1px solid #2b303b;display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
          <button type="button" id="dex-up" style="padding:6px 10px;border-radius:8px;border:1px solid #374151;background:#1f2937;color:#e5e7eb;cursor:pointer;font-size:13px;">⬆️ Parent</button>
          <code id="dex-path" style="font-size:12px;color:#93c5fd;word-break:break-all;flex:1;min-width:120px;"></code>
          <button type="button" id="dex-fav" style="padding:6px 10px;border-radius:8px;border:1px solid #374151;background:#1f2937;color:#d1d5db;cursor:pointer;font-size:13px;white-space:nowrap;">☆ Favori</button>
          <button type="button" id="dex-mkdir" title="Nouveau dossier" style="padding:6px 10px;border-radius:8px;border:1px solid #374151;background:#1f2937;color:#34d399;cursor:pointer;font-size:13px;white-space:nowrap;">+ Dossier</button>
        </div>
        <div id="dex-list" style="flex:1;overflow-y:auto;padding:8px 14px;display:flex;flex-direction:column;gap:6px;"></div>
        <div style="padding:12px 14px;border-top:1px solid #2b303b;display:flex;gap:8px;justify-content:flex-end;background:#13161a;">
          <button type="button" id="dex-cancel" style="padding:10px 14px;border-radius:8px;border:1px solid #374151;background:#1f2937;color:#d1d5db;cursor:pointer;">Annuler</button>
          <button type="button" id="dex-select" style="padding:10px 16px;border-radius:8px;border:none;background:#10b981;color:#052e16;font-weight:700;cursor:pointer;">✅ Sélectionner ce dossier</button>
        </div>
      </div>`;
    document.body.appendChild(div);
    div.onclick = (e) => { if (e.target === div) closeModal(); };
    document.getElementById("dex-close").onclick = closeModal;
    document.getElementById("dex-cancel").onclick = closeModal;
    document.getElementById("dex-up").onclick = () => { if (state.parent) loadDir(state.parent); };
    document.getElementById("dex-fav").onclick = () => { if (state.current) toggleFavorite(state.current); };
    document.getElementById("dex-mkdir").onclick = async () => {
      const name = prompt(tr("explorer_new_folder_prompt", "Nom du nouveau sous-dossier :"));
      if (!name || !name.trim()) return;
      const r = await fetch("/api/fs/mkdir", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ parent: state.current, name: name.trim() }) });
      const d = await r.json();
      if (d.ok) loadDir(d.path);
    };
    document.getElementById("dex-select").onclick = () => {
      if (!state.input) return;
      let val = state.current;
      if (state.isSubpath && state.baseDir) {
        if (val === state.baseDir) val = ".";
        else if (val.startsWith(state.baseDir + "/")) val = val.slice(state.baseDir.length + 1);
      }
      state.input.value = val;
      state.input.dispatchEvent(new Event("input", { bubbles: true }));
      state.input.dispatchEvent(new Event("change", { bubbles: true }));
      closeModal();
    };
    applyModalTranslations();
  }

  function closeModal() {
    const m = document.getElementById("dir-explorer-modal");
    if (m) m.style.display = "none";
  }

  async function loadDir(path) {
    const res = await fetch("/api/fs/browse?path=" + encodeURIComponent(path || ""));
    const data = await res.json();
    state.current = data.current;
    state.parent = data.parent;
    state.dl_base = data.dl_base;
    state.sym_base = data.sym_base;
    state.roots = data.roots || [];
    if (state.isSubpath) state.baseDir = state.mode === "symlink" ? data.sym_base : data.dl_base;

    document.getElementById("dex-path").textContent = data.current;
    document.getElementById("dex-up").disabled = !data.parent;

    renderRootsAndFavorites();
    updateFavoriteButton();

    const listEl = document.getElementById("dex-list");
    listEl.innerHTML = "";
    if (!data.dirs || !data.dirs.length) {
      const emptyMsg = tr("explorer_no_subdirs", "Aucun sous-dossier");
      listEl.innerHTML = `<div style="color:#6b7280;font-size:13px;padding:12px 0;text-align:center;">${emptyMsg}</div>`;
      return;
    }
    data.dirs.forEach(d => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = "📁 " + d.name;
      btn.style.cssText = "text-align:left;padding:10px 12px;border-radius:8px;border:1px solid #262b36;background:#1f242d;color:#f3f4f6;font-size:14px;cursor:pointer;";
      btn.onclick = () => loadDir(d.path);
      listEl.appendChild(btn);
    });
  }

  async function openForInput(inp) {
    favorites = loadLocalFavorites();
    ensureModal();
    const row = inp.closest("[data-service-row], .service-row, tr, .svc-item");
    const sel = row ? row.querySelector("select") : null;
    const isSub = !!(inp.classList.contains("svc-subpath") || (sel && [...sel.options].some(o => o.value === "symlink" || o.value === "download")));
    const mode = sel ? sel.value : "download";
    state = { current: "", parent: null, dl_base: "", sym_base: "", roots: [], input: inp, isSubpath: isSub, mode, baseDir: "" };
    document.getElementById("dir-explorer-modal").style.display = "flex";
    renderRootsAndFavorites();
    updateFavoriteButton();
    syncFavoritesWithServer();
    let start = inp.value.trim();
    if (isSub && start && !start.startsWith("/")) {
      const pre = await (await fetch("/api/fs/browse")).json();
      const base = mode === "symlink" ? pre.sym_base : pre.dl_base;
      start = start === "." ? base : base + "/" + start;
    } else if (isSub && !start) {
      const pre = await (await fetch("/api/fs/browse")).json();
      start = mode === "symlink" ? pre.sym_base : pre.dl_base;
    }
    loadDir(start);
  }

  function scanInputs() {
    document.querySelectorAll("input").forEach(inp => {
      if (inp.dataset.dirExp || inp.closest("#dir-explorer-modal")) return;
      const t = (inp.type || "text").toLowerCase();
      if (t !== "text" && t !== "") return;
      const meta = [inp.id, inp.name, inp.placeholder, inp.className].join(" ");
      if (/(url|link|magnet|query|search|token|api_?key|pass|secret|host|port|tracker|rss|regex|filter|ext)/i.test(meta)) return;
      if (!/(dir|path|folder|dest|subpath|dossier|chemin)/i.test(meta) && !inp.value.trim().startsWith("/")) return;
      inp.dataset.dirExp = "1";
      const wrap = document.createElement("div");
      wrap.style.cssText = "display:flex;gap:6px;align-items:center;width:100%;";
      inp.parentNode.insertBefore(wrap, inp);
      inp.style.flex = "1";
      inp.style.minWidth = "0";
      wrap.appendChild(inp);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = "📁";
      btn.title = tr("explorer_browse_title", "Parcourir les dossiers");
      btn.style.cssText = "flex:0 0 auto;padding:8px 11px;border-radius:8px;border:1px solid #374151;background:#1f2937;color:#e5e7eb;cursor:pointer;font-size:15px;line-height:1;";
      btn.onclick = () => openForInput(inp);
      wrap.appendChild(btn);
    });
  }

  window.addEventListener("DOMContentLoaded", () => {
    scanInputs();
    new MutationObserver(scanInputs).observe(document.body, { childList: true, subtree: true });
  });
})();
