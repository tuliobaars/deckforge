/* ============================================================================
   DeckForge homepage (root index.html): import a .pptx and recreate it in a
   look (or the Acme template / a journey through all 18 looks), write speaker
   notes, suggest timing with a maximum; browse, open and present presentations;
   run the CLI tools as buttons. Needs `python -m deckforge serve` for imports and
   tools; from file:// the lists are read-only.
   ============================================================================ */
(function () {
  "use strict";
  const DF = window.DeckForge;
  const html = document.documentElement;
  const $ = (id) => document.getElementById(id);
  let serverUp = false;
  let library = [];
  let file = null;
  let style = localStorage.getItem("df-import-style") || "journey";

  // ---------------------------------------------------------------- page look
  // A different look from the sample deck every time the homepage opens
  // (?look=<id> pins one, e.g. for screenshots and tests).
  const looks = DF.LOOKS.filter((l) => l.slide).map((l) => l.id);
  const pinned = DF.params.get("look");
  const startLook = looks.includes(pinned) ? pinned : looks[Math.floor(Math.random() * looks.length)];
  $("menuTheme").innerHTML = DF.themeOptions(startLook, { pptx: false });
  DF.applyTheme(html, startLook);
  $("menuTheme").addEventListener("change", (e) => DF.applyTheme(html, e.target.value));

  // ---------------------------------------------------------------- helpers
  const ago = (iso) => {
    if (!iso) return "";
    const sec = (Date.now() - new Date(iso).getTime()) / 1000;
    if (sec < 60) return "just now";
    if (sec < 3600) return `${Math.floor(sec / 60)} min ago`;
    if (sec < 86400) return `${Math.floor(sec / 3600)} h ago`;
    return `${Math.floor(sec / 86400)} d ago`;
  };
  const deckLike = (item) => ({
    aspect: item.aspect, source_theme: item.source_theme, author: item.author, theme: item.theme,
    sections: (item.sections || []).map((s, i) => ({ name: s.name, slides: i === 0 ? [0] : [] })),
    __base: `${DF.config.root}${item.path}/`
  });
  function thumb(container, item, look) {
    container.querySelector(".df-thumb-host")?.remove();
    if (!item.cover) return;
    const host = DF.el("div", "df-thumb-host");
    container.prepend(host);
    const deck = deckLike(item);
    DF.mount(host, DF.renderSlide(deck, Object.assign({}, item.cover, { index: 0 }), { look }), deck);
  }
  const download = (href) => {
    const a = DF.el("a");
    a.href = href;
    a.download = "";
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  // ---------------------------------------------------------------- look picker + preview
  const SAMPLE = {
    aspect: 16 / 9, author: "Ana Lima", theme: "neue-light",
    source_theme: { colors: { dk1: "#1F2937", lt1: "#FFFFFF", dk2: "#1F4E79", lt2: "#EEF2F7", accent1: "#2E75B6", accent2: "#C9A227", accent3: "#10B981" }, major_font: "Georgia", minor_font: "Segoe UI" },
    sections: [{ name: "Your presentation", slides: [0, 1, 2] }],
    slides: [
      { index: 0, layout: "title", title: "Your presentation", subtitle: "Recreated by DeckForge", bullets: [], images: [], tables: [], captions: [] },
      { index: 1, layout: "bullets", title: "Agenda", lede: "What we will cover today.", bullets: [
        { text: "Context: Why this matters now", level: 0 }, { text: "Results: What changed this quarter", level: 0 },
        { text: "Next steps: Who does what", level: 0 }], images: [], tables: [], captions: [] },
      { index: 2, layout: "table", title: "Results at a glance", bullets: [], images: [], captions: [], tables: [{ header: true, rows: [
        [{ text: "Metric" }, { text: "Target" }, { text: "Actual" }], [{ text: "Adoption" }, { text: "450" }, { text: "530" }],
        [{ text: "Turnaround" }, { text: "3 days" }, { text: "1.5 days" }]] }] }
    ]
  };
  const CHOICES = [
    { id: "pptx", label: "Keep original template", sub: "your file's colours & fonts" },
    { id: "acme-template", label: "Acme template", sub: "sample slides 1–3" },
    { id: "journey", label: "Journey", sub: "morph through all 18" },
    ...DF.LOOKS.filter((l) => l.slide).map((l) => ({ id: l.id, label: l.label, sub: `slide ${l.slide}` }))
  ];
  const looksFor = (id, n) => {
    if (DF.themeById(id)) return Array(n).fill(id);
    const looks = DF.LOOKS.filter((l) => l.slide).map((l) => l.id);
    if (id === "journey") return Array.from({ length: n }, (_, i) => looks[Math.round((i * (looks.length - 1)) / Math.max(1, n - 1))]);
    return ["acme-cover", "acme-agenda", "acme-content"].slice(0, n);
  };

  function buildPicker() {
    $("lookGrid").innerHTML = CHOICES.map((c) => {
      const swatchLooks = DF.themeById(c.id) ? [c.id] : looksFor(c.id, c.id === "journey" ? 6 : 3);
      const sw = swatchLooks.map((l) => `<i data-theme="${l}"></i>`).join("");
      return `<button type="button" class="df-look" role="radio" data-style="${c.id}" aria-checked="false" title="${DF.esc(c.label)}">
        <span class="df-look-sw n-${swatchLooks.length}">${sw}</span>
        <span class="df-look-label">${DF.esc(c.label)}</span><span class="df-look-sub">${DF.esc(c.sub)}</span></button>`;
    }).join("");
    $("lookGrid").querySelectorAll("i[data-theme='pptx']").forEach((i) => DF.applyTheme(i, "pptx", SAMPLE));
    $("lookGrid").addEventListener("click", (e) => {
      const b = e.target.closest("[data-style]");
      if (b) chooseStyle(b.dataset.style);
    });
  }
  function chooseStyle(id) {
    style = id;
    localStorage.setItem("df-import-style", id);
    $("lookGrid").querySelectorAll("[data-style]").forEach((b) => {
      b.classList.toggle("is-on", b.dataset.style === id);
      b.setAttribute("aria-checked", b.dataset.style === id ? "true" : "false");
    });
    $("styleChosen").textContent = `· ${DF.styleLabel(id)}`;
    const meta = DF.themeById(id);
    $("styleBlurb").textContent = meta ? meta.blurb
      : id === "journey" ? "Each slide takes the next look of the sample deck — from the Acme cover to the Q&A playground, like the original talk."
      : "Title, section and closing slides use the Acme cover; agenda slides the agenda rail; everything else the crisp content look.";
    renderPreview();
    renderCli();
  }
  function renderPreview() {
    const looks = looksFor(style, 3);
    const main = DF.renderSlide(SAMPLE, SAMPLE.slides[1], { look: looks[1] || looks[0] });
    DF.mount($("stylePreview"), main, SAMPLE);
    const strip = $("styleStrip");
    strip.innerHTML = "";
    SAMPLE.slides.forEach((slide, i) => {
      const cell = DF.el("div", "df-preview-cell");
      strip.appendChild(cell);
      DF.mount(cell, DF.renderSlide(SAMPLE, slide, { look: looks[i] || looks[0] }), SAMPLE);
    });
  }

  // ---------------------------------------------------------------- import
  const notesMode = () => (document.querySelector('input[name="notes"]:checked') || {}).value || "missing";
  const maxMinutes = () => { const v = parseFloat($("maxMinutes").value); return Number.isFinite(v) && v > 0 ? v : null; };
  function renderCli() {
    const name = file ? file.name : "file.pptx";
    const quoted = /\s/.test(name) ? `"${name}"` : name;
    const max = maxMinutes();
    $("importCli").textContent = `deckforge add ${quoted} --theme ${style}${notesMode() !== "missing" ? ` --notes ${notesMode()}` : ""}${max ? ` --max-minutes ${max}` : ""}`;
  }
  document.querySelectorAll('input[name="notes"]').forEach((r) => r.addEventListener("change", renderCli));
  $("maxMinutes").addEventListener("input", renderCli);

  const msg = (text, error = false) => { $("uploadMsg").textContent = text; $("uploadMsg").classList.toggle("is-error", error); };
  function setFile(f) {
    if (f && !/\.pptx$/i.test(f.name)) { msg(`${f.name} is not a .pptx file`, true); return; }
    file = f || null;
    $("fileName").textContent = file ? `${file.name} · ${(file.size / 1024 / 1024).toFixed(1)} MB` : "or drop it here";
    $("importBtn").disabled = !file || !serverUp;
    $("parseBtn").disabled = !file || !serverUp;
    msg("");
    renderCli();
  }
  $("fileInput").addEventListener("change", (e) => { setFile(e.target.files[0]); e.target.value = ""; });
  const drop = $("drop");
  ["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("is-over"); }));
  ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("is-over"); }));
  drop.addEventListener("drop", (e) => setFile(e.dataTransfer && e.dataTransfer.files[0]));

  function send(url, body, onDone) {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url);
    xhr.setRequestHeader("X-DeckForge-Request", "1");
    xhr.setRequestHeader("X-Filename", encodeURIComponent(file.name));
    xhr.setRequestHeader("Content-Type", "application/vnd.openxmlformats-officedocument.presentationml.presentation");
    const bar = $("uploadBar").querySelector("i");
    $("uploadBar").hidden = false;
    bar.style.width = "0%";
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) bar.style.width = `${Math.round((e.loaded / e.total) * 85)}%`;
      if (e.loaded === e.total) msg(`Recreating ${file.name}…`);
    };
    xhr.onload = () => {
      bar.style.width = "100%";
      setTimeout(() => { $("uploadBar").hidden = true; }, 700);
      onDone(xhr);
    };
    xhr.onerror = () => msg("Request failed — is the DeckForge server still running?", true);
    xhr.send(body);
  }

  $("importBtn").addEventListener("click", () => {
    if (!file) return;
    const q = new URLSearchParams({ theme: style, notes: notesMode() });
    if (maxMinutes()) q.set("max_minutes", String(maxMinutes()));
    msg(`Uploading ${file.name}…`);
    $("importResult").hidden = true;
    send(`api/presentations?${q}`, file, async (xhr) => {
      let data = null;
      try { data = JSON.parse(xhr.responseText); } catch (_) { /* ignore */ }
      if (xhr.status !== 201 || !data || !data.ok) { msg((data && data.error) || `Import failed (${xhr.status})`, true); return; }
      const p = data.presentation;
      msg("");
      showResult(p);
      setFile(null);
      await refreshLibrary();
    });
  });
  $("parseBtn").addEventListener("click", () => extractJson());

  function extractJson() {
    if (!file) { msg("Choose a .pptx in step 1 first.", true); document.getElementById("import").scrollIntoView({ behavior: "smooth" }); return; }
    msg(`Extracting ${file.name}…`);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "api/tools/parse");
    xhr.responseType = "blob";
    xhr.setRequestHeader("X-DeckForge-Request", "1");
    xhr.setRequestHeader("X-Filename", encodeURIComponent(file.name));
    xhr.onload = () => {
      if (xhr.status !== 200) { msg("Could not read this .pptx", true); return; }
      const url = URL.createObjectURL(xhr.response);
      const a = DF.el("a");
      a.href = url;
      a.download = file.name.replace(/\.pptx$/i, ".json");
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      msg(`Extracted ${a.download}.`);
    };
    xhr.send(file);
  }

  function showResult(p) {
    const fitted = p.max_minutes && p.suggested_min > p.max_minutes;
    const box = $("importResult");
    box.hidden = false;
    box.innerHTML = `
      <div><div class="df-kicker">Imported</div><h3>${DF.esc(p.title)}</h3>
        <div class="df-card-meta"><span>${p.slides} slides</span><span>${p.sections.length} sections</span>
          <span>${DF.esc(p.style_label)}</span><span>${p.notes_written} notes written</span>
          <span>suggested ${DF.fmtMin(p.suggested_min)}${fitted ? ` → fitted to ${DF.fmtMin(p.duration_min)}` : ` · planned ${DF.fmtMin(p.duration_min)}`}</span></div></div>
      <div class="df-card-actions">
        <a class="df-btn df-btn-primary df-btn-sm" href="${DF.appUrl("player", { deck: p.path })}">▶ Open</a>
        <a class="df-btn df-btn-sm" href="${DF.appUrl("presenter", { deck: p.path, back: "../index.html" })}">🖥 Present</a>
        <button type="button" class="df-btn df-btn-sm" data-result-settings>⚙ Settings</button>
      </div>`;
    box.querySelector("[data-result-settings]").addEventListener("click", () => openSettings(p));
  }

  // ---------------------------------------------------------------- cards
  function card(item, { editable }) {
    const meta = DF.styleShort(item.theme);
    const isLibrary = String(item.path).startsWith("library/");
    const when = !isLibrary ? "" : item.last_opened_at ? `opened ${ago(item.last_opened_at)}` : item.added_at ? `added ${ago(item.added_at)}` : "";
    const demoLook = DF.themeById(item.theme) && item.theme !== "pptx" ? item.theme : "neue-light";
    const el = DF.el("article", "df-card", `
      <div class="df-card-thumb" title="Open"><span class="df-theme-tag">${DF.esc(meta)}</span></div>
      <div class="df-card-body">
        <h3 class="df-card-title">${DF.esc(item.title)}</h3>
        <div class="df-card-meta">
          <span>${item.slides} slides</span><span>${(item.sections || []).length} sections</span>
          <span>${DF.fmtMin(item.duration_min || 0)}${item.max_minutes ? ` (max ${DF.fmtMin(item.max_minutes)})` : ""}</span>
          ${item.notes_written ? `<span>${item.notes_written} notes written</span>` : ""}${when ? `<span>${when}</span>` : ""}
        </div>
        <div class="df-card-actions">
          <a class="df-btn df-btn-primary df-btn-sm" href="${DF.appUrl("player", { deck: item.path })}">▶ Open</a>
          <a class="df-btn df-btn-sm" href="${DF.appUrl("presenter", { deck: item.path, back: "../index.html" })}" title="Presenter console + audience screen">🖥 Present</a>
          <a class="df-btn df-btn-sm" data-act="notes" href="${DF.appUrl("notes", { deck: item.path, back: "../index.html" })}" title="Read and edit all speaker notes">✎ Notes</a>
          ${editable ? `
            <button type="button" class="df-btn df-btn-sm df-btn-ghost" data-act="settings" title="Recreate: look, notes, timing">⚙ Recreate</button>
            <a class="df-btn df-btn-sm df-btn-ghost" data-act="standalone" href="api/presentations/${encodeURIComponent(item.id)}/standalone.zip" download title="deckforge build — player + deck, works offline">⬇ Standalone</a>
            <a class="df-btn df-btn-sm df-btn-ghost" data-act="json" href="api/presentations/${encodeURIComponent(item.id)}/extraction.json" download title="deckforge parse — extracted content as JSON">⬇ JSON</a>
            <a class="df-btn df-btn-sm df-btn-ghost" data-act="pptx" href="${DF.esc(item.path)}/source.pptx" download="${DF.esc(item.source_filename || "presentation.pptx")}" title="Original .pptx">⬇ .pptx</a>
            <button type="button" class="df-btn df-btn-sm df-btn-ghost df-btn-danger" data-act="delete" title="Delete">🗑</button>`
          : `<a class="df-btn df-btn-sm df-btn-ghost" href="demo/${demoLook}.html?deck=${encodeURIComponent(item.path)}" title="See this deck in all 18 looks">18 looks</a>`}
        </div>
      </div>`);
    el.dataset.id = item.id;
    el.querySelector(".df-card-thumb").addEventListener("click", () => { location.href = DF.appUrl("player", { deck: item.path }); });
    if (editable) {
      el.querySelector('[data-act="settings"]').addEventListener("click", () => openSettings(item));
      el.querySelector('[data-act="delete"]').addEventListener("click", () => removeDeck(item));
    }
    requestAnimationFrame(() => thumb(el.querySelector(".df-card-thumb"), item));
    return el;
  }
  function renderList(targetId, items, opts) {
    const box = $(targetId);
    box.innerHTML = "";
    if (!items.length) { box.innerHTML = `<div class="df-empty">${opts.empty}</div>`; return; }
    items.forEach((item) => box.appendChild(card(item, opts)));
  }
  async function refreshLibrary() {
    library = serverUp ? (await DF.api("api/presentations")).presentations : await DF.loadIndex("library");
    $("libCount").textContent = library.length ? `${library.length} presentation${library.length > 1 ? "s" : ""} · most recent first` : "";
    renderList("libraryCards", library, {
      editable: serverUp,
      empty: serverUp ? "No presentations yet — import a .pptx above." : "No presentations found. Start the server to import: <code>python -m deckforge serve</code>"
    });
  }
  async function refreshExamples() {
    const items = await DF.loadIndex("examples");
    renderList("exampleCards", items, { editable: false, empty: "Examples missing — run <code>python -m deckforge examples</code>." });
  }

  // ---------------------------------------------------------------- settings (recreate)
  let editing = null;
  function openSettings(item) {
    editing = item;
    $("setTitle").value = item.title;
    $("setTheme").innerHTML = DF.themeOptions(item.theme, { modes: true });
    $("setNotes").value = item.notes_mode || "missing";
    $("setMax").value = item.max_minutes || "";
    $("setBudgets").innerHTML = (item.sections || []).map((s, i) =>
      `<label for="budget${i}">${DF.esc(s.name)} <small>(${s.slides} slides)</small></label>
       <input id="budget${i}" type="number" min="0" step="any" value="${s.budget_min}" data-name="${DF.esc(s.name)}" data-initial="${s.budget_min}">`).join("");
    $("setMsg").textContent = "";
    $("settings").showModal();
    previewSettings();
  }
  function previewSettings() {
    if (!editing) return;
    const id = $("setTheme").value;
    const look = DF.themeById(id) ? id : id === "journey" ? "acme-cover" : id === "acme-template" ? "acme-cover" : null;
    thumb($("setPreview"), Object.assign({}, editing, { title: $("setTitle").value }), look);
  }
  $("setTheme").addEventListener("change", previewSettings);
  $("setCancel").addEventListener("click", () => $("settings").close());
  $("setResetBudgets").addEventListener("click", () => saveSettings({ section_budgets: {} }));
  $("settingsForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const max = parseFloat($("setMax").value);
    const body = {
      title: $("setTitle").value.trim() || null,
      theme: $("setTheme").value,
      notes: $("setNotes").value,
      max_minutes: Number.isFinite(max) && max > 0 ? max : 0
    };
    const changed = {};
    $("setBudgets").querySelectorAll("input").forEach((inp) => {
      if (inp.value !== "" && parseFloat(inp.value) !== parseFloat(inp.dataset.initial)) changed[inp.dataset.name] = parseFloat(inp.value);
    });
    if (Object.keys(changed).length) body.section_budgets = Object.assign({}, editing.section_overrides || {}, changed);
    saveSettings(body);
  });
  async function saveSettings(body) {
    try {
      const data = await DF.api(`api/presentations/${encodeURIComponent(editing.id)}`, {
        method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
      });
      $("settings").close();
      if (!$("importResult").hidden && $("importResult").textContent.includes(editing.title)) showResult(data.presentation);
      await refreshLibrary();
    } catch (err) {
      $("setMsg").textContent = err.message;
    }
  }
  async function removeDeck(item) {
    if (!confirm(`Delete “${item.title}” from the library? The stored .pptx copy is removed too.`)) return;
    try {
      await DF.api(`api/presentations/${encodeURIComponent(item.id)}`, { method: "DELETE" });
      await refreshLibrary();
    } catch (err) {
      alert(err.message);
    }
  }

  // ---------------------------------------------------------------- tools
  const out = $("toolOutput");
  function showOutput(title, bodyHtml) {
    out.hidden = false;
    out.innerHTML = `<div class="df-tool-output-head"><strong>${DF.esc(title)}</strong><button type="button" class="df-hud" id="toolClose">Close</button></div>${bodyHtml}`;
    $("toolClose").addEventListener("click", () => { out.hidden = true; });
    out.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  const TOOLS = {
    async examples(btn) {
      btn.textContent = "Running…";
      const data = await DF.api("api/tools/examples", { method: "POST" });
      await refreshExamples();
      showOutput("Examples regenerated", `<ul>${data.presentations.map((p) => `<li>${DF.esc(p.title)} — ${p.slides} slides, ${DF.esc(p.style_label)}</li>`).join("")}</ul>`);
    },
    async demo(btn) {
      btn.textContent = "Running…";
      const data = await DF.api("api/tools/demo", { method: "POST" });
      showOutput("Demo pages regenerated", `<p>${data.pages.length} pages written · <a href="demo/index.html">open the gallery</a></p>`);
    },
    async check() {
      const data = await DF.api("api/tools/check");
      showOutput(`Links in ${data.page}`, data.missing.length
        ? `<p>${data.missing.length} missing file(s):</p><ul>${data.missing.map((m) => `<li><code>${DF.esc(m)}</code></li>`).join("")}</ul>`
        : "<p>All local references resolve.</p>");
    },
    async demos() {
      const data = await DF.api("api/tools/demos");
      showOutput("Standalone HTML demos of the original deck", `<ul class="df-tool-list">${data.demos.map((d) =>
        `<li><a href="${DF.esc(d.url)}" target="_blank" rel="noopener">${DF.esc(d.name)}</a> <span>${d.size_mb} MB</span></li>`).join("")}</ul>`);
    },
    async styles() {
      const rows = [...DF.MODES.map((m) => [m.id, m.label, "mode"]), ...DF.LOOKS.map((l) => [l.id, l.label, l.slide ? `slide ${l.slide}` : "your file"])];
      showOutput("Looks & recreate modes", `<table class="df-mini-table">${rows.map(([id, label, src]) =>
        `<tr><td><code>${id}</code></td><td>${DF.esc(label)}</td><td>${src}</td></tr>`).join("")}</table>`);
    },
    async parse() { extractJson(); },
    async deckzip() { download("api/tools/deck.zip"); },
    async brand(btn) {
      btn.textContent = "Running…";
      const data = await DF.api("api/tools/brand", { method: "POST" });
      showOutput("Acme brand images regenerated", `<ul>${data.files.map((f) => `<li><a href="${DF.esc(f)}" target="_blank" rel="noopener">${DF.esc(f)}</a></li>`).join("")}</ul>`);
    }
  };
  $("toolGrid").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-tool]");
    if (!btn) return;
    const label = btn.textContent;
    btn.disabled = true;
    try { await TOOLS[btn.dataset.tool](btn); } catch (err) { showOutput("Something went wrong", `<p class="df-msg is-error">${DF.esc(err.message)}</p>`); }
    btn.disabled = !serverUp && btn.dataset.tool !== "styles";
    btn.textContent = label;
  });

  // ---------------------------------------------------------------- boot
  (async function boot() {
    buildPicker();
    chooseStyle(CHOICES.some((c) => c.id === style) ? style : "journey");
    if (DF.isServer) {
      try { await DF.api("api/health"); serverUp = true; } catch (_) { serverUp = false; }
    }
    $("serverStatus").textContent = serverUp ? "● Server connected" : "● Offline mode (read-only)";
    $("serverStatus").className = `df-status ${serverUp ? "is-live" : "is-off"}`;
    drop.classList.toggle("is-disabled", !serverUp);
    $("fileInput").disabled = !serverUp;
    $("offlineHelp").hidden = serverUp;
    document.querySelectorAll("#toolGrid [data-tool]").forEach((b) => { b.disabled = !serverUp && b.dataset.tool !== "styles"; });
    await Promise.all([refreshLibrary().catch((e) => msg(e.message, true)), refreshExamples()]);
  })();
})();
