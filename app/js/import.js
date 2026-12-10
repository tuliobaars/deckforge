/* ============================================================================
   Wizard step 1 · Import: pick a .pptx (server), a sample or a recent deck and
   how to recreate it. Choices autosave as a draft; Next imports (server) and
   continues to step 2.
   ============================================================================ */
(function () {
  "use strict";
  const DF = window.DeckForge;
  const $ = (id) => document.getElementById(id);
  DF.applyTheme(document.documentElement, DF.wizard.siteLook());
  DF.wizard.mount({ active: "import", deck: DF.params.get("deck") });

  const DRAFT = "df-import-draft";
  const draft = (() => { try { return JSON.parse(localStorage.getItem(DRAFT) || "{}"); } catch (_) { return {}; } })();
  const saveDraft = () => localStorage.setItem(DRAFT, JSON.stringify({ style, source: source && source.kind !== "file" ? source : null }));
  let serverUp = false;
  let source = null;      // {kind: "file", file} | {kind: "sample"|"recent", path, title, id}
  let sourceDeck = null;  // loaded deck of a sample/recent source (for the preview)
  let style = draft.style || "journey";

  // ---------------------------------------------------------------- look picker
  const CHOICES = [
    { id: "pptx", label: "Keep my template", sub: "colours, fonts, logo" },
    { id: "match", label: "Match my template", sub: "closest of the 18" },
    { id: "acme-template", label: "Acme template", sub: "sample slides 1–3" },
    { id: "journey", label: "Journey", sub: "morph through all 18" },
    ...DF.LOOKS.filter((l) => l.slide).map((l) => ({ id: l.id, label: l.label, sub: `slide ${l.slide}` }))
  ];
  const LOOK_IDS = DF.LOOKS.filter((l) => l.slide).map((l) => l.id);

  /** Same rule as deckforge.styling.match_look, using the palettes from themes.css. */
  const palette = (() => {
    const cache = {};
    return (look) => {
      if (cache[look]) return cache[look];
      const probe = DF.el("div");
      probe.dataset.theme = look;
      probe.style.display = "none";
      document.body.appendChild(probe);
      const cs = getComputedStyle(probe);
      const toHex = (v) => { const m = v.match(/\d+(\.\d+)?/g) || [0, 0, 0]; return "#" + m.slice(0, 3).map((x) => Math.round(+x).toString(16).padStart(2, "0")).join(""); };
      cache[look] = ["--bg", "--accent", "--accent-2", "--accent-3"].map((k) => toHex(cs.getPropertyValue(k)));
      probe.remove();
      return cache[look];
    };
  })();
  const hls = (hex) => {
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
    const max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2;
    if (max === min) return [0, l, 0];
    const d = max - min, s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    const h = max === r ? ((g - b) / d + (g < b ? 6 : 0)) / 6 : max === g ? ((b - r) / d + 2) / 6 : ((r - g) / d + 4) / 6;
    return [h, l, s];
  };
  const hueDist = (a, b) => {
    const [ha, , sa] = hls(a), [hb, , sb] = hls(b);
    if (sa < 0.12 || sb < 0.12) return 0.6;
    const d = Math.abs(ha - hb);
    return Math.min(d, 1 - d) * 2;
  };
  DF.matchLook = (src) => {
    if (!src || !src.colors) return "neue-light";
    const bg = src.background || src.colors.lt1 || "#ffffff";
    const acc = [src.colors.accent1, src.colors.accent2].filter(Boolean);
    let best = "neue-light", bestScore = Infinity;
    LOOK_IDS.forEach((look) => {
      const [pBg, pA, pA2, pA3] = palette(look);
      let score = 3 * Math.abs(hls(bg)[1] - hls(pBg)[1]);
      if (acc[0]) score += Math.min(hueDist(acc[0], pA), hueDist(acc[0], pA2));
      if (acc[1]) score += 0.5 * Math.min(hueDist(acc[1], pA), hueDist(acc[1], pA2), hueDist(acc[1], pA3));
      if (score < bestScore - 1e-9) { best = look; bestScore = score; }
    });
    return best;
  };

  const looksFor = (id, n, deck) => {
    if (DF.themeById(id)) return Array(n).fill(id);
    if (id === "match") return Array(n).fill(DF.matchLook(deck && deck.source_theme));
    if (id === "journey") return Array.from({ length: n }, (_, i) => LOOK_IDS[Math.round((i * (LOOK_IDS.length - 1)) / Math.max(1, n - 1))]);
    return ["acme-cover", "acme-agenda", "acme-content"].slice(0, n);
  };

  const SAMPLE = {
    aspect: 16 / 9, author: "Ana Lima", theme: "neue-light", __base: "",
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

  function renderPicker() {
    $("lookGrid").innerHTML = CHOICES.map((c) => {
      const sw = DF.themeById(c.id) ? [c.id] : c.id === "match" ? ["pptx", "neue-light", "lumen-quant"] : looksFor(c.id, c.id === "journey" ? 6 : 3);
      return `<button type="button" class="df-look" role="radio" data-style="${c.id}" aria-checked="false" title="${DF.esc(DF.styleLabel(c.id))}">
        <span class="df-look-sw n-${sw.length}">${sw.map((l) => `<i data-theme="${l}"></i>`).join("")}</span>
        <span class="df-look-label">${DF.esc(c.label)}</span><span class="df-look-sub">${DF.esc(c.sub)}</span></button>`;
    }).join("");
    $("lookGrid").querySelectorAll("i[data-theme='pptx']").forEach((i) => DF.applyTheme(i, "pptx", SAMPLE));
  }
  function chooseStyle(id, { announce = true } = {}) {
    style = id;
    saveDraft();
    $("lookGrid").querySelectorAll("[data-style]").forEach((b) => {
      b.classList.toggle("is-on", b.dataset.style === id);
      b.setAttribute("aria-checked", b.dataset.style === id ? "true" : "false");
    });
    $("styleChosen").textContent = `· ${DF.styleLabel(id)}`;
    const meta = DF.themeById(id);
    const deck = sourceDeck || SAMPLE;
    $("styleBlurb").textContent = meta ? meta.blurb
      : id === "journey" ? "Each slide takes the next look of the sample deck — from the Acme cover to the Q&A playground."
      : id === "match" ? `Picks the look closest to the template's background and accent colours${sourceDeck ? ` — for this deck: ${DF.styleLabel(DF.matchLook(deck.source_theme))}` : ""}.`
      : "Title, section and closing slides use the Acme cover, agenda slides the agenda rail, the rest the crisp content look.";
    renderPreview();
    if (announce) document.dispatchEvent(new Event("df:style"));
  }
  function renderPreview() {
    const deck = sourceDeck || SAMPLE;
    const picks = sourceDeck ? pickSlides(deck) : deck.slides;
    const looks = looksFor(style, picks.length, deck);
    const main = picks[Math.min(1, picks.length - 1)];
    DF.show($("stylePreview"), DF.renderSlide(deck, main, { look: looks[Math.min(1, looks.length - 1)] }), deck, { animate: true });
    const strip = $("styleStrip");
    strip.innerHTML = "";
    picks.forEach((slide, i) => {
      const cell = DF.el("div", "df-preview-cell");
      strip.appendChild(cell);
      DF.mount(cell, DF.renderSlide(deck, slide, { look: style === "journey" ? LOOK_IDS[Math.round((slide.index * 17) / Math.max(1, deck.slides.length - 1))] : looks[i] }), deck);
    });
  }
  const pickSlides = (deck) => {
    const n = deck.slides.length;
    return [...new Set([0, Math.floor(n / 3), Math.floor((2 * n) / 3)])].map((i) => deck.slides[i]);
  };
  $("lookGrid").addEventListener("click", (e) => {
    const b = e.target.closest("[data-style]");
    if (b) chooseStyle(b.dataset.style);
  });

  // ---------------------------------------------------------------- sources
  const msg = (text, error = false) => { $("importMsg").textContent = text; $("importMsg").classList.toggle("is-error", error); };
  async function chooseSource(src, { announce = true } = {}) {
    source = src;
    sourceDeck = null;
    document.querySelectorAll("[data-source]").forEach((b) => b.classList.toggle("is-on", src && b.dataset.source === src.path));
    if (!src) { $("sourceSummary").textContent = "Nothing chosen yet."; $("nextBtn").disabled = true; return; }
    if (src.kind === "file") {
      $("fileName").textContent = `${src.file.name} · ${(src.file.size / 1024 / 1024).toFixed(1)} MB`;
      $("sourceSummary").innerHTML = `<b>${DF.esc(src.file.name)}</b> will be imported into your library.`;
    } else {
      $("fileName").textContent = "or drop it here";
      try { sourceDeck = await DF.loadDeck(src.path); } catch (_) { sourceDeck = null; }
      const what = src.kind === "sample"
        ? (serverUp ? "A copy of this sample is imported into your library, so you can edit it freely." : "Opens the sample directly (offline: edits stay in this browser).")
        : "Continue with this presentation; the look you pick is applied to it.";
      $("sourceSummary").innerHTML = `<b>${DF.esc(src.title)}</b> · ${sourceDeck ? `${sourceDeck.slides.length} slides · ` : ""}${what}`;
    }
    $("nextBtn").disabled = src.kind === "file" && !serverUp;
    saveDraft();
    renderPreview();
    chooseStyle(style, { announce: false });
    if (announce) document.dispatchEvent(new Event("df:source"));
  }
  $("fileInput").addEventListener("change", (e) => {
    const f = e.target.files[0];
    e.target.value = "";
    if (!f) return;
    if (!/\.pptx$/i.test(f.name)) { msg(`${f.name} is not a .pptx file`, true); return; }
    msg("");
    chooseSource({ kind: "file", file: f, path: "file" });
  });
  const drop = $("drop");
  ["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); if (serverUp) drop.classList.add("is-over"); }));
  ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("is-over"); }));
  drop.addEventListener("drop", (e) => {
    const f = e.dataTransfer && e.dataTransfer.files[0];
    if (f && serverUp && /\.pptx$/i.test(f.name)) chooseSource({ kind: "file", file: f, path: "file" });
  });
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-source]");
    if (b) chooseSource(JSON.parse(b.dataset.json));
  });
  const sourceButton = (src, meta) => `<button type="button" class="df-sample" data-source="${DF.esc(src.path)}" data-json='${DF.esc(JSON.stringify(src))}'>
      <b>${DF.esc(src.title)}</b><span>${DF.esc(meta)}</span></button>`;

  // ---------------------------------------------------------------- next
  function upload(blob, filename) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${DF.config.root}api/presentations?${new URLSearchParams({ theme: style, notes: "missing" })}`);
      xhr.setRequestHeader("X-DeckForge-Request", "1");
      xhr.setRequestHeader("X-Filename", encodeURIComponent(filename));
      const bar = $("uploadBar").querySelector("i");
      $("uploadBar").hidden = false;
      xhr.upload.onprogress = (e) => { if (e.lengthComputable) bar.style.width = `${Math.round((e.loaded / e.total) * 85)}%`; if (e.loaded === e.total) msg("Recreating the slides and writing notes…"); };
      xhr.onload = () => {
        bar.style.width = "100%";
        let data = null;
        try { data = JSON.parse(xhr.responseText); } catch (_) { /* ignore */ }
        if (xhr.status === 201 && data && data.ok) resolve(data.presentation);
        else reject(new Error((data && data.error) || `Import failed (${xhr.status})`));
      };
      xhr.onerror = () => reject(new Error("Import failed — is the DeckForge server running?"));
      xhr.send(blob);
    });
  }
  $("nextBtn").addEventListener("click", async () => {
    if (!source) return;
    $("nextBtn").disabled = true;
    try {
      let path = source.path;
      if (serverUp && source.kind === "file") {
        msg(`Uploading ${source.file.name}…`);
        path = (await upload(source.file, source.file.name)).path;
      } else if (serverUp && source.kind === "sample") {
        msg(`Importing a copy of “${source.title}”…`);
        const blob = await (await fetch(`${DF.config.root}${source.path}/source.pptx`)).blob();
        path = (await upload(blob, `${source.path.split("/").pop()}.pptx`)).path;
      } else if (serverUp && source.kind === "recent" && sourceDeck && sourceDeck.theme !== style) {
        msg("Applying the look…");
        await DF.api(`api/decks/${source.path}/settings`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ theme: style }) });
      }
      DF.wizard.tour.continueOn("notes");
      const params = { deck: path };
      if (!serverUp && DF.themeById(style)) params.theme = style; // offline: the look is applied when presenting
      location.href = DF.appUrl("notes", params);
    } catch (err) {
      msg(err.message, true);
      $("nextBtn").disabled = false;
    }
  });

  // ---------------------------------------------------------------- boot
  (async function boot() {
    renderPicker();
    serverUp = await DF.wizard.serverUp();
    $("offlineNote").hidden = serverUp;
    drop.classList.toggle("is-disabled", !serverUp);
    $("fileInput").disabled = !serverUp;
    const examples = await DF.loadIndex("examples");
    $("samples").innerHTML = examples.map((x) => sourceButton({ kind: "sample", path: x.path, title: x.title, id: x.id },
      `${x.slides} slides · ${DF.styleShort(x.theme)}`)).join("");
    const recent = serverUp ? (await DF.api("api/presentations")).presentations : await DF.loadIndex("library");
    $("recentBlock").hidden = !recent.length;
    $("recent").innerHTML = recent.slice(0, 8).map((x) => sourceButton({ kind: "recent", path: x.path, title: x.title, id: x.id },
      `${x.slides} slides · ${DF.styleShort(x.theme)}`)).join("");
    const wanted = DF.params.get("deck");
    const pre = [...examples, ...recent].find((x) => x.path === wanted);
    if (pre) await chooseSource({ kind: recent.includes(pre) ? "recent" : "sample", path: pre.path, title: pre.title, id: pre.id }, { announce: false });
    else if (draft.source) await chooseSource(draft.source, { announce: false });
    chooseStyle(CHOICES.some((c) => c.id === style) ? style : "journey", { announce: false });

    DF.wizard.tour.register("import", [
      { target: ".df-steps", title: "A three-step wizard", text: "Import → Notes &amp; timing → Present. The steps stay in the top bar — jump back and forth at any time." },
      { target: "#sourceCard", title: "Choose a presentation", text: "Drop a .pptx — or, for this tour, click one of the samples.", waitFor: "df:source", waitLabel: "Pick a sample to continue…" },
      { target: "#lookGrid", title: "Choose how to recreate it", text: "Keep your template, match it, use the Acme template, morph through all 18 looks — or pick one.", waitFor: "df:style", waitLabel: "Click a look…" },
      { target: "#stylePreview", title: "Live preview", text: "The preview uses your deck's own slides and animates like the player." },
      { target: "#nextBtn", title: "Import and continue", text: "DeckForge recreates the slides, writes missing notes and suggests timing.", waitFor: "df:never", waitLabel: "Click “Next” →" }
    ]);
  })();
})();
