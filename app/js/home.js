/* ============================================================================
   DeckForge homepage: a showcase. A live stage plays example slides with the
   slide transitions (looks morph from one to the next), the 18 looks, the
   examples and the way into the three-step wizard / interactive tutorial.
   ============================================================================ */
(function () {
  "use strict";
  const DF = window.DeckForge;
  const $ = (id) => document.getElementById(id);

  // A random look every time the homepage opens (?look=<id> pins one).
  DF.applyTheme(document.documentElement, DF.wizard.siteLook(true));
  DF.wizard.mount({ active: "home", lookSelect: true });

  $("startTour").addEventListener("click", (e) => {
    e.preventDefault();
    DF.wizard.tour.start();
  });

  // ---------------------------------------------------------------- live stage
  const reel = []; // { deck, slide }
  let pos = 0;
  let playing = true;
  let timer = null;
  let forcedLook = null;

  function showReel(direction = 1, animate = true) {
    if (!reel.length) return;
    const { deck, slide } = reel[pos];
    DF.show($("heroStage"), DF.renderSlide(deck, slide, { look: forcedLook }), deck, { animate, direction });
    const look = DF.themeById(DF.lookFor(deck, slide, forcedLook));
    const slideTitle = slide.title && slide.title !== deck.title ? ` · ${slide.title}` : "";
    $("heroCaption").textContent = `${deck.title}${slideTitle} · ${look ? look.label : ""}`;
    document.querySelectorAll(".df-look-chip").forEach((c) => c.classList.toggle("is-on", c.dataset.look === (forcedLook || look.id)));
  }
  function step(d) {
    if (!reel.length) return;
    pos = (pos + d + reel.length) % reel.length;
    showReel(d);
  }
  function play(on) {
    playing = on;
    clearInterval(timer);
    $("heroPause").textContent = on ? "❚❚" : "▶";
    $("heroPause").setAttribute("aria-label", on ? "Pause" : "Play");
    if (on) timer = setInterval(() => step(1), 3800);
  }
  $("heroPrev").addEventListener("click", () => { play(false); step(-1); });
  $("heroNext").addEventListener("click", () => { play(false); step(1); });
  $("heroPause").addEventListener("click", () => play(!playing));

  // ---------------------------------------------------------------- looks strip
  $("lookStrip").innerHTML = DF.LOOKS.filter((l) => l.slide).map((l) =>
    `<button type="button" class="df-look-chip" data-look="${l.id}" title="${DF.esc(l.blurb)}">
       <i data-theme="${l.id}"></i><span>${String(l.slide).padStart(2, "0")} · ${DF.esc(l.label)}</span></button>`).join("");
  $("lookStrip").addEventListener("click", (e) => {
    const chip = e.target.closest("[data-look]");
    if (!chip) return;
    forcedLook = forcedLook === chip.dataset.look ? null : chip.dataset.look;
    play(false);
    showReel(1);
  });

  // ---------------------------------------------------------------- examples + reel
  (async function boot() {
    const index = await DF.loadIndex("examples");
    const strip = $("exampleStrip");
    strip.innerHTML = "";
    for (const item of index) {
      const card = DF.el("a", "df-example-card", `<div class="df-example-thumb"></div><b>${DF.esc(item.title)}</b>
        <span>${item.slides} slides · ${DF.fmtMin(item.duration_min)} · ${DF.esc(DF.styleShort(item.theme))}</span>`);
      card.href = DF.appUrl("player", { deck: item.path });
      strip.appendChild(card);
      const deck = { aspect: item.aspect, source_theme: item.source_theme, author: item.author, theme: item.theme,
        sections: [{ name: item.sections[0] ? item.sections[0].name : "", slides: [0] }], __base: `${item.path}/` };
      requestAnimationFrame(() => DF.mount(card.querySelector(".df-example-thumb"), DF.renderSlide(deck, Object.assign({}, item.cover, { index: 0 })), deck));
    }
    // The reel: the journey through the original talk, then a few slides of other examples.
    const picks = [["examples/all-teach-all-learn", [0, 3, 5, 7, 9, 11, 12, 14, 15, 16]], ["examples/quarterly-business-review", [3]],
      ["examples/offline-first-field-notes", [2]], ["examples/survival-analysis-workshop", [2]]];
    for (const [path, slides] of picks) {
      try {
        const deck = await DF.loadDeck(path);
        slides.filter((i) => i < deck.slides.length).forEach((i) => reel.push({ deck, slide: deck.slides[i] }));
      } catch (_) { /* example missing */ }
    }
    showReel(1, false);
    play(true);
  })();
})();
