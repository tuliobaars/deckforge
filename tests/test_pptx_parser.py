"""Unit tests for deckforge.pptx_parser using programmatically generated decks."""

from __future__ import annotations

import hashlib
import json
import zipfile

import pytest
from pptx import Presentation

from deckforge.cli import main as cli_main
from deckforge.pptx_parser import (
    THEME_COLOR_SLOTS,
    PptxParseError,
    parse_pptx,
    parse_theme_xml,
)
from pptx_factory import RED_PNG, TEAL_PNG, rewrite_theme

# --- theme -----------------------------------------------------------------------------


def test_default_office_theme_colors_and_fonts(sample_pptx):
    theme = parse_pptx(sample_pptx).theme
    assert theme.name == "Office Theme"
    assert theme.color_scheme == "Office"
    assert set(theme.colors) == set(THEME_COLOR_SLOTS)
    # dk1/lt1 are <a:sysClr> in the default template -> resolved via lastClr
    assert theme.colors["dk1"] == "#000000"
    assert theme.colors["lt1"] == "#FFFFFF"
    assert theme.colors["accent1"] == "#4F81BD"
    assert theme.major_font.latin == "Calibri"
    assert theme.minor_font.latin == "Calibri"
    assert theme.minor_font.east_asian is None  # empty typeface -> None


def test_custom_theme_colors_fonts_and_name(sample_pptx):
    rewrite_theme(
        sample_pptx,
        name="Acme Brand",
        colors={"accent1": "ff671f", "accent2": "EB3300", "dk2": "101820"},
        major_latin="Aptos Display",
        minor_latin="Aptos",
        minor_ea="Yu Gothic",
    )
    theme = parse_pptx(sample_pptx).theme
    assert theme.name == "Acme Brand"
    assert theme.colors["accent1"] == "#FF671F"  # normalised to upper case
    assert theme.colors["accent2"] == "#EB3300"
    assert theme.colors["dk2"] == "#101820"
    assert theme.major_font.latin == "Aptos Display"
    assert theme.minor_font.latin == "Aptos"
    assert theme.minor_font.east_asian == "Yu Gothic"


def test_theme_scrgb_and_unsupported_colors(sample_pptx):
    rewrite_theme(
        sample_pptx,
        raw_color_xml={
            "lt2": '<a:scrgbClr r="100000" g="50000" b="0"/>',
            "accent6": '<a:prstClr val="red"/>',  # preset names are not resolved
        },
    )
    colors = parse_pptx(sample_pptx).theme.colors
    assert colors["lt2"] == "#FF8000"
    assert "accent6" not in colors


def test_parse_theme_xml_tolerates_missing_schemes():
    theme = parse_theme_xml(
        b'<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        b'name="Bare"><a:themeElements/></a:theme>'
    )
    assert theme.name == "Bare"
    assert theme.colors == {}
    assert theme.major_font.latin is None


# --- slides ----------------------------------------------------------------------------


def test_slide_overview(sample_pptx):
    deck = parse_pptx(sample_pptx)
    assert [s.index for s in deck.slides] == [1, 2, 3, 4, 5]
    assert [s.title for s in deck.slides] == ["Quarterly Review", "Agenda", "Results", None, None]
    assert [s.layout for s in deck.slides] == [
        "Title Slide",
        "Title and Content",
        "Title Only",
        "Blank",
        "Blank",
    ]
    assert len({s.slide_id for s in deck.slides}) == 5
    assert all(s.master_index == 0 for s in deck.slides)
    assert [s.hidden for s in deck.slides] == [False, False, False, False, True]
    assert deck.slide_width == Presentation().slide_width
    assert deck.core == {"title": "Quarterly Review", "author": "Test Author", "subject": None}


def test_sections(sample_pptx, tmp_path):
    deck = parse_pptx(sample_pptx)
    assert [(s.name, s.slides) for s in deck.sections] == [
        ("Intro", [1, 2]),
        ("Data", [3]),
        ("Visuals", [4, 5]),
    ]
    assert [s.section for s in deck.slides] == ["Intro", "Intro", "Data", "Visuals", "Visuals"]
    plain = tmp_path / "plain.pptx"
    prs = Presentation()
    prs.slides.add_slide(prs.slide_layouts[6])
    prs.save(plain)
    no_sections = parse_pptx(plain)
    assert no_sections.sections == [] and no_sections.slides[0].section is None


def test_title_and_subtitle_roles(sample_pptx):
    texts = parse_pptx(sample_pptx).slides[0].texts
    assert [(t.role, t.placeholder, t.text) for t in texts] == [
        ("title", "CENTER_TITLE", "Quarterly Review"),
        ("subtitle", "SUBTITLE", "Acme Corp · 20 Nov 2026"),
    ]


def test_bullet_paragraphs_keep_outline_levels(sample_pptx):
    body = [t for t in parse_pptx(sample_pptx).slides[1].texts if t.role == "body"]
    assert len(body) == 1
    assert [(p.text, p.level) for p in body[0].paragraphs] == [
        ("Results", 0),
        ("Revenue", 1),
        ("By region", 2),
        ("Next steps", 0),
    ]
    assert body[0].box.left is not None and body[0].box.width > 0


