/* ============================================================================
   DeckForge notes editor — every slide with its thumbnail and an editable
   notes box. Autosaves (server: into the deck; file://: in this browser),
   Save all with Ctrl/Cmd+S, per-slide ✨ Suggest (from the slide and its
   neighbours) and ↺ Revert, export as Markdown or back into the .pptx.
   ?deck=<path>&back=<relative url>
   ============================================================================ */
(function () {
  "use strict";
  const DF = window.DeckForge;
  const cfg = DF.config;
  const params = DF.params;
  const $ = (id) => document.getElementById(id);

  document.body.classList.add("df-notes-page");
  document.body.insertAdjacentHTML("afterbegin", `
    <div class="df-ambient" aria-hidden="true"></div>
    <div class="df-page df-notes-wrap">
      <header class="df-page-head">
        <div class="df-page-head-left">
          <a class="df-hud" id="neBack" href="${cfg.root}index.html">← Back</a>
          <span class="df-brand"><span class="df-brand-mark sm">D</span>Notes editor</span>
          <span class="df-pill" id="neTitle">Loading…</span>
        </div>
        <div class="df-page-head-right">
          <span class="df-save-state" id="neState" role="status">—</span>
          <button type="button" class="df-btn df-btn-primary df-btn-sm" id="neSave" title="Save all (Ctrl/Cmd+S)">Save all</button>
          <button type="button" class="df-btn df-btn-sm" id="neMissing" title="Write notes for every empty slide">✨ Fill empty</button>
          <button type="button" class="df-btn df-btn-sm" id="neMd" title="Download all notes as Markdown">⬇ .md</button>
          <a class="df-btn df-btn-sm" id="nePptx" title="Original .pptx with these notes written in">⬇ .pptx with notes</a>
          <a class="df-btn df-btn-sm" id="nePlay">▶ Open</a>
          <a class="df-btn df-btn-sm" id="nePresent">🖥 Present</a>
        </div>
      </header>
      <p class="df-hint" id="neHint"></p>
      <div id="neList" class="df-ne-list"></div>
    </div>
    <div class="df-toast" id="neToast" role="status"></div>
  `);

  let deck = null;
  const dirty = new Map(); // index -> text
  let saveTimer = null;
  let saving = false;
  let toastHandle = null;

  const toast = (text) => {
    const t = $("neToast");
    t.textContent = text;
    t.classList.add("is-on");
    clearTimeout(toastHandle);
    toastHandle = setTimeout(() => t.classList.remove("is-on"), 2000);
  };
  const setState = (text, cls = "") => { $("neState").textContent = text; $("neState").className = `df-save-state ${cls}`; };
  const badge = (s) => s.notes_edited ? `<span class="df-badge is-edited">${s.__local ? "edited · this browser" : "edited"}</span>`
    : s.notes_auto ? `<span class="df-badge is-auto">written by DeckForge</span>`
    : s.notes ? `<span class="df-badge">from the .pptx</span>` : `<span class="df-badge is-empty">empty</span>`;
  const grow = (ta) => { ta.style.height = "auto"; ta.style.height = `${Math.max(120, ta.scrollHeight + 4)}px`; };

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
            <span>${DF.fmtMin(DF.slideTarget(deck, i))} · ${DF.esc(s.layout)}</span>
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

  function build() {
    const list = $("neList");
    list.innerHTML = deck.sections.map((sec) => `
      <section class="df-ne-section"><h2>${DF.esc(sec.name)} <span>${sec.slides.length} slides · ${DF.fmtMin(sec.budget_min)}</span></h2>
        ${sec.slides.map(rowHtml).join("")}</section>`).join("");
    list.querySelectorAll(".df-ne-row").forEach((row) => {
      const i = Number(row.dataset.index);
      const ta = row.querySelector("textarea");
      ta.value = deck.slides[i].notes || "";
      grow(ta);
      ta.addEventListener("input", () => {
        grow(ta);
        dirty.set(i, ta.value);
        setState("Unsaved changes", "is-dirty");
        clearTimeout(saveTimer);
        saveTimer = setTimeout(saveAll, 1200);
      });
      DF.mount(row.querySelector(".df-ne-thumb"), DF.renderSlide(deck, deck.slides[i]), deck);
    });
  }

  function refreshRow(i) {
    const row = document.querySelector(`.df-ne-row[data-index="${i}"]`);
    if (!row) return;
    const s = deck.slides[i];
    row.querySelector(".df-ne-badge").innerHTML = badge(s);
    row.querySelector('[data-act="revert"]').disabled = !s.notes_edited;
    row.querySelector(".df-ne-meta span").textContent = `${DF.fmtMin(DF.slideTarget(deck, i))} · ${s.layout}`;
    const ta = row.querySelector("textarea");
    if (!dirty.has(i) && document.activeElement !== ta) { ta.value = s.notes || ""; grow(ta); }
  }

  async function saveAll() {
    clearTimeout(saveTimer);
    if (saving || !dirty.size) { if (!dirty.size) setState(savedLabel(), "is-saved"); return; }
    saving = true;
    const updates = Object.fromEntries(dirty);
    dirty.clear();
    setState("Saving…");
    try {
      const res = await DF.saveNotes(deck, updates);
      Object.keys(updates).forEach((i) => refreshRow(Number(i)));
      setState(res.where === "server" ? "All changes saved" : "Saved in this browser", "is-saved");
    } catch (err) {
      Object.entries(updates).forEach(([i, t]) => { if (!dirty.has(Number(i))) dirty.set(Number(i), t); });
      setState(`Not saved: ${err.message}`, "is-error");
    } finally {
      saving = false;
      if (dirty.size) saveTimer = setTimeout(saveAll, 800);
    }
  }
  const savedLabel = () => (DF.canSaveNotes(deck) ? "All changes saved" : "Edits are kept in this browser");

  $("neList").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    const row = btn.closest(".df-ne-row");
    const i = Number(row.dataset.index);
    const ta = row.querySelector("textarea");
    if (btn.dataset.act === "suggest") {
      btn.disabled = true;
      try {
        ta.value = await DF.suggestNotes(deck, i);
        grow(ta);
        dirty.set(i, ta.value);
        await saveAll();
      } catch (err) { toast(err.message); }
      btn.disabled = false;
    }
    if (btn.dataset.act === "revert") {
      dirty.delete(i);
      try {
        await DF.saveNotes(deck, { [i]: null });
        ta.value = deck.slides[i].notes || "";
        grow(ta);
        refreshRow(i);
        toast(`Slide ${i + 1}: original notes restored`);
      } catch (err) { toast(err.message); }
    }
  });

  $("neSave").addEventListener("click", saveAll);
  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "s") { e.preventDefault(); saveAll(); }
  });
  window.addEventListener("beforeunload", (e) => { if (dirty.size) { e.preventDefault(); e.returnValue = ""; } });

  $("neMissing").addEventListener("click", async () => {
    if (!DF.canSaveNotes(deck)) { toast("Writing notes needs the DeckForge server."); return; }
    const empty = deck.slides.map((s, i) => (!(s.notes || "").trim() ? i : -1)).filter((i) => i >= 0);
    if (!empty.length) { toast("Every slide already has notes"); return; }
    for (const i of empty) {
      const ta = document.querySelector(`.df-ne-row[data-index="${i}"] textarea`);
      ta.value = await DF.suggestNotes(deck, i);
      grow(ta);
      dirty.set(i, ta.value);
    }
    await saveAll();
    toast(`Wrote notes for ${empty.length} slide${empty.length > 1 ? "s" : ""}`);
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

  (async function boot() {
    const back = params.get("back");
    if (back && !/^[a-z][a-z0-9+.-]*:|^\/\//i.test(back)) $("neBack").href = back;
    try {
      deck = await DF.loadDeck(params.get("deck") || "");
    } catch (err) {
      $("neList").innerHTML = `<div class="df-error"><h2>Could not open this presentation</h2><p>${DF.esc(err.message)}</p></div>`;
      return;
    }
    DF.applyLocalNotes(deck);
    DF.applyTheme(document.documentElement, "neue-light", deck);
    document.title = `Notes · ${deck.title} — DeckForge`;
    $("neTitle").textContent = deck.title;
    $("nePlay").href = DF.appUrl("player", { deck: deck.__path });
    $("nePresent").href = DF.appUrl("presenter", { deck: deck.__path, back: `notes.html${location.search}` });
    const server = DF.canSaveNotes(deck);
    const pptx = $("nePptx");
    if (server) pptx.href = `${cfg.root}api/decks/${deck.__path}/with-notes.pptx`;
    else { pptx.classList.add("is-disabled"); pptx.title = "Needs the DeckForge server"; }
    $("neHint").textContent = server
      ? "Edits save automatically into the presentation. Suggestions use the slide, the previous and the next slide."
      : "Opened without the server: edits are kept in this browser. Start `python -m deckforge serve` to save them into the deck.";
    build();
    setState(savedLabel(), "is-saved");
  })();
})();
