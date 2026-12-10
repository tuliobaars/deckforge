"""Browser tests (Playwright/Chromium): homepage showcase, the three-step wizard with
autosave, the interactive tutorial, the player (features, transitions, resume), demo
pages, the dual-screen presenter console and the handcrafted deck."""

from __future__ import annotations

import re
import threading

import pytest

from deckforge.library import Library
from deckforge.server import make_server

from conftest import REPO_ROOT

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect
pytestmark = pytest.mark.e2e


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as exc:  # browser binaries not installed
            pytest.skip(f"Chromium unavailable for Playwright: {exc}")
        yield browser
        browser.close()


@pytest.fixture
def context(browser):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    yield ctx
    ctx.close()


@pytest.fixture
def page(context):
    pg = context.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    return pg


@pytest.fixture
def server(tmp_path):
    srv = make_server(library=Library(tmp_path / "library"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def file_url(rel: str) -> str:
    path, _, rest = rel.partition("?")
    return (REPO_ROOT / path).as_uri() + (f"?{rest}" if rest else "")


CURRENT = "#dfStage .df-slide.is-current"


# --- homepage -------------------------------------------------------------------------


def test_homepage_showcase(page):
    from deckforge.styling import LOOK_IDS

    page.goto(file_url("index.html"))
    expect(page.locator(".df-wizard .df-step-link")).to_have_count(3)
    expect(page.locator(".df-step-link.is-disabled")).to_have_count(2)  # steps 2-3 need a presentation
    expect(page.locator("#wzStatus")).to_contain_text("Offline")
    expect(page.locator("#heroStage .df-slide.is-current")).to_be_attached()
    expect(page.locator("#heroCaption")).to_contain_text("All Teach All Learn")
    expect(page.locator(".df-look-chip")).to_have_count(18)
    expect(page.locator("#exampleStrip .df-example-card")).to_have_count(10)
    assert page.locator("html").get_attribute("data-theme") in LOOK_IDS
    page.click("#heroNext")
    expect(page.locator("#heroStage .df-slide.df-enter")).to_be_attached()     # transition
    page.locator('.df-look-chip[data-look="golden-hour"]').click()
    expect(page.locator("#heroStage .df-slide.is-current")).to_have_attribute("data-theme", "golden-hour")
    assert page.errors == []


def test_homepage_starts_with_a_random_look(page):
    from deckforge.styling import LOOK_IDS

    seen = set()
    for _ in range(6):
        page.goto(file_url("index.html"))
        expect(page.locator("#exampleStrip .df-example-card")).to_have_count(10)
        look = page.locator("html").get_attribute("data-theme")
        assert look in LOOK_IDS
        seen.add(look)
    assert len(seen) > 1  # 6 draws from 18 looks: identical every time is ~1e-6
    page.goto(file_url("index.html?look=golden-hour"))
    expect(page.locator("html")).to_have_attribute("data-theme", "golden-hour")
    expect(page.locator("#wzLook")).to_have_value("golden-hour")
    # the wizard pages keep the session's look
    page.goto(file_url("app/import.html"))
    expect(page.locator("html")).to_have_attribute("data-theme", "golden-hour")


# --- the wizard: import → notes & timing → present ---------------------------------------------


def test_wizard_flow_with_autosave(page, server, sample_pptx):
    page.goto(server.url + "app/import.html")
    expect(page.locator("#wzStatus")).to_contain_text("Server connected")
    expect(page.locator("#nextBtn")).to_be_disabled()
    page.set_input_files("#fileInput", str(sample_pptx))
    expect(page.locator("#sourceSummary")).to_contain_text("sample.pptx")
    page.click('[data-style="acme-template"]')
    expect(page.locator("#stylePreview .df-slide.is-current")).to_have_attribute("data-theme", "acme-agenda")
    page.click("#nextBtn")

    # step 2 · notes & timing
    page.wait_for_url("**/app/notes.html?deck=library%2Fsample*", timeout=30_000)
    expect(page.locator(".df-step-link.is-done")).to_have_count(1)
    rows = page.locator(".df-ne-row")
    expect(rows).to_have_count(4)
    expect(rows.nth(3).locator(".df-badge")).to_have_text("AutoNotes")
    rows.nth(1).locator("textarea").fill("• Agenda, rewritten by hand")   # autosaves, no button
    expect(page.locator("#neState")).to_have_text("All changes saved ✓", timeout=10_000)
    lib = Library(server.library.root)
    assert lib.get("sample")["slides"][1]["notes"] == "• Agenda, rewritten by hand"
    expect(rows.nth(1).locator(".df-badge")).to_have_text("edited")

    rows.nth(2).locator(".df-ne-time").fill("5")                          # minutes autosave
    expect(rows.nth(2).locator(".df-ne-source")).to_have_text("set by you", timeout=10_000)
    expect(page.locator("#timeTotal")).to_contain_text("planned")
    assert lib.get("sample")["slides"][2]["time_override"] == 5

    page.fill("#setMax", "6")                                            # settings autosave
    expect(page.locator("#setState")).to_have_text("All changes saved ✓", timeout=10_000)
    expect(page.locator("#timeTotal")).to_contain_text("of 6 min max")
    assert lib.get("sample")["duration_min"] <= 6

    rows.nth(2).locator('[data-act="suggest"]').click()
    expect(rows.nth(2).locator("textarea")).to_have_value(re.compile(r"the table: Q1 and Q2 by Region"))
    rows.nth(1).locator('[data-act="revert"]').click()
    expect(rows.nth(1).locator("textarea")).to_have_value("Keep the agenda short.")
    page.click("#nextBtn")

    # step 3 · present
    page.wait_for_url("**/app/present.html?deck=library%2Fsample*")
    expect(page.locator(".df-step-link.is-done")).to_have_count(2)
    expect(page.locator("#prTitle")).to_have_text("Quarterly Review")
    expect(page.locator("#presentBtn")).to_have_attribute("href", re.compile(r"presenter\.html\?.*deck=library%2Fsample"))
    for button, name in (("#exPptx", "sample-with-notes.pptx"), ("#exStandalone", "sample-standalone.zip"),
                         ("#exJson", "sample.json"), ("#exMd", "sample-notes.md")):
        with page.expect_download() as dl:
            page.click(button)
        assert dl.value.suggested_filename == name
    expect(page.locator("#libraryCards .df-card")).to_have_count(1)
    page.locator("#tools summary").click()
    page.click('[data-tool="check"]')
    expect(page.locator("#toolOutput")).to_contain_text("All local references resolve")
    page.once("dialog", lambda d: d.accept())
    page.locator('#libraryCards [data-act="delete"]').click()
    expect(page.locator("#libraryCards .df-empty")).to_be_visible()
    assert page.errors == []


def test_wizard_sample_is_imported_as_a_copy(page, server):
    page.goto(server.url + "app/import.html")
    page.click('[data-source="examples/sprint-42-review"]')
    expect(page.locator("#sourceSummary")).to_contain_text("A copy of this sample")
    page.click('[data-style="match"]')
    page.click("#nextBtn")
    page.wait_for_url("**/app/notes.html?deck=library%2Fsprint-42-review*", timeout=30_000)
    assert Library(server.library.root).get("sprint-42-review")["theme"] == "match"


def test_wizard_offline_uses_samples_directly(page):
    page.goto(file_url("app/import.html"))
    expect(page.locator("#offlineNote")).to_be_visible()
    expect(page.locator("#fileInput")).to_be_disabled()
    page.click('[data-source="examples/town-hall-2026"]')
    page.click('[data-style="lumen-day"]')
    page.click("#nextBtn")
    page.wait_for_url("**/app/notes.html?deck=examples%2Ftown-hall-2026&theme=lumen-day")
    expect(page.locator("#setMax")).to_be_disabled()
    box = page.locator(".df-ne-text").first
    box.fill("Offline edit")
    expect(page.locator("#neState")).to_have_text("Saved in this browser ✓", timeout=10_000)
    page.reload()
    expect(page.locator(".df-ne-text").first).to_have_value("Offline edit")
    page.evaluate("localStorage.clear()")


def test_import_rejects_non_pptx(page, server, tmp_path):
    bogus = tmp_path / "notes.pptx"
    bogus.write_text("not a presentation", encoding="utf-8")
    page.goto(server.url + "app/import.html")
    expect(page.locator("#wzStatus")).to_contain_text("Server connected")
    page.set_input_files("#fileInput", str(bogus))
    page.click("#nextBtn")
    expect(page.locator("#importMsg")).to_contain_text("not a .pptx")
    expect(page.locator("#importMsg")).to_have_class("df-msg is-error")


# --- interactive tutorial -------------------------------------------------------------------


def test_interactive_tutorial_spans_the_three_steps(page, server):
    page.goto(server.url)
    page.click("#startTour")
    page.wait_for_url("**/app/import.html")
    card = page.locator(".df-tour-card")
    expect(card).to_contain_text("A three-step wizard")
    card.locator('[data-t="next"]').click()
    expect(card).to_contain_text("Choose a presentation")
    expect(card.locator(".df-tour-wait")).to_be_visible()          # waits for the user
    page.click('[data-source="examples/quarterly-business-review"]')
    expect(card).to_contain_text("Choose how to recreate it")
    page.click('[data-style="journey"]')
    expect(card).to_contain_text("Live preview")
    card.locator('[data-t="next"]').click()
    expect(card).to_contain_text("Import and continue")
    page.click("#nextBtn")

    page.wait_for_url("**/app/notes.html*", timeout=30_000)
    expect(card).to_contain_text("AutoNotes and a time limit")
    expect(card).to_contain_text("step 2 of 3")
    for _ in range(4):  # edit a note · minutes · autosave status · next
        card.locator('[data-t="next"]').click()
    expect(card).to_contain_text("On to presenting")
    page.click("#nextBtn")

    page.wait_for_url("**/app/present.html*")
    expect(card).to_contain_text("Present on two screens")
    for _ in range(3):
        card.locator('[data-t="next"]').click()
    expect(card).to_contain_text("Your presentations")
    card.locator('[data-t="next"]').click()                          # Finish
    expect(page.locator(".df-tour-layer")).to_have_count(0)
    assert page.evaluate("sessionStorage.getItem('df-tour')") is None
    assert page.errors == []


def test_tutorial_can_be_ended(page):
    page.goto(file_url("app/import.html?tour=1"))
    expect(page.locator(".df-tour-card")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".df-tour-layer")).to_have_count(0)
    page.click("#wzTour")                                            # restart from the top bar
    expect(page.locator(".df-tour-card")).to_contain_text("A three-step wizard")


# --- player ----------------------------------------------------------------------------


def test_player_features(page):
    page.goto(file_url("app/player.html?deck=examples/quarterly-business-review#1"))
    counter = page.locator("#dfCounter")
    expect(counter).to_have_text("1 / 8")
    expect(page.locator("html")).to_have_attribute("data-theme", "acme-cover")  # Acme template: cover first
    expect(page.locator(CURRENT)).to_have_attribute("data-layout", "title")

    page.keyboard.press("ArrowRight")
    expect(counter).to_have_text("2 / 8")
    expect(page.locator("html")).to_have_attribute("data-theme", "acme-agenda")
    assert page.url.endswith("#2")
    page.keyboard.press("4")
    page.keyboard.press("Enter")
    expect(counter).to_have_text("4 / 8")
    expect(page.locator("#dfSectionLabel")).to_have_text("2/3 · Performance")

    page.keyboard.press("t")
    expect(page.locator("#dfTimer")).to_have_class("df-hud timer active")
    page.wait_for_timeout(1300)
    expect(page.locator("#dfTimer")).not_to_contain_text("17:00")

    page.keyboard.press("n")
    expect(page.locator("#dfNotes")).to_have_class("df-notes is-open")
    expect(page.locator("#dfNotesBody")).to_contain_text("August step")

    page.keyboard.press("g")
    expect(page.locator("#dfOverview")).to_have_class("df-modal is-open")
    expect(page.locator(".df-ov-section")).to_have_count(3)
    expect(page.locator(".df-ov-card .df-slide")).to_have_count(8)
    page.locator(".df-ov-card").nth(6).click()
    expect(counter).to_have_text("7 / 8")

    page.keyboard.press("v")
    expect(page.locator("#dfTheme")).to_have_value("acme-cover")
    page.select_option("#dfTheme", "stage-amber")
    expect(page.locator("html")).to_have_attribute("data-theme", "stage-amber")
    expect(page.locator(CURRENT)).to_have_attribute("data-title", "head")
    page.select_option("#dfTheme", "")
    expect(page.locator("html")).to_have_attribute("data-theme", "acme-content")

    page.keyboard.press("b")
    expect(page.locator("#dfBlack")).to_have_class("df-black is-on")
    page.keyboard.press("b")
    page.keyboard.press("?")
    expect(page.locator("#dfHelp")).to_have_class("df-modal is-open")
    page.keyboard.press("Escape")
    page.keyboard.press("End")
    expect(counter).to_have_text("8 / 8")
    assert page.errors == []


def test_slide_transitions_and_motion_toggle(page):
    page.goto(file_url("app/player.html?deck=examples/quarterly-business-review#3"))
    expect(page.locator("#dfCounter")).to_have_text("3 / 8")
    # Press → inside the page and read the stage in the same tick (the old slide only lives ~0.6 s).
    state = page.evaluate("""() => {
        document.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
        const slides = [...document.querySelectorAll('#dfStage .df-slide')];
        const entering = document.querySelector('#dfStage .df-slide.df-enter');
        return { classes: slides.map(s => s.className),
                 delays: [...entering.querySelectorAll('.df-anim')].map(el => getComputedStyle(el).animationDelay) };
    }""")
    assert state["classes"] == ["df-slide df-leave", "df-slide is-current df-enter"]  # cross-fade
    delays = state["delays"]
    entering = page.locator("#dfStage .df-slide.df-enter")
    assert len(delays) >= 5 and len(set(delays)) >= 5                          # elements arrive one by one
    expect(page.locator("#dfStage .df-slide")).to_have_count(1, timeout=3000)  # old slide removed
    page.keyboard.press("ArrowLeft")
    expect(entering).to_have_attribute("data-dir", "back")
    page.keyboard.press("m")                                                   # animations off
    expect(page.locator("#dfToast")).to_contain_text("animations off")
    page.keyboard.press("ArrowRight")
    expect(page.locator("#dfStage .df-slide")).to_have_count(1)
    expect(page.locator("#dfStage .df-slide.df-enter")).to_have_count(0)
    page.keyboard.press("m")
    assert page.errors == []


def test_player_resumes_where_you_left(page):
    page.goto(file_url("app/player.html?deck=examples/launching-lumen-notes"))
    expect(page.locator("#dfCounter")).to_have_text("1 / 6")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    page.goto(file_url("app/player.html?deck=examples/launching-lumen-notes"))
    expect(page.locator("#dfCounter")).to_have_text("3 / 6")
    expect(page.locator("#dfToast")).to_contain_text("Resumed at slide 3")


def test_journey_morphs_through_all_looks(page):
    from deckforge.styling import LOOK_IDS

    page.goto(file_url("app/player.html?deck=examples/all-teach-all-learn#1"))
    seen = []
    for i in range(18):
        expect(page.locator("#dfCounter")).to_have_text(f"{i + 1} / 18")
        seen.append(page.locator("html").get_attribute("data-theme"))
        page.keyboard.press("ArrowRight")
    assert seen == LOOK_IDS
    assert page.errors == []


def test_player_notes_autosave_offline(page):
    page.goto(file_url("app/player.html?deck=examples/sprint-42-review#2"))
    expect(page.locator("#dfCounter")).to_have_text("2 / 6")
    page.keyboard.press("e")
    ta = page.locator("#dfNotesBody textarea")
    expect(ta).to_be_visible()
    ta.fill("My offline note")
    page.keyboard.press("ArrowRight")                        # typing in the editor does not navigate
    expect(page.locator("#dfCounter")).to_have_text("2 / 6")
    expect(page.locator("[data-n-state]")).to_have_text("saved in this browser ✓", timeout=5000)
    page.reload()
    expect(page.locator("#dfNotesBody")).to_have_text("My offline note")
    page.keyboard.press("e")
    page.locator("#dfNotesBody textarea").fill("Saved by navigating away")
    page.locator("#dfNext").click()                           # flushes the open editor
    page.locator("#dfPrev").click()
    expect(page.locator("#dfNotesBody")).to_have_text("Saved by navigating away")
    page.evaluate("localStorage.clear()")
    assert page.errors == []


def test_player_missing_deck(page):
    page.goto(file_url("app/player.html?deck=examples/nope"))
    expect(page.locator(".df-error")).to_contain_text("Could not open")


def test_template_logo_and_original_colours(page):
    page.goto(file_url("app/player.html?deck=examples/onboarding-week-one#4"))
    slide = page.locator(CURRENT)
    expect(slide).to_have_attribute("data-theme", "pptx")
    expect(slide).to_have_attribute("data-deck", "onboarding-week-one")
    expect(slide.locator(".df-template-logo")).to_have_attribute("src", re.compile(r"images/template-logo\.png$"))
    accent = page.evaluate("getComputedStyle(document.querySelector('#dfStage .df-slide.is-current')).getPropertyValue('--accent').trim()")
    assert accent in ("#6c1d45", "rgb(108, 29, 69)")        # from theme.css of the imported template


# --- demo pages ------------------------------------------------------------------------


def test_demo_gallery_and_variants(page):
    page.goto(file_url("demo/index.html"))
    expect(page.locator("[data-variant]")).to_have_count(18)
    expect(page.locator("[data-variant] .df-slide")).to_have_count(18)
    page.locator('[data-variant="neue-dark"]').click()
    page.wait_for_url("**/demo/neue-dark.html*")
    expect(page.locator("html")).to_have_attribute("data-theme", "neue-dark")
    picker = page.locator("#dfExampleSelect")
    expect(picker.locator("option")).to_have_count(10)
    picker.select_option("examples/clinical-data-standards-101")
    expect(page.locator("#dfCounter")).to_have_text("1 / 9")
    page.click("#dfExNext")
    expect(picker).to_have_value("examples/offline-first-field-notes")
    page.click("#dfExPrev")
    page.keyboard.press("ArrowRight")
    page.click("#dfLookNext")
    page.wait_for_url("**/demo/neue-emerald.html*")
    expect(page.locator("html")).to_have_attribute("data-theme", "neue-emerald")
    expect(page.locator("#dfCounter")).to_have_text("2 / 9")
    assert page.errors == []


# --- dual-screen presenter -------------------------------------------------------------


@pytest.mark.parametrize("mode", ["server", "file"])
def test_presenter_drives_audience_window(context, page, server, mode):
    rel = "app/presenter.html?deck=examples/all-teach-all-learn&theme=lab-twilight"
    page.goto(server.url + rel if mode == "server" else file_url(rel))
    expect(page.locator("#pcTitle")).to_have_text("All Teach All Learn")
    with context.expect_page() as popup:
        page.click("#pcCalloutOpen")
    audience = popup.value
    audience.wait_for_load_state()
    expect(audience.locator("body")).to_have_class("df-player df-audience")
    expect(audience.locator("#dfCounter")).to_have_text("1 / 18")
    expect(page.locator("#pcConn")).to_have_text("Audience: live")
    page.keyboard.press("ArrowRight")                       # advancing from slide 1 starts the timer
    expect(audience.locator("#dfCounter")).to_have_text("2 / 18")
    expect(page.locator("#pcTimer")).to_contain_text("Pause")
    audience.keyboard.press("ArrowRight")
    expect(page.locator("#pcCounter")).to_have_text("3 / 18")
    page.locator(".df-sec-row").nth(2).click()
    expect(audience.locator("#dfCounter")).to_have_text("11 / 18")
    page.select_option("#pcTheme", "neue-light")
    expect(audience.locator("html")).to_have_attribute("data-theme", "neue-light")
    page.keyboard.press("b")
    expect(audience.locator("#dfBlack")).to_have_class("df-black is-on")
    assert page.errors == []


def test_presenter_restores_timing_after_reload(page):
    rel = "app/presenter.html?deck=examples/town-hall-2026"
    page.goto(file_url(rel))
    page.click("#pcCalloutSkip")
    page.keyboard.press("ArrowRight")                       # starts the timer
    page.wait_for_timeout(5300)                             # autosaved every 5 s
    page.keyboard.press("ArrowRight")
    page.goto(file_url(rel))
    expect(page.locator("#pcCounter")).to_have_text("3 / 5")
    expect(page.locator("#pcToast")).to_contain_text("Restored your timing")
    assert page.locator("#pcElapsed").inner_text() != "00:00"
    page.keyboard.press("r")
    expect(page.locator("#pcElapsed")).to_have_text("00:00")
    assert page.evaluate("localStorage.getItem('df-presenter:examples/town-hall-2026')") is None


# --- handcrafted deck and the UI checker ----------------------------------------------------


def test_handcrafted_deck_html_demos(page):
    page.goto(file_url("deck/index.html") + "#7")
    expect(page.locator("#slideCounter")).to_have_text("7 / 18")
    page.keyboard.press("d")
    expect(page.locator("#theatreBody img.theatre-image")).to_have_attribute("src", "assets/shots/teal-neue-home.jpg")
    page.keyboard.press("Escape")
    page.goto(file_url("deck/index.html") + "#9")
    page.reload()
    page.keyboard.press("d")
    expect(page.locator("#theatreBody iframe")).to_have_attribute("src", "demos/tealdeck.html")
    assert page.errors == []


def test_standalone_export_works_offline(page, server, sample_pptx, tmp_path):
    import io
    import urllib.request
    import zipfile

    from test_server import upload

    deck_id = upload(server, sample_pptx.read_bytes(), "Offline Talk.pptx", "?theme=golden-hour")[1]["presentation"]["id"]
    with urllib.request.urlopen(f"{server.url}api/presentations/{deck_id}/standalone.zip") as resp:
        zipfile.ZipFile(io.BytesIO(resp.read())).extractall(tmp_path)
    page.goto((tmp_path / deck_id / "index.html").as_uri())
    page.wait_for_url("**/app/player.html?deck=deck*")
    expect(page.locator("#dfCounter")).to_have_text("1 / 4")
    expect(page.locator("html")).to_have_attribute("data-theme", "golden-hour")
    assert page.errors == []


def test_check_deck_ui_script():
    """The standalone UI checker passes: python3 tests/check_deck_ui.py (one example + synthetic)."""
    import subprocess
    import sys

    proc = subprocess.run(
        [sys.executable, "tests/check_deck_ui.py", "--deck", "examples/town-hall-2026", "--no-original"],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=280, check=False,
    )
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-2000:]
    assert "checks passed" in proc.stdout and "FAIL" not in proc.stdout
