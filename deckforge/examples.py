"""Generate the ten example presentations (real .pptx files) and build them as decks.

1. ``all-teach-all-learn`` — the current handcrafted talk, extracted from ``deck/index.html``
2. ``quarterly-business-review`` — corporate review: KPI tables, merged cells, a chart
3. ``clinical-data-standards-101`` — 4:3 training deck with section headers and a diagram
4. ``offline-first-field-notes`` — image-heavy meetup talk built from app screenshots
5. ``launching-lumen-notes`` — product launch with screenshots and big statements
6. ``sprint-42-review`` — engineering review *without notes* (DeckForge writes them)
7. ``user-research-findings`` — research readout *without notes*, capped at 8 minutes
8. ``onboarding-week-one`` — onboarding deck kept in its own PPTX template, no notes
9. ``survival-analysis-workshop`` — workshop with a generated Kaplan–Meier chart, partial notes
10. ``town-hall-2026`` — town hall; all notes rewritten, capped at 15 minutes

Each example also picks how it is recreated (a look, ``journey`` or ``acme-template``).

``python -m deckforge examples`` regenerates ``examples/`` (pptx + deck folders + index).
All figures in the examples are illustrative.
"""

from __future__ import annotations

import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Callable

import lxml.html
from PIL import Image, ImageDraw, ImageFont

from .authoring import DeckWriter
from .library import Library
from .paths import deck_path, examples_dir

AUTHOR = "Ana Lima"

EXAMPLES: list[dict[str, Any]] = [
    {"id": "all-teach-all-learn", "theme": "journey"},
    {"id": "quarterly-business-review", "theme": "acme-template"},
    {"id": "clinical-data-standards-101", "theme": "neue-bridge"},
    {"id": "offline-first-field-notes", "theme": "lumen-quant"},
    {"id": "launching-lumen-notes", "theme": "lumen-day"},
    {"id": "sprint-42-review", "theme": "neue-dark"},
    {"id": "user-research-findings", "theme": "lumen-polyglot", "max_minutes": 8},
    {"id": "onboarding-week-one", "theme": "pptx"},
    {"id": "survival-analysis-workshop", "theme": "neue-emerald"},
    {"id": "town-hall-2026", "theme": "stage-amber", "notes": "all", "max_minutes": 15},
]


# --- image helpers -----------------------------------------------------------------------


def _shrink(src: Path, dest_dir: Path, max_width: int = 1280) -> Path:
    """Downscale a screenshot to keep the example .pptx files small."""
    dest = dest_dir / (src.stem + ".jpg")
    with Image.open(src) as im:
        im = im.convert("RGB")
        if im.width > max_width:
            im = im.resize((max_width, round(im.height * max_width / im.width)), Image.LANCZOS)
        im.save(dest, "JPEG", quality=82, optimize=True)
    return dest


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size=size)


def _bar_chart(path: Path, labels: list[str], values: list[float], title: str, color: str) -> Path:
    w, h, pad = 1200, 700, 90
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)
    d.text((pad, 30), title, fill="#1f2937", font=_font(34))
    top, bottom = 110, h - 80
    vmax = max(values) * 1.15
    for i in range(5):
        y = bottom - (bottom - top) * i / 4
        d.line((pad, y, w - 40, y), fill="#e5e7eb", width=2)
        d.text((20, y - 12), f"{vmax * i / 4:.0f}", fill="#6b7280", font=_font(20))
    slot = (w - pad - 40) / len(values)
    for i, (label, value) in enumerate(zip(labels, values)):
        x0 = pad + i * slot + slot * 0.18
        x1 = pad + (i + 1) * slot - slot * 0.18
        y0 = bottom - (bottom - top) * value / vmax
        d.rounded_rectangle((x0, y0, x1, bottom), radius=8, fill=color)
        d.text((x0, y0 - 32), f"{value:g}", fill="#111827", font=_font(22))
        d.text((x0, bottom + 14), label, fill="#374151", font=_font(22))
    im.save(path, "PNG")
    return path


