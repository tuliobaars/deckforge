"""Synthetic PowerPoint files generated on the fly with python-pptx (no binary fixtures).

``make_template`` writes a *template* presentation whose theme has custom colours and
fonts; ``make_presentation`` builds a multi-slide deck from that template that exercises
every feature the ingestor handles. Theme and section XML is written directly (lxml on
python-pptx parts) so these files do not depend on DeckForge's own authoring helper.

``SPEC`` describes what the generated deck contains, for assertions.
"""

from __future__ import annotations

import struct
import uuid
import zlib
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

A = "http://schemas.openxmlformats.org/drawingml/2006/main"
P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"

THEME_NAME = "Synthetic Corporate"
COLORS = {
    "dk1": "1B1F24", "lt1": "FFFFFF", "dk2": "203A5C", "lt2": "EEF3F8",
    "accent1": "0B7A75", "accent2": "E4572E", "accent3": "F3A712",
    "accent4": "5F4BB6", "accent5": "2E86AB", "accent6": "A23B72",
    "hlink": "2E86AB", "folHlink": "5F4BB6",
}
MAJOR_FONT, MINOR_FONT = "Trebuchet MS", "Georgia"

SPEC = {
    "slides_total": 10,
    "visible": 9,
    "titles": [
        "Synthetic Quarterly Update", "Agenda", "Data", "Results by region", "Pipeline health",
        "Gallery of prototypes", "Stay curious.", "Everything we shipped", "Ações · São Paulo · 北京",
    ],
    "layouts": ["title", "bullets", "section", "table", "split", "image", "statement", "bullets", "bullets"],
    "sections": ["Intro", "Data", "Visuals", "Wrap-up"],
    "section_slides": [[0, 1], [2, 3, 4], [5, 6], [7, 8]],
    "markers": {0: 1.0, 4: 3.0},          # slide index -> minutes from "[N min]" notes
    "authored_notes": {0, 1, 4, 8},        # slides that carry notes in the .pptx
    "images": {4: 1, 5: 3},                # slide index -> number of pictures
    "image_sizes": [(320, 180), (240, 240), (240, 240), (240, 240)],
}