def test_free_text_boxes_and_grouped_shapes(sample_pptx):
    slides = parse_pptx(sample_pptx).slides
    source = [t for t in slides[2].texts if t.role == "text"]
    assert [t.text for t in source] == ["Source: internal finance data"]
    assert source[0].placeholder is None
    assert [t.text for t in slides[3].texts] == ["Grouped caption"]
    assert [t.text for t in slides[4].texts] == ["Backup"]


def test_tables_with_header_and_merged_cells(sample_pptx):
    tables = parse_pptx(sample_pptx).slides[2].tables
    assert len(tables) == 1
    table = tables[0]
    assert table.first_row_is_header is True
    assert table.grid == [
        ["Region", "Q1", "Q2"],
        ["North", "10", "12"],
        ["South", "8", "9"],
        ["Total", "", "21"],
    ]
    total, covered, last = table.rows[3]
    assert (total.col_span, total.row_span, total.is_spanned) == (2, 1, False)
    assert covered.is_spanned is True
    assert (last.col_span, last.is_spanned) == (1, False)


def test_slide_text_aggregates_text_and_tables(sample_pptx):
    text = parse_pptx(sample_pptx).slides[2].text
    assert "Results" in text
    assert "Source: internal finance data" in text
    assert "North\t10\t12" in text


def test_images_metadata(sample_pptx):
    slides = parse_pptx(sample_pptx).slides
    assert [len(s.images) for s in slides] == [0, 0, 0, 2, 0]
    banner, grouped = slides[3].images
    assert banner.alt_text == "Orange product banner"
    assert (banner.content_type, banner.ext) == ("image/png", "png")
    assert (banner.width_px, banner.height_px) == (40, 20)
    assert banner.size_bytes == len(RED_PNG)
    assert banner.sha1 == hashlib.sha1(RED_PNG).hexdigest()
    assert banner.saved_path is None
    assert grouped.sha1 == hashlib.sha1(TEAL_PNG).hexdigest()  # picture inside a group
    assert (grouped.width_px, grouped.height_px) == (16, 16)


def test_images_are_extracted_to_disk(sample_pptx, tmp_path):
    out = tmp_path / "extracted"
    images = parse_pptx(sample_pptx, image_dir=out).slides[3].images
    saved = sorted(p.name for p in out.iterdir())
    assert saved == ["slide04-image01.png", "slide04-image02.png"]
    assert (out / "slide04-image01.png").read_bytes() == RED_PNG
    assert images[0].saved_path == str(out / "slide04-image01.png")


def test_speaker_notes(sample_pptx):
    notes = [s.notes for s in parse_pptx(sample_pptx).slides]
    assert notes == [
        "Welcome everyone.\nStart the 45-minute timer.",
        "Keep the agenda short.",
        "Totals are unaudited.",
        "",
        "",
    ]


def test_parsing_does_not_modify_or_add_notes_slides(sample_pptx):
    before = sample_pptx.read_bytes()
    parse_pptx(sample_pptx)
    assert sample_pptx.read_bytes() == before
    assert [s.has_notes_slide for s in Presentation(str(sample_pptx)).slides] == [
        True, True, True, False, False,
    ]  # fmt: skip


def test_empty_presentation(tmp_path):
    path = tmp_path / "empty.pptx"
    Presentation().save(path)
    deck = parse_pptx(path)
    assert deck.slides == []
    assert deck.theme is not None and deck.theme.colors["accent1"] == "#4F81BD"


# --- serialisation & errors ------------------------------------------------------------


def test_to_json_round_trip(sample_pptx):
    data = json.loads(parse_pptx(sample_pptx).to_json())
    assert data["theme"]["colors"]["accent1"] == "#4F81BD"
    assert data["theme"] == data["themes"][0]
    slide2 = data["slides"][1]
    assert slide2["title"] == "Agenda"
    assert slide2["notes"] == "Keep the agenda short."
    assert slide2["texts"][1]["text"] == "Results\nRevenue\nBy region\nNext steps"
    assert data["slides"][2]["tables"][0]["rows"][3][0] == {
        "text": "Total",
        "row_span": 1,
        "col_span": 2,
        "is_spanned": False,
    }
    assert "Acme Corp · 20 Nov 2026" in parse_pptx(sample_pptx).to_json()  # no \\u escapes


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        parse_pptx(tmp_path / "nope.pptx")


def test_non_pptx_file_raises(tmp_path):
    bogus = tmp_path / "bogus.pptx"
    bogus.write_text("definitely not a zip", encoding="utf-8")
    with pytest.raises(PptxParseError):
        parse_pptx(bogus)


def test_zip_without_presentation_raises(tmp_path):
    bogus = tmp_path / "other.pptx"
    with zipfile.ZipFile(bogus, "w") as z:
        z.writestr("hello.txt", "hi")
    with pytest.raises(PptxParseError):
        parse_pptx(bogus)


# --- CLI -------------------------------------------------------------------------------


def test_cli_parse_writes_json_and_images(sample_pptx, tmp_path):
    out_json = tmp_path / "deck.json"
    out_images = tmp_path / "imgs"
    assert cli_main(["parse", str(sample_pptx), "-o", str(out_json), "--images", str(out_images)]) == 0
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(data["slides"]) == 5
    assert len(list(out_images.glob("*.png"))) == 2


def test_cli_parse_reports_errors(tmp_path, capsys):
    bogus = tmp_path / "bogus.pptx"
    bogus.write_bytes(b"nope")
    assert cli_main(["parse", str(bogus)]) == 1
    assert "Not a readable .pptx" in capsys.readouterr().err