def _pipeline_diagram(path: Path, steps: list[tuple[str, str]], colors: list[str]) -> Path:
    w, h = 1400, 420
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)
    n = len(steps)
    box_w, gap = 260, (w - 80 - 260 * n) / (n - 1)
    for i, ((name, sub), color) in enumerate(zip(steps, colors)):
        x = 40 + i * (box_w + gap)
        d.rounded_rectangle((x, 120, x + box_w, 300), radius=24, fill=color)
        d.text((x + 24, 150), name, fill="white", font=_font(40))
        d.text((x + 24, 220), sub, fill="white", font=_font(22))
        if i < n - 1:
            ax = x + box_w + 12
            d.line((ax, 210, ax + gap - 24, 210), fill="#64748b", width=6)
            d.polygon([(ax + gap - 24, 196), (ax + gap - 8, 210), (ax + gap - 24, 224)], fill="#64748b")
    im.save(path, "PNG")
    return path


# --- 1. the current handcrafted talk -------------------------------------------------------


def _clean(text: str) -> str:
    return " ".join(text.split())


def _html_text(fragment: str) -> str:
    if not fragment.strip():
        return ""
    return _clean(lxml.html.fragment_fromstring(fragment, create_parent="div").text_content())


def extract_handcrafted_slides(index_html: Path) -> list[dict[str, Any]]:
    """Pull title, lede, bullets, screenshot, notes and timing out of each deck slide."""
    doc = lxml.html.fromstring(index_html.read_text(encoding="utf-8"))
    for br in doc.iter("br"):
        br.tail = " " + (br.tail or "")
    for tag in doc.xpath('//*[contains(concat(" ", normalize-space(@class), " "), " mini-tag ")]'):
        tag.drop_tree()
    slides = []
    for sec in doc.xpath('//section[contains(concat(" ", normalize-space(@class), " "), " slide ")]'):
        heading = sec.xpath(".//h1|.//h2")
        lede = sec.xpath('.//p[contains(@class, "lede")]')
        bullets: list[str] = []
        for li in sec.xpath('.//ul[contains(@class, "feat-list")]/li'):
            bullets.append(_clean("".join(li.xpath("./div")[0].itertext())) if li.xpath("./div") else _clean(li.text_content()))
        if not bullets:
            for row in sec.xpath('.//*[contains(@class, "agenda-row")]'):
                t = _clean("".join(row.xpath('.//*[@class="agenda-title"]')[0].itertext()))
                desc = _clean("".join(row.xpath('.//*[@class="agenda-desc"]')[0].itertext()))
                when = _clean("".join(row.xpath('.//*[@class="agenda-time"]')[0].itertext()))
                bullets.append(f"{t} ({when}): {desc}")
        if not bullets:
            for chain in sec.xpath('.//*[contains(@class, "lineage-chain")]'):
                nodes = [_clean(n.xpath("string(./text())")) or _clean(n.text_content()) for n in chain.xpath('./*[contains(@class, "l-node")]')]
                bullets.append(" → ".join(nodes))
        if not bullets:
            for card in sec.xpath('.//*[contains(@class, "card") or contains(@class, "voice-card")][.//h3]'):
                name = _clean(card.xpath(".//h3")[0].text_content())
                desc = card.xpath(".//p")
                if desc:
                    bullets.append(f"{name}: {_clean(desc[0].text_content())}")
        if not bullets:
            for tile in sec.xpath('.//button[contains(@class, "dock-btn")]/strong'):
                bullets.append(_clean(tile.text_content()).rstrip("▶🎤🎛 ").strip())
        image = None
        for src in sec.xpath('.//*[contains(@class, "media-frame")]//img/@src'):
            if "assets/shots/" in src:
                image = src
                break
        time = sec.get("data-time", "")
        minutes = float(time.split()[0]) if time and time.split()[0].replace(".", "").isdigit() else None
        slides.append(
            {
                "short_title": sec.get("data-short-title", ""),
                "title": _clean(heading[0].text_content()) if heading else sec.get("data-short-title", ""),
                "lede": _clean(lede[0].text_content()) if lede else "",
                "bullets": bullets,
                "image": image,
                "notes": _html_text(sec.get("data-notes", "")),
                "minutes": minutes,
            }
        )
    return slides


