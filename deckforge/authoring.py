"""Small helper for generating real .pptx files programmatically (examples and tests).

Adds what python-pptx lacks out of the box: PowerPoint slide *sections*, theme colour /
font edits, widescreen placeholder positioning and aspect-correct pictures::

    w = DeckWriter("Quarterly Review", author="Ana Lima", theme_colors={"accent1": "FF671F"})
    w.section("Overview")
    w.title_slide("Quarterly Review", "Q3 2026", notes="Welcome", minutes=1)
    w.bullets("Agenda", ["Results", ("Revenue", 1)], minutes=2)
    w.save("qbr.pptx")
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any, Iterable, Sequence

from lxml import etree
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
SECTION_EXT_URI = "{521415D9-36F7-43E2-AB2F-B90AF26B5E84}"

# Layout indices of python-pptx's default template.
L_TITLE, L_CONTENT, L_SECTION, L_TITLE_ONLY = 0, 1, 2, 5

Bullet = str | tuple[str, int]


def add_sections(prs: Any, sections: Sequence[tuple[str, Sequence[Any]]]) -> None:
    """Write PowerPoint 2010+ slide sections: ``[(name, [slide, ...]), ...]``."""
    pres = prs.part._element
    ext_lst = pres.find(qn("p:extLst"))
    if ext_lst is None:
        ext_lst = etree.SubElement(pres, qn("p:extLst"))
    ext = etree.SubElement(ext_lst, qn("p:ext"), uri=SECTION_EXT_URI)
    section_lst = etree.SubElement(ext, f"{{{P14}}}sectionLst", nsmap={"p14": P14})
    for name, slides in sections:
        sec = etree.SubElement(
            section_lst, f"{{{P14}}}section", name=name, id="{" + str(uuid.uuid4()).upper() + "}"
        )
        ids = etree.SubElement(sec, f"{{{P14}}}sldIdLst")
        for slide in slides:
            etree.SubElement(ids, f"{{{P14}}}sldId", id=str(slide.slide_id))


def set_theme(
    prs: Any,
    *,
    name: str | None = None,
    colors: dict[str, str] | None = None,
    major_font: str | None = None,
    minor_font: str | None = None,
) -> None:
    """Edit the first master's theme (colours as ``RRGGBB`` per slot, latin fonts)."""
    part = prs.slide_masters[0].part.part_related_by(RT.THEME)
    root = etree.fromstring(part.blob)
    ns = {"a": A_NS}
    if name:
        root.set("name", name)
    scheme = root.find(".//a:clrScheme", ns)
    for slot, value in (colors or {}).items():
        el = scheme.find(f"a:{slot}", ns)
        if el is None:
            raise KeyError(f"Unknown theme colour slot: {slot}")
        for child in list(el):
            el.remove(child)
        etree.SubElement(el, f"{{{A_NS}}}srgbClr", val=value.lstrip("#").upper())
    for tag, face in (("majorFont", major_font), ("minorFont", minor_font)):
        if face:
            root.find(f".//a:{tag}/a:latin", ns).set("typeface", face)
    # The theme part is a plain (blob) part in python-pptx; replace its bytes.
    part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def add_master_picture(prs: Any, image: str | Path, box: tuple[float, float, float, float], name: str = "Logo") -> None:
    """Place a picture on the first slide master (e.g. a logo); ``box`` as slide fractions."""
    from pptx.oxml.shapes.picture import CT_Picture

    master = prs.slide_masters[0]
    _, r_id = master.part.get_or_add_image_part(str(image))
    w, h = int(prs.slide_width), int(prs.slide_height)
    left, top, width, height = box
    from PIL import Image as PILImage

    with PILImage.open(image) as im:  # keep the picture's aspect ratio inside the box
        ratio = im.width / im.height
    if width * w / ratio > height * h:
        width = height * h * ratio / w
    else:
        height = width * w / ratio / h
    tree = master.shapes._spTree
    shape_id = max((int(x) for x in tree.xpath("//p:cNvPr/@id")), default=1) + 1
    pic = CT_Picture.new_pic(shape_id, name, name, r_id, int(w * left), int(h * top), int(w * width), int(h * height))
    tree.append(pic)


def make_dark_template(prs: Any) -> None:
    """Swap the master colour map so backgrounds use dk1/dk2 and text lt1/lt2."""
    clr_map = prs.slide_masters[0]._element.find(qn("p:clrMap"))
    clr_map.set("bg1", "dk1"), clr_map.set("tx1", "lt1"), clr_map.set("bg2", "dk2"), clr_map.set("tx2", "lt2")


