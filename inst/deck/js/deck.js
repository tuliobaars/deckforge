/* ============================================================================
   DeckForge Presentation Engine — Presenter Baars · Acme Corp
   Standalone HTML Demos + Live Shiny Launcher + Native Mandarin Audio +
   Celestial Sky Morpher + Animated Mobile Portability Showcase
   ============================================================================ */
(function () {
  "use strict";

  const slides = Array.from(document.querySelectorAll(".slide"));
  const root = document.documentElement;
  const topbar = document.getElementById("deckTopbar");
  const eraLabel = document.getElementById("eraLabel");
  const trackBadge = document.getElementById("trackBadge");
  const slideCounter = document.getElementById("slideCounter");
  const slideBudget = document.getElementById("slideBudget");
  const progressFill = document.getElementById("progressFill");
  const btnPrev = document.getElementById("btnPrev");
  const btnNext = document.getElementById("btnNext");
  const btnOverview = document.getElementById("btnOverview");
  const btnNotes = document.getElementById("btnNotes");
  const btnTimer = document.getElementById("btnTimer");
  const btnFullscreen = document.getElementById("btnFullscreen");

  // Theatre modal
  const theatre = document.getElementById("theatre");
  const theatreTitle = document.getElementById("theatreTitle");
  const theatreBadge = document.getElementById("theatreBadge");
  const theatreBody = document.getElementById("theatreBody");
  const theatrePopout = document.getElementById("theatrePopout");
  const theatreClose = document.getElementById("theatreClose");

  // Overview & Notes
  const overviewModal = document.getElementById("overviewModal");
  const overviewGrid = document.getElementById("overviewGrid");
  const overviewClose = document.getElementById("overviewClose");
  const notesDrawer = document.getElementById("notesDrawer");
  const notesMeta = document.getElementById("notesMeta");
  const notesBody = document.getElementById("notesBody");
  const notesClose = document.getElementById("notesClose");

  const skyCaption = document.getElementById("skyTimeCaption");

  let current = 0;
  let acCycleInterval = null;
  let phoneCycleInterval = null;
  let pendingLiveAppId = null;

  const DARK_PHASES = new Set([
    "lumen-twilight", "leisure-divider", "neue-dark", "neue-emerald",
    "lumen-quant", "acontecer-dusk", "stage-amber",
    "ac-dusk", "ac-night", "finale", "qa"
  ]);

  const SKY_LABELS = {
    "ac-day":    "12:00 · Daylight · Sun at Zenith",
    "ac-golden": "16:45 · Golden Hour · Warm Low Sun",
    "ac-sunset": "18:10 · Sunset · Sun Kisses Horizon",
    "ac-dusk":   "19:05 · Dusk · Crescent Rising",
    "ac-night":  "21:30 · Night · Starlight Sky"
  };

  const PHASE_SWATCH = {
    "pptx-cover":      "linear-gradient(90deg, #ff671f, #eb3300, #ff9e1b)",
    "pptx-agenda":     "linear-gradient(90deg, #ff671f, #ff9e1b, #ffffff)",
    "pptx-content":    "linear-gradient(90deg, #0e8f83, #ff671f, #6c1d45)",
    "lumen-paper":     "linear-gradient(90deg, #f8f7f3, #0a62c9, #7c3aed)",
    "lumen-day":       "linear-gradient(90deg, #fbfbfd, #0071e3, #7c3aed)",
    "neue-bridge":     "linear-gradient(90deg, #f3f6f6, #0e8f83, #3a62c9)",
    "neue-light":      "linear-gradient(90deg, #f3f5f6, #0e8f83, #b4572c)",
    "neue-dark":       "linear-gradient(90deg, #0c1116, #22b8a8, #60a5fa)",
    "neue-emerald":    "linear-gradient(90deg, #091214, #10b981, #0ea5e9)",
    "lumen-quant":     "linear-gradient(90deg, #080915, #6366f1, #ec4899)",
    "leisure-divider": "linear-gradient(90deg, #111827, #f5a524, #06b6d4)",
    "lumen-twilight":  "linear-gradient(90deg, #111827, #1db954, #06b6d4)",
    "lumen-polyglot":  "linear-gradient(90deg, #f6e7dc, #ea580c, #db2777)",
    "acontecer-dusk":  "linear-gradient(90deg, #201835, #ffb224, #bf5af2)",
    "stage-amber":     "linear-gradient(90deg, #0b0d14, #f5a524, #ff375f)",
    "ac-golden":       "linear-gradient(90deg, #f6e8cf, #f59e0b, #ff7a45)",
    "finale":          "linear-gradient(90deg, #ff671f, #7c3aed, #10b981)",
    "qa":              "linear-gradient(90deg, #10b981, #ff671f, #3b82f6)"
  };

  function applyPhase(phase) {
    root.setAttribute("data-phase", phase);
    root.setAttribute("data-dark", DARK_PHASES.has(phase) ? "true" : "false");
    if (skyCaption && SKY_LABELS[phase]) {
      skyCaption.textContent = SKY_LABELS[phase];
    }
  }

  function goTo(index, pushHash = true) {
    const next = Math.max(0, Math.min(slides.length - 1, index));
    if (acCycleInterval) { clearInterval(acCycleInterval); acCycleInterval = null; }
    if (phoneCycleInterval) { clearInterval(phoneCycleInterval); phoneCycleInterval = null; }

    slides.forEach((s, i) => {
      s.classList.toggle("is-active", i === next);
      s.classList.toggle("is-prev", i < next);
      s.setAttribute("aria-hidden", i === next ? "false" : "true");
    });

    current = next;
    const active = slides[current];
    const phase = active.dataset.phase || "pptx-cover";
    applyPhase(phase);

    topbar.classList.toggle("is-hidden", phase === "pptx-cover");
    eraLabel.textContent = active.dataset.era || "DeckForge";

    const track = active.dataset.track || "";
    if (trackBadge) {
      if (track === "work") {
        trackBadge.textContent = "PART I · WORK";
        trackBadge.className = "track-badge is-work";
        trackBadge.style.display = "inline-flex";
      } else if (track === "leisure") {
        trackBadge.textContent = "PART II · AFTER-HOURS LAB";
        trackBadge.className = "track-badge is-leisure";
        trackBadge.style.display = "inline-flex";
      } else {
        trackBadge.style.display = "none";
      }
    }

    slideCounter.textContent = `${current + 1} / ${slides.length}`;
    slideBudget.textContent = active.dataset.time ? `Target · ${active.dataset.time}` : "";
    progressFill.style.width = `${((current + 1) / slides.length) * 100}%`;

    notesMeta.textContent = `Slide ${current + 1}/${slides.length} · ${active.dataset.time || ""} · ${active.dataset.era || ""}`;
    notesBody.innerHTML = active.dataset.notes || "No speaker notes for this slide.";

    overviewGrid.querySelectorAll(".ov-card").forEach((c, i) => {
      c.classList.toggle("is-current", i === current);
    });

    if (active.id === "slide-tones" && window._drawTone) {
      setTimeout(() => window._drawTone(window._activeTone || 1), 120);
    }

    if (active.id === "slide-portability" && window._startPhoneCycle) {
      window._startPhoneCycle();
    } else if (window._unloadPhone) {
      window._unloadPhone();
    }

    if (pushHash) {
      history.replaceState(null, "", `#${current + 1}`);
    }
  }

  function nextSlide() { goTo(current + 1); }
  function prevSlide() { goTo(current - 1); }

  // ============================================================================
  // LIVE DEMO THEATRE (Standalone HTML + Live Sibling Shiny Apps)
  // ============================================================================
  function openTheatre({ src, title, kind = "html", badge = "Standalone HTML · Foolproof Offline" }) {
    pendingLiveAppId = null;
    theatreTitle.textContent = title || "Live Demo";
    theatreBadge.textContent = badge;
    theatrePopout.href = src;
    theatrePopout.style.display = kind === "html" ? "inline-flex" : "none";

    theatreBody.innerHTML = "";
    if (kind === "video") {
      const vid = document.createElement("video");
      vid.className = "theatre-video";
      vid.src = src;
      vid.controls = true;
      vid.autoplay = true;
      vid.playsInline = true;
      theatreBody.appendChild(vid);
    } else {
      const iframe = document.createElement("iframe");
      iframe.className = "theatre-frame";
      iframe.src = src;
      iframe.title = title || "Live Demo";
      iframe.allow = "microphone; autoplay; fullscreen";
      theatreBody.appendChild(iframe);
    }

    theatre.classList.add("is-open");
    theatre.setAttribute("aria-hidden", "false");
  }

  function launchLiveApp({ id, title, fallbackDemo, fallbackTitle }) {
    theatreTitle.textContent = title || id;
    theatreBadge.textContent = "Live Shiny App";
    theatrePopout.style.display = "none";
    theatre.classList.add("is-open");
    theatre.setAttribute("aria-hidden", "false");

    const hasShiny = Boolean(window.Shiny && typeof window.Shiny.setInputValue === "function");
    if (!hasShiny) {
      theatreBody.innerHTML = `
        <div class="theatre-status">
          <div style="font-size:38px;">🚀</div>
          <h3 style="margin:0; font-size:24px; color:#f4f6fa;">Live Shiny App Launcher</h3>
          <p style="margin:0; font-size:16px; line-height:1.55; color:#b4c2cf;">
            Run the presentation via RStudio using
            <code style="background:rgba(255,255,255,0.10); padding:2px 7px; border-radius:5px;">DeckForge::run_app()</code>
            (or click <strong>Run App</strong> on <code>app.R</code>) to boot <strong>${title || id}</strong> live.
          </p>
          ${fallbackDemo ? `<button type="button" class="btn btn-primary" data-demo="${fallbackDemo}" data-demo-title="${fallbackTitle || title}">▶ Open Offline Standalone HTML Instead</button>` : ""}
        </div>
      `;
      return;
    }

    pendingLiveAppId = id;
    theatreBody.innerHTML = `
      <div class="theatre-status">
        <div class="theatre-spinner"></div>
        <h3 style="margin:0; font-size:22px; color:#f4f6fa;">Launching ${title || id}…</h3>
        <p style="margin:0; font-size:15px; color:#9fb0c2;">
          Starting the local Shiny server (cached after first open).
        </p>
      </div>
    `;
    window.Shiny.setInputValue("launch_live_app", { id: id, nonce: Date.now() }, { priority: "event" });
  }

  function registerShinyHandler() {
    if (window.Shiny && typeof window.Shiny.addCustomMessageHandler === "function") {
      window.Shiny.addCustomMessageHandler("atal_live_app_result", function (res) {
        if (!res || (pendingLiveAppId && res.id !== pendingLiveAppId)) return;
        if (res.ok && res.url) {
          theatreTitle.textContent = res.title || res.id;
          theatreBadge.textContent = res.reused ? "Live Shiny · Ready" : "Live Shiny · Running";
          theatrePopout.href = res.url;
          theatrePopout.style.display = "inline-flex";
          theatreBody.innerHTML = "";
          const iframe = document.createElement("iframe");
          iframe.className = "theatre-frame";
          iframe.src = res.url;
          iframe.title = res.title || res.id;
          iframe.allow = "microphone; autoplay; fullscreen";
          theatreBody.appendChild(iframe);
        } else {
          theatreBody.innerHTML = `
            <div class="theatre-status">
              <div style="font-size:34px;">⚠️</div>
              <h3 style="margin:0; font-size:22px; color:#fca5a5;">Could not start ${res.title || res.id}</h3>
              <pre style="text-align:left; max-width:100%; overflow:auto; padding:14px; border-radius:10px; background:rgba(0,0,0,0.45); color:#e2e8f0; font-size:12.5px;">${res.error || "Unknown error"}</pre>
            </div>
          `;
        }
      });
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", registerShinyHandler);
  } else {
    registerShinyHandler();
  }
  window.addEventListener("load", registerShinyHandler);

  function closeTheatre() {
    pendingLiveAppId = null;
    theatre.classList.remove("is-open");
    theatre.setAttribute("aria-hidden", "true");
    setTimeout(() => { theatreBody.innerHTML = ""; }, 260);
  }

  document.addEventListener("click", (e) => {
    const liveBtn = e.target.closest("[data-live-app]");
    if (liveBtn) {
      e.preventDefault();
      launchLiveApp({
        id: liveBtn.dataset.liveApp,
        title: liveBtn.dataset.demoTitle || liveBtn.textContent.trim(),
        fallbackDemo: liveBtn.dataset.fallbackDemo || "",
        fallbackTitle: liveBtn.dataset.fallbackTitle || ""
      });
      return;
    }

    const demoBtn = e.target.closest("[data-demo]");
    if (demoBtn) {
      e.preventDefault();
      const kind = demoBtn.dataset.demoKind || "html";
      openTheatre({
        src: demoBtn.dataset.demo,
        title: demoBtn.dataset.demoTitle || demoBtn.textContent.trim(),
        kind,
        badge: demoBtn.dataset.demoBadge || (kind === "video" ? "60s Film · Directed by DirectoR" : "Standalone HTML · Zero Server")
      });
      return;
    }

    const jumpBtn = e.target.closest("[data-jump]");
    if (jumpBtn) {
      e.preventDefault();
      goTo(parseInt(jumpBtn.dataset.jump, 10) - 1);
      return;
    }

    const tabBtn = e.target.closest("[data-shot-tab]");
    if (tabBtn) {
      const group = tabBtn.closest("[data-shot-group]");
      if (!group) return;
      group.querySelectorAll("[data-shot-tab]").forEach(b => b.classList.remove("active"));
      tabBtn.classList.add("active");
      const img = group.querySelector("[data-shot-img]");
      const cap = group.querySelector("[data-shot-caption]");
      if (img) img.src = tabBtn.dataset.shotTab;
      if (cap && tabBtn.dataset.shotCaption) cap.textContent = tabBtn.dataset.shotCaption;
      return;
    }

    const morphBtn = e.target.closest("[data-morph-phase]");
    if (morphBtn) {
      const bar = morphBtn.closest(".morph-bar");
      if (acCycleInterval) { clearInterval(acCycleInterval); acCycleInterval = null; }
      const phase = morphBtn.dataset.morphPhase;
      if (phase === "auto") {
        const seq = ["ac-day", "ac-golden", "ac-sunset", "ac-dusk", "ac-night"];
        let idx = 0;
        const step = () => {
          const p = seq[idx % seq.length];
          applyPhase(p);
          bar.querySelectorAll(".morph-chip").forEach(b => b.classList.toggle("active", b.dataset.morphPhase === p));
          idx++;
        };
        step();
        acCycleInterval = setInterval(step, 2000);
      } else {
        bar.querySelectorAll(".morph-chip").forEach(b => b.classList.remove("active"));
        morphBtn.classList.add("active");
        applyPhase(phase);
      }
      return;
    }

    const phoneBtn = e.target.closest("[data-phone-idx]");
    if (phoneBtn && window._selectPhone) {
      if (phoneCycleInterval) { clearInterval(phoneCycleInterval); phoneCycleInterval = null; }
      window._selectPhone(parseInt(phoneBtn.dataset.phoneIdx, 10));
      return;
    }
  });

  theatreClose.addEventListener("click", closeTheatre);
  theatre.addEventListener("click", (e) => { if (e.target === theatre) closeTheatre(); });

  // ============================================================================
  // OVERVIEW GRID & SPEAKER NOTES
  // ============================================================================
  function buildOverview() {
    overviewGrid.innerHTML = "";
    slides.forEach((s, i) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "ov-card" + (i === current ? " is-current" : "");
      const phase = s.dataset.phase || "pptx-cover";
      const sw = PHASE_SWATCH[phase] || PHASE_SWATCH["pptx-cover"];
      const trackLbl = s.dataset.track === "work" ? "WORK" : (s.dataset.track === "leisure" ? "LEISURE" : "");
      card.innerHTML = `
        <div class="ov-swatch" style="background:${sw}"></div>
        <div class="ov-num">SLIDE ${String(i + 1).padStart(2, "0")} ${trackLbl ? "· " + trackLbl : ""}</div>
        <div class="ov-title">${s.dataset.shortTitle || `Slide ${i + 1}`}</div>
        <div class="ov-meta">${s.dataset.time || ""} · ${s.dataset.era || ""}</div>
      `;
      card.addEventListener("click", () => {
        goTo(i);
        overviewModal.classList.remove("is-open");
      });
      overviewGrid.appendChild(card);
    });
  }

  function toggleOverview(force) {
    const open = typeof force === "boolean" ? force : !overviewModal.classList.contains("is-open");
    overviewModal.classList.toggle("is-open", open);
    btnOverview.classList.toggle("active", open);
  }
  function toggleNotes(force) {
    const open = typeof force === "boolean" ? force : !notesDrawer.classList.contains("is-open");
    notesDrawer.classList.toggle("is-open", open);
    btnNotes.classList.toggle("active", open);
  }

  btnOverview.addEventListener("click", () => toggleOverview());
  overviewClose.addEventListener("click", () => toggleOverview(false));
  btnNotes.addEventListener("click", () => toggleNotes());
  notesClose.addEventListener("click", () => toggleNotes(false));

  // ============================================================================
  // 45-MINUTE PRESENTER TIMER
  // ============================================================================
  const TOTAL_SEC = 45 * 60;
  let elapsedSec = 0;
  let timerRunning = false;
  let timerHandle = null;

  function renderTimer() {
    const rem = TOTAL_SEC - elapsedSec;
    const neg = rem < 0;
    const abs = Math.abs(rem);
    const m = Math.floor(abs / 60);
    const s = abs % 60;
    btnTimer.textContent = `${timerRunning ? "⏸" : "▶"} ${neg ? "-" : ""}${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
    btnTimer.classList.toggle("warn", rem <= 7 * 60 && rem > 0);
    btnTimer.classList.toggle("over", rem <= 0);
    btnTimer.classList.toggle("active", timerRunning);
  }
  function toggleTimer() {
    timerRunning = !timerRunning;
    if (timerRunning) {
      timerHandle = setInterval(() => { elapsedSec++; renderTimer(); }, 1000);
    } else if (timerHandle) {
      clearInterval(timerHandle); timerHandle = null;
    }
    renderTimer();
  }
  btnTimer.addEventListener("click", toggleTimer);
  btnTimer.addEventListener("dblclick", () => {
    elapsedSec = 0; timerRunning = false;
    if (timerHandle) { clearInterval(timerHandle); timerHandle = null; }
    renderTimer();
  });

  btnFullscreen.addEventListener("click", () => {
    if (!document.fullscreenElement) document.documentElement.requestFullscreen?.().catch(() => {});
    else document.exitFullscreen?.().catch(() => {});
  });

  // ============================================================================
  // SLIDE 14: MANDARIN TONALITY LAB (REAL NATIVE MANDARIN AUDIO + YIN F0 CURVE)
  // ============================================================================
  const toneCanvas = document.getElementById("toneCanvas");
  const toneBtns = document.querySelectorAll(".tone-btn");
  const toneHeroChar = document.getElementById("toneHeroChar");
  const toneHeroPy = document.getElementById("toneHeroPy");
  const toneHeroMeaning = document.getElementById("toneHeroMeaning");
  const btnPlayAllTones = document.getElementById("btnPlayAllTones");
  let activeAudio = null;
  window._activeTone = 1;

  const TONE_SPECS = {
    1: { char: "妈", py: "mā", meaning: "mother — High Level (55)",      color: "#ffb224", audio: "assets/audio/ma1.mp3", fn: () => 0.84 },
    2: { char: "麻", py: "má", meaning: "hemp / numb — Rising (35)",     color: "#34d399", audio: "assets/audio/ma2.mp3", fn: (t) => 0.42 + 0.46 * Math.pow(t, 1.15) },
    3: { char: "马", py: "mǎ", meaning: "horse — Dipping (214)",         color: "#60a5fa", audio: "assets/audio/ma3.mp3", fn: (t) => 0.36 - 0.24 * Math.sin(Math.PI * Math.pow(t, 0.82)) + 0.22 * Math.max(0, t - 0.55) },
    4: { char: "骂", py: "mà", meaning: "to scold — Sharp Falling (51)", color: "#ff4d79", audio: "assets/audio/ma4.mp3", fn: (t) => 0.88 - 0.72 * Math.pow(t, 1.25) }
  };

  function playMandarinAudio(src) {
    try {
      if (activeAudio) { activeAudio.pause(); activeAudio.currentTime = 0; }
      activeAudio = new Audio(src);
      activeAudio.play().catch(() => {});
    } catch (_) {}
  }

  let toneAnimId = null;
  function drawTone(toneNum) {
    if (!toneCanvas) return;
    window._activeTone = toneNum;
    const spec = TONE_SPECS[toneNum];
    if (toneHeroChar) {
      toneHeroChar.textContent = spec.char;
      toneHeroChar.style.color = spec.color;
    }
    if (toneHeroPy) toneHeroPy.textContent = `${spec.py}  (Tone ${toneNum})`;
    if (toneHeroMeaning) toneHeroMeaning.textContent = spec.meaning;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = toneCanvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    toneCanvas.width = rect.width * dpr;
    toneCanvas.height = rect.height * dpr;
    const ctx = toneCanvas.getContext("2d");
    ctx.scale(dpr, dpr);
    const W = rect.width, H = rect.height;
    const padX = 48, padY = 26;

    if (toneAnimId) cancelAnimationFrame(toneAnimId);
    const start = performance.now();
    const animDur = 580;

    function frame(now) {
      const p = Math.min(1, (now - start) / animDur);
      const easeP = 1 - Math.pow(1 - p, 3);
      ctx.clearRect(0, 0, W, H);

      ctx.strokeStyle = "rgba(255,255,255,0.09)";
      ctx.fillStyle = "rgba(210,198,255,0.52)";
      ctx.font = "11px 'JetBrains Mono', monospace";
      for (let lvl = 1; lvl <= 5; lvl++) {
        const y = H - padY - ((lvl - 1) / 4) * (H - padY * 2);
        ctx.beginPath(); ctx.moveTo(padX, y); ctx.lineTo(W - 20, y); ctx.stroke();
        ctx.fillText(`L${lvl}`, 14, y + 4);
      }

      Object.keys(TONE_SPECS).forEach((k) => {
        if (Number(k) === toneNum) return;
        const g = TONE_SPECS[k];
        ctx.beginPath();
        for (let i = 0; i <= 50; i++) {
          const t = i / 50;
          const x = padX + t * (W - padX - 22);
          const y = H - padY - g.fn(t) * (H - padY * 2);
          if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = "rgba(255,255,255,0.10)";
        ctx.lineWidth = 1.6;
        ctx.stroke();
      });

      const steps = Math.max(2, Math.floor(64 * easeP));
      for (let i = 0; i <= steps; i += 2) {
        const t = i / 64;
        const jitter = Math.sin(i * 1.9 + toneNum) * 0.025;
        const x = padX + t * (W - padX - 22);
        const y = H - padY - (spec.fn(t) + jitter) * (H - padY * 2);
        ctx.beginPath(); ctx.arc(x, y, 2.5, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(255,255,255,0.62)"; ctx.fill();
      }

      ctx.beginPath();
      for (let i = 0; i <= steps; i++) {
        const t = i / 64;
        const x = padX + t * (W - padX - 22);
        const y = H - padY - spec.fn(t) * (H - padY * 2);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = spec.color;
      ctx.lineWidth = 4.5; ctx.lineCap = "round";
      ctx.shadowColor = spec.color; ctx.shadowBlur = 16;
      ctx.stroke(); ctx.shadowBlur = 0;

      ctx.fillStyle = "#f6f1ff";
      ctx.font = "600 13px 'JetBrains Mono', monospace";
      ctx.fillText(`YIN F0 Contour · ${spec.char} (${spec.py})`, padX, 18);

      if (p < 1) toneAnimId = requestAnimationFrame(frame);
    }
    toneAnimId = requestAnimationFrame(frame);
  }
  window._drawTone = drawTone;

  toneBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const t = Number(btn.dataset.tone);
      toneBtns.forEach(b => b.classList.toggle("active", b === btn));
      drawTone(t);
      playMandarinAudio(TONE_SPECS[t].audio);
    });
  });

  if (btnPlayAllTones) {
    btnPlayAllTones.addEventListener("click", () => {
      playMandarinAudio("assets/audio/ma_all.mp3");
      [1, 2, 3, 4].forEach((t, idx) => {
        setTimeout(() => {
          toneBtns.forEach(b => b.classList.toggle("active", Number(b.dataset.tone) === t));
          drawTone(t);
        }, idx * 720);
      });
    });
  }

  // ============================================================================
  // SLIDE 17: LIVE INTERACTIVE RESPONSIVE IPHONE MOCKUP (390x846 NATIVE MOBILE!)
  // ============================================================================
  const PHONE_APPS = [
    { name: "comerHoje",    tag: "OCR · Lumen/Neue", url: "demos/comerhoje.html" },
    { name: "lumenJourney", tag: "ADaM Study Story", url: "demos/lumen-story.html" },
    { name: "PolyglotR",    tag: "10-Lang PWA",      url: "demos/polyglotr.html" },
    { name: "QuantSkill",   tag: "12-Domain IRT",    url: "demos/quantskill.html" },
    { name: "aconteceR",    tag: "Events Map",       url: "demos/acontecer.html" },
    { name: "WorldWrapped", tag: "72 Markets",       url: "demos/worldwrapped.html" }
  ];
  let activePhoneIdx = 0;

  function renderPhones(idx) {
    activePhoneIdx = (idx + PHONE_APPS.length) % PHONE_APPS.length;
    const item = PHONE_APPS[activePhoneIdx];
    const frame = document.getElementById("phoneLiveFrame");
    const lbl = document.getElementById("phoneLiveLbl");
    const tag = document.getElementById("phoneLiveTag");
    if (lbl) lbl.textContent = item.name;
    if (tag) tag.textContent = item.tag;
    if (frame) {
      frame.classList.add("is-fading");
      setTimeout(() => {
        frame.src = item.url;
        frame.onload = () => frame.classList.remove("is-fading");
        setTimeout(() => frame.classList.remove("is-fading"), 900);
      }, 180);
    }

    document.querySelectorAll("[data-phone-idx]").forEach((b) => {
      b.classList.toggle("active", Number(b.dataset.phoneIdx) === activePhoneIdx);
    });
  }
  window._selectPhone = renderPhones;
  window._startPhoneCycle = function () {
    renderPhones(activePhoneIdx);
    const autoBtn = document.getElementById("btnPhoneAuto");
    if (autoBtn) autoBtn.classList.remove("active");
  };
  window._unloadPhone = function () {
    const frame = document.getElementById("phoneLiveFrame");
    if (frame && frame.src && frame.src !== "about:blank") {
      frame.src = "about:blank";
    }
  };

  const btnPhoneAuto = document.getElementById("btnPhoneAuto");
  if (btnPhoneAuto) {
    btnPhoneAuto.addEventListener("click", () => {
      if (phoneCycleInterval) {
        clearInterval(phoneCycleInterval);
        phoneCycleInterval = null;
        btnPhoneAuto.classList.remove("active");
        btnPhoneAuto.textContent = "↻ Auto-Tour";
      } else {
        btnPhoneAuto.classList.add("active");
        btnPhoneAuto.textContent = "⏸ Stop Tour";
        renderPhones(activePhoneIdx + 1);
        phoneCycleInterval = setInterval(() => renderPhones(activePhoneIdx + 1), 4500);
      }
    });
  }

  // ============================================================================
  // KEYBOARD, TOUCH & BUTTON NAVIGATION
  // ============================================================================
  btnPrev.addEventListener("click", prevSlide);
  btnNext.addEventListener("click", nextSlide);

  document.addEventListener("keydown", (e) => {
    if (e.target && ["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) return;

    if (e.key === "Escape") {
      if (theatre.classList.contains("is-open")) { closeTheatre(); return; }
      if (overviewModal.classList.contains("is-open")) { toggleOverview(false); return; }
      if (notesDrawer.classList.contains("is-open")) { toggleNotes(false); return; }
      return;
    }
    if (theatre.classList.contains("is-open")) return;

    switch (e.key) {
      case "ArrowRight": case "PageDown": case " ":
        e.preventDefault(); nextSlide(); break;
      case "ArrowLeft": case "PageUp":
        e.preventDefault(); prevSlide(); break;
      case "Home": e.preventDefault(); goTo(0); break;
      case "End": e.preventDefault(); goTo(slides.length - 1); break;
      case "g": case "G": case "o": case "O": e.preventDefault(); toggleOverview(); break;
      case "n": case "N": e.preventDefault(); toggleNotes(); break;
      case "t": case "T": e.preventDefault(); toggleTimer(); break;
      case "f": case "F": e.preventDefault(); btnFullscreen.click(); break;
      case "d": case "D": {
        const primary = slides[current].querySelector("[data-demo], [data-live-app]");
        if (primary) { e.preventDefault(); primary.click(); }
        break;
      }
    }
  });

  let touchX = null;
  document.addEventListener("touchstart", (e) => { touchX = e.touches[0].clientX; }, { passive: true });
  document.addEventListener("touchend", (e) => {
    if (touchX === null || theatre.classList.contains("is-open")) return;
    const dx = e.changedTouches[0].clientX - touchX;
    if (Math.abs(dx) > 55) { dx < 0 ? nextSlide() : prevSlide(); }
    touchX = null;
  }, { passive: true });

  buildOverview();
  renderTimer();
  const initialHash = parseInt((location.hash || "").replace("#", ""), 10);
  goTo(Number.isFinite(initialHash) && initialHash >= 1 ? initialHash - 1 : 0, false);
})();
