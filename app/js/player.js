/* ============================================================================
   DeckForge player — presents one deck with timer, speaker notes, overview
   grid, visual-language switcher, fullscreen, black screen and help.
   ?deck=<path>      deck folder relative to the repo root (e.g. examples/x)
   ?theme=<id>       visual language override
   ?role=audience    shared-screen window driven by the presenter console
   DECKFORGE_CONFIG: { root, theme, examples: [paths], demo: true, variants: {...} }
   ============================================================================ */
(function () {
  "use strict";
  const DF = window.DeckForge;
  const cfg = DF.config;
  const params = DF.params;
  const isAudience = params.get("role") === "audience";
  const html = document.documentElement;

  const SHORTCUTS = [
    ["→ / Space / PgDn", "Next slide"], ["← / PgUp", "Previous slide"], ["Home / End", "First / last slide"],
    ["1…9 + Enter", "Jump to slide"], ["T", "Start / pause timer (double-click resets)"], ["N", "Speaker notes"],
    ["G / O", "Overview grid"], ["P", "Presenter console (dual screen)"], ["V", "Next visual language"],
    ["E", "Edit speaker notes"], ["M", "Slide animations on/off"], ["B", "Black screen"], ["F", "Fullscreen"], ["?", "This help"], ["Esc", "Close panels"], ["Click image", "Zoom"]
  ];

  // ---------------------------------------------------------------- skeleton
  document.body.classList.add("df-player");
  if (isAudience) document.body.classList.add("df-audience");
  document.body.insertAdjacentHTML("afterbegin", `
    <div class="df-ambient" aria-hidden="true"></div>
    <header class="df-topbar" id="dfTopbar">
      <div class="df-topbar-left">
        <a class="df-brand" id="dfBrand" href="${cfg.root}index.html" title="Homepage"><span class="df-brand-mark">D</span><span>DeckForge</span></a>
        <span class="df-pill" id="dfSectionPill"><span class="df-pill-dot"></span><span id="dfSectionLabel">Loading…</span></span>
      </div>
      <div class="df-topbar-right">
        <select class="df-select" id="dfTheme" title="Visual language (V)" aria-label="Visual language">${DF.themeOptions("")}</select>
        <button type="button" class="df-hud timer" id="dfTimer" title="Start / pause timer (T) · double-click to reset">▶ 00:00</button>
        <button type="button" class="df-hud" id="dfBtnNotes" title="Speaker notes (N)">Notes <kbd>N</kbd></button>
        <button type="button" class="df-hud" id="dfBtnGrid" title="Overview grid (G)">Grid <kbd>G</kbd></button>
        <button type="button" class="df-hud" id="dfBtnPresent" title="Presenter console for two screens (P)">Present <kbd>P</kbd></button>
        <button type="button" class="df-hud" id="dfBtnFull" title="Fullscreen (F)" aria-label="Fullscreen"><svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M1.5 5.5v-4h4M10.5 1.5h4v4M14.5 10.5v4h-4M5.5 14.5h-4v-4"/></svg></button>
        <button type="button" class="df-hud" id="dfBtnHelp" title="Keyboard shortcuts (?)">?</button>
      </div>
    </header>
    <div class="df-demo-bar" id="dfDemoBar" hidden>
      <div class="df-examples"><span class="df-kicker">Example</span><nav class="df-examples" id="dfExamples"></nav></div>
      <div class="df-looks" id="dfLooks"></div>
    </div>
    <main class="df-stage" id="dfStage"></main>
    <footer class="df-footer">
      <div class="df-footer-left"><span id="dfDeckLabel"></span><span id="dfTarget"></span></div>
      <div class="df-nav">
        <button type="button" class="df-arrow" id="dfPrev" aria-label="Previous slide">←</button>
        <span class="df-counter" id="dfCounter">– / –</span>
        <button type="button" class="df-arrow" id="dfNext" aria-label="Next slide">→</button>
      </div>
    </footer>
    <div class="df-progress"><div class="df-progress-fill" id="dfProgress"></div></div>
    <aside class="df-notes" id="dfNotes" aria-hidden="true">
      <div class="df-notes-head"><span id="dfNotesMeta">Speaker notes</span>
        <span class="df-notes-tools">
          <button type="button" class="df-hud" id="dfNotesEdit" title="Edit these notes (E)">✎ Edit <kbd>E</kbd></button>
          <a class="df-hud" id="dfNotesAll" title="Edit all notes side by side">All notes</a>
          <button type="button" class="df-hud" id="dfNotesClose">Hide <kbd>N</kbd></button>
        </span></div>
      <div class="df-notes-body" id="dfNotesBody"></div>
    </aside>
    <div class="df-modal" id="dfOverview" aria-hidden="true">
      <div class="df-modal-head"><div><div class="df-kicker" id="dfOvKicker">Overview</div><h2 id="dfOvTitle">All slides</h2></div>
        <button type="button" class="df-hud" id="dfOvClose">Close <kbd>Esc</kbd></button></div>
      <div class="df-overview" id="dfOvGrid"></div>
    </div>
    <div class="df-modal" id="dfHelp" aria-hidden="true">
      <div class="df-modal-head"><div><div class="df-kicker">DeckForge player</div><h2>Keyboard shortcuts</h2></div>
        <button type="button" class="df-hud" id="dfHelpClose">Close <kbd>Esc</kbd></button></div>
      <div class="df-help-grid">${SHORTCUTS.map(([k, v]) => `<div class="df-help-row"><span>${v}</span><kbd>${k}</kbd></div>`).join("")}</div>
    </div>
    <div class="df-lightbox" id="dfLightbox"><img alt=""></div>
    <div class="df-black" id="dfBlack"></div>
    <div class="df-toast" id="dfToast" role="status"></div>
    <button type="button" class="df-hud df-audience-fs" id="dfAudFs" hidden><svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M1.5 5.5v-4h4M10.5 1.5h4v4M14.5 10.5v4h-4M5.5 14.5h-4v-4"/></svg> Fullscreen</button>
  `);
  const $ = (id) => document.getElementById(id);
  const stage = $("dfStage");
  const themeSelect = $("dfTheme");

  // ---------------------------------------------------------------- state
  let deck = null;
  let current = 0;
  let override = null; // a look id forcing every slide, or null = as designed
  let overviewBuiltFor = null;
  let elapsed = 0;
  let running = false;
  let timerHandle = null;
  let jumpBuffer = "";
  let toastHandle = null;
  let channel = null;
  let tourEl = null;
  let shownIndex = 0;

  const toast = (text) => {
    const t = $("dfToast");
    t.textContent = text;
    t.classList.add("is-on");
    clearTimeout(toastHandle);
    toastHandle = setTimeout(() => t.classList.remove("is-on"), 1800);
  };
  const notesEditor = DF.notesEditor({
    host: $("dfNotesBody"), getDeck: () => deck, getIndex: () => current, toast,
    onSaved: () => { overviewBuiltFor = null; render(false); }
  });
  function editNotes() {
    if (!deck || isAudience) return;
    toggle("dfNotes", true);
    notesEditor.edit();
  }

  // ---------------------------------------------------------------- looks
  function fillThemeSelect() {
    themeSelect.innerHTML = DF.themeOptions(override || "", { designed: deck ? DF.styleLabel(deck.theme) : "deck" });
    themeSelect.value = override || "";
  }
  function setTheme(id, { announce = false } = {}) {
    override = DF.themeById(id) ? id : null;
    themeSelect.value = override || "";
    overviewBuiltFor = null;
    if (deck) render(false);
    if (announce) toast(`Look: ${override ? DF.styleLabel(override) : `as designed (${DF.styleLabel(deck.theme)})`}`);
  }
  function cycleTheme() {
    const ids = ["", ...DF.LOOKS.map((t) => t.id)];
    chooseTheme(ids[(ids.indexOf(override || "") + 1) % ids.length]);
  }
  function chooseTheme(id) {
    const variants = cfg.variants || {};
    if (cfg.demo && variants[id] && variants[id] !== location.pathname.split("/").pop()) {
      const q = new URLSearchParams({ deck: deck.__path });
      location.href = `${variants[id]}?${q}#${current + 1}`;
      return;
    }
    setTheme(id, { announce: true });
  }

  // ---------------------------------------------------------------- rendering
  function render(animate = true) {
    const slide = deck.slides[current];
    DF.applyTheme(html, DF.lookFor(deck, slide, override), deck); // the page follows the slide's look
    const el = DF.renderSlide(deck, slide, { look: override });
    DF.show(stage, el, deck, { animate, direction: current < shownIndex ? -1 : 1 });
    shownIndex = current;

    const sIdx = DF.sectionIndexOf(deck, current);
    const section = deck.sections[sIdx];
    $("dfSectionLabel").textContent = section ? `${sIdx + 1}/${deck.sections.length} · ${section.name}` : deck.title;
    $("dfCounter").textContent = `${current + 1} / ${deck.slides.length}`;
    $("dfProgress").style.width = `${((current + 1) / deck.slides.length) * 100}%`;
    $("dfTarget").textContent = `Target · ${DF.fmtMin(DF.slideTarget(deck, current))}${section ? ` · section ${DF.fmtMin(section.budget_min)}` : ""}`;
    $("dfNotesMeta").textContent = `Slide ${current + 1}/${deck.slides.length} · ${section ? section.name : ""}`;
    if (!notesEditor.isEditing()) notesEditor.render();
    document.querySelectorAll(".df-ov-card").forEach((c) => c.classList.toggle("is-current", Number(c.dataset.index) === current));
  }

  function goTo(index, { broadcast = true } = {}) {
    if (!deck) return;
    notesEditor.saveIfEditing();
    if (index !== current) hideTour();
    const next = Math.max(0, Math.min(deck.slides.length - 1, index));
    const changed = next !== current;
    current = next;
    render(changed);
    history.replaceState(null, "", `#${current + 1}`);
    if (!isAudience) localStorage.setItem(`df-player:${deck.__path}`, String(current)); // autosave position
    if (isAudience && broadcast && channel) channel.send({ type: "goto", index: current });
  }
  const next = () => goTo(current + 1);
  const prev = () => goTo(current - 1);

  // ---------------------------------------------------------------- overview
  function buildOverview() {
    if (overviewBuiltFor === deck.__path + override) return;
    overviewBuiltFor = deck.__path + override;
    $("dfOvKicker").textContent = `${deck.slides.length} slides · ${deck.sections.length} sections · ${DF.fmtMin(deck.duration_min)}`;
    $("dfOvTitle").textContent = deck.title;
    const grid = $("dfOvGrid");
    grid.innerHTML = "";
    deck.sections.forEach((section, sIdx) => {
      const block = DF.el("section", "df-ov-section",
        `<h3>${String(sIdx + 1).padStart(2, "0")} · ${DF.esc(section.name)} <span>${section.slides.length} slides · ${DF.fmtMin(section.budget_min)}</span></h3><div class="df-ov-grid"></div>`);
      const cards = block.querySelector(".df-ov-grid");
      section.slides.forEach((i) => {
        const s = deck.slides[i];
        const card = DF.el("button", "df-ov-card" + (i === current ? " is-current" : ""),
          `<div class="df-ov-thumb"></div><div class="df-ov-title">${DF.esc(s.title || "Untitled")}</div>
           <div class="df-ov-meta"><span>${String(i + 1).padStart(2, "0")}</span><span>${DF.fmtMin(DF.slideTarget(deck, i))}</span></div>`);
        card.type = "button";
        card.dataset.index = i;
        card.addEventListener("click", () => { goTo(i); toggle("dfOverview", false); });
        cards.appendChild(card);
      });
      grid.appendChild(block);
    });
    // Render thumbnails after the modal is visible so they can be measured.
    requestAnimationFrame(() => {
      grid.querySelectorAll(".df-ov-card").forEach((card) => {
        const i = Number(card.dataset.index);
        DF.mount(card.querySelector(".df-ov-thumb"), DF.renderSlide(deck, deck.slides[i], { look: override }), deck);
      });
    });
  }

  // ---------------------------------------------------------------- panels
  function toggle(id, force) {
    const el = $(id);
    const open = typeof force === "boolean" ? force : !el.classList.contains("is-open");
    el.classList.toggle("is-open", open);
    el.setAttribute("aria-hidden", open ? "false" : "true");
    if (id === "dfOverview" && open) buildOverview();
    const btn = { dfNotes: "dfBtnNotes", dfOverview: "dfBtnGrid", dfHelp: "dfBtnHelp" }[id];
    if (btn) $(btn).classList.toggle("active", open);
    return open;
  }
  function setBlack(on) {
    $("dfBlack").classList.toggle("is-on", on);
  }

  // ---------------------------------------------------------------- timer
  function renderTimer() {
    const total = (deck ? deck.duration_min : 0) * 60;
    const rem = total - elapsed;
    const btn = $("dfTimer");
    btn.textContent = `${running ? "⏸" : "▶"} ${DF.fmtClock(rem)}`;
    btn.classList.toggle("active", running);
    btn.classList.toggle("warn", rem > 0 && rem <= total * 0.15);
    btn.classList.toggle("over", rem <= 0);
  }
  function toggleTimer() {
    running = !running;
    clearInterval(timerHandle);
    if (running) timerHandle = setInterval(() => { elapsed += 1; renderTimer(); }, 1000);
    renderTimer();
  }
  function resetTimer() {
    running = false;
    clearInterval(timerHandle);
    elapsed = 0;
    renderTimer();
  }

  // ---------------------------------------------------------------- presenter / fullscreen
  function openPresenter() {
    const back = location.pathname.split("/").pop() + location.search + `#${current + 1}`;
    location.href = DF.appUrl("presenter", { deck: deck.__path, theme: override || "", start: current + 1, back: cfg.demo ? `../demo/${back}` : back });
  }
  function toggleFullscreen() {
    if (!document.fullscreenElement) document.documentElement.requestFullscreen?.().catch(() => {});
    else document.exitFullscreen?.().catch(() => {});
  }

  // ---------------------------------------------------------------- loading
  async function loadDeck(path, startIndex) {
    try {
      deck = await DF.loadDeck(path);
    } catch (err) {
      stage.innerHTML = `<div class="df-error"><h2>Could not open this presentation</h2><p>${DF.esc(err.message)}</p>
        <p><a href="${cfg.root}index.html">Back to the homepage</a></p></div>`;
      $("dfSectionLabel").textContent = "Not found";
      return;
    }
    DF.applyLocalNotes(deck);
    const here = location.pathname.split("/").pop() + location.search;
    $("dfNotesAll").href = DF.appUrl("notes", { deck: deck.__path, back: cfg.demo ? `../demo/${here}` : here });
    document.title = `${isAudience ? "Audience · " : ""}${deck.title} — DeckForge`;
    $("dfDeckLabel").textContent = [deck.title, deck.author].filter(Boolean).join(" · ");
    current = Math.max(0, Math.min(deck.slides.length - 1, startIndex || 0));
    overviewBuiltFor = null;
    resetTimer();
    if (override === null) override = DF.themeById(params.get("theme") || cfg.theme) ? params.get("theme") || cfg.theme : null;
    fillThemeSelect();
    render(true);
    history.replaceState(null, "", `#${current + 1}`);
    syncExamplePicker();
    if (!isAudience) DF.markOpened(deck);
  }

  function buildLooks() {
    const ids = Object.keys(cfg.variants || {});
    const i = ids.indexOf(cfg.theme);
    if (i < 0) return;
    const go = (k) => `${cfg.variants[ids[(k + ids.length) % ids.length]]}`;
    const meta = DF.themeById(cfg.theme);
    $("dfLooks").innerHTML = `<button type="button" class="df-hud" id="dfTourBtn" title="Feature tour">Tour</button>
      <a class="df-hud" id="dfLookPrev" href="${go(i - 1)}" title="Previous visual language">‹</a>
      <span class="df-kicker">Look ${i + 1}/${ids.length} · ${DF.esc(meta.label)} · slide ${meta.slide}</span>
      <a class="df-hud" id="dfLookNext" href="${go(i + 1)}" title="Next visual language">›</a>`;
    $("dfTourBtn").addEventListener("click", () => (tourEl ? hideTour() : showTour(true)));
    $("dfLooks").querySelectorAll("a").forEach((a) => a.addEventListener("click", (e) => {
      e.preventDefault();
      location.href = `${a.getAttribute("href")}?${new URLSearchParams({ deck: deck ? deck.__path : "" })}#${current + 1}`;
    }));
  }

  function syncExamplePicker() {
    const sel = $("dfExampleSelect");
    if (sel && deck) sel.value = deck.__path;
  }
  function switchExample(path) {
    const q = new URLSearchParams(location.search);
    q.set("deck", path);
    history.replaceState(null, "", `?${q}#1`);
    loadDeck(path, 0);
  }
  async function buildExampleTabs() {
    if (!cfg.examples || !cfg.examples.length) return;
    document.body.classList.add("df-has-demo-bar");
    $("dfDemoBar").hidden = false;
    buildLooks();
    const index = await DF.loadIndex("examples");
    const label = (path) => {
      const info = index.find((x) => x.path === path);
      return info ? info.title : path.split("/").pop();
    };
    $("dfExamples").innerHTML = `
      <button type="button" class="df-hud" id="dfExPrev" title="Previous example">‹</button>
      <select class="df-select" id="dfExampleSelect" aria-label="Example presentation">
        ${cfg.examples.map((p, i) => `<option value="${DF.esc(p)}">${i + 1}. ${DF.esc(label(p))}</option>`).join("")}
      </select>
      <button type="button" class="df-hud" id="dfExNext" title="Next example">›</button>
      <span class="df-kicker">${cfg.examples.length} examples</span>`;
    const sel = $("dfExampleSelect");
    const step = (d) => {
      const i = cfg.examples.indexOf(sel.value);
      switchExample(cfg.examples[(i + d + cfg.examples.length) % cfg.examples.length]);
    };
    sel.addEventListener("change", () => switchExample(sel.value));
    $("dfExPrev").addEventListener("click", () => step(-1));
    $("dfExNext").addEventListener("click", () => step(1));
    syncExamplePicker();
  }

  // ---------------------------------------------------------------- events
  $("dfPrev").addEventListener("click", prev);
  $("dfNext").addEventListener("click", next);
  $("dfTimer").addEventListener("click", toggleTimer);
  $("dfTimer").addEventListener("dblclick", resetTimer);
  $("dfBtnNotes").addEventListener("click", () => toggle("dfNotes"));
  $("dfNotesClose").addEventListener("click", () => toggle("dfNotes", false));
  $("dfNotesEdit").addEventListener("click", editNotes);
  $("dfBtnGrid").addEventListener("click", () => toggle("dfOverview"));
  $("dfOvClose").addEventListener("click", () => toggle("dfOverview", false));
  $("dfBtnHelp").addEventListener("click", () => toggle("dfHelp"));
  $("dfHelpClose").addEventListener("click", () => toggle("dfHelp", false));
  $("dfBtnPresent").addEventListener("click", openPresenter);
  $("dfBtnFull").addEventListener("click", toggleFullscreen);
  $("dfAudFs").addEventListener("click", toggleFullscreen);
  themeSelect.addEventListener("change", () => chooseTheme(themeSelect.value));
  $("dfLightbox").addEventListener("click", () => $("dfLightbox").classList.remove("is-open"));
  stage.addEventListener("click", (e) => {
    const img = e.target.closest("img[data-zoom]");
    if (img && !isAudience) {
      $("dfLightbox").querySelector("img").src = img.src;
      $("dfLightbox").classList.add("is-open");
    }
  });
  window.addEventListener("hashchange", () => {
    const n = parseInt(location.hash.slice(1), 10);
    if (Number.isFinite(n) && n - 1 !== current) goTo(n - 1);
  });

  document.addEventListener("keydown", (e) => {
    if (e.target && ["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) return;
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key === "Escape") {
      if ($("dfLightbox").classList.contains("is-open")) return $("dfLightbox").classList.remove("is-open");
      for (const id of ["dfHelp", "dfOverview", "dfNotes"]) if ($(id).classList.contains("is-open")) return toggle(id, false);
      return;
    }
    if (/^[0-9]$/.test(e.key)) { jumpBuffer += e.key; return; }
    if (e.key === "Enter" && jumpBuffer) { goTo(parseInt(jumpBuffer, 10) - 1); jumpBuffer = ""; return; }
    jumpBuffer = "";
    switch (e.key) {
      case "ArrowRight": case "ArrowDown": case "PageDown": case " ": e.preventDefault(); next(); break;
      case "ArrowLeft": case "ArrowUp": case "PageUp": e.preventDefault(); prev(); break;
      case "Home": e.preventDefault(); goTo(0); break;
      case "End": e.preventDefault(); goTo(deck ? deck.slides.length - 1 : 0); break;
      case "f": case "F": toggleFullscreen(); break;
      case "b": case "B": case ".": if (!isAudience) setBlack(!$("dfBlack").classList.contains("is-on")); break;
      default:
        if (isAudience) break;
        switch (e.key) {
          case "t": case "T": toggleTimer(); break;
          case "n": case "N": toggle("dfNotes"); break;
          case "e": case "E": e.preventDefault(); editNotes(); break;
          case "m": case "M": DF.setMotion(!DF.motion()); toast(`Slide animations ${DF.motion() ? "on" : "off"}`); break;
          case "g": case "G": case "o": case "O": toggle("dfOverview"); break;
          case "p": case "P": openPresenter(); break;
          case "v": case "V": cycleTheme(); break;
          case "?": toggle("dfHelp"); break;
        }
    }
  });

  let touchX = null;
  document.addEventListener("touchstart", (e) => { touchX = e.touches[0].clientX; }, { passive: true });
  document.addEventListener("touchend", (e) => {
    if (touchX === null) return;
    const dx = e.changedTouches[0].clientX - touchX;
    if (Math.abs(dx) > 55) (dx < 0 ? next : prev)();
    touchX = null;
  }, { passive: true });

  // ---------------------------------------------------------------- audience sync
  function setupAudience(path) {
    channel = DF.channel(path);
    channel.on((msg) => {
      if (msg.type === "state") {
        if ((msg.theme || null) !== override) setTheme(msg.theme || "");
        if (typeof msg.index === "number" && msg.index !== current) goTo(msg.index, { broadcast: false });
        setBlack(Boolean(msg.black));
      }
    });
    channel.send({ type: "hello" });
    setInterval(() => channel.send({ type: "alive" }), 2000);
    const fs = $("dfAudFs");
    fs.hidden = false;
    setTimeout(() => fs.classList.add("is-faded"), 4000);
    document.addEventListener("fullscreenchange", () => { fs.hidden = Boolean(document.fullscreenElement); });
  }

  // ---------------------------------------------------------------- boot
  const path = params.get("deck") || (cfg.examples && cfg.examples[0]);
  const startHash = parseInt((location.hash || "").slice(1), 10);
  // Without a #slide in the URL, resume where this presentation was left (autosaved).
  const resumed = path && !isAudience ? parseInt(localStorage.getItem(`df-player:${path}`) || "", 10) : NaN;
  const start = Number.isFinite(startHash) && startHash >= 1 ? startHash - 1 : Number.isFinite(resumed) ? resumed : 0;
  if (!(startHash >= 1) && resumed > 0) setTimeout(() => toast(`Resumed at slide ${resumed + 1} — Home goes back to the start`), 600);
  if (cfg.demo) $("dfBrand").href = `${cfg.root}demo/index.html`;
  if (!path) {
    stage.innerHTML = `<div class="df-error"><h2>No presentation selected</h2><p>Open one from the <a href="${cfg.root}index.html">homepage</a>.</p></div>`;
  } else {
    buildExampleTabs();
    loadDeck(path, start).then(() => { if (isAudience && deck) setupAudience(deck.__path); });
    if (cfg.demo && !isAudience) showTour();
  }
  renderTimer();

  function hideTour() {
    if (tourEl) { tourEl.remove(); tourEl = null; sessionStorage.setItem("df-tour-closed", "1"); }
  }
  function showTour(force = false) {
    if (tourEl || (!force && sessionStorage.getItem("df-tour-closed"))) return;
    const meta = DF.themeById(cfg.theme) || {};
    const tour = DF.el("div", "df-tour", `
      <button type="button" class="df-tour-close" aria-label="Close">✕</button>
      <h4>${DF.esc(meta.label || "Demo")}${meta.slide ? ` · from slide ${meta.slide}` : ""}</h4>
      <p>${DF.esc(meta.blurb || "")} Pick any of the ten examples above, then try the features:</p>
      <div class="df-tour-grid">
        <button type="button" class="df-hud" data-act="timer">Timer <kbd>T</kbd></button>
        <button type="button" class="df-hud" data-act="notes">Notes <kbd>N</kbd></button>
        <button type="button" class="df-hud" data-act="grid">Grid <kbd>G</kbd></button>
        <button type="button" class="df-hud" data-act="present">Presenter <kbd>P</kbd></button>
        <button type="button" class="df-hud" data-act="theme">Next look <kbd>V</kbd></button>
        <button type="button" class="df-hud" data-act="help">Shortcuts <kbd>?</kbd></button>
      </div>`);
    tourEl = tour;
    tour.addEventListener("click", (e) => {
      const act = e.target.closest("[data-act]");
      if (e.target.closest(".df-tour-close")) { hideTour(); return; }
      if (!act || !deck) return;
      ({ timer: toggleTimer, notes: () => toggle("dfNotes"), grid: () => toggle("dfOverview"), present: openPresenter,
         theme: cycleTheme, help: () => toggle("dfHelp") })[act.dataset.act]();
    });
    document.body.appendChild(tour);
  }
})();