def build_all_teach_all_learn(path: Path, work: Path) -> Path:
    deck_dir = deck_path()
    slides = extract_handcrafted_slides(deck_dir / "index.html")
    w = DeckWriter(
        "All Teach All Learn",
        author=AUTHOR,
        subject="From Static Outputs to Living Instruments",
        theme_name="Acme Corp",
        theme_colors={"accent1": "FF671F", "accent2": "EB3300", "accent3": "FF9E1B", "dk2": "101820"},
        major_font="Aptos Display",
        minor_font="Aptos",
    )
    # Sections follow the agenda of the talk (slide numbers are 1-based).
    bounds = [(1, "Opening"), (4, "Part I · Clinical & Enterprise Work"), (11, "Part II · After-Hours R&D Lab"), (17, "Takeaways & Q&A")]
    for number, s in enumerate(slides, start=1):
        for start, name in bounds:
            if number == start:
                w.section(name)
        minutes = s["minutes"] if s["minutes"] is not None else 5
        if number == 1:
            w.title_slide(s["title"], "From Static Outputs to Living Instruments · Ana Lima · 20 Nov 2026", notes=s["notes"], minutes=minutes)
        elif number == 11:
            w.section_slide(s["title"], s["lede"], notes=s["notes"], minutes=minutes)
        else:
            image = _shrink(deck_dir / s["image"], work) if s["image"] else None
            w.bullets(
                s["title"],
                s["bullets"][:5] or [s["short_title"]],
                lede=s["lede"],
                image=image,
                image_alt=s["short_title"],
                notes=s["notes"],
                minutes=minutes,
            )
    return w.save(path)


# --- 2. quarterly business review -----------------------------------------------------------


def build_quarterly_review(path: Path, work: Path) -> Path:
    w = DeckWriter(
        "Quarterly Business Review — Q3 2026",
        author=AUTHOR,
        subject="Acme Corp · Data Products",
        theme_name="Acme Navy",
        theme_colors={"accent1": "1F4E79", "accent2": "2E75B6", "accent3": "C9A227", "dk2": "0B1F33"},
        major_font="Georgia",
        minor_font="Segoe UI",
    )
    chart = _bar_chart(work / "revenue.png", ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep"],
                       [3.1, 3.4, 3.3, 3.8, 4.0, 4.4, 4.2, 4.9, 5.3], "Monthly active study teams (hundreds)", "#2E75B6")
    w.section("Overview")
    w.title_slide("Quarterly Business Review", "Q3 2026 · Data Products · Ana Lima",
                  notes="Welcome. Frame the quarter in one sentence: adoption is up, cost per study is down.", minutes=1)
    w.bullets("Agenda", ["Highlights of the quarter", "KPIs against targets", "Regional performance",
                         "Risks and mitigations", "Priorities for Q4"],
              notes="Keep this under a minute — the detail is in the next slides.", minutes=1)
    w.section("Performance")
    w.table("KPIs against targets", [
        ["KPI", "Target", "Actual", "Status"],
        ["Active study teams", "450", "530", "Ahead"],
        ["Median table turnaround", "3 days", "1.5 days", "Ahead"],
        ["Reproducible outputs", "95%", "97%", "On track"],
        ["Cost per study", "−10%", "−7%", "Behind"],
    ], lede="Four of five KPIs are on track or ahead.", caption="Illustrative figures.",
        notes="Spend time on cost per study — explain the one-off validation effort.", minutes=3)
    w.bullets("Adoption keeps compounding", [
        "Teams onboarded: 530 (+23% QoQ)",
        "Self-service share: 68% of tables built without a programmer",
        ("Driven by the new template catalog", 1),
        "Support tickets per team down 31%",
    ], lede="Growth came mostly from self-service.", image=chart, image_alt="Monthly active study teams",
        notes="Point at the August step: that is the template catalog launch.", minutes=3)
    w.table("Regional performance", [
        ["Region", "Q2", "Q3", "Change"],
        ["Europe", "210", "248", "+18%"],
        ["North America", "160", "191", "+19%"],
        ["Latin America", "61", "91", "+49%"],
        ["Total", "", "530", "+23%"],
    ], merges=[(4, 0, 4, 1)], caption="Active study teams by region. Illustrative figures.",
        notes="Latin America is the breakout — São Paulo hub went live in July.", minutes=2)
    w.section("Outlook")
    w.bullets("Risks and mitigations", [
        "Validation backlog: Add two reviewers; automate the checklist",
        "Legacy SAS macros: Dual-run period until March",
        "Single points of failure: Pair rotations on the ARD engine",
    ], notes="Ask for the two reviewer headcount here.", minutes=2)
    w.bullets("Priorities for Q4", [
        "Ship the ARD-native table catalog",
        "Cut cost per study by a further 5%",
        "Open the catalog to two partner organisations",
    ], notes="Close with the ask and the date of the next review.", minutes=2)
    w.statement("Questions?", "ana.lima@acme.example · #data-products",
                notes="Leave the contact slide up during Q&A.", minutes=3)
    hidden = w.bullets("Appendix: methodology", ["Definitions and data sources"], notes="Backup only.")
    w.hide(hidden)
    return w.save(path)


