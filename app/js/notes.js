/* ============================================================================
   Wizard step 2 · Notes & timing. Settings (AutoNotes mode, maximum time,
   look), a timing overview, and every slide with its thumbnail, editable notes
   and editable minutes. Everything autosaves: into the deck with the server,
   notes in this browser otherwise. ✨ Suggest / ↺ Revert per slide, export as
   Markdown or back into the .pptx.  ?deck=<path>
   ============================================================================ */
(function () {
  "use strict";
  const DF = window.DeckForge;
  const cfg = DF.config;
  const params = DF.params;
  const $ = (id) => document.getElementById(id);
  const deckPath = params.get("deck") || "";

  DF.applyTheme(document.documentElement, DF.wizard.siteLook());
  document.body.classList.add("df-site", "df-notes-page");
  DF.wizard.mount({ active: "notes", deck: deckPath });
  document.body.insertAdjacentHTML("beforeend", `
    <div class="df-ambient" aria-hidden="true"></div>
    <main class="df-page df-wizard-page">
      <div class="df-step-head">
        <div class="df-kicker">Step 2 of 3</div>
        <h1>Notes &amp; timing <span class="df-pill" id="neTitle">Loading…</span></h1>
        <p id="neHint"></p>
      </div>
      <div class="df-step-grid df-step-grid-2">
        <section class="df-panel-card" id="settingsCard" aria-labelledby="setTitle">
          <h2 id="setTitle">AutoNotes &amp; time <span class="df-save-state" id="setState"></span></h2>
          <label class="df-field">Speaker notes
            <select id="setNotes">
              <option value="missing">Keep mine, write the missing ones</option>
              <option value="all">Write new notes for every slide</option>
              <option value="off">Leave notes as they are</option>
            </select></label>
          <label class="df-field">Maximum total time (minutes, empty = no limit)
            <input id="setMax" type="number" min="1" step="any" placeholder="no limit"></label>
          <label class="df-field">Look<select id="setLook"></select></label>
        </section>
        <section class="df-panel-card" id="timingCard" aria-labelledby="timeTitle">
          <h2 id="timeTitle">Timing <span class="df-kicker" id="timeTotal"></span></h2>
          <div class="df-time-bars" id="timeBars"></div>
          <p class="df-hint">Times come from <code>[N min]</code> in your notes, the content of each slide, or your edits below —
            and shrink to fit the maximum.</p>
        </section>
      </div>
      <div class="df-ne-toolbar">
        <span class="df-save-state" id="neState" role="status">—</span>
        <button type="button" class="df-btn df-btn-sm" id="neSave" title="Save now (Ctrl/Cmd+S) — changes also save automatically">Save now</button>
        <button type="button" class="df-btn df-btn-sm" id="neMissing" title="Write notes for every empty slide">✨ Fill empty</button>
        <button type="button" class="df-btn df-btn-sm" id="neMd" title="Download all notes as Markdown">⬇ .md</button>
        <a class="df-btn df-btn-sm" id="nePptx" title="Original .pptx with these notes written in">⬇ .pptx with notes</a>
        <a class="df-btn df-btn-sm" id="nePlay">▶ Preview</a>
      </div>
      <div id="neList" class="df-ne-list"></div>
      <div class="df-step-actions">
        <a class="df-btn" id="backBtn">← Import</a>
        <span></span>
        <a class="df-btn df-btn-primary df-btn-lg" id="nextBtn">Next: Present →</a>
      </div>
    </main>
  `);

  let deck = null;
  let server = false;

  const setState = (el, text, cls = "") => { el.textContent = text; el.className = `df-save-state ${cls}`; };
  const stateLabel = (st, detail, where) => ({ dirty: ["Unsaved changes", "is-dirty"], saving: ["Saving…", ""],
    error: [`Not saved: ${detail && detail.message}`, "is-error"] }[st] || [where === "browser" ? "Saved in this browser ✓" : "All changes saved ✓", "is-saved"]);
  const badge = (s) => s.notes_edited ? `<span class="df-badge is-edited">${s.__local ? "edited · this browser" : "edited"}</span>`
    : s.notes_auto ? `<span class="df-badge is-auto">AutoNotes</span>`
    : s.notes ? `<span class="df-badge">from the .pptx</span>` : `<span class="df-badge is-empty">empty</span>`;
  const grow = (ta) => { ta.style.height = "auto"; ta.style.height = `${Math.max(120, ta.scrollHeight + 4)}px`; };

  // ---------------------------------------------------------------- autosavers
  const notesSaver = DF.autosaver({
    delay: 900,
    save: async (updates) => {
      const res = await DF.saveNotes(deck, updates);
      Object.keys(updates).forEach((i) => refreshRow(Number(i)));
      if (res.where === "server") renderTiming(); // note length feeds the suggested time
      return res;
    },
    onState: (st, detail) => { const [t, c] = stateLabel(st, detail, detail && detail.where); setState($("neState"), t, c); }
  });
  const timesSaver = DF.autosaver({
    delay: 700,
    save: async (updates) => {
      const data = await DF.api(`api/decks/${deckPath}/times`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ updates }) });
      applyTiming(data);
      return { where: "server" };
    },
    onState: (st, detail) => { const [t, c] = stateLabel(st, detail); setState($("neState"), t, c); }
  });
  const settingsSaver = DF.autosaver({
    delay: 600,
    save: async (settings) => {
      const data = await DF.api(`api/decks/${deckPath}/settings`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(settings) });
      deck = await DF.loadDeck(deckPath); // notes and times may all have changed
      DF.applyLocalNotes(deck);
      build();
      return data;
    },
    onState: (st, detail) => { const [t, c] = stateLabel(st, detail); setState($("setState"), t, c); }
  });

  // ---------------------------------------------------------------- timing
  function applyTiming(data) {
    data.slides.forEach((t) => Object.assign(deck.slides[t.index], t));
    data.sections.forEach((sec, i) => { deck.sections[i].budget_min = sec.budget_min; });
    deck.duration_min = data.duration_min;
    deck.slides.forEach((_, i) => refreshRow(i));
    renderTiming();
  }
  function renderTiming() {
    const max = deck.max_minutes;
    const total = deck.duration_min;
    $("timeTotal").textContent = `· ${DF.fmtMin(total)} planned${max ? ` of ${DF.fmtMin(max)} max` : ""}`;
    const scale = Math.max(total, max || 0) || 1;
    const row = (name, minutes, cls = "") => `
      <div class="df-time-row ${cls}"><span class="df-time-name">${DF.esc(name)}</span>
        <span class="df-time-bar"><i style="width:${Math.min(100, (minutes / scale) * 100)}%"></i></span>
        <span class="df-time-val">${DF.fmtMin(minutes)}</span></div>`;
    $("timeBars").innerHTML = deck.sections.map((sec) => row(sec.name, sec.budget_min)).join("")
      + row("Total", total, "is-total") + (max ? row("Maximum", max, "is-max") : "");
  }

  // ---------------------------------------------------------------- rows
  function rowHtml(i) {
    const s = deck.slides[i];
    const prev = deck.slides[i - 1];
    const next = deck.slides[i + 1];
    return `
      <article class="df-ne-row" data-index="${i}">
        <div class="df-ne-left">
          <div class="df-ne-thumb"></div>
          <div class="df-ne-meta">
            <strong>${i + 1}. ${DF.esc(s.title || "Untitled")}</strong>
            <label class="df-ne-time-label">Minutes
              <input class="df-ne-time" type="number" min="0.25" max="120" step="0.25" value="${DF.slideTarget(deck, i)}" ${server ? "" : "disabled"}
                     aria-label="Minutes for slide ${i + 1}"></label>
            <span class="df-ne-source"></span>
            <span class="df-ne-badge">${badge(s)}</span>
          </div>
        </div>
        <div class="df-ne-right">
          <div class="df-ne-context">${prev ? `← ${DF.esc(prev.title || "previous")}` : "Opening slide"}<span>${next ? `${DF.esc(next.title || "next")} →` : "Last slide"}</span></div>
          <textarea class="df-ne-text" aria-label="Speaker notes for slide ${i + 1}" spellcheck="true"></textarea>
          <div class="df-ne-actions">
            <button type="button" class="df-btn df-btn-sm df-btn-ghost" data-act="suggest" ${DF.canSaveNotes(deck) ? "" : "disabled title=\"Needs the DeckForge server\""}>✨ Suggest</button>
            <button type="button" class="df-btn df-btn-sm df-btn-ghost" data-act="revert" ${s.notes_edited ? "" : "disabled"}>↺ Revert to original</button>
          </div>
        </div>
      </article>`;
  }
  const SOURCE = { marker: "from [N min] in the notes", suggested: "suggested from the content", scaled: "fitted to the maximum", edited: "set by you" };

  function build() {
    $("neList").innerHTML = deck.sections.map((sec) => `
      <section class="df-ne-section"><h2>${DF.esc(sec.name)} <span>${sec.slides.length} slides</span></h2>
        ${sec.slides.map(rowHtml).join("")}</section>`).join("");
    document.querySelectorAll(".df-ne-row").forEach((row) => {
      const i = Number(row.dataset.index);
      const ta = row.querySelector("textarea");
      ta.value = deck.slides[i].notes || "";
      grow(ta);
      ta.addEventListener("input", () => { grow(ta); notesSaver.schedule({ [i]: ta.value }); });
      const time = row.querySelector(".df-ne-time");
      time.addEventListener("input", () => {
        const v = parseFloat(time.value);
        if (Number.isFinite(v) && v > 0) timesSaver.schedule({ [i]: v });
      });
      refreshRow(i);
      DF.mount(row.querySelector(".df-ne-thumb"), DF.renderSlide(deck, deck.slides[i]), deck);
    });
    renderTiming();
  }

  function refreshRow(i) {
    const row = document.querySelector(`.df-ne-row[data-index="${i}"]`);
    if (!row) return;
    const s = deck.slides[i];
    row.querySelector(".df-ne-badge").innerHTML = badge(s);
    row.querySelector('[data-act="revert"]').disabled = !s.notes_edited;
    row.querySelector(".df-ne-source").textContent = SOURCE[s.time_source] || "";
    const time = row.querySelector(".df-ne-time");
    if (document.activeElement !== time) time.value = DF.slideTarget(deck, i);
    const ta = row.querySelector("textarea");
    if (document.activeElement !== ta) { ta.value = s.notes || ""; grow(ta); }
  }

  $("neList").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    const row = btn.closest(".df-ne-row");
    const i = Number(row.dataset.index);
    const ta = row.querySelector("textarea");
    if (btn.dataset.act === "suggest") {
      btn.disabled = true;
      try { ta.value = await DF.suggestNotes(deck, i); grow(ta); notesSaver.schedule({ [i]: ta.value }); await notesSaver.flush(); } catch (err) { DF.toast(err.message); }
      btn.disabled = false;
    }
    if (btn.dataset.act === "revert") {
      await notesSaver.flush();
      try {
        await DF.saveNotes(deck, { [i]: null });
        refreshRow(i);
        DF.toast(`Slide ${i + 1}: original notes restored`);
      } catch (err) { DF.toast(err.message); }
    }
  });

  // ---------------------------------------------------------------- toolbar & settings
  $("neSave").addEventListener("click", () => { notesSaver.flush(); timesSaver.flush(); settingsSaver.flush(); });
  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "s") { e.preventDefault(); notesSaver.flush(); timesSaver.flush(); }
  });
  window.addEventListener("beforeunload", (e) => {
    if (notesSaver.hasPending() || timesSaver.hasPending() || settingsSaver.hasPending()) {
      notesSaver.flush(); timesSaver.flush(); settingsSaver.flush();
      e.preventDefault();
      e.returnValue = "";
    }
  });
  $("neMissing").addEventListener("click", async () => {
    if (!DF.canSaveNotes(deck)) { DF.toast("Writing notes needs the DeckForge server."); return; }
    const empty = deck.slides.map((s, i) => (!(s.notes || "").trim() ? i : -1)).filter((i) => i >= 0);
    if (!empty.length) { DF.toast("Every slide already has notes"); return; }
    for (const i of empty) {
      const ta = document.querySelector(`.df-ne-row[data-index="${i}"] textarea`);
      ta.value = await DF.suggestNotes(deck, i);
      grow(ta);
      notesSaver.schedule({ [i]: ta.value });
    }
    await notesSaver.flush();
    DF.toast(`Wrote notes for ${empty.length} slide${empty.length > 1 ? "s" : ""}`);
  });
  $("neMd").addEventListener("click", () => {
    const blob = new Blob([DF.notesMarkdown(deck)], { type: "text/markdown" });
    const a = DF.el("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${deck.id}-notes.md`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  });
  $("setNotes").addEventListener("change", () => settingsSaver.schedule({ notes: $("setNotes").value }));
  $("setMax").addEventListener("input", () => {
    const v = parseFloat($("setMax").value);
    settingsSaver.schedule({ max_minutes: Number.isFinite(v) && v > 0 ? v : 0 });
  });
  $("setLook").addEventListener("change", () => settingsSaver.schedule({ theme: $("setLook").value }));

  // ---------------------------------------------------------------- boot
  (async function boot() {
    try {
      deck = await DF.loadDeck(deckPath);
    } catch (err) {
      $("neList").innerHTML = `<div class="df-error"><h2>Choose a presentation first</h2><p>${DF.esc(err.message)}</p>
        <p><a href="${DF.wizard.stepUrl("import")}">Go to step 1 · Import</a></p></div>`;
      return;
    }
    server = DF.canSaveNotes(deck) && (await DF.wizard.serverUp());
    DF.applyLocalNotes(deck);
    document.title = `Step 2 · Notes & timing · ${deck.title} — DeckForge`;
    $("neTitle").textContent = deck.title;
    const look = params.get("theme");
    $("nePlay").href = DF.appUrl("player", Object.assign({ deck: deck.__path }, look ? { theme: look } : {}));
    $("backBtn").href = DF.appUrl("import", { deck: deck.__path });
    $("nextBtn").href = DF.appUrl("present", Object.assign({ deck: deck.__path }, look ? { theme: look } : {}));
    $("nextBtn").addEventListener("click", async (e) => {
      e.preventDefault();
      await Promise.all([notesSaver.flush(), timesSaver.flush(), settingsSaver.flush()]);
      DF.wizard.tour.continueOn("present");
      location.href = $("nextBtn").href;
    });
    $("setNotes").value = (deck.settings && deck.settings.notes) || "missing";
    $("setMax").value = deck.max_minutes || "";
    $("setLook").innerHTML = DF.themeOptions(deck.theme, { modes: true });
    $("setLook").value = deck.theme;
    ["setNotes", "setMax", "setLook"].forEach((id) => { $(id).disabled = !server; });
    const pptx = $("nePptx");
    if (server) pptx.href = `${cfg.root}api/decks/${deck.__path}/with-notes.pptx`;
    else { pptx.classList.add("is-disabled"); pptx.title = "Needs the DeckForge server"; }
    $("neHint").textContent = server
      ? "AutoNotes wrote bullet points from each slide and its neighbours. Edit anything — notes, minutes and settings save automatically."
      : "Opened without the server: note edits are kept in this browser; settings and minutes need `python -m deckforge serve`.";
    build();
    setState($("neState"), server ? "All changes saved ✓" : "Edits are kept in this browser", "is-saved");

    DF.wizard.tour.register("notes", [
      { target: "#settingsCard", title: "AutoNotes and a time limit", text: "Choose whether DeckForge writes the missing notes or all of them, and set a maximum total time — suggested times shrink to fit. Changes save automatically." },
      { target: ".df-ne-text", title: "Edit any note", text: "Notes are bullet points built from the slide, the previous and the next slide. Type away — it autosaves." },
      { target: ".df-ne-time", title: "Adjust a slide's minutes", text: "The sections and the total update right away." },
      { target: "#neState", title: "Autosave status", text: "Shows whether everything is saved. Ctrl/Cmd+S saves immediately." },
      { target: "#nextBtn", title: "On to presenting", text: "Your notes and times travel with the presentation.", waitFor: "df:never", waitLabel: "Click “Next” →" }
    ]);
  })();
})();
