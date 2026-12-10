/* ============================================================================
   Wizard step 3 · Present: play or present on two screens, exports, your
   presentations (library) and the command-line tools as buttons.  ?deck=<path>
   ============================================================================ */
(function () {
  "use strict";
  const DF = window.DeckForge;
  const $ = (id) => document.getElementById(id);
  const deckPath = DF.params.get("deck");
  const look = DF.params.get("theme");
  DF.applyTheme(document.documentElement, DF.wizard.siteLook());
  DF.wizard.mount({ active: "present", deck: deckPath });
  let serverUp = false;
  let deck = null;

  const ago = (iso) => {
    if (!iso) return "";
    const sec = (Date.now() - new Date(iso).getTime()) / 1000;
    if (sec < 60) return "just now";
    if (sec < 3600) return `${Math.floor(sec / 60)} min ago`;
    if (sec < 86400) return `${Math.floor(sec / 3600)} h ago`;
    return `${Math.floor(sec / 86400)} d ago`;
  };
  const download = (href) => { const a = DF.el("a"); a.href = href; a.download = ""; document.body.appendChild(a); a.click(); a.remove(); };

  // ---------------------------------------------------------------- the deck
  async function showDeck() {
    try { deck = await DF.loadDeck(deckPath); } catch (_) { return; }
    DF.applyLocalNotes(deck);
    $("prMain").hidden = false;
    $("prTitle").textContent = deck.title;
    const written = deck.slides.filter((s) => s.notes_auto).length;
    $("prSummary").textContent = `${deck.slides.length} slides · ${deck.sections.length} sections · ${DF.fmtMin(deck.duration_min)}`
      + `${deck.max_minutes ? ` (max ${DF.fmtMin(deck.max_minutes)})` : ""} · ${DF.styleLabel(deck.theme)}${written ? ` · ${written} notes by AutoNotes` : ""}`;
    const params = Object.assign({ deck: deck.__path }, look ? { theme: look } : {});
    $("presentBtn").href = DF.appUrl("presenter", Object.assign({ back: `present.html${location.search}` }, params));
    $("playBtn").href = DF.appUrl("player", params);
    $("backBtn").href = DF.appUrl("notes", params);
    const server = serverUp && DF.canSaveNotes(deck);
    const setLink = (id, href) => { if (server) $(id).href = href; else { $(id).classList.add("is-disabled"); $(id).title = "Needs the DeckForge server"; } };
    const lib = deck.__path.startsWith("library/") ? deck.id : null;
    setLink("exPptx", `${DF.config.root}api/decks/${deck.__path}/with-notes.pptx`);
    if (lib) {
      setLink("exStandalone", `${DF.config.root}api/presentations/${encodeURIComponent(lib)}/standalone.zip`);
      setLink("exJson", `${DF.config.root}api/presentations/${encodeURIComponent(lib)}/extraction.json`);
    } else {
      ["exStandalone", "exJson"].forEach((id) => { $(id).classList.add("is-disabled"); $(id).title = "Import the deck first (step 1)"; });
    }
    $("exMd").addEventListener("click", () => {
      const a = DF.el("a");
      a.href = URL.createObjectURL(new Blob([DF.notesMarkdown(deck)], { type: "text/markdown" }));
      a.download = `${deck.id}-notes.md`;
      document.body.appendChild(a);
      a.click();
      a.remove();
    });
    // A small reel of the deck with its transitions.
    let i = 0;
    const show = (animate) => {
      const slide = deck.slides[i];
      DF.show($("prStage"), DF.renderSlide(deck, slide, { look }), deck, { animate });
      $("prCaption").textContent = `${i + 1}/${deck.slides.length} · ${slide.title || ""} · ${DF.fmtMin(DF.slideTarget(deck, i))}`;
    };
    show(false);
    setInterval(() => { i = (i + 1) % deck.slides.length; show(true); }, 3500);
  }

  // ---------------------------------------------------------------- library
  function card(item) {
    const when = item.last_opened_at ? `opened ${ago(item.last_opened_at)}` : item.added_at ? `added ${ago(item.added_at)}` : "";
    const el = DF.el("article", "df-card", `
      <div class="df-card-thumb"><span class="df-theme-tag">${DF.esc(DF.styleShort(item.theme))}</span></div>
      <div class="df-card-body">
        <h3 class="df-card-title">${DF.esc(item.title)}</h3>
        <div class="df-card-meta"><span>${item.slides} slides</span><span>${DF.fmtMin(item.duration_min || 0)}</span>${when ? `<span>${when}</span>` : ""}</div>
        <div class="df-card-actions">
          <a class="df-btn df-btn-primary df-btn-sm" href="${DF.appUrl("player", { deck: item.path })}">▶ Play</a>
          <a class="df-btn df-btn-sm" href="${DF.appUrl("presenter", { deck: item.path, back: "present.html" })}">🖥 Present</a>
          <a class="df-btn df-btn-sm" href="${DF.appUrl("import", { deck: item.path })}" title="Open it in the wizard">Wizard</a>
          ${serverUp ? '<button type="button" class="df-btn df-btn-sm df-btn-ghost df-btn-danger" data-act="delete" title="Delete">🗑</button>' : ""}
        </div>
      </div>`);
    if (serverUp) el.querySelector('[data-act="delete"]').addEventListener("click", async () => {
      if (!confirm(`Delete “${item.title}” from the library?`)) return;
      try { await DF.api(`api/presentations/${encodeURIComponent(item.id)}`, { method: "DELETE" }); await refreshLibrary(); } catch (err) { DF.toast(err.message); }
    });
    const deckLike = { aspect: item.aspect, source_theme: item.source_theme, author: item.author, theme: item.theme,
      sections: [{ name: (item.sections[0] || {}).name || "", slides: [0] }], __base: `${DF.config.root}${item.path}/` };
    requestAnimationFrame(() => item.cover && DF.mount(el.querySelector(".df-card-thumb"), DF.renderSlide(deckLike, Object.assign({}, item.cover, { index: 0 })), deckLike));
    return el;
  }
  async function refreshLibrary() {
    const items = serverUp ? (await DF.api("api/presentations")).presentations : await DF.loadIndex("library");
    $("libCount").textContent = items.length ? `${items.length} · most recent first` : "";
    const box = $("libraryCards");
    box.innerHTML = items.length ? "" : `<div class="df-empty">Nothing imported yet — <a href="${DF.wizard.stepUrl("import")}">start with step 1</a>.</div>`;
    items.forEach((item) => box.appendChild(card(item)));
  }

  // ---------------------------------------------------------------- tools
  const out = $("toolOutput");
  function showOutput(title, html) {
    out.hidden = false;
    out.innerHTML = `<div class="df-tool-output-head"><strong>${DF.esc(title)}</strong><button type="button" class="df-hud" id="toolClose">Close</button></div>${html}`;
    $("toolClose").addEventListener("click", () => { out.hidden = true; });
  }
  const TOOLS = {
    async examples() {
      const data = await DF.api("api/tools/examples", { method: "POST" });
      showOutput("Examples regenerated", `<ul>${data.presentations.map((p) => `<li>${DF.esc(p.title)} — ${p.slides} slides, ${DF.esc(p.style_label)}</li>`).join("")}</ul>`);
    },
    async demo() {
      const data = await DF.api("api/tools/demo", { method: "POST" });
      showOutput("Demo pages regenerated", `<p>${data.pages.length} pages written · <a href="../demo/index.html">open the gallery</a></p>`);
    },
    async brand() {
      const data = await DF.api("api/tools/brand", { method: "POST" });
      showOutput("Acme brand images regenerated", `<ul>${data.files.map((f) => `<li><a href="../${DF.esc(f)}" target="_blank" rel="noopener">${DF.esc(f)}</a></li>`).join("")}</ul>`);
    },
    async check() {
      const data = await DF.api("api/tools/check");
      showOutput(`Links in ${data.page}`, data.missing.length
        ? `<ul>${data.missing.map((m) => `<li><code>${DF.esc(m)}</code></li>`).join("")}</ul>` : "<p>All local references resolve.</p>");
    },
    async demos() {
      const data = await DF.api("api/tools/demos");
      showOutput("Standalone HTML demos of the original deck", `<ul class="df-tool-list">${data.demos.map((d) =>
        `<li><a href="../${DF.esc(d.url)}" target="_blank" rel="noopener">${DF.esc(d.name)}</a> <span>${d.size_mb} MB</span></li>`).join("")}</ul>`);
    },
    async deckzip() { download(`${DF.config.root}api/tools/deck.zip`); },
    async styles() {
      const rows = [...DF.MODES.map((m) => [m.id, m.label, "mode"]), ...DF.LOOKS.map((l) => [l.id, l.label, l.slide ? `slide ${l.slide}` : "your file"])];
      showOutput("Looks & recreate modes", `<table class="df-mini-table">${rows.map(([id, label, src]) => `<tr><td><code>${id}</code></td><td>${DF.esc(label)}</td><td>${src}</td></tr>`).join("")}</table>`);
    }
  };
  $("toolGrid").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-tool]");
    if (!btn) return;
    const label = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Running…";
    try { await TOOLS[btn.dataset.tool](); } catch (err) { showOutput("Something went wrong", `<p class="df-msg is-error">${DF.esc(err.message)}</p>`); }
    btn.textContent = label;
    btn.disabled = !serverUp && btn.dataset.tool !== "styles";
  });

  // ---------------------------------------------------------------- boot
  (async function boot() {
    serverUp = await DF.wizard.serverUp();
    document.querySelectorAll("#toolGrid [data-tool]").forEach((b) => { b.disabled = !serverUp && b.dataset.tool !== "styles"; });
    if (location.hash === "#tools") $("tools").open = true;
    if (deckPath) await showDeck();
    await refreshLibrary();
    DF.wizard.tour.register("present", [
      { target: "#presentBtn", title: "Present on two screens", text: "Opens the presenter console on your screen; from there open the audience window and share it." },
      { target: "#playBtn", title: "Or just play it", text: "Slides animate in gently; <b>M</b> turns animations off, <b>?</b> lists every shortcut." },
      { target: "#exports", title: "Take it with you", text: "A standalone HTML copy that runs offline, your notes written back into the .pptx, or the notes as Markdown." },
      { target: "#library", title: "Your presentations", text: "Everything you import is kept here, most recent first. That's the whole tour — restart it any time from the top bar." }
    ]);
  })();
})();