# --- 3. clinical data standards training (4:3) ---------------------------------------------


def build_clinical_standards(path: Path, work: Path) -> Path:
    w = DeckWriter(
        "Clinical Data Standards 101",
        author=AUTHOR,
        subject="Onboarding training",
        aspect="4:3",
        theme_name="Neue Clinical",
        theme_colors={"accent1": "0E8F83", "accent2": "3A62C9", "accent3": "7650B6", "dk2": "0F1720"},
        major_font="Source Sans Pro",
        minor_font="Source Sans Pro",
    )
    diagram = _pipeline_diagram(work / "pipeline.png",
                                [("CRF", "raw collection"), ("SDTM", "tabulation"), ("ADaM", "analysis"), ("TLG", "tables & figures")],
                                ["#64748b", "#0e8f83", "#3a62c9", "#7650b6"])
    w.section("Why standards")
    w.title_slide("Clinical Data Standards 101", "Onboarding · Statistical Programming · Ana Lima",
                  notes="Ask who has worked with SDTM before — adapt depth accordingly.", minutes=1)
    w.bullets("Why standards matter", [
        "Regulators: Submissions must follow CDISC standards",
        "Reuse: The same program works across studies",
        "Traceability: Every number links back to collected data",
    ], notes="Anchor on traceability — it is what reviewers check first.", minutes=3)
    w.bullets("The data journey", ["From collection to the tables in the CSR"], image=diagram,
              image_alt="CRF to SDTM to ADaM to TLG", notes="Walk left to right; we will zoom into SDTM and ADaM.", minutes=2)
    w.section("SDTM")
    w.section_slide("SDTM", "Study Data Tabulation Model", notes="Section 2: the tabulation layer.", minutes=0.5)
    w.table("Core SDTM domains", [
        ["Domain", "Name", "One record per"],
        ["DM", "Demographics", "Subject"],
        ["AE", "Adverse Events", "Event"],
        ["EX", "Exposure", "Dosing interval"],
        ["LB", "Laboratory", "Test per visit"],
        ["VS", "Vital Signs", "Measurement"],
    ], notes="Emphasise the 'one record per' column — it drives every merge.", minutes=3)
    w.section("ADaM")
    w.section_slide("ADaM", "Analysis Data Model", notes="Section 3: analysis-ready data.", minutes=0.5)
    w.bullets("ADaM principles", [
        "Analysis-ready: One proc away from the table",
        "Traceable: Keep source variables and derivation flags",
        ("ADSL: one record per subject", 1),
        ("BDS: one record per parameter per timepoint", 1),
        "Documented: Define-XML describes every variable",
    ], notes="Show a real ADSL if time allows.", minutes=3)
    w.section("Wrap-up")
    w.statement("Quick check", "Which dataset would you use to count subjects with a serious AE?",
                notes="Answer: ADAE with ADSL flags — take two guesses from the room first.", minutes=2)
    w.bullets("Key takeaways", ["SDTM tabulates what was collected", "ADaM makes analysis reproducible",
                                "Traceability connects the two"], notes="Point to the internal wiki for next steps.", minutes=1)
    return w.save(path)


