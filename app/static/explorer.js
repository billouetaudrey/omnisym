(() => {
  let state = { current: "", parent: null, dl_base: "", sym_base: "", input: null, isSubpath: false, baseDir: "" };

  function ensureModal() {
    if (document.getElementById("dir-explorer-modal")) return;
    const div = document.createElement("div");
    div.id = "dir-explorer-modal";
    div.style.cssText = "display:none;position:fixed;inset:0;z-index:99999;background:rgba(0,0,0,.78);align-items:center;justify-content:center;padding:12px;";
    div.innerHTML = `
      <div style="background:#181b20;color:#f3f4f6;border:1px solid #2e3440;border-radius:14px;width:100%;max-width:540px;max-height:86vh;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,.6);">
        <div style="padding:12px 14px;border-bottom:1px solid #2b303b;display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <strong style="font-size:15px;">📁 Explorateur de dossiers</strong>
          <button type="button" id="dex-close" style="background:none;border:none;color:#9ca3af;font-size:20px;cursor:pointer;padding:2px 6px;">✕</button>
        </div>
        <div id="dex-roots" style="padding:8px 14px;display:flex;flex-wrap:wrap;gap:6px;border-bottom:1px solid #2b303b;background:#13161a;"></div>
        <div style="padding:8px 14px;background:#111317;border-bottom:1px solid #2b303b;display:flex;align-items:center;gap:8px;">
          <button type="button" id="dex-up" style="padding:6px 10px;border-radius:8px;border:1px solid #374151;background:#1f2937;color:#e5e7eb;cursor:pointer;font-size:13px;">⬆️ Parent</button>
          <code id="dex-path" style="font-size:12px;color:#93c5fd;word-break:break-all;flex:1;"></code>
          <button type="button" id="dex-mkdir" title="Nouveau dossier" style="padding:6px 10px;border-radius:8px;border:1px solid #374151;background:#1f2937;color:#34d399;cursor:pointer;font-size:13px;">+ Dossier</button>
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
    document.getElementById("dex-mkdir").onclick = async () => {
      const name = prompt("Nom du nouveau sous-dossier :");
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
    if (state.isSubpath) state.baseDir = state.mode === "symlink" ? data.sym_base : data.dl_base;

    document.getElementById("dex-path").textContent = data.current;
    document.getElementById("dex-up").disabled = !data.parent;

    const rootsEl = document.getElementById("dex-roots");
    rootsEl.innerHTML = "";
    (data.roots || []).forEach(r => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = r.label;
      b.style.cssText = "padding:4px 9px;border-radius:6px;border:1px solid #374151;background:#1f2937;color:#93c5fd;font-size:12px;cursor:pointer;";
      b.onclick = () => loadDir(r.path);
      rootsEl.appendChild(b);
    });

    const listEl = document.getElementById("dex-list");
    listEl.innerHTML = "";
    if (!data.dirs || !data.dirs.length) {
      listEl.innerHTML = '<div style="color:#6b7280;font-size:13px;padding:12px 0;text-align:center;">Aucun sous-dossier</div>';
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
    ensureModal();
    const row = inp.closest("[data-service-row], .service-row, tr, .svc-item");
    const sel = row ? row.querySelector("select") : null;
    const isSub = !!(inp.classList.contains("svc-subpath") || (sel && [...sel.options].some(o => o.value === "symlink" || o.value === "download")));
    const mode = sel ? sel.value : "download";
    state = { current: "", parent: null, dl_base: "", sym_base: "", input: inp, isSubpath: isSub, mode, baseDir: "" };
    document.getElementById("dir-explorer-modal").style.display = "flex";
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
      btn.title = "Parcourir les dossiers";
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