class DeckWriter:
    def __init__(
        self,
        title: str,
        *,
        author: str = "",
        subject: str = "",
        aspect: str = "16:9",
        theme_name: str | None = None,
        theme_colors: dict[str, str] | None = None,
        major_font: str | None = None,
        minor_font: str | None = None,
        master_logo: str | Path | None = None,
        master_logo_box: tuple[float, float, float, float] = (0.84, 0.04, 0.12, 0.07),
        dark_template: bool = False,
    ) -> None:
        self.prs = Presentation()
        if aspect == "16:9":
            self.prs.slide_width, self.prs.slide_height = Inches(13.333), Inches(7.5)
        elif aspect != "4:3":
            raise ValueError("aspect must be '16:9' or '4:3'")
        self.prs.core_properties.title = title
        self.prs.core_properties.author = author
        self.prs.core_properties.subject = subject
        if theme_name or theme_colors or major_font or minor_font:
            set_theme(self.prs, name=theme_name, colors=theme_colors, major_font=major_font, minor_font=minor_font)
        if master_logo:
            add_master_picture(self.prs, master_logo, master_logo_box)
        if dark_template:
            make_dark_template(self.prs)
        self._sections: list[tuple[str, list[Any]]] = []

    # --- geometry ----------------------------------------------------------------------
    @property
    def width(self) -> int:
        return int(self.prs.slide_width)

    @property
    def height(self) -> int:
        return int(self.prs.slide_height)

    def _place(self, shape: Any, left: float, top: float, width: float, height: float) -> None:
        """Position a shape using fractions of the slide size."""
        shape.left, shape.top = Emu(int(self.width * left)), Emu(int(self.height * top))
        shape.width, shape.height = Emu(int(self.width * width)), Emu(int(self.height * height))

    # --- building blocks ---------------------------------------------------------------
    def section(self, name: str) -> None:
        self._sections.append((name, []))

    def _new(self, layout: int, notes: str, minutes: float | None) -> Any:
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[layout])
        if self._sections:
            self._sections[-1][1].append(slide)
        text = notes.strip()
        if minutes is not None:
            text = f"[{minutes:g} min] {text}".strip()
        if text:
            slide.notes_slide.notes_text_frame.text = text
        if slide.shapes.title is not None:
            self._place(slide.shapes.title, 0.06, 0.07, 0.88, 0.16)
        return slide

    def _text_box(self, slide: Any, text: str, box: tuple[float, float, float, float], size: int) -> Any:
        shape = slide.shapes.add_textbox(0, 0, 0, 0)
        self._place(shape, *box)
        frame = shape.text_frame
        frame.word_wrap = True
        for i, line in enumerate(text.split("\n")):
            para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            para.text = line
            for run in para.runs:
                run.font.size = Pt(size)
        return shape

    def _fill_body(self, placeholder: Any, items: Iterable[Bullet]) -> None:
        frame = placeholder.text_frame
        first = True
        for item in items:
            text, level = (item, 0) if isinstance(item, str) else item
            para = frame.paragraphs[0] if first else frame.add_paragraph()
            para.text, para.level = text, level
            first = False

    def picture(
        self, slide: Any, image: str | Path, box: tuple[float, float, float, float], alt: str = ""
    ) -> Any:
        """Add a picture scaled to fit ``box`` (fractions) keeping its aspect ratio."""
        from PIL import Image as PILImage

        with PILImage.open(image) as im:
            ratio = im.width / im.height
        left, top, width, height = box
        box_w, box_h = self.width * width, self.height * height
        w, h = (box_w, box_w / ratio) if box_w / ratio <= box_h else (box_h * ratio, box_h)
        x = self.width * left + (box_w - w) / 2
        y = self.height * top + (box_h - h) / 2
        pic = slide.shapes.add_picture(
            str(image), Emu(int(x)), Emu(int(y)), Emu(int(w)), Emu(int(h))
        )
        pic._element.nvPicPr.cNvPr.set("descr", alt)
        return pic

    # --- slide types -------------------------------------------------------------------
    def title_slide(self, title: str, subtitle: str = "", *, notes: str = "", minutes: float | None = None) -> Any:
        slide = self._new(L_TITLE, notes, minutes)
        self._place(slide.shapes.title, 0.08, 0.28, 0.84, 0.22)
        slide.shapes.title.text = title
        sub = slide.placeholders[1]
        self._place(sub, 0.08, 0.52, 0.84, 0.18)
        sub.text = subtitle
        return slide

    def section_slide(self, title: str, subtitle: str = "", *, notes: str = "", minutes: float | None = None) -> Any:
        slide = self._new(L_SECTION, notes, minutes)
        self._place(slide.shapes.title, 0.08, 0.34, 0.84, 0.2)
        slide.shapes.title.text = title
        body = slide.placeholders[1]
        self._place(body, 0.08, 0.56, 0.84, 0.14)
        body.text = subtitle
        return slide

    def bullets(
        self,
        title: str,
        items: Sequence[Bullet],
        *,
        lede: str = "",
        image: str | Path | None = None,
        image_alt: str = "",
        caption: str = "",
        notes: str = "",
        minutes: float | None = None,
    ) -> Any:
        slide = self._new(L_CONTENT, notes, minutes)
        slide.shapes.title.text = title
        body = slide.placeholders[1]
        top = 0.36 if lede else 0.27
        body_w = 0.46 if image else 0.88
        self._place(body, 0.06, top, body_w, 0.86 - top)
        self._fill_body(body, items)
        if lede:
            self._text_box(slide, lede, (0.06, 0.23, 0.88, 0.1), 20)
        if image:
            self.picture(slide, image, (0.55, 0.27, 0.39, 0.6), image_alt)
        if caption:
            self._text_box(slide, caption, (0.06, 0.9, 0.88, 0.06), 12)
        return slide

    def table(
        self,
        title: str,
        rows: Sequence[Sequence[str]],
        *,
        lede: str = "",
        merges: Sequence[tuple[int, int, int, int]] = (),
        caption: str = "",
        notes: str = "",
        minutes: float | None = None,
    ) -> Any:
        """``merges``: ``(row, col, last_row, last_col)`` ranges; text of the origin cell wins."""
        slide = self._new(L_TITLE_ONLY, notes, minutes)
        slide.shapes.title.text = title
        top = 0.36 if lede else 0.27
        if lede:
            self._text_box(slide, lede, (0.06, 0.23, 0.88, 0.1), 20)
        n_rows, n_cols = len(rows), max(len(r) for r in rows)
        frame = slide.shapes.add_table(n_rows, n_cols, 0, 0, 0, 0)
        self._place(frame, 0.06, top, 0.88, min(0.07 * n_rows, 0.86 - top))
        table = frame.table
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                table.cell(r, c).text = value
        for r0, c0, r1, c1 in merges:
            text = table.cell(r0, c0).text
            table.cell(r0, c0).merge(table.cell(r1, c1))
            table.cell(r0, c0).text = text
        if caption:
            self._text_box(slide, caption, (0.06, 0.9, 0.88, 0.06), 12)
        return slide

    def gallery(
        self,
        title: str,
        images: Sequence[tuple[str | Path, str]],
        *,
        caption: str = "",
        notes: str = "",
        minutes: float | None = None,
    ) -> Any:
        """Title plus 1–4 pictures side by side: ``[(path, alt text), ...]``."""
        slide = self._new(L_TITLE_ONLY, notes, minutes)
        slide.shapes.title.text = title
        n = len(images)
        gap, left, span = 0.02, 0.06, 0.88
        w = (span - gap * (n - 1)) / n
        for i, (path, alt) in enumerate(images):
            self.picture(slide, path, (left + i * (w + gap), 0.27, w, 0.6), alt)
        if caption:
            self._text_box(slide, caption, (0.06, 0.9, 0.88, 0.06), 12)
        return slide

    def statement(self, title: str, subtitle: str = "", *, notes: str = "", minutes: float | None = None) -> Any:
        slide = self._new(L_TITLE_ONLY, notes, minutes)
        self._place(slide.shapes.title, 0.08, 0.3, 0.84, 0.22)
        slide.shapes.title.text = title
        if subtitle:
            self._text_box(slide, subtitle, (0.08, 0.54, 0.84, 0.14), 24)
        return slide

    def hide(self, slide: Any) -> None:
        slide._element.set("show", "0")

    def save(self, path: str | Path) -> Path:
        if self._sections:
            add_sections(self.prs, [(n, s) for n, s in self._sections if s])
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.prs.save(path)
        return path