# --- 4. offline-first meetup talk (image heavy) -------------------------------------------


def build_offline_first(path: Path, work: Path) -> Path:
    shots = deck_path("assets", "shots")
    img = {name: _shrink(shots / f"{name}.jpg", work, 1000) for name in (
        "phone-comerhoje-lumen", "phone-comerhoje-neue", "phone-comerhoje-scan",
        "worldwrapped-hero", "polyglotr-home", "quantskill-landing")}
    w = DeckWriter(
        "Offline-First Web Apps — Field Notes",
        author=AUTHOR,
        subject="Meetup talk",
        theme_name="Lumen Night",
        theme_colors={"accent1": "7C3AED", "accent2": "DB2777", "accent3": "0EA5E9", "dk2": "111827"},
        major_font="Inter",
        minor_font="Inter",
    )
    w.section("Why offline")
    w.title_slide("Offline-First Web Apps", "Field notes from four single-file apps · Ana Lima",
                  notes="Open with the airplane-mode demo story.", minutes=1)
    w.bullets("A single HTML file is a superpower", [
        "Email it: No install, no server, no login",
        "Archive it: Still opens in ten years",
        "Trust it: Data never leaves the device",
    ], lede="Everything in this talk ships as one file.", notes="Pause after 'no server'.", minutes=2)
    w.section("Case studies")
    w.gallery("comerHoje — one codebase, two voices", [
        (img["phone-comerhoje-lumen"], "Lumen theme"), (img["phone-comerhoje-neue"], "Neue theme"),
        (img["phone-comerhoje-scan"], "Expiry scan")],
        caption="In-browser OCR reads expiry dates; the theme toggles live.",
        notes="Show that the OCR model is inside the HTML file.", minutes=3)
    w.bullets("WorldWrapped", ["583 days of charts across 72 countries", "Drop your own history in — it never leaves the browser"],
              image=img["worldwrapped-hero"], image_alt="WorldWrapped hero", notes="Mention the 7.8 MB file size.", minutes=2)
    w.gallery("Learning and assessment", [(img["polyglotr-home"], "PolyglotR"), (img["quantskill-landing"], "QuantSkill")],
              caption="Adaptive engines running entirely client-side.", notes="Both reuse the same IRT engine.", minutes=2)
    w.section("Lessons learned")
    w.table("What we would do again", [
        ["Decision", "Why it paid off"],
        ["Inline every asset", "Nothing can 404 on stage"],
        ["Design tokens first", "Theme switches for free"],
        ["Budget the file size", "Email limits are real"],
    ], notes="Invite questions on the size budget.", minutes=2)
    w.statement("Ship the file.", "Thank you! · Slides and demos: ask Ana Lima",
                notes="End on the one-line takeaway.", minutes=1)
    return w.save(path)


# --- 5. product launch ------------------------------------------------------------------


