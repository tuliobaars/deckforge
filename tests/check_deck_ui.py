#!/usr/bin/env python3
"""Browser checks for DeckForge decks: rendering, keyboard navigation, notes, console errors.

    python3 tests/check_deck_ui.py                      # all examples + synthetic deck + original deck + homepage
    python3 tests/check_deck_ui.py --quick              # synthetic deck + 2 examples + original deck + homepage
    python3 tests/check_deck_ui.py --server             # same, served by the DeckForge server (saves notes there)
    python3 tests/check_deck_ui.py --deck examples/town-hall-2026 --screenshots out/

For every deck it verifies in Chromium (Playwright):

* rendering — each slide renders with a layout and a look, text fits its canvas, images load;
* transitions — the previous slide fades out while the new one's elements arrive one by one;
* keyboard navigation — →/Space/PageDown/←/PageUp/Home/End, "N + Enter" jumps, URL hash;
* notes — every slide has notes, the drawer shows them, E edits and the edit autosaves,
  survives a reload, and ↺ Revert restores the original; the presenter console shows them;
* overview grid, help overlay, presenter console, the three wizard pages and the homepage;
* console — no console errors, page errors or failed requests.

Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(HERE)]

from playwright.sync_api import Error as PlaywrightError  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from deckforge.ingest import ingest  # noqa: E402
from deckforge.styling import LOOK_IDS  # noqa: E402

QUICK_EXAMPLES = ["examples/quarterly-business-review", "examples/all-teach-all-learn"]
# Expected when pages are opened from file:// before anything was imported: the optional
# library/index.js (previous presentations) does not exist yet — the server creates it.
OPTIONAL_OFFLINE = ("library/index.js",)


@dataclass
class Report:
    results: list[tuple[str, bool, str]] = field(default_factory=list)

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.results.append((name, bool(ok), detail))
        mark = "PASS" if ok else "FAIL"
        print(f"  [{mark}] {name}{f' — {detail}' if detail and not ok else ''}", flush=True)
        return bool(ok)

    @property
    def failed(self) -> list[tuple[str, bool, str]]:
        return [r for r in self.results if not r[1]]


class Console:
    """Collects console errors, uncaught exceptions and failed requests of a page."""

    def __init__(self, page, allow: tuple[str, ...] = ()):
        self.items: list[str] = []
        self.allow = allow
        page.on("console", lambda m: m.type == "error" and self._add(f"console: {m.text} @ {m.location.get('url', '')}"))
        page.on("pageerror", lambda e: self._add(f"pageerror: {e}"))
        # net::ERR_ABORTED = the browser cancelled the request itself (navigation, an iframe
        # switched to about:blank, a media source it will not use) — not a failure.
        page.on("requestfailed", lambda r: "ERR_ABORTED" not in (r.failure or "") and self._add(f"requestfailed: {r.url} ({r.failure})"))
        page.on("response", lambda r: r.status >= 400 and self._add(f"http {r.status}: {r.url}"))

    def _add(self, text: str) -> None:
        if not any(a in text for a in self.allow):
            self.items.append(text)

    def take(self) -> list[str]:
        items, self.items = self.items, []
        return items


# --- checks ---------------------------------------------------------------------------


def check_player(ctx, rep: Report, base: str, deck_path: str, label: str, shots: Path | None, server: bool,
                 bundle: bool = False) -> None:
    print(f"\n▶ {label}: player", flush=True)
    page = ctx.new_page()
    con = Console(page)
    try:
        _check_player(ctx, rep, page, con, base, deck_path, label, shots, server, bundle)
    except PlaywrightError as exc:
        errors = con.take()
        rep.check(f"{label}: player checks ran to completion", False,
                  f"{str(exc).splitlines()[0]}{' · ' + errors[0] if errors else ''}")
    finally:
        if not page.is_closed():
            page.close()


def _check_player(ctx, rep: Report, page, con, base: str, deck_path: str, label: str, shots: Path | None, server: bool,
                  bundle: bool) -> None:
    page.goto(f"{base}app/player.html?deck={deck_path}")
    counter = page.locator("#dfCounter")
    page.wait_for_function("document.querySelector('#dfCounter').textContent.includes('/') && !document.querySelector('#dfCounter').textContent.startsWith('–')", timeout=15000)
    total = int(counter.inner_text().split("/")[1])
    rep.check(f"{label}: loads ({total} slides)", total > 0)
    page.keyboard.press("n")
    rep.check(f"{label}: notes drawer opens (N)", "is-open" in (page.locator("#dfNotes").get_attribute("class") or ""))

    problems = {"render": [], "overflow": [], "images": [], "notes": [], "nav": []}
    looks = []
    transitions_ok = False
    for i in range(total):
        try:
            page.wait_for_function(f"document.querySelector('#dfCounter').textContent.trim() === '{i + 1} / {total}'", timeout=4000)
        except PlaywrightError:
            problems["nav"].append(f"slide {i + 1}: counter {counter.inner_text()!r}")
        if not page.url.endswith(f"#{i + 1}"):
            problems["nav"].append(f"slide {i + 1}: hash {page.url.rsplit('#', 1)[-1]}")
        info = page.evaluate("""() => {
            const slide = document.querySelector('#dfStage .df-slide.is-current');
            if (!slide) return null;
            const inner = slide.querySelector('.df-slide-inner');
            const imgs = [...slide.querySelectorAll('img')];
            return { layout: slide.dataset.layout, look: slide.dataset.theme,
                     overflow: inner.scrollHeight - inner.clientHeight,
                     text: inner.innerText.trim().length,
                     imgs: imgs.length, pending: imgs.filter(im => !im.complete).length,
                     broken: imgs.filter(im => im.complete && !im.naturalWidth).map(im => im.getAttribute('src')),
                     notes: document.querySelector('#dfNotesBody').innerText.trim() };
        }""")
        if not info or not info["layout"] or not info["look"] or not info["text"]:
            problems["render"].append(f"slide {i + 1}: {info}")
        else:
            looks.append(info["look"])
            if info["overflow"] > 2:
                problems["overflow"].append(f"slide {i + 1}: {info['overflow']}px")
            if info["pending"]:
                page.wait_for_function("[...document.querySelectorAll('#dfStage img')].every(im => im.complete)", timeout=8000)
            if info["broken"]:
                problems["images"].append(f"slide {i + 1}: {info['broken']}")
            if not info["notes"] or info["notes"].startswith("No speaker notes"):
                problems["notes"].append(f"slide {i + 1}")
        if shots:
            page.screenshot(path=str(shots / f"{label}-{i + 1:02d}.png"))
        if i < total - 1:
            page.keyboard.press(["ArrowRight", "Space", "PageDown"][i % 3])
            if i == 0:  # the first transition: cross-fade + staggered entrance
                stagger = page.evaluate("""() => {
                    const entering = document.querySelector('#dfStage .df-slide.df-enter');
                    if (!entering) return null;
                    return new Set([...entering.querySelectorAll('.df-anim')].map(el => getComputedStyle(el).animationDelay)).size;
                }""")
                transitions_ok = stagger is not None and stagger >= 2
            page.wait_for_function("document.querySelectorAll('#dfStage .df-slide').length === 1", timeout=4000)
    rep.check(f"{label}: every slide renders with a layout and a look", not problems["render"], "; ".join(problems["render"][:3]))
    rep.check(f"{label}: text fits every slide canvas", not problems["overflow"], "; ".join(problems["overflow"][:3]))
    rep.check(f"{label}: every image loads", not problems["images"], "; ".join(problems["images"][:3]))
    rep.check(f"{label}: every slide has speaker notes", not problems["notes"], ", ".join(problems["notes"][:5]))
    rep.check(f"{label}: → / Space / PageDown walk every slide (counter + #hash)", not problems["nav"], "; ".join(problems["nav"][:3]))
    rep.check(f"{label}: every look is a sample-deck look or the template", set(looks) <= set(LOOK_IDS) | {"pptx"}, str(set(looks)))
    if total > 1:
        rep.check(f"{label}: slide transition staggers the elements", transitions_ok)

    def at(n: int) -> bool:
        try:
            page.wait_for_function(f"document.querySelector('#dfCounter').textContent.trim() === '{n} / {total}'", timeout=3000)
            return True
        except PlaywrightError:
            return False

    page.keyboard.press("Home")
    ok = at(1)
    page.keyboard.press("End")
    ok = at(total) and ok
    page.keyboard.press("ArrowLeft")
    ok = at(max(1, total - 1)) and ok
    page.keyboard.press("PageUp")
    ok = at(max(1, total - 2)) and ok
    target = min(3, total)
    page.keyboard.type(str(target))
    page.keyboard.press("Enter")
    ok = at(target) and ok
    rep.check(f"{label}: Home / End / ← / PageUp / digits+Enter", ok)

    page.keyboard.press("g")
    grid = page.locator(".df-ov-card .df-slide")
    try:
        grid.nth(total - 1).wait_for(timeout=5000)
    except PlaywrightError:
        pass
    rep.check(f"{label}: overview grid shows every slide (G)", grid.count() == total, f"{grid.count()} thumbnails")
    page.keyboard.press("Escape")
    page.keyboard.press("?")
    help_open = "is-open" in (page.locator("#dfHelp").get_attribute("class") or "")
    page.keyboard.press("Escape")
    rep.check(f"{label}: help overlay (?) opens and Esc closes it",
              help_open and "is-open" not in (page.locator("#dfHelp").get_attribute("class") or ""))

    # --- notes: edit (autosaves), persist, revert
    page.keyboard.press("e")
    ta = page.locator("#dfNotesBody textarea")
    edited = f"UI check note {int(time.time())}"
    saved = False
    if ta.count():
        ta.fill(edited)
        try:
            page.wait_for_function("(document.querySelector('[data-n-state]') || {}).dataset?.state === 'saved'", timeout=6000)
            saved = True
        except PlaywrightError:
            saved = False
        ta.press("Escape")
    rep.check(f"{label}: E edits notes and they autosave", saved)
    page.reload()
    at(target)
    persisted = edited in page.locator("#dfNotesBody").inner_text()
    rep.check(f"{label}: edited notes survive a reload ({'server' if server else 'browser'})", persisted)
    page.keyboard.press("n")
    page.keyboard.press("e")
    reverted = False
    revert = page.locator('#dfNotesBody [data-n="revert"]')
    if revert.count() and revert.is_enabled():
        revert.click()
        try:
            page.wait_for_selector("#dfNotesBody textarea", state="detached", timeout=5000)
            reverted = edited not in page.locator("#dfNotesBody").inner_text() and bool(page.locator("#dfNotesBody").inner_text().strip())
        except PlaywrightError:
            reverted = False
    rep.check(f"{label}: ↺ Revert restores the original notes", reverted)

    errors = con.take()
    rep.check(f"{label}: no console errors in the player", not errors, "; ".join(errors[:3]))
    page.close()

    # presenter console and notes editor
    page = ctx.new_page()
    con = Console(page, allow=() if server else OPTIONAL_OFFLINE)
    page.goto(f"{base}app/presenter.html?deck={deck_path}&start=2")
    page.wait_for_function("document.querySelector('#pcCounter').textContent.includes('/')", timeout=15000)
    page.locator("#pcCalloutSkip").click()
    page.keyboard.press("ArrowRight")
    ok = page.locator("#pcCounter").inner_text().startswith("3 /") and len(page.locator("#pcNotes").inner_text().strip()) > 0
    ok = ok and page.locator("#pcNow .df-slide").count() == 1 and page.locator("#pcSections .df-sec-row").count() > 0
    rep.check(f"{label}: presenter console shows slide, notes and sections", ok)
    errors = con.take()
    rep.check(f"{label}: no console errors in the presenter console", not errors, "; ".join(errors[:3]))
    page.goto(f"{base}app/notes.html?deck={deck_path}")
    try:
        page.wait_for_selector(".df-ne-text", timeout=15000)
    except PlaywrightError:
        pass
    boxes = page.locator(".df-ne-text")
    filled = page.evaluate("[...document.querySelectorAll('.df-ne-text')].filter(t => t.value.trim()).length")
    rep.check(f"{label}: step 2 lists every slide with notes and minutes",
              boxes.count() == total and filled == total and page.locator(".df-ne-time").count() == total, f"{filled}/{boxes.count()}")
    page.goto(f"{base}app/present.html?deck={deck_path}")
    page.wait_for_selector("#prStage .df-slide", timeout=15000)
    rep.check(f"{label}: step 3 shows the deck and the ways to present",
              page.locator("#presentBtn").get_attribute("href") is not None and page.locator("#prTitle").inner_text() != "—")
    page.goto(f"{base}app/import.html?deck={deck_path}")
    page.wait_for_selector("#stylePreview .df-slide", timeout=15000)
    if not bundle:  # a standalone bundle has no samples or library to pick from
        rep.check(f"{label}: step 1 preselects the deck", page.locator(".df-sample.is-on").count() == 1)
    errors = con.take()
    rep.check(f"{label}: no console errors in the wizard pages", not errors, "; ".join(errors[:3]))
    page.close()


def check_original_deck(ctx, rep: Report, base: str, shots: Path | None) -> None:
    print("\n▶ original deck (deck/index.html)", flush=True)
    page = ctx.new_page()
    con = Console(page)
    try:
        _check_original_deck(rep, page, con, base, shots)
    except PlaywrightError as exc:
        rep.check("original deck: checks ran to completion", False, str(exc).splitlines()[0])
    finally:
        if not page.is_closed():
            page.close()


def _check_original_deck(rep: Report, page, con, base: str, shots: Path | None) -> None:
    page.goto(f"{base}deck/index.html")
    total = page.locator("section.slide").count()
    ok = True
    for i in range(total):
        ok = ok and page.locator("#slideCounter").inner_text() == f"{i + 1} / {total}"
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(60)
    rep.check(f"original deck: → walks all {total} slides", ok and total == 18)
    page.goto(f"{base}deck/index.html#1")
    page.reload()
    page.wait_for_timeout(600)
    broken = page.evaluate("[...document.images].filter(im => im.complete && !im.naturalWidth && im.getAttribute('src')).map(im => im.getAttribute('src'))")
    rep.check("original deck: brand images load (logos, cover, agenda bar)", not broken, str(broken))
    page.goto(f"{base}deck/index.html#10")
    page.reload()
    page.locator('[data-demo-kind="video"]').first.click()
    try:
        page.wait_for_function("(() => { const v = document.querySelector('.theatre-video'); return v && v.readyState >= 1 && v.duration > 50; })()", timeout=20000)
        info = page.evaluate("(() => { const v = document.querySelector('.theatre-video'); return { d: v.duration, src: v.currentSrc.split('/').pop(), cues: v.textTracks[0] ? v.textTracks[0].cues.length : 0 }; })()")
        rep.check(f"original deck: QuantSkill film plays ({info['src']}, {info['d']:.0f}s, {info['cues']} captions)", info["cues"] >= 10)
    except PlaywrightError:
        rep.check("original deck: QuantSkill film plays", False, "video did not load (needs H.264 or the .webm fallback)")
    if shots:
        page.screenshot(path=str(shots / "original-film.png"))
    page.keyboard.press("Escape")
    errors = con.take()
    rep.check("original deck: no console errors", not errors, "; ".join(errors[:3]))
    page.close()


def check_homepage(ctx, rep: Report, base: str, server: bool, shots: Path | None) -> None:
    print("\n▶ homepage (index.html)", flush=True)
    looks = []
    for _ in range(3):
        page = ctx.new_page()
        con = Console(page, allow=() if server else OPTIONAL_OFFLINE)
        page.goto(base + "index.html")
        page.wait_for_selector("#exampleStrip .df-example-card", timeout=15000)
        page.wait_for_selector("#heroStage .df-slide", timeout=15000)
        looks.append(page.locator("html").get_attribute("data-theme"))
        errors = con.take()
        if shots and len(looks) == 1:
            page.screenshot(path=str(shots / "homepage.png"))
        page.close()
    rep.check(f"homepage: opens in a sample-deck look each time ({', '.join(looks)})", all(l in LOOK_IDS for l in looks))
    rep.check("homepage: no console errors", not errors, "; ".join(errors[:3]))


# --- main ------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--deck", action="append", help="deck folder relative to the repo (repeatable)")
    parser.add_argument("--quick", action="store_true", help="synthetic deck + two examples")
    parser.add_argument("--server", action="store_true", help="serve with the DeckForge server instead of file://")
    parser.add_argument("--no-synthetic", action="store_true", help="skip the freshly ingested synthetic deck")
    parser.add_argument("--no-original", action="store_true", help="skip the handcrafted deck")
    parser.add_argument("--screenshots", type=Path, help="write a screenshot of every slide here")
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args(argv)

    if args.deck:
        decks = args.deck
    elif args.quick:
        decks = QUICK_EXAMPLES
    else:
        decks = sorted(f"examples/{p.name}" for p in (ROOT / "examples").iterdir() if (p / "deck.js").is_file())
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)

    rep = Report()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        server = None
        if args.server:
            from deckforge.library import Library
            from deckforge.server import make_server

            server = make_server(library=Library(tmp / "library"))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            base = server.url
        else:
            base = ROOT.as_uri() + "/"

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=not args.headed)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            try:
                if not args.no_synthetic:
                    from synthetic_pptx import make_synthetic

                    src = make_synthetic(tmp / "src")
                    if server:
                        item = server.library.add(src, theme="journey")
                        check_player(ctx, rep, base, item["path"], "synthetic", args.screenshots, True)
                    else:
                        bundle = ingest(src, tmp / "bundle", theme="journey")
                        check_player(ctx, rep, bundle.out_dir.as_uri() + "/", "deck", "synthetic", args.screenshots, False,
                                     bundle=True)
                for path in decks:
                    if server and path.startswith("examples/"):
                        # Check a copy in the temporary library so saving notes never
                        # modifies the committed examples.
                        copy = server.library.root / Path(path).name
                        shutil.copytree(ROOT / path, copy, dirs_exist_ok=True)
                        server.library.write_index()
                        path = f"library/{Path(path).name}"
                    check_player(ctx, rep, base, path, Path(path).name, args.screenshots, bool(server))
                if not args.no_original:
                    check_original_deck(ctx, rep, base, args.screenshots)
                check_homepage(ctx, rep, base, bool(server), args.screenshots)
            finally:
                browser.close()
                if server:
                    server.shutdown()
                    server.server_close()

    failed = rep.failed
    print(f"\n{len(rep.results) - len(failed)}/{len(rep.results)} checks passed.")
    for name, _, detail in failed:
        print(f"  FAIL {name}: {detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
