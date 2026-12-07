"""Build .pptx files programmatically for the parser tests (no binary fixtures)."""

from __future__ import annotations

import re
import struct
import zipfile
import zlib
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt

from deckforge.authoring import add_sections

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


def make_png(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    """Return a valid solid-colour RGB PNG."""

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


RED_PNG = make_png(40, 20, (255, 103, 31))
TEAL_PNG = make_png(16, 16, (14, 143, 131))

# Layout indices in python-pptx's default template.
TITLE_SLIDE, TITLE_AND_CONTENT, TITLE_ONLY, BLANK = 0, 1, 5, 6


def _set_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def build_sample_pptx(path: Path, image_dir: Path) -> Path:
    """Five slides covering titles, bullets, tables, images, groups, notes and hidden slides.

    1. Title slide  – title + subtitle, two-line notes
    2. Bullets      – three outline levels, notes
    3. Table        – 4x3 table with header row and a horizontally merged cell, text box
    4. Pictures     – picture with alt text + group (text box + picture), *no* notes slide
    5. Hidden       – hidden slide with a single text box

    Sections: Intro (1–2), Data (3), Visuals (4–5).
    """
    image_dir.mkdir(parents=True, exist_ok=True)
    red = image_dir / "red.png"
    teal = image_dir / "teal.png"
    red.write_bytes(RED_PNG)
    teal.write_bytes(TEAL_PNG)

    prs = Presentation()
    prs.core_properties.title = "Quarterly Review"
    prs.core_properties.author = "Test Author"

    s1 = prs.slides.add_slide(prs.slide_layouts[TITLE_SLIDE])
    s1.shapes.title.text = "Quarterly Review"
    s1.placeholders[1].text = "Acme Corp · 20 Nov 2026"
    _set_notes(s1, "Welcome everyone.\nStart the 45-minute timer.")

    s2 = prs.slides.add_slide(prs.slide_layouts[TITLE_AND_CONTENT])
    s2.shapes.title.text = "Agenda"
    body = s2.placeholders[1].text_frame
    body.text = "Results"
    for text, level in (("Revenue", 1), ("By region", 2), ("Next steps", 0)):
        para = body.add_paragraph()
        para.text = text
        para.level = level
    _set_notes(s2, "Keep the agenda short.")

    s3 = prs.slides.add_slide(prs.slide_layouts[TITLE_ONLY])
    s3.shapes.title.text = "Results"
    table = s3.shapes.add_table(4, 3, Inches(1), Inches(1.5), Inches(6), Inches(2)).table
    data = [["Region", "Q1", "Q2"], ["North", "10", "12"], ["South", "8", "9"]]
    for r, row in enumerate(data):
        for c, value in enumerate(row):
            table.cell(r, c).text = value
    table.cell(3, 0).merge(table.cell(3, 1))
    table.cell(3, 0).text = "Total"
    table.cell(3, 2).text = "21"
    box = s3.shapes.add_textbox(Inches(1), Inches(4), Inches(4), Inches(0.5))
    box.text_frame.text = "Source: internal finance data"
    box.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
    _set_notes(s3, "Totals are unaudited.")

    s4 = prs.slides.add_slide(prs.slide_layouts[BLANK])
    pic = s4.shapes.add_picture(str(red), Inches(1), Inches(1), width=Inches(4))
    pic._element.nvPicPr.cNvPr.set("descr", "Orange product banner")
    group = s4.shapes.add_group_shape()
    caption = group.shapes.add_textbox(Inches(1), Inches(4), Inches(3), Inches(0.5))
    caption.text_frame.text = "Grouped caption"
    group.shapes.add_picture(str(teal), Inches(5), Inches(4), width=Inches(1))

    s5 = prs.slides.add_slide(prs.slide_layouts[BLANK])
    s5.shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1)).text_frame.text = "Backup"
    s5._element.set("show", "0")

    add_sections(prs, [("Intro", [s1, s2]), ("Data", [s3]), ("Visuals", [s4, s5])])
    prs.save(path)
    return path


def rewrite_theme(
    path: Path,
    *,
    name: str | None = None,
    colors: dict[str, str] | None = None,
    raw_color_xml: dict[str, str] | None = None,
    major_latin: str | None = None,
    minor_latin: str | None = None,
    minor_ea: str | None = None,
) -> Path:
    """Edit ``ppt/theme/theme1.xml`` inside ``path`` in place.

    ``colors`` maps slots (``accent1`` …) to ``RRGGBB`` hex and is written as
    ``<a:srgbClr>``; ``raw_color_xml`` replaces a slot's inner XML verbatim.
    """
    member = "ppt/theme/theme1.xml"
    with zipfile.ZipFile(path) as zin:
        items = [(info, zin.read(info.filename)) for info in zin.infolist()]
    xml = dict((i.filename, d) for i, d in items)[member].decode("utf-8")

    def replace_slot(slot: str, inner: str) -> None:
        nonlocal xml
        pattern = re.compile(rf"(<a:{slot}>).*?(</a:{slot}>)", re.DOTALL)
        xml, count = pattern.subn(lambda m: m.group(1) + inner + m.group(2), xml, count=1)
        assert count == 1, f"slot {slot} not found in theme"

    for slot, hex_value in (colors or {}).items():
        replace_slot(slot, f'<a:srgbClr val="{hex_value}"/>')
    for slot, inner in (raw_color_xml or {}).items():
        replace_slot(slot, inner)
    if name is not None:
        xml = re.sub(r'(<a:theme [^>]*name=")[^"]*"', rf'\g<1>{name}"', xml, count=1)
    if major_latin is not None:
        xml = re.sub(
            r'(<a:majorFont><a:latin typeface=")[^"]*"', rf'\g<1>{major_latin}"', xml, count=1
        )
    if minor_latin is not None:
        xml = re.sub(
            r'(<a:minorFont><a:latin typeface=")[^"]*"', rf'\g<1>{minor_latin}"', xml, count=1
        )
    if minor_ea is not None:
        xml = re.sub(
            r'(<a:minorFont>.*?<a:ea typeface=")[^"]*"',
            rf'\g<1>{minor_ea}"',
            xml,
            count=1,
            flags=re.DOTALL,
        )

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zout:
        for info, data in items:
            zout.writestr(info, xml.encode("utf-8") if info.filename == member else data)
    return path
