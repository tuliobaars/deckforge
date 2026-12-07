/* ============================================================================
   DeckForge core — shared by the homepage, player, presenter console and
   demo pages: deck loading, themes, slide rendering, timing and window sync.
   Works from http:// (DeckForge server) and file:// (decks load via <script>).
   ============================================================================ */
(function (global) {
  "use strict";

  const DF = (global.DeckForge = global.DeckForge || {});
  DF.config = Object.assign({ root: "" }, global.DECKFORGE_CONFIG || {});
  DF.params = new URLSearchParams(global.location.search);
  DF.isServer = /^https?:$/.test(global.location.protocol);

  // The 18 looks of the sample deck (keep in sync with deckforge/styling.py LOOKS; a test
  // checks this) plus "pptx". `style` drives per-slide structure:
  //   title: plain | gradient | mono | tail (last word gradient) | head (first word gradient)
  //   bullets: numbers | checks | rows (agenda) | tiles (dock) · align: left | center
  //   deco: none | scrim (cover photo) | rail (agenda bar) | rule (orange rule) | sun
  //   brand: none | acme (Acme Corp logo; images in app/assets/brand, see `deckforge brand`)
  const L = (id, label, slide, dark, style, blurb) => ({ id, label, slide, dark, style, blurb });
  DF.LOOKS = [
    L("acme-cover", "Acme Cover", 1, true, { title: "plain", bullets: "numbers", deco: "scrim", brand: "acme" }, "The corporate PPTX cover: photo scrim, white type, orange accents."),
    L("acme-agenda", "Acme Agenda", 2, false, { title: "plain", bullets: "rows", deco: "rail", brand: "acme" }, "Corporate agenda: orange rail, numbered rows with dividers."),
    L("acme-content", "Acme Content", 3, false, { title: "plain", bullets: "numbers", deco: "rule", brand: "acme" }, "Crisp corporate white with an orange rule above every title."),
    L("lumen-paper", "Lumen Paper", 4, false, { title: "gradient", bullets: "numbers" }, "Warm paper, soft glass and blue→violet gradient headlines."),
    L("lumen-day", "Lumen Day", 5, false, { title: "gradient", bullets: "numbers" }, "Light glass, soft glows and generous 24px radii."),
    L("neue-bridge", "Neue Bridge", 6, false, { title: "mono", bullets: "numbers" }, "Clinical teal on a dot-grid with monospaced instrument headlines."),
    L("neue-light", "Neue Light", 7, false, { title: "plain", bullets: "numbers" }, "Calm, dense and crisp — 8px radii, almost no glow."),
    L("neue-dark", "Neue Dark", 8, true, { title: "plain", bullets: "checks" }, "Dark instrument panel with teal and sky accents."),
    L("neue-emerald", "Neue Emerald", 9, true, { title: "gradient", bullets: "checks" }, "Deep green-black with emerald light and soft glass."),
    L("lumen-quant", "Lumen Quant", 10, true, { title: "gradient", bullets: "checks" }, "Indigo night glass with violet-to-pink gradients."),
    L("lab-divider", "Lab Divider", 11, true, { title: "tail", bullets: "numbers", align: "center" }, "Centred twilight divider with a green→cyan accent phrase."),
    L("lab-twilight", "Lab Twilight", 12, true, { title: "gradient", bullets: "checks" }, "Twilight navy with Spotify-green gradient headlines."),
    L("lumen-polyglot", "Lumen Polyglot", 13, false, { title: "gradient", bullets: "checks" }, "Peach sunset glass with orange→pink headlines."),
    L("acontecer-dusk", "aconteceR Dusk", 14, true, { title: "tail", bullets: "checks" }, "Purple dusk with an amber accent word."),
    L("stage-amber", "Stage Amber", 15, true, { title: "head", bullets: "checks" }, "Concert-stage black with an amber→pink lead word."),
    L("golden-hour", "Golden Hour", 16, false, { title: "plain", bullets: "numbers", deco: "sun" }, "Warm golden sky with a low sun."),
    L("finale", "Finale", 17, true, { title: "tail", bullets: "numbers" }, "Night finale with an orange→violet→emerald closing phrase."),
    L("qa-playground", "Q&A Playground", 18, true, { title: "tail", bullets: "tiles" }, "Dark playground with colour-edged dock tiles."),
    L("pptx", "Original PPTX template", null, false, { title: "plain", bullets: "numbers" }, "Colours and fonts extracted from the imported file.")
  ];
  DF.MODES = [
    { id: "journey", label: "Journey — morph through all 18 looks" },
    { id: "acme-template", label: "Acme template (sample slides 1–3)" }
  ];
  DF.themeById = (id) => DF.LOOKS.find((t) => t.id === id) || null;
  DF.THEMES = DF.LOOKS; // backwards-compatible alias
  DF.styleLabel = (id) => (DF.themeById(id) || DF.MODES.find((m) => m.id === id) || { label: id }).label;
  DF.styleShort = (id) => DF.styleLabel(id).split(" — ")[0].split(" (")[0];

  // --------------------------------------------------------------------------
  // Utilities
  // --------------------------------------------------------------------------
  DF.esc = (value) =>
    String(value == null ? "" : value).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

  DF.el = (tag, cls, html) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (html != null) node.innerHTML = html;
    return node;
  };

  DF.fmtClock = (seconds) => {
    const neg = seconds < 0;
    const abs = Math.abs(Math.round(seconds));
    const h = Math.floor(abs / 3600);
    const m = Math.floor((abs % 3600) / 60);
    const s = abs % 60;
    const body = h ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}` : `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
    return (neg ? "−" : "") + body;
  };
  DF.fmtMin = (min) => `${Math.round(min * 10) / 10} min`;

  DF.api = async (path, options = {}) => {
    const opts = Object.assign({ method: "GET", headers: {} }, options);
    if (opts.method !== "GET") opts.headers["X-DeckForge-Request"] = "1";
    const resp = await fetch(DF.config.root + path.replace(/^\//, ""), opts);
    let data = null;
    try { data = await resp.json(); } catch (_) { /* non-JSON */ }
    if (!resp.ok || !data || data.ok === false) {
      throw new Error((data && data.error) || `Request failed (${resp.status})`);
    }
    return data;
  };

  DF.loadScript = (src) =>
    new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = src;
      s.onload = () => { s.remove(); resolve(); };
      s.onerror = () => { s.remove(); reject(new Error(`Could not load ${src}`)); };
      document.head.appendChild(s);
    });

  /** Load a deck folder (path relative to the repo root, e.g. "examples/x"). */
  DF.loadDeck = async (path) => {
    const clean = String(path || "").replace(/^\/+|\/+$/g, "");
    if (!/^[\w.-]+(\/[\w.-]+)*$/.test(clean) || clean.split("/").includes("..")) {
      throw new Error(`Invalid deck path: ${path}`);
    }
    const before = (global.DECKFORGE_DECKS || []).length;
    await DF.loadScript(`${DF.config.root}${clean}/deck.js?v=${Date.now()}`);
    const decks = global.DECKFORGE_DECKS || [];
    if (decks.length <= before) throw new Error(`Deck data missing in ${clean}/deck.js`);
    const deck = decks[decks.length - 1];
    deck.__path = clean;
    deck.__base = `${DF.config.root}${clean}/`;
    if (deck.theme_css) {
      // The deck's own template (theme.css, generated at import) styles the "pptx" look.
      const href = `${deck.__base}${deck.theme_css}`;
      if (!document.querySelector(`link[data-deck-css="${CSS.escape(clean)}"]`)) {
        const link = document.createElement("link");
        link.rel = "stylesheet";
        link.href = href;
        link.dataset.deckCss = clean;
        document.head.appendChild(link);
      }
      deck.__themeCss = true;
    }
    return deck;
  };

  /** Load an index.js written by the Python library ("library" or "examples"). */
  DF.loadIndex = async (prefix) => {
    try {
      await DF.loadScript(`${DF.config.root}${prefix}/index.js?v=${Date.now()}`);
    } catch (_) {
      return [];
    }
    return ((global.DECKFORGE_INDEX || {})[prefix] || []).slice();
  };

  // --------------------------------------------------------------------------
  // Themes
  // --------------------------------------------------------------------------
  const PPTX_VARS = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3"];

  /** Put a look on an element (page, slide or thumbnail). Returns the look applied. */
  DF.applyTheme = (el, lookId, deck) => {
    let look = DF.themeById(lookId) ? lookId : "neue-light";
    const src = deck && deck.source_theme;
    if (look === "pptx" && !(src && src.colors)) look = "neue-light";
    el.dataset.theme = look;
    PPTX_VARS.forEach((k) => el.style.removeProperty(`--pp-${k}`));
    el.style.removeProperty("--pp-major");
    el.style.removeProperty("--pp-minor");
    if (look === "pptx" && deck && deck.id) el.dataset.deck = deck.id;
    // Decks loaded with their theme.css need no inline variables (thumbnails built
    // from summaries, and decks imported before theme.css existed, still do).
    if (look === "pptx" && !deck.__themeCss) {
      PPTX_VARS.forEach((k) => { if (src.colors[k]) el.style.setProperty(`--pp-${k}`, src.colors[k]); });
      if (src.major_font) el.style.setProperty("--pp-major", JSON.stringify(src.major_font));
      if (src.minor_font) el.style.setProperty("--pp-minor", JSON.stringify(src.minor_font));
    }
    el.dataset.dark = DF.themeById(look).dark ? "true" : "false";
    return look;
  };

  /** The look a slide is shown in: an explicit override, else the slide's own look. */
  DF.lookFor = (deck, slide, override) => {
    if (override && DF.themeById(override)) return override;
    if (slide && DF.themeById(slide.look)) return slide.look;
    return DF.themeById(deck && deck.theme) ? deck.theme : "neue-light";
  };

  /** <option>s for a look picker. `designed` adds an "as designed" entry (value ""). */
  DF.themeOptions = (selected, opts = {}) => {
    const opt = (id, label) => `<option value="${id}"${id === selected ? " selected" : ""}>${DF.esc(label)}</option>`;
    let html = "";
    if (opts.designed) html += opt("", `As designed · ${opts.designed}`);
    if (opts.modes) html += `<optgroup label="Recreate modes">${DF.MODES.map((m) => opt(m.id, m.label)).join("")}</optgroup>`;
    html += `<optgroup label="Looks from the sample deck">${DF.LOOKS.filter((l) => l.slide)
      .map((l) => opt(l.id, `${String(l.slide).padStart(2, "0")} · ${l.label}`)).join("")}</optgroup>`;
    if (opts.pptx !== false) html += `<optgroup label="Your file">${opt("pptx", "Original PPTX template")}</optgroup>`;
    return html;
  };

  // --------------------------------------------------------------------------
  // Timing helpers
  // --------------------------------------------------------------------------
  DF.sectionIndexOf = (deck, slideIndex) => {
    const i = (deck.sections || []).findIndex((s) => s.slides.includes(slideIndex));
    return i < 0 ? 0 : i;
  };
  DF.slideTarget = (deck, i) => {
    const s = deck.slides[i];
    return (s && s.time_min) || deck.default_slide_min || 1.5;
  };

  // --------------------------------------------------------------------------
  // Slide rendering — every slide is laid out on a fixed logical canvas
  // (1600 px wide) and scaled to fit its container, so the audience view,
  // presenter previews and overview thumbnails are pixel-identical.
  // --------------------------------------------------------------------------
  DF.CANVAS_W = 1600;
  DF.canvasSize = (deck) => {
    const aspect = (deck && deck.aspect) || 16 / 9;
    return { w: DF.CANVAS_W, h: Math.round(DF.CANVAS_W / aspect) };
  };

  const LABEL_RE = /^([^:]{2,60}?):\s+([\s\S]+)$/;
  function richText(text) {
    const m = LABEL_RE.exec(text);
    if (m && !/\/\//.test(m[1])) return `<strong>${DF.esc(m[1])}:</strong> ${DF.esc(m[2])}`;
    return DF.esc(text);
  }
  const lines = (text) => DF.esc(text).replace(/\n/g, "<br>");

  function bulletsHtml(bullets) {
    if (!bullets || !bullets.length) return "";
    let n = 0;
    const items = bullets.map((b) => {
      const level = Math.min(b.level || 0, 3);
      if (level === 0) n += 1;
      const marker = level === 0 ? `<span class="df-bullet">${n}</span>` : `<span class="df-sub-bullet"></span>`;
      return `<li class="df-level-${level}">${marker}<div>${richText(b.text)}</div></li>`;
    });
    return `<ul class="df-feat">${items.join("")}</ul>`;
  }

  function imagesHtml(deck, images, opts) {
    return images.map((img) => {
      const label = DF.esc(img.alt || "");
      const media = img.supported === false
        ? `<div class="df-media-missing">Image format not supported by browsers<br><small>${DF.esc(img.src)}</small></div>`
        : `<img src="${DF.esc((deck.__base || "") + img.src)}" alt="${label}" draggable="false" data-zoom>`;
      const chrome = opts.chrome
        ? `<div class="df-media-chrome"><span class="df-dots"><i></i><i></i><i></i></span><span>${label || "&nbsp;"}</span></div>`
        : "";
      return `<figure class="df-media">${chrome}<div class="df-media-box">${media}</div></figure>`;
    }).join("");
  }

  function tablesHtml(tables) {
    return tables.map((t) => {
      const rows = t.rows.map((row, r) => {
        const tag = t.header && r === 0 ? "th" : "td";
        return `<tr>${row.map((c) => `<${tag}${c.colspan > 1 ? ` colspan="${c.colspan}"` : ""}${c.rowspan > 1 ? ` rowspan="${c.rowspan}"` : ""}>${lines(c.text)}</${tag}>`).join("")}</tr>`;
      });
      return `<div class="df-table-card"><table class="df-table">${rows.join("")}</table></div>`;
    }).join("");
  }

  function sectionChips(deck, current) {
    return `<div class="df-section-chips">${(deck.sections || []).map((s, i) =>
      `<span class="df-chip${i === current ? " is-current" : ""}">${String(i + 1).padStart(2, "0")} · ${DF.esc(s.name)}</span>`).join("")}</div>`;
  }

  function titleHtml(text, mode) {
    const t = String(text || "");
    if (!t) return "";
    if (mode === "gradient") return `<span class="df-grad">${DF.esc(t)}</span>`;
    const words = t.split(" ");
    if ((mode === "tail" || mode === "head") && words.length > 1) {
      const n = Math.max(1, Math.round(words.length / (words.length > 3 ? 2.5 : 2)));
      const plain = mode === "tail" ? words.slice(0, words.length - n) : words.slice(n);
      const grad = mode === "tail" ? words.slice(words.length - n) : words.slice(0, n);
      return mode === "tail"
        ? `${DF.esc(plain.join(" "))} <span class="df-grad">${DF.esc(grad.join(" "))}</span>`
        : `<span class="df-grad">${DF.esc(grad.join(" "))}</span> ${DF.esc(plain.join(" "))}`;
    }
    if (mode === "tail" || mode === "head") return `<span class="df-grad">${DF.esc(t)}</span>`;
    return DF.esc(t);
  }

  DF.renderSlide = (deck, slide, opts = {}) => {
    const { w, h } = DF.canvasSize(deck);
    const el = DF.el("div", "df-slide");
    el.style.width = `${w}px`;
    el.style.height = `${h}px`;
    el.dataset.layout = slide.layout;
    const look = DF.applyTheme(el, DF.lookFor(deck, slide, opts.look), deck);
    const style = Object.assign({ title: "plain", bullets: "numbers", align: "left", deco: "none", brand: "none" }, DF.themeById(look).style);
    Object.entries(style).forEach(([k, v]) => { el.dataset[k] = v; });
    const sIdx = DF.sectionIndexOf(deck, slide.index);
    const section = (deck.sections || [])[sIdx];
    const eyebrow = section && section.name && section.name !== slide.title ? `<span class="df-eyebrow">${DF.esc(section.name)}</span>` : "";
    const title = titleHtml(slide.title, style.title);
    const heroTitle = title;
    const lede = slide.lede ? `<p class="df-lede">${lines(slide.lede)}</p>` : "";
    const captions = (slide.captions || []).length ? `<div class="df-captions">${slide.captions.map(lines).join("<br>")}</div>` : "";
    let body = "";

    switch (slide.layout) {
      case "title":
        body = `<div class="df-center-block is-left">
            <span class="df-eyebrow">${DF.esc(deck.author || (section && section.name) || "Presentation")}</span>
            <h1 class="df-h-display">${heroTitle}</h1>
            ${slide.subtitle ? `<p class="df-lede df-lede-lg">${lines(slide.subtitle)}</p>` : ""}
            <div class="df-title-rule"></div>
          </div>`;
        break;
      case "section":
        body = `<div class="df-center-block is-left">
            <span class="df-eyebrow">Section ${sIdx + 1} of ${(deck.sections || []).length}</span>
            <h1 class="df-h-display">${title}</h1>
            ${slide.subtitle ? `<p class="df-lede df-lede-lg">${lines(slide.subtitle)}</p>` : ""}
            ${sectionChips(deck, sIdx)}
          </div>`;
        break;
      case "statement":
        body = `<div class="df-center-block">
            ${eyebrow}
            <h1 class="df-h-display">${heroTitle}</h1>
            ${slide.subtitle ? `<p class="df-lede df-lede-lg">${lines(slide.subtitle)}</p>` : ""}
          </div>`;
        break;
      case "split":
        body = `<div class="df-split">
            <div class="df-col df-col-text">${eyebrow}<h2 class="df-h-title">${title}</h2>${lede}${bulletsHtml(slide.bullets)}</div>
            <div class="df-col df-col-media n-${slide.images.length}">${imagesHtml(deck, slide.images, { chrome: true })}</div>
          </div>`;
        break;
      case "image":
        body = `${eyebrow}<h2 class="df-h-title">${title}</h2>${lede}
          <div class="df-gallery n-${slide.images.length}">${imagesHtml(deck, slide.images, { chrome: false })}</div>`;
        break;
      case "table":
        body = `${eyebrow}<h2 class="df-h-title">${title}</h2>${lede}${tablesHtml(slide.tables)}${bulletsHtml(slide.bullets)}`;
        break;
      default:
        body = `${eyebrow}<h2 class="df-h-title">${title}</h2>${lede}${bulletsHtml(slide.bullets)}`;
    }
    el.innerHTML = `<div class="df-slide-bg"></div><div class="df-slide-inner">${body}${captions}</div>`;
    if (opts.number) el.insertAdjacentHTML("beforeend", `<span class="df-slide-num">${opts.number}</span>`);
    return el;
  };

  /** Shrink text until the slide content fits its canvas (needs the slide in the DOM). */
  DF.fit = (slideEl) => {
    const inner = slideEl.querySelector(".df-slide-inner");
    if (!inner) return;
    let fit = 1;
    inner.style.setProperty("--fit", "1");
    let guard = 0;
    while (inner.scrollHeight > inner.clientHeight + 2 && fit > 0.56 && guard++ < 12) {
      fit -= 0.04;
      inner.style.setProperty("--fit", fit.toFixed(2));
    }
  };

  /** Place a rendered slide inside `container`, scaled to fit; keeps scaling on resize. */
  DF.mount = (container, slideEl, deck) => {
    const { w, h } = DF.canvasSize(deck);
    let frame = container.querySelector(":scope > .df-frame");
    if (!frame) {
      frame = DF.el("div", "df-frame");
      container.replaceChildren(frame);
    }
    frame.replaceChildren(slideEl);
    const rescale = () => {
      const cw = container.clientWidth;
      const ch = container.clientHeight || cw * (h / w);
      const scale = Math.min(cw / w, ch / h) || 0;
      frame.style.width = `${w * scale}px`;
      frame.style.height = `${h * scale}px`;
      slideEl.style.transform = `scale(${scale})`;
    };
    rescale();
    DF.fit(slideEl);
    slideEl.querySelectorAll("img").forEach((img) => { if (!img.complete) img.addEventListener("load", () => DF.fit(slideEl), { once: true }); });
    if (!container.__dfObserver) {
      container.__dfObserver = new ResizeObserver(() => container.__dfRescale && container.__dfRescale());
      container.__dfObserver.observe(container);
    }
    container.__dfRescale = rescale;
    return slideEl;
  };

  // --------------------------------------------------------------------------
  // Cross-window sync (presenter console <-> audience window). Uses
  // BroadcastChannel when available plus postMessage to known windows, with
  // de-duplication, so it works over http:// and file://.
  // --------------------------------------------------------------------------
  DF.channel = (key) => {
    const tag = `deckforge:${key}`;
    const listeners = [];
    const peers = new Set();
    const seen = new Set();
    const sender = Math.random().toString(36).slice(2);
    let bc = null;
    try { bc = "BroadcastChannel" in global ? new BroadcastChannel(tag) : null; } catch (_) { bc = null; }
    const deliver = (msg) => {
      if (!msg || msg.__tag !== tag || msg.sender === sender || seen.has(msg.id)) return;
      seen.add(msg.id);
      if (seen.size > 500) seen.clear();
      listeners.forEach((fn) => fn(msg));
    };
    if (bc) bc.onmessage = (e) => deliver(e.data);
    global.addEventListener("message", (e) => {
      if (e.source && e.data && e.data.__tag === tag) peers.add(e.source);
      deliver(e.data);
    });
    if (global.opener) peers.add(global.opener);
    return {
      send(msg) {
        const full = Object.assign({}, msg, { __tag: tag, sender, id: `${sender}-${Date.now()}-${Math.random()}` });
        if (bc) { try { bc.postMessage(full); } catch (_) { /* ignore */ } }
        peers.forEach((w) => { try { if (!w.closed) w.postMessage(full, "*"); else peers.delete(w); } catch (_) { peers.delete(w); } });
      },
      on(fn) { listeners.push(fn); },
      addPeer(win) { if (win) peers.add(win); },
      close() { if (bc) bc.close(); }
    };
  };

  // --------------------------------------------------------------------------
  // Speaker notes: edit & save. With the DeckForge server, notes are saved into
  // the deck (library/ or examples/). Otherwise (file:// or a static host) they
  // are kept in this browser (localStorage) and re-applied on every load.
  // --------------------------------------------------------------------------
  const localKey = (deck) => `df-notes:${deck.__path}`;
  const serverPath = (deck) => (/^(library|examples)\/[\w.-]+$/.test(deck.__path || "") ? deck.__path : null);

  DF.localNotes = (deck) => {
    try { return JSON.parse(localStorage.getItem(localKey(deck)) || "{}"); } catch (_) { return {}; }
  };
  DF.applyLocalNotes = (deck) => {
    const local = DF.localNotes(deck);
    Object.entries(local).forEach(([i, text]) => {
      const slide = deck.slides[Number(i)];
      if (slide && typeof text === "string") Object.assign(slide, { notes: text, notes_edited: true, notes_auto: false, __local: true });
    });
    return Object.keys(local).length;
  };
  DF.canSaveNotes = (deck) => DF.isServer && Boolean(serverPath(deck));

  /** Save notes: updates = {index: text | null (revert)}. Resolves to {where, slides}. */
  DF.saveNotes = async (deck, updates) => {
    if (DF.canSaveNotes(deck)) {
      try {
        const data = await DF.api(`api/decks/${serverPath(deck)}/notes`, {
          method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ updates })
        });
        const local = DF.localNotes(deck);
        data.slides.forEach((u) => { Object.assign(deck.slides[u.index], u, { __local: false }); delete local[u.index]; });
        localStorage.setItem(localKey(deck), JSON.stringify(local));
        return { where: "server", slides: data.slides };
      } catch (err) {
        if (!/Failed to fetch|Not found|404/.test(err.message)) throw err;
      }
    }
    const local = DF.localNotes(deck);
    Object.entries(updates).forEach(([i, text]) => {
      const slide = deck.slides[Number(i)];
      if (text === null) {
        delete local[i];
        if (slide) Object.assign(slide, { notes: slide.source_notes || slide.original_notes || "", notes_edited: false, __local: false });
      } else {
        local[i] = text;
        if (slide) Object.assign(slide, { notes: text, notes_edited: true, notes_auto: false, __local: true });
      }
    });
    localStorage.setItem(localKey(deck), JSON.stringify(local));
    return { where: "browser", slides: [] };
  };

  /** Ask the server to write notes for a slide from its content and neighbours. */
  DF.suggestNotes = async (deck, index) => {
    if (!DF.canSaveNotes(deck)) throw new Error("Suggestions need the DeckForge server (python -m deckforge serve).");
    const data = await DF.api(`api/decks/${serverPath(deck)}/notes/suggest`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ index })
    });
    return data.notes;
  };

  /** Markdown of all notes (client-side, works offline too). */
  DF.notesMarkdown = (deck) => {
    const out = [`# ${deck.title} — speaker notes`, ""];
    deck.sections.forEach((sec) => {
      out.push(`## ${sec.name} (${DF.fmtMin(sec.budget_min)})`, "");
      sec.slides.forEach((i) => {
        const s = deck.slides[i];
        out.push(`### ${i + 1}. ${s.title || "Untitled"} · ${DF.fmtMin(DF.slideTarget(deck, i))}`, "", s.notes || "_No notes._", "");
      });
    });
    return out.join("\n");
  };

  /**
   * Inline notes editor (player drawer, presenter panel). `host` shows the notes;
   * returns {edit(), isEditing()}. Save with the button or Ctrl/Cmd+S; Esc cancels.
   */
  DF.notesEditor = ({ host, getDeck, getIndex, onSaved, toast }) => {
    let editing = false;
    const render = () => {
      const deck = getDeck();
      const slide = deck && deck.slides[getIndex()];
      host.classList.remove("is-editing");
      host.textContent = (slide && slide.notes) || "No speaker notes for this slide.";
    };
    const edit = () => {
      const deck = getDeck();
      if (!deck || editing) return;
      const index = getIndex();
      const slide = deck.slides[index];
      editing = true;
      host.classList.add("is-editing");
      host.innerHTML = `
        <textarea class="df-notes-text" aria-label="Speaker notes for slide ${index + 1}"></textarea>
        <div class="df-notes-actions">
          <button type="button" class="df-btn df-btn-primary df-btn-sm" data-n="save">Save <kbd>⌘/Ctrl S</kbd></button>
          <button type="button" class="df-btn df-btn-sm" data-n="cancel">Cancel <kbd>Esc</kbd></button>
          <button type="button" class="df-btn df-btn-sm df-btn-ghost" data-n="suggest" ${DF.canSaveNotes(deck) ? "" : "disabled title=\"Needs the DeckForge server\""}>✨ Suggest</button>
          <button type="button" class="df-btn df-btn-sm df-btn-ghost" data-n="revert" ${slide.notes_edited ? "" : "disabled"}>↺ Revert</button>
          <span class="df-notes-where">${DF.canSaveNotes(deck) ? "saves into the deck" : "saves in this browser"}</span>
        </div>`;
      const ta = host.querySelector("textarea");
      ta.value = slide.notes || "";
      ta.focus();
      const finish = () => { editing = false; render(); };
      const save = async (text) => {
        try {
          const res = await DF.saveNotes(deck, { [index]: text });
          toast && toast(res.where === "server" ? "Notes saved" : "Notes saved in this browser");
          finish();
          onSaved && onSaved(index, res);
        } catch (err) {
          toast && toast(`Could not save: ${err.message}`);
        }
      };
      ta.addEventListener("keydown", (e) => {
        e.stopPropagation();
        if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "s") { e.preventDefault(); save(ta.value); }
        if (e.key === "Escape") { e.preventDefault(); finish(); }
      });
      host.querySelector(".df-notes-actions").addEventListener("click", async (e) => {
        const act = e.target.closest("[data-n]");
        if (!act) return;
        if (act.dataset.n === "save") save(ta.value);
        if (act.dataset.n === "cancel") finish();
        if (act.dataset.n === "revert") save(null);
        if (act.dataset.n === "suggest") {
          try { ta.value = await DF.suggestNotes(deck, index); ta.focus(); } catch (err) { toast && toast(err.message); }
        }
      });
    };
    const saveIfEditing = async () => {
      if (!editing) return;
      const ta = host.querySelector("textarea");
      const deck = getDeck();
      const index = Number(ta.getAttribute("aria-label").match(/slide (\d+)/)[1]) - 1;
      const changed = ta.value !== (deck.slides[index].notes || "");
      editing = false;
      if (changed) {
        try {
          const res = await DF.saveNotes(deck, { [index]: ta.value });
          toast && toast(res.where === "server" ? "Notes saved" : "Notes saved in this browser");
        } catch (err) {
          toast && toast(`Could not save: ${err.message}`);
        }
      }
    };
    return { render, edit, saveIfEditing, isEditing: () => editing };
  };

  /** Resolve a sibling app page (player/presenter) from the current page. */
  DF.appUrl = (page, params) => {
    const q = new URLSearchParams(params);
    return `${DF.config.root}app/${page}.html?${q.toString()}`;
  };

  /** Tell the server a library deck was opened (for "recently used" ordering). */
  DF.markOpened = (deck) => {
    if (!DF.isServer || !deck.__path || !deck.__path.startsWith("library/")) return;
    DF.api(`api/presentations/${encodeURIComponent(deck.id)}/opened`, { method: "POST" }).catch(() => {});
  };
})(window);
