/* ============================================================================
   DeckForge wizard: the step bar shared by the homepage and the three wizard
   pages (1 Import · 2 Notes & timing · 3 Present), the interactive tutorial
   (spotlight + explanation, waits for the user where it makes sense, continues
   across pages) and the session look of the site.
   ============================================================================ */
(function () {
  "use strict";
  const DF = window.DeckForge;
  const W = (DF.wizard = {});

  const STEPS = [
    { id: "import", n: 1, label: "Import", sub: "file & look", page: "import" },
    { id: "notes", n: 2, label: "Notes & timing", sub: "review, edit, time", page: "notes" },
    { id: "present", n: 3, label: "Present", sub: "two screens & share", page: "present" }
  ];

  /** The look of the site for this session (the homepage picks a random one). */
  W.siteLook = (fresh = false) => {
    const looks = DF.LOOKS.filter((l) => l.slide).map((l) => l.id);
    const pinned = DF.params.get("look");
    if (looks.includes(pinned)) { sessionStorage.setItem("df-site-look", pinned); return pinned; }
    const saved = sessionStorage.getItem("df-site-look");
    if (!fresh && looks.includes(saved)) return saved;
    const pick = looks[Math.floor(Math.random() * looks.length)];
    sessionStorage.setItem("df-site-look", pick);
    return pick;
  };

  W.serverUp = (() => {
    let promise = null;
    return () => (promise = promise || (DF.isServer ? DF.api("api/health").then(() => true, () => false) : Promise.resolve(false)));
  })();

  W.stepUrl = (page, deck) => (page === "home" ? `${DF.config.root}index.html` : DF.appUrl(page, deck ? { deck } : {}));

  /** Insert the step bar at the top of the page. */
  W.mount = ({ active, deck = null, lookSelect = false }) => {
    const idx = STEPS.findIndex((s) => s.id === active);
    const steps = STEPS.map((s, i) => {
      const cls = ["df-step-link", i === idx ? "is-active" : "", idx >= 0 && i < idx ? "is-done" : ""].join(" ").trim();
      const needsDeck = s.id !== "import" && !deck;
      const body = `<span class="df-step-n">${idx >= 0 && i < idx ? "✓" : s.n}</span><span class="df-step-text"><b>${s.label}</b><small>${s.sub}</small></span>`;
      return needsDeck
        ? `<span class="${cls} is-disabled" title="Choose a presentation in step 1 first" aria-disabled="true">${body}</span>`
        : `<a class="${cls}" href="${W.stepUrl(s.page, deck)}" ${i === idx ? 'aria-current="step"' : ""}>${body}</a>`;
    }).join('<span class="df-step-sep" aria-hidden="true"></span>');
    const bar = DF.el("header", "df-wizard", `
      <a class="df-brand${active === "home" ? " is-active" : ""}" href="${W.stepUrl("home")}" title="Homepage"><span class="df-brand-mark">D</span><span>DeckForge</span></a>
      <nav class="df-steps" aria-label="Wizard steps">${steps}</nav>
      <div class="df-wizard-right">
        <span class="df-status" id="wzStatus">●</span>
        ${lookSelect ? '<select class="df-select" id="wzLook" aria-label="Look of this page" title="Look of this page"></select>' : ""}
        <button type="button" class="df-hud" id="wzTour" title="Interactive tutorial">? Tutorial</button>
      </div>`);
    document.body.prepend(bar);
    W.serverUp().then((up) => {
      const st = document.getElementById("wzStatus");
      st.textContent = up ? "● Server connected" : "● Offline (read-only)";
      st.className = `df-status ${up ? "is-live" : "is-off"}`;
    });
    document.getElementById("wzTour").addEventListener("click", () => W.tour.start());
    if (lookSelect) {
      const sel = document.getElementById("wzLook");
      sel.innerHTML = DF.themeOptions(document.documentElement.dataset.theme, { pptx: false });
      sel.addEventListener("change", () => {
        sessionStorage.setItem("df-site-look", sel.value);
        DF.applyTheme(document.documentElement, sel.value);
      });
    }
    return bar;
  };

  // --------------------------------------------------------------------------
  // Interactive tutorial: a sequence of spotlighted steps per page. State lives in
  // sessionStorage so the tour continues when a step navigates to the next page.
  // --------------------------------------------------------------------------
  const KEY = "df-tour";
  const tour = (W.tour = {});
  const state = () => { try { return JSON.parse(sessionStorage.getItem(KEY) || "null"); } catch (_) { return null; } };
  const save = (st) => (st ? sessionStorage.setItem(KEY, JSON.stringify(st)) : sessionStorage.removeItem(KEY));

  tour.active = () => Boolean(state());
  /** Start from step 1 (import page). */
  tour.start = () => {
    save({ page: "import", step: 0 });
    const here = location.pathname.split("/").pop();
    if (here === "import.html") tour.resume();
    else location.href = W.stepUrl("import");
  };
  /** Continue the tour on another page (call right before navigating there). */
  tour.continueOn = (page) => { if (state()) save({ page, step: 0 }); };
  tour.stop = () => { save(null); teardown(); };

  let pageSteps = {};
  let layer = null;
  let cleanup = [];
  tour.register = (page, steps) => {
    pageSteps[page] = steps;
    if (DF.params.get("tour") === "1" && !state()) save({ page, step: 0 });
    tour.resume();
  };
  tour.resume = () => {
    const st = state();
    if (!st || !pageSteps[st.page]) return;
    setTimeout(() => show(st.page, st.step), 350);
  };

  function teardown() {
    cleanup.forEach((fn) => fn());
    cleanup = [];
    if (layer) layer.remove();
    layer = null;
  }

  function place(target, spot, card) {
    const pad = 8;
    if (!target) {
      spot.style.cssText = "left:50%;top:50%;width:0;height:0;";
      card.style.left = `${Math.max(16, (innerWidth - card.offsetWidth) / 2)}px`;
      card.style.top = `${Math.max(16, (innerHeight - card.offsetHeight) / 2)}px`;
      return;
    }
    const r = target.getBoundingClientRect();
    Object.assign(spot.style, { left: `${r.left - pad}px`, top: `${r.top - pad}px`, width: `${r.width + pad * 2}px`, height: `${r.height + pad * 2}px` });
    const below = r.bottom + 14 + card.offsetHeight < innerHeight;
    const top = below ? r.bottom + 14 : Math.max(12, r.top - card.offsetHeight - 14);
    const left = Math.min(Math.max(12, r.left), innerWidth - card.offsetWidth - 12);
    Object.assign(card.style, { left: `${left}px`, top: `${top}px` });
  }

  function show(page, i) {
    teardown();
    const steps = pageSteps[page];
    const step = steps[i];
    if (!step) return;
    save({ page, step: i });
    const target = typeof step.target === "function" ? step.target() : step.target ? document.querySelector(step.target) : null;
    if (target) target.scrollIntoView({ block: "center" });
    const pageIndex = ["import", "notes", "present"].indexOf(page);
    layer = DF.el("div", "df-tour-layer", `
      <div class="df-tour-spot"></div>
      <div class="df-tour-card" role="dialog" aria-live="polite" aria-label="Tutorial">
        <div class="df-kicker">Tutorial · step ${pageIndex + 1} of 3 · ${i + 1}/${steps.length}</div>
        <h4>${DF.esc(step.title)}</h4>
        <p>${step.text}</p>
        <div class="df-tour-actions">
          <button type="button" class="df-btn df-btn-ghost df-btn-sm" data-t="skip">End tutorial</button>
          <span></span>
          ${i > 0 ? '<button type="button" class="df-btn df-btn-sm" data-t="back">Back</button>' : ""}
          ${step.waitFor ? `<span class="df-tour-wait">${DF.esc(step.waitLabel || "Do it to continue…")}</span>`
            : `<button type="button" class="df-btn df-btn-primary df-btn-sm" data-t="next">${i === steps.length - 1 && !step.nextPage ? "Finish" : "Next"}</button>`}
        </div>
      </div>`);
    document.body.appendChild(layer);
    const spot = layer.querySelector(".df-tour-spot");
    const card = layer.querySelector(".df-tour-card");
    const reposition = () => place(target, spot, card);
    reposition();
    addEventListener("resize", reposition);
    addEventListener("scroll", reposition, true);
    cleanup.push(() => { removeEventListener("resize", reposition); removeEventListener("scroll", reposition, true); });
    const next = () => {
      if (i + 1 < steps.length) show(page, i + 1);
      else if (step.nextPage) { tour.continueOn(step.nextPage); teardown(); step.onNext && step.onNext(); }
      else { tour.stop(); DF.toast && DF.toast("Tutorial finished — restart it any time from the top bar"); }
    };
    layer.addEventListener("click", (e) => {
      const act = e.target.closest("[data-t]");
      if (!act) return;
      if (act.dataset.t === "skip") tour.stop();
      if (act.dataset.t === "back") show(page, i - 1);
      if (act.dataset.t === "next") { step.onNext && !step.nextPage && step.onNext(); next(); }
    });
    if (step.waitFor) {
      const done = () => setTimeout(next, 250);
      document.addEventListener(step.waitFor, done, { once: true });
      cleanup.push(() => document.removeEventListener(step.waitFor, done));
    }
    const onKey = (e) => {
      if (e.key === "Escape") tour.stop();
      if (e.key === "Enter" && !step.waitFor && !["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) { e.preventDefault(); next(); }
    };
    document.addEventListener("keydown", onKey);
    cleanup.push(() => document.removeEventListener("keydown", onKey));
  }
})();