def png(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _edit_theme(prs: Presentation) -> None:
    part = prs.slide_masters[0].part.part_related_by(RT.THEME)
    root = etree.fromstring(part.blob)
    ns = {"a": A}
    root.set("name", THEME_NAME)
    scheme = root.find(".//a:clrScheme", ns)
    scheme.set("name", THEME_NAME)
    for slot, value in COLORS.items():
        el = scheme.find(f"a:{slot}", ns)
        for child in list(el):
            el.remove(child)
        etree.SubElement(el, f"{{{A}}}srgbClr", val=value)
    root.find(".//a:majorFont/a:latin", ns).set("typeface", MAJOR_FONT)
    root.find(".//a:minorFont/a:latin", ns).set("typeface", MINOR_FONT)
    part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def make_template(path: Path) -> Path:
    """A 16:9 template whose theme carries custom colours and fonts."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    _edit_theme(prs)
    prs.save(path)
    return path


def _notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def _sections(prs: Presentation, groups: list[tuple[str, list]]) -> None:
    pres = prs.part._element
    ext_lst = pres.find(qn("p:extLst"))
    if ext_lst is None:
        ext_lst = etree.SubElement(pres, qn("p:extLst"))
    ext = etree.SubElement(ext_lst, qn("p:ext"), uri="{521415D9-36F7-43E2-AB2F-B90AF26B5E84}")
    lst = etree.SubElement(ext, f"{{{P14}}}sectionLst", nsmap={"p14": P14})
    for name, slides in groups:
        sec = etree.SubElement(lst, f"{{{P14}}}section", name=name, id="{" + str(uuid.uuid4()).upper() + "}")
        ids = etree.SubElement(sec, f"{{{P14}}}sldIdLst")
        for s in slides:
            etree.SubElement(ids, f"{{{P14}}}sldId", id=str(s.slide_id))


def make_presentation(template: Path, path: Path, work: Path) -> Path:
    """Build the multi-slide synthetic deck from ``template`` (see ``SPEC``)."""
    work.mkdir(parents=True, exist_ok=True)
    pics = []
    for i, ((w, h), rgb) in enumerate(zip(SPEC["image_sizes"], [(11, 122, 117), (228, 87, 46), (243, 167, 18), (95, 75, 182)])):
        p = work / f"pic{i}.png"
        p.write_bytes(png(w, h, rgb))
        pics.append(p)

    prs = Presentation(str(template))
    prs.core_properties.title = "Synthetic Quarterly Update"
    prs.core_properties.author = "Ana Lima"
    L = prs.slide_layouts  # 0 title, 1 title+content, 2 section, 5 title only, 6 blank

    s1 = prs.slides.add_slide(L[0])
    s1.shapes.title.text = "Synthetic Quarterly Update"
    s1.placeholders[1].text = "Generated with python-pptx · Ana Lima"
    _notes(s1, "[1 min] Welcome the room and set the scene.")

    s2 = prs.slides.add_slide(L[1])
    s2.shapes.title.text = "Agenda"
    tf = s2.placeholders[1].text_frame
    tf.text = "Results: What changed this quarter"
    for text, level in (("By region", 1), ("Europe first", 2), ("Pipeline: Health of the delivery pipeline", 0),
                        ("Next steps: Owners and dates", 0)):
        para = tf.add_paragraph()
        para.text, para.level = text, level
    _notes(s2, "Keep the agenda short; the detail follows.")

    s3 = prs.slides.add_slide(L[2])
    s3.shapes.title.text = "Data"
    s3.placeholders[1].text = "Where the numbers come from"

    s4 = prs.slides.add_slide(L[5])
    s4.shapes.title.text = "Results by region"
    table = s4.shapes.add_table(5, 4, Inches(0.8), Inches(1.7), Inches(11.5), Inches(3.6)).table
    for r, row in enumerate([["Region", "Q1", "Q2", "Change"], ["Europe", "210", "248", "+18%"],
                             ["Americas", "160", "191", "+19%"], ["Asia", "61", "91", "+49%"]]):
        for c, value in enumerate(row):
            table.cell(r, c).text = value
    table.cell(4, 0).merge(table.cell(4, 1))
    table.cell(4, 0).text = "Total"
    table.cell(4, 2).text = "530"
    table.cell(4, 3).text = "+23%"
    cap = s4.shapes.add_textbox(Inches(0.8), Inches(6.6), Inches(8), Inches(0.5))
    cap.text_frame.text = "Source: synthetic data generated for tests"

    s5 = prs.slides.add_slide(L[1])
    s5.shapes.title.text = "Pipeline health"
    body = s5.placeholders[1]
    body.left, body.top, body.width, body.height = Inches(0.8), Inches(2.2), Inches(6), Inches(4.5)
    body.text_frame.text = "Build time: 6 minutes, down from 14"
    body.text_frame.add_paragraph().text = "Flaky tests: 2 left in quarantine"
    lede = s5.shapes.add_textbox(Inches(0.8), Inches(1.5), Inches(11), Inches(0.6))
    lede.text_frame.text = "The pipeline is faster and calmer."
    pic = s5.shapes.add_picture(str(pics[0]), Inches(7.4), Inches(2.2), width=Inches(5))
    pic._element.nvPicPr.cNvPr.set("descr", "Build time trend")
    _notes(s5, "[3 min] Walk through the build-time chart.")

    s6 = prs.slides.add_slide(L[5])
    s6.shapes.title.text = "Gallery of prototypes"
    group = s6.shapes.add_group_shape()
    for k, p in enumerate(pics[1:]):
        gp = group.shapes.add_picture(str(p), Inches(0.8 + k * 4.1), Inches(2), width=Inches(3.6))
        gp._element.nvPicPr.cNvPr.set("descr", f"Prototype {k + 1}")
    cap6 = s6.shapes.add_textbox(Inches(0.8), Inches(6.4), Inches(8), Inches(0.5))
    cap6.text_frame.text = "Three prototypes from the design sprint."

    s7 = prs.slides.add_slide(L[5])
    s7.shapes.title.text = "Stay curious."
    sub = s7.shapes.add_textbox(Inches(1), Inches(4), Inches(10), Inches(1))
    sub.text_frame.text = "A statement slide with a short subtitle"

    s8 = prs.slides.add_slide(L[1])
    s8.shapes.title.text = "Everything we shipped"
    tf8 = s8.placeholders[1].text_frame
    tf8.text = "Item 1: a deliberately long list to exercise text fitting on the canvas"
    for k in range(2, 13):
        tf8.add_paragraph().text = f"Item {k}: another shipped improvement with a description"

    s9 = prs.slides.add_slide(L[1])
    s9.shapes.title.text = "Ações · São Paulo · 北京"
    s9.placeholders[1].text_frame.text = "Unicode: naïve café, São Paulo, 北京, مرحبا"
    _notes(s9, "Check that non-ASCII text survives the round trip: ñ, ü, 北京.")

    s10 = prs.slides.add_slide(L[1])
    s10.shapes.title.text = "Backup: methodology"
    s10.placeholders[1].text = "Hidden slide — must not be presented"
    s10._element.set("show", "0")

    _sections(prs, [("Intro", [s1, s2]), ("Data", [s3, s4, s5]), ("Visuals", [s6, s7]), ("Wrap-up", [s8, s9, s10])])
    prs.save(path)
    return path


def make_synthetic(folder: Path) -> Path:
    """Template + presentation in ``folder``; returns the presentation path."""
    folder.mkdir(parents=True, exist_ok=True)
    template = make_template(folder / "synthetic-template.pptx")
    return make_presentation(template, folder / "synthetic-update.pptx", folder / "pics")
