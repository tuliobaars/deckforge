/* ============================================================================
   DeckForge presenter console — the private screen of a dual-screen setup.
   Opens the audience window (the shared screen) and drives it; shows the
   current + next slide, big speaker notes, timers, pace and time per section.
   ?deck=<path>&theme=<id>&start=<n>&back=<relative url>
   ============================================================================ */
(function () {
  "use strict";
  const DF = window.DeckForge;
  const cfg = DF.config;
  const params = DF.params;
  const html = document.documentElement;

  document.body.classList.add("df-presenter");
  document.body.insertAdjacentHTML("afterbegin", `
    <div class="df-ambient" aria-hidden="true"></div>
    <div class="df-pc">
      <header class="df-pc-top">
        <div class="df-pc-top-left">
          <a class="df-hud" id="pcBack" href="${cfg.root}index.html">← Back</a>
          <span class="df-brand"><span class="df-brand-mark sm">D</span>Presenter</span>
          <span class="df-pill" id="pcTitle">Loading…</span>
          <span class="df-hud df-conn" id="pcConn" title="Audience window status">Audience: not open</span>
        </div>
        <div class="df-pc-top-right">
          <button type="button" class="df-hud active" id="pcOpen" title="Open the shared-screen window (A)">▣ Open audience screen <kbd>A</kbd></button>
          <button type="button" class="df-hud" id="pcScreens" title="Place the audience window on your other screen (asks for permission)">⇆ Use 2nd screen</button>
          <select class="df-select" id="pcTheme" aria-label="Visual language">${DF.themeOptions("")}</select>
          <button type="button" class="df-hud" id="pcBlack" title="Black screen for the audience (B)">Black <kbd>B</kbd></button>
        </div>
      </header>
      <div class="df-pc-main">
        <div class="df-pc-left">
          <section class="df-panel">
            <div class="df-panel-head"><span id="pcNowLabel">Now</span><span id="pcNowSection"></span></div>
            <div class="df-preview" id="pcNow"></div>
          </section>
          <section class="df-panel">
            <div class="df-panel-head"><span>Up next</span><span id="pcNextLabel"></span></div>
            <div class="df-preview-next">
              <div class="df-preview" id="pcNext"></div>
              <div><div class="df-next-title" id="pcNextTitle"></div><div class="df-next-meta" id="pcNextMeta"></div></div>
            </div>
          </section>
          <section class="df-panel" style="flex:1">
            <div class="df-panel-head"><span>Time per section</span><span id="pcSecTotal"></span></div>
            <div class="df-sections" id="pcSections"></div>
          </section>
        </div>
        <div class="df-pc-right">
          <section class="df-panel" style="gap:8px">
            <div class="df-timers">
              <div class="df-timer-box is-big"><div class="lbl">Elapsed</div><div class="val" id="pcElapsed">00:00</div>
                <div class="sub"><button type="button" class="df-hud df-btn-sm" id="pcTimer">▶ Start <kbd>T</kbd></button></div></div>
              <div class="df-timer-box"><div class="lbl">Remaining</div><div class="val" id="pcRemaining">00:00</div><div class="sub" id="pcTotal"></div></div>
              <div class="df-timer-box"><div class="lbl">This slide</div><div class="val" id="pcSlideTime">00:00</div><div class="sub" id="pcSlideTarget"></div></div>
              <div class="df-timer-box"><div class="lbl">Clock</div><div class="val" id="pcClock">--:--</div><div class="sub df-pace" id="pcPace">Timer not started</div></div>
            </div>
          </section>
          <section class="df-panel">
            <div class="df-panel-head"><span id="pcNotesHead">Speaker notes</span>
              <span><button type="button" class="df-hud df-btn-sm" id="pcEditNotes" title="Edit notes (E)">✎ Edit <kbd>E</kbd></button>
                    <a class="df-hud df-btn-sm" id="pcAllNotes" title="Edit all notes side by side">All notes</a>
                    <button type="button" class="df-hud df-btn-sm" id="pcSmaller" title="Smaller notes (−)">A−</button>
                    <button type="button" class="df-hud df-btn-sm" id="pcLarger" title="Larger notes (+)">A+</button></span></div>
            <div class="df-pc-notes" id="pcNotes"></div>
          </section>
        </div>
      </div>
      <footer class="df-pc-bottom">
        <button type="button" class="df-btn" id="pcPrev">← Prev</button>
        <div class="df-strip" id="pcStrip"></div>
        <span class="df-counter" id="pcCounter">– / –</span>
        <button type="button" class="df-btn df-btn-primary" id="pcNextBtn">Next →</button>
      </footer>
    </div>
    <div class="df-callout" id="pcCallout">
      <div class="df-callout-card">
        <div class="df-kicker">Dual-screen presentation</div>
        <h2>Open the audience screen</h2>
        <p>The audience window is what you share or move to the projector (press <b>F</b> there for fullscreen).
           This console stays private: previews, notes and time per section.</p>
        <div style="display:flex; gap:8px; flex-wrap:wrap; justify-content:center">
          <button type="button" class="df-btn df-btn-primary" id="pcCalloutOpen">▣ Open audience screen</button>
          <button type="button" class="df-btn" id="pcCalloutSkip">Not now</button>
        </div>
      </div>
    </div>
    <div class="df-toast" id="pcToast" role="status"></div>
  `);
  const $ = (id) => document.getElementById(id);

  let deck = null;
  let current = 0;
  let override = null; // look forced on every slide, or null = as designed
  let black = false;
  let running = false;
  let elapsed = 0;
  let slideSpent = [];
  let sectionSpent = [];
  let timerHandle = null;
  let audienceWin = null;
  let audienceSeen = 0;
  let channel = null;
  let notesSize = parseInt(localStorage.getItem("df-notes-size") || "24", 10);
  let toastHandle = null;

  const toast = (text) => {
    const t = $("pcToast");
    t.textContent = text;
    t.classList.add("is-on");
    clearTimeout(toastHandle);
    toastHandle = setTimeout(() => t.classList.remove("is-on"), 2200);
  };

  // A safe relative "back" link (no schemes, no protocol-relative URLs).
  const back = params.get("back");
  if (back && !/^[a-z][a-z0-9+.-]*:|^\/\//i.test(back)) $("pcBack").href = back;

  // ---------------------------------------------------------------- sync
  function broadcast() {
    if (channel) channel.send({ type: "state", index: current, theme: override || "", black });
  }
  function audienceConnected() {
    return (audienceWin && !audienceWin.closed) || Date.now() - audienceSeen < 5000;
  }
  function renderConn() {
    const live = audienceConnected();
    $("pcConn").classList.toggle("is-live", live);
    $("pcConn").textContent = live ? "Audience: live" : "Audience: not open";
  }

  async function placementFeatures() {
    try {
      if (!("getScreenDetails" in window)) return null;
      const perm = await navigator.permissions.query({ name: "window-management" });
      if (perm.state !== "granted") return null;
      const details = await window.getScreenDetails();
      const other = details.screens.find((s) => s !== details.currentScreen);
      return other ? `left=${other.availLeft},top=${other.availTop},width=${other.availWidth},height=${other.availHeight}` : null;
    } catch (_) {
      return null;
    }
  }

  async function openAudience() {
    $("pcCallout").hidden = true;
    if (audienceWin && !audienceWin.closed) { audienceWin.focus(); return; }
    const url = `${DF.appUrl("player", { deck: deck.__path, role: "audience", theme: override || "" })}#${current + 1}`;
    const placed = await placementFeatures();
    audienceWin = window.open(url, "deckforge-audience", `popup=yes,${placed || "width=1280,height=760"}`);
    if (!audienceWin) { toast("Popup blocked — allow popups for this page, then press A"); return; }
    channel.addPeer(audienceWin);
    toast(placed ? "Audience screen opened on your second display" : "Audience screen opened — drag it to the shared screen and press F");
    renderConn();
  }

  async function useSecondScreen() {
    if (!("getScreenDetails" in window)) { toast("This browser cannot place windows — drag the audience window instead"); return; }
    try {
      const details = await window.getScreenDetails();
      const other = details.screens.find((s) => s !== details.currentScreen);
      if (!other) { toast("Only one screen detected"); return; }
      if (!audienceWin || audienceWin.closed) { await openAudience(); }
      if (audienceWin) {
        audienceWin.moveTo(other.availLeft, other.availTop);
        audienceWin.resizeTo(other.availWidth, other.availHeight);
        toast("Moved the audience window to the other screen");
      }
    } catch (_) {
      toast("Screen placement permission was not granted");
    }
  }

  // ---------------------------------------------------------------- rendering
  function render() {
    const slide = deck.slides[current];
    const sIdx = DF.sectionIndexOf(deck, current);
    const section = deck.sections[sIdx];
    DF.applyTheme(html, DF.lookFor(deck, slide, override), deck);
    DF.mount($("pcNow"), DF.renderSlide(deck, slide, { look: override }), deck);
    $("pcNowLabel").textContent = `Now · slide ${current + 1} of ${deck.slides.length}`;
    $("pcNowSection").textContent = section ? section.name : "";
    const nextSlide = deck.slides[current + 1];
    if (nextSlide) {
      DF.mount($("pcNext"), DF.renderSlide(deck, nextSlide, { look: override }), deck);
      $("pcNextTitle").textContent = nextSlide.title || "Untitled slide";
      const nextSec = deck.sections[DF.sectionIndexOf(deck, current + 1)];
      $("pcNextMeta").textContent = `${DF.fmtMin(DF.slideTarget(deck, current + 1))}${nextSec && nextSec !== section ? ` · new section: ${nextSec.name}` : ""}`;
      $("pcNextLabel").textContent = `slide ${current + 2}`;
    } else {
      $("pcNext").innerHTML = `<div class="df-error" style="margin:auto;padding:14px">End of presentation</div>`;
      $("pcNextTitle").textContent = "End of presentation";
      $("pcNextMeta").textContent = "";
      $("pcNextLabel").textContent = "";
    }
    const notes = $("pcNotes");
    if (!notesEditor.isEditing()) notesEditor.render();
    notes.classList.toggle("is-empty", !slide.notes);
    $("pcNotesHead").textContent = slide.notes_auto ? "Speaker notes · written by DeckForge" : slide.notes_edited ? "Speaker notes · edited" : "Speaker notes";
    notes.scrollTop = 0;
    $("pcCounter").textContent = `${current + 1} / ${deck.slides.length}`;
    document.querySelectorAll("#pcStrip button").forEach((b) => b.classList.toggle("is-current", Number(b.dataset.index) === current));
    const cur = document.querySelector("#pcStrip button.is-current");
    if (cur) cur.scrollIntoView({ block: "nearest", inline: "nearest" });
    renderTimers();
  }

  function buildStrip() {
    const strip = $("pcStrip");
    strip.innerHTML = "";
    deck.sections.forEach((section, sIdx) => {
      section.slides.forEach((i, k) => {
        const b = DF.el("button", k === 0 && sIdx > 0 ? "sec-start" : "", String(i + 1));
        b.type = "button";
        b.dataset.index = i;
        b.title = `${deck.slides[i].title || "Untitled"} · ${section.name}`;
        b.addEventListener("click", () => goTo(i));
        strip.appendChild(b);
      });
    });
  }

  function renderSections() {
    const cur = DF.sectionIndexOf(deck, current);
    const box = $("pcSections");
    if (!box.children.length) {
      deck.sections.forEach((s, i) => {
        const row = DF.el("button", "df-sec-row",
          `<span class="df-sec-name">${String(i + 1).padStart(2, "0")} · ${DF.esc(s.name)}</span><span class="df-sec-time"></span><span class="df-sec-bar"><i></i></span>`);
        row.type = "button";
        row.addEventListener("click", () => goTo(s.slides[0]));
        box.appendChild(row);
      });
    }
    [...box.children].forEach((row, i) => {
      const s = deck.sections[i];
      const spent = sectionSpent[i] || 0;
      const budget = s.budget_min * 60;
      row.classList.toggle("is-current", i === cur);
      row.classList.toggle("is-done", i < cur);
      row.classList.toggle("is-over", spent > budget && budget > 0);
      row.querySelector(".df-sec-time").textContent = `${DF.fmtClock(spent)} / ${DF.fmtClock(budget)}`;
      row.querySelector(".df-sec-bar i").style.width = `${Math.min(100, budget ? (spent / budget) * 100 : 0)}%`;
    });
    $("pcSecTotal").textContent = `${deck.sections.length} sections · ${DF.fmtMin(deck.duration_min)}`;
  }

  function renderTimers() {
    const total = deck.duration_min * 60;
    const rem = total - elapsed;
    $("pcElapsed").textContent = DF.fmtClock(elapsed);
    $("pcRemaining").textContent = DF.fmtClock(rem);
    $("pcRemaining").className = "val" + (rem <= 0 ? " is-over" : rem <= total * 0.15 ? " is-warn" : "");
    $("pcTotal").textContent = `of ${DF.fmtMin(deck.duration_min)}`;
    const target = DF.slideTarget(deck, current) * 60;
    const spent = slideSpent[current] || 0;
    $("pcSlideTime").textContent = DF.fmtClock(spent);
    $("pcSlideTime").className = "val" + (spent > target ? " is-over" : "");
    const source = { marker: "from notes", suggested: "suggested", scaled: "fitted to max" }[deck.slides[current].time_source] || "";
    $("pcSlideTarget").textContent = `target ${DF.fmtClock(target)}${source ? ` · ${source}` : ""}`;
    $("pcTimer").innerHTML = `${running ? "⏸ Pause" : elapsed ? "▶ Resume" : "▶ Start"} <kbd>T</kbd>`;
    $("pcTimer").classList.toggle("active", running);
    const pace = $("pcPace");
    if (!elapsed) {
      pace.textContent = "Timer not started";
      pace.className = "sub df-pace on";
    } else {
      let planned = 0;
      for (let i = 0; i < current; i++) planned += DF.slideTarget(deck, i) * 60;
      const plannedEnd = planned + target;
      const diff = elapsed < planned ? elapsed - planned : Math.max(0, elapsed - plannedEnd);
      if (diff > 30) { pace.textContent = `Behind by ${DF.fmtClock(diff)}`; pace.className = "sub df-pace behind"; }
      else if (diff < -30) { pace.textContent = `Ahead by ${DF.fmtClock(-diff)}`; pace.className = "sub df-pace ahead"; }
      else { pace.textContent = "On pace"; pace.className = "sub df-pace on"; }
    }
    renderSections();
  }

  // ---------------------------------------------------------------- actions
  const notesEditor = DF.notesEditor({
    host: $("pcNotes"), getDeck: () => deck, getIndex: () => current, toast,
    onSaved: () => render()
  });

  // Autosave of the presentation state: position and timing survive a reload.
  const stateKey = () => `df-presenter:${deck.__path}`;
  function persist() {
    if (!deck) return;
    localStorage.setItem(stateKey(), JSON.stringify({ index: current, elapsed, slideSpent, sectionSpent, at: Date.now() }));
  }
  function restore() {
    try {
      const st = JSON.parse(localStorage.getItem(stateKey()) || "null");
      if (!st || Date.now() - st.at > 12 * 3600 * 1000 || !st.elapsed) return false;
      elapsed = st.elapsed;
      slideSpent = st.slideSpent || [];
      sectionSpent = st.sectionSpent || [];
      if (!params.get("start")) current = Math.min(deck.slides.length - 1, st.index || 0);
      toast(`Restored your timing: ${DF.fmtClock(elapsed)} elapsed — press T to continue, R to reset`);
      return true;
    } catch (_) { return false; }
  }

  function goTo(index) {
    notesEditor.saveIfEditing();
    const next = Math.max(0, Math.min(deck.slides.length - 1, index));
    if (!running && elapsed === 0 && next > current) { toggleTimer(); toast("Timer started"); }
    current = next;
    render();
    broadcast();
    persist();
  }
  function toggleTimer() {
    running = !running;
    if (!running) persist();
    clearInterval(timerHandle);
    if (running) {
      timerHandle = setInterval(() => {
        elapsed += 1;
        slideSpent[current] = (slideSpent[current] || 0) + 1;
        const s = DF.sectionIndexOf(deck, current);
        sectionSpent[s] = (sectionSpent[s] || 0) + 1;
        renderTimers();
        if (elapsed % 5 === 0) persist();
      }, 1000);
    }
    renderTimers();
  }
  function resetTimer() {
    running = false;
    clearInterval(timerHandle);
    elapsed = 0;
    slideSpent = [];
    sectionSpent = [];
    renderTimers();
    localStorage.removeItem(stateKey());
    toast("Timer reset");
  }
  function setBlack(on) {
    black = on;
    $("pcBlack").classList.toggle("active", on);
    broadcast();
  }
  function setTheme(id) {
    override = DF.themeById(id) ? id : null;
    $("pcTheme").value = override || "";
    if (deck) render();
    broadcast();
  }
  function setNotesSize(px) {
    notesSize = Math.max(14, Math.min(48, px));
    document.documentElement.style.setProperty("--notes-size", `${notesSize}px`);
    localStorage.setItem("df-notes-size", String(notesSize));
  }

  // ---------------------------------------------------------------- events
  $("pcPrev").addEventListener("click", () => goTo(current - 1));
  $("pcNextBtn").addEventListener("click", () => goTo(current + 1));
  $("pcTimer").addEventListener("click", toggleTimer);
  $("pcElapsed").addEventListener("dblclick", resetTimer);
  $("pcBlack").addEventListener("click", () => setBlack(!black));
  $("pcOpen").addEventListener("click", openAudience);
  $("pcCalloutOpen").addEventListener("click", openAudience);
  $("pcCalloutSkip").addEventListener("click", () => { $("pcCallout").hidden = true; });
  $("pcScreens").addEventListener("click", useSecondScreen);
  $("pcTheme").addEventListener("change", () => setTheme($("pcTheme").value));
  $("pcSmaller").addEventListener("click", () => setNotesSize(notesSize - 2));
  $("pcEditNotes").addEventListener("click", () => notesEditor.edit());
  $("pcLarger").addEventListener("click", () => setNotesSize(notesSize + 2));
  document.addEventListener("keydown", (e) => {
    if (!deck || (e.target && ["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName))) return;
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    switch (e.key) {
      case "ArrowRight": case "ArrowDown": case "PageDown": case " ": e.preventDefault(); goTo(current + 1); break;
      case "ArrowLeft": case "ArrowUp": case "PageUp": e.preventDefault(); goTo(current - 1); break;
      case "Home": e.preventDefault(); goTo(0); break;
      case "End": e.preventDefault(); goTo(deck.slides.length - 1); break;
      case "t": case "T": toggleTimer(); break;
      case "r": case "R": resetTimer(); break;
      case "b": case "B": case ".": setBlack(!black); break;
      case "a": case "A": openAudience(); break;
      case "e": case "E": e.preventDefault(); notesEditor.edit(); break;
      case "+": case "=": setNotesSize(notesSize + 2); break;
      case "-": case "_": setNotesSize(notesSize - 2); break;
      case "Escape": $("pcCallout").hidden = true; break;
    }
  });
  setInterval(() => {
    const now = new Date();
    $("pcClock").textContent = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
    renderConn();
  }, 1000);

  // ---------------------------------------------------------------- boot
  (async function boot() {
    setNotesSize(notesSize);
    const path = params.get("deck");
    try {
      if (!path) throw new Error("No presentation selected.");
      deck = await DF.loadDeck(path);
    } catch (err) {
      document.querySelector(".df-pc").innerHTML = `<div class="df-error"><h2>Could not open this presentation</h2><p>${DF.esc(err.message)}</p>
        <p><a href="${cfg.root}index.html">Back to the homepage</a></p></div>`;
      $("pcCallout").hidden = true;
      return;
    }
    DF.applyLocalNotes(deck);
    $("pcAllNotes").href = DF.appUrl("notes", { deck: deck.__path, back: `presenter.html${location.search}` });
    document.title = `Presenter · ${deck.title} — DeckForge`;
    $("pcTitle").textContent = deck.title;
    const start = parseInt(params.get("start") || "1", 10);
    current = Number.isFinite(start) ? Math.max(0, Math.min(deck.slides.length - 1, start - 1)) : 0;
    restore();
    channel = DF.channel(deck.__path);
    channel.on((msg) => {
      if (msg.type === "hello") { audienceSeen = Date.now(); broadcast(); renderConn(); }
      if (msg.type === "goto" && typeof msg.index === "number" && msg.index !== current) goTo(msg.index);
      if (msg.type === "alive") audienceSeen = Date.now();
    });
    buildStrip();
    $("pcTheme").innerHTML = DF.themeOptions("", { designed: DF.styleLabel(deck.theme) });
    setTheme(params.get("theme") || "");
    DF.markOpened(deck);
  })();
})();