def build_product_launch(path: Path, work: Path) -> Path:
    shots = deck_path("assets", "shots")
    img = {n: _shrink(shots / f"{n}.jpg", work, 1100) for n in ("quantskill-results", "polyglotr-tones", "worldwrapped-events")}
    w = DeckWriter("Launching Lumen Notes", author=AUTHOR, subject="Product launch",
                   theme_colors={"accent1": "0071E3", "accent2": "7C3AED", "accent3": "DB2777"})
    w.section("Why")
    w.title_slide("Launching Lumen Notes", "Study notes that explain themselves · Launch briefing",
                  notes="Thank the launch squad by name before starting.", minutes=1)
    w.statement("Reviewers spend 40% of their time finding context.", "Internal survey, 2026 (illustrative)",
                notes="Let the number sit for a second.", minutes=1)
    w.section("What")
    w.bullets("What ships on Monday", ["Linked notes: Every output links to its source data",
                                       "Explain mode: Plain-language summaries per table",
                                       "Offline export: One HTML file per study"],
              image=img["quantskill-results"], image_alt="Results view", minutes=3,
              notes="Demo the explain mode live if the Wi-Fi behaves.")
    w.gallery("Designed in the open", [(img["polyglotr-tones"], "Early prototype"), (img["worldwrapped-events"], "Final layout")],
              caption="Prototype to final in six weeks.", notes="Credit the design review group.", minutes=2)
    w.section("How")
    w.table("Rollout plan", [["Week", "Who", "What"], ["1", "Pilot teams", "Early access + feedback"],
                             ["2–3", "All statisticians", "Training sessions"], ["4", "Everyone", "General availability"]],
            notes="Emphasise the feedback channel.", minutes=2)
    w.statement("Ship it.", "Questions → #lumen-notes", notes="Open the floor.", minutes=2)
    return w.save(path)


# --- 6. sprint review (no notes: DeckForge writes them) -------------------------------------


def build_sprint_review(path: Path, work: Path) -> Path:
    burndown = _bar_chart(work / "burndown.png", ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9", "D10"],
                          [42, 39, 35, 33, 28, 24, 19, 13, 8, 3], "Story points remaining", "#22B8A8")
    w = DeckWriter("Sprint 42 Review", author=AUTHOR, subject="Platform team")
    w.section("Sprint goal")
    w.title_slide("Sprint 42 Review", "Platform team · two-week sprint")
    w.bullets("Sprint goal", ["Make table exports 3× faster", "Remove the last SAS-only dependency", "Zero P1 bugs open"])
    w.section("Delivery")
    w.table("What we delivered", [["Ticket", "Summary", "Status"], ["PLAT-311", "Streaming XLSX writer", "Done"],
                                  ["PLAT-318", "ADaM loader in pure Python", "Done"], ["PLAT-320", "Cache warm-up job", "In review"],
                                  ["PLAT-327", "Flaky test quarantine", "Done"]])
    w.bullets("Burndown", ["Finished with 3 points left", "Scope grew by 5 points on day 4"], image=burndown,
              image_alt="Burndown chart, 42 points down to 3")
    w.section("Next")
    w.bullets("Next sprint", ["Finish cache warm-up", ("Pair with data engineering on the schedule", 1),
                              "Start the R-free validation pipeline", "Retro action: smaller tickets"])
    w.statement("Demo time", "Live walkthrough of the new export")
    return w.save(path)


# --- 7. user research readout (no notes, 12-minute cap) -----------------------------------


def build_user_research(path: Path, work: Path) -> Path:
    shots = deck_path("assets", "shots")
    phone = _shrink(shots / "phone-comerhoje-plano.jpg", work, 800)
    w = DeckWriter("User Research Findings", author=AUTHOR, subject="Reviewer interviews",
                   theme_colors={"accent1": "EA580C", "accent2": "DB2777"})
    w.section("Method")
    w.title_slide("What Reviewers Told Us", "12 interviews · 3 sites · May 2026")
    w.bullets("How we ran it", ["12 interviews: Clinical reviewers and statisticians",
                                "45 minutes each: Think-aloud with real outputs", "Affinity mapping: 214 notes, 9 themes"])
    w.section("Findings")
    w.statement("“I trust the table, not the slide.”", "Biostatistician, site B")
    w.bullets("Top three themes", ["Provenance: Where does this number come from?", "Speed: Waiting for reruns breaks focus",
                                   "Mobile: Reviewing on the go is common"], image=phone, image_alt="Mobile review prototype")
    w.table("Theme frequency", [["Theme", "Mentions", "Interviews"], ["Provenance", "61", "11 of 12"],
                                ["Speed", "47", "9 of 12"], ["Mobile", "29", "7 of 12"]])
    w.section("Recommendations")
    w.bullets("Recommendations", ["Show source links on every output", "Cache reruns by default",
                                  "Design the mobile review flow next"])
    return w.save(path)


# --- 8. onboarding (own template kept, no notes) --------------------------------------------


def build_onboarding(path: Path, work: Path) -> Path:
    w = DeckWriter("Welcome to Acme — Week One", author=AUTHOR, subject="Onboarding", aspect="4:3",
                   theme_name="Acme Onboarding", theme_colors={"accent1": "6C1D45", "accent2": "FF671F",
                                                               "accent3": "0E8F83", "dk2": "101820", "lt2": "F7F6F4"},
                   major_font="Georgia", minor_font="Verdana",
                   # the company logo sits on the slide master, top right (extracted on import)
                   master_logo=deck_path("assets", "brand", "Acme-logo-color.png"), master_logo_box=(0.72, 0.04, 0.24, 0.06))
    w.section("Welcome")
    w.title_slide("Welcome to Acme", "Your first week · Data & Analytics")
    w.bullets("Agenda", ["Monday: Accounts, laptop and buddy", "Tuesday: Data standards crash course",
                         "Wednesday: Shadow a study team", "Thursday: First small ticket", "Friday: Demo and retro"])
    w.section("People")
    w.section_slide("People", "Who to ask")
    w.table("Your contacts", [["Topic", "Who", "Where"], ["Access & laptop", "IT service desk", "#it-help"],
                              ["Data questions", "Your buddy", "Team channel"], ["Anything else", "Ana Lima", "ana.lima@acme.example"]])
    w.section("Ways of working")
    w.bullets("How we work", ["Everything in Git: Code, specs and reviews", "Reproducible by default: No manual steps",
                              "Ask early: Questions are part of the job"])
    w.statement("Glad you are here!", "See you at Friday's demo")
    return w.save(path)


# --- 9. survival analysis workshop (partial notes, KM chart) -------------------------------


def _km_chart(path: Path) -> Path:
    w, h, pad = 1200, 700, 90
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)
    d.text((pad, 28), "Overall survival (illustrative)", fill="#1f2937", font=_font(34))
    top, bottom, left, right = 100, h - 80, pad, w - 40
    for i in range(5):
        y = bottom - (bottom - top) * i / 4
        d.line((left, y, right, y), fill="#e5e7eb", width=2)
        d.text((30, y - 12), f"{i * 25}%", fill="#6b7280", font=_font(20))
    for arm, color, hazard in (("Treatment", "#10B981", 0.035), ("Control", "#0EA5E9", 0.06)):
        surv, x_prev, y_prev = 1.0, left, top
        for month in range(0, 37, 3):
            x = left + (right - left) * month / 36
            y = bottom - (bottom - top) * surv
            d.line((x_prev, y_prev, x, y_prev), fill=color, width=5)
            d.line((x, y_prev, x, y), fill=color, width=5)
            x_prev, y_prev = x, y
            surv *= 1 - hazard * 3 * (0.9 if month % 2 else 1.1)
        d.text((right - 190, y_prev - 36), arm, fill=color, font=_font(24))
    d.text((left, bottom + 18), "Months since randomisation", fill="#374151", font=_font(22))
    im.save(path, "PNG")
    return path


def build_survival_workshop(path: Path, work: Path) -> Path:
    km = _km_chart(work / "km.png")
    w = DeckWriter("Survival Analysis Workshop", author=AUTHOR, subject="Hands-on workshop",
                   theme_colors={"accent1": "10B981", "accent2": "0EA5E9"})
    w.section("Concepts")
    w.title_slide("Survival Analysis in Practice", "Hands-on workshop · Kaplan–Meier to Cox",
                  notes="Check everyone has the notebook open.", minutes=2)
    w.bullets("Key ideas", ["Time-to-event: Not just whether, but when", "Censoring: Incomplete follow-up is information",
                            "Hazard: The instantaneous risk at time t"])
    w.bullets("Reading a Kaplan–Meier curve", ["Steps are events", "Ticks are censored subjects", "Compare medians, not endpoints"],
              image=km, image_alt="Kaplan–Meier curves for treatment and control",
              notes="Ask: where is the median for each arm? Give them 30 seconds.", minutes=4)
    w.section("Modelling")
    w.table("Cox model output", [["Term", "HR", "95% CI", "p"], ["Treatment", "0.62", "0.48–0.80", "<0.001"],
                                 ["Age (10y)", "1.18", "1.05–1.33", "0.006"], ["ECOG 1 vs 0", "1.41", "1.09–1.82", "0.009"]],
            caption="Illustrative model on simulated data.")
    w.bullets("Checking assumptions", ["Proportional hazards: Schoenfeld residuals", "Functional form: Martingale residuals",
                                       "Influence: dfbeta plots"])
    w.section("Practice")
    w.statement("Your turn", "Exercise 3 in the notebook — 15 minutes", notes="Walk around the room.", minutes=15)
    return w.save(path)


# --- 10. town hall (all notes rewritten, 15-minute cap) --------------------------------------


def build_town_hall(path: Path, work: Path) -> Path:
    shots = deck_path("assets", "shots")
    img = {n: _shrink(shots / f"{n}.jpg", work, 1100) for n in ("rockshiny-highway", "director-story")}
    w = DeckWriter("Town Hall 2026", author=AUTHOR, subject="All-hands",
                   theme_colors={"accent1": "F5A524", "accent2": "FF375F", "accent3": "38BDF8"})
    w.section("Look back")
    w.title_slide("Town Hall 2026", "Data & Analytics · all-hands", notes="Old notes that will be rewritten.", minutes=5)
    w.table("2026 in numbers", [["Metric", "2025", "2026"], ["Studies supported", "38", "61"],
                                ["Outputs automated", "54%", "81%"], ["Median turnaround", "6 days", "1.5 days"]],
            caption="Illustrative figures.", notes="Spend time here.", minutes=6)
    w.gallery("Built by this team", [(img["rockshiny-highway"], "RockShiny 3D highway"), (img["director-story"], "DirectoR storyboard")],
              caption="Side projects that sharpened our engineering.")
    w.section("Look ahead")
    w.bullets("Three bets for 2027", ["Reproducible by default", "Every output explains itself", "Ship smaller, ship weekly"],
              notes="Explain each bet with one story.", minutes=6)
    w.statement("Thank you!", "Open Q&A — no question too small", minutes=10)
    return w.save(path)


BUILDERS: dict[str, Callable[[Path, Path], Path]] = {
    "all-teach-all-learn": build_all_teach_all_learn,
    "quarterly-business-review": build_quarterly_review,
    "clinical-data-standards-101": build_clinical_standards,
    "offline-first-field-notes": build_offline_first,
    "launching-lumen-notes": build_product_launch,
    "sprint-42-review": build_sprint_review,
    "user-research-findings": build_user_research,
    "onboarding-week-one": build_onboarding,
    "survival-analysis-workshop": build_survival_workshop,
    "town-hall-2026": build_town_hall,
}


def build_examples(out_dir: str | Path | None = None) -> list[dict[str, Any]]:
    """(Re)generate all example .pptx files and their decks; returns the summaries."""
    out = Path(out_dir) if out_dir else examples_dir()
    if out.exists():
        shutil.rmtree(out)
    library = Library(out, url_prefix="examples")
    summaries = []
    with tempfile.TemporaryDirectory() as tmp:
        for spec in EXAMPLES:
            work = Path(tmp) / spec["id"]
            work.mkdir()
            pptx = BUILDERS[spec["id"]](work / f"{spec['id']}.pptx", work)
            summaries.append(
                library.add(
                    pptx, pptx.name, theme=spec["theme"], deck_id=spec["id"],
                    notes=spec.get("notes", "missing"), max_minutes=spec.get("max_minutes"),
                )
            )
    library.write_index(summaries)  # keep the curated order
    return summaries
