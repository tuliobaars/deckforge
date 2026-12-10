"""Parse PowerPoint (.pptx) files into plain, JSON-serialisable data.

Extracts, per presentation:

* **theme** colours (``dk1``/``lt1``/``dk2``/``lt2``/``accent1-6``/``hlink``/``folHlink``)
  and fonts (major = headings, minor = body; latin / east-asian / complex-script),
  one :class:`Theme` per slide master;
* the **template** of each master: resolved background colour (through the colour map,
  scheme colours and brightness modifiers), title/body text colours, sizes and fonts,
  whether it is a dark template, and a logo placed on the master;
* **sections** (PowerPoint 2010+ slide sections) and the section of every slide;
* per slide: **title**, **text** (paragraphs with outline level), **tables** (cell
  grids incl. merge information), **images** (format, pixel size, hash, alt text,
  optionally written to disk) and **speaker notes**.

Shapes nested in groups are included (in document order). Example::

    from deckforge.pptx_parser import parse_pptx
    deck = parse_pptx("talk.pptx", image_dir="out/images")
    deck.theme.colors["accent1"]      # '#FF671F'
    deck.slides[0].title, deck.slides[0].notes
    deck.to_json(indent=2)
"""

from __future__ import annotations

import colorsys
import hashlib
import json
import logging
import os
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterator

from lxml import etree
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
from pptx.exc import PackageNotFoundError
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.shapes.picture import Picture

log = logging.getLogger(__name__)

_NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "p14": "http://schemas.microsoft.com/office/powerpoint/2010/main",
}
THEME_COLOR_SLOTS = (
    "dk1", "lt1", "dk2", "lt2",
    "accent1", "accent2", "accent3", "accent4", "accent5", "accent6",
    "hlink", "folHlink",
)  # fmt: skip
_TITLE_TYPES = {PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE, PP_PLACEHOLDER.VERTICAL_TITLE}


class PptxParseError(ValueError):
    """Raised when a file cannot be read as a PowerPoint presentation."""


# --- data model ------------------------------------------------------------------------


@dataclass
class FontSpec:
    """Theme font typefaces for one role (major = headings, minor = body)."""

    latin: str | None = None
    east_asian: str | None = None
    complex_script: str | None = None


@dataclass
class Theme:
    name: str | None
    color_scheme: str | None
    colors: dict[str, str]  # slot -> '#RRGGBB'
    font_scheme: str | None
    major_font: FontSpec
    minor_font: FontSpec


@dataclass
class Box:
    """Shape position and size in EMU (914400 EMU = 1 inch); ``None`` if inherited/unknown."""

    left: int | None
    top: int | None
    width: int | None
    height: int | None


@dataclass
class Paragraph:
    text: str
    level: int = 0


@dataclass
class TextBlock:
    shape_id: int
    name: str
    role: str  # "title" | "subtitle" | "body" | "text"
    placeholder: str | None  # e.g. "TITLE", "BODY"; None for free text boxes/shapes
    paragraphs: list[Paragraph]
    box: Box

    @property
    def text(self) -> str:
        return "\n".join(p.text for p in self.paragraphs)


@dataclass
class TableCell:
    text: str
    row_span: int = 1
    col_span: int = 1
    is_spanned: bool = False  # True when covered by another cell's merge


@dataclass
class Table:
    shape_id: int
    name: str
    rows: list[list[TableCell]]
    first_row_is_header: bool
    box: Box

    @property
    def grid(self) -> list[list[str]]:
        """Cell text as a plain list of rows."""
        return [[c.text for c in row] for row in self.rows]


@dataclass
class Image:
    shape_id: int
    name: str
    alt_text: str
    content_type: str
    ext: str
    width_px: int | None
    height_px: int | None
    size_bytes: int
    sha1: str
    box: Box
    saved_path: str | None = None


@dataclass
class TemplateLogo:
    """A picture placed on the slide master (typically the company logo)."""

    image: "Image"
    left: float  # position and size as fractions of the slide
    top: float
    width: float
    height: float


@dataclass
class Template:
    """How a slide master looks: background, text styles and logo (colours as ``#RRGGBB``)."""

    background: str | None
    background_kind: str  # solid | gradient | image | pattern | none
    title_color: str | None
    body_color: str | None
    title_font: str | None
    body_font: str | None
    title_size_pt: float | None
    body_size_pt: float | None
    color_map: dict[str, str]
    dark: bool
    logo: TemplateLogo | None = None


@dataclass
class Slide:
    index: int  # 1-based position in the deck
    slide_id: int
    layout: str
    master_index: int
    hidden: bool
    title: str | None
    section: str | None = None
    background: str | None = None  # slide-level background override, if any
    texts: list[TextBlock] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)
    images: list[Image] = field(default_factory=list)
    notes: str = ""

    @property
    def text(self) -> str:
        """All slide text (text blocks, then table cells) as one string."""
        chunks = [t.text for t in self.texts if t.text]
        for table in self.tables:
            chunks += ["\t".join(row) for row in table.grid]
        return "\n".join(chunks)


@dataclass
class Section:
    name: str
    slides: list[int]  # 1-based slide indices


@dataclass
class ParsedPresentation:
    source: str
    slide_width: int | None
    slide_height: int | None
    core: dict[str, str | None]
    themes: list[Theme]
    slides: list[Slide]
    sections: list[Section] = field(default_factory=list)
    templates: list[Template] = field(default_factory=list)

    @property
    def template(self) -> Template | None:
        """Template of the first slide master."""
        return self.templates[0] if self.templates else None

    @property
    def theme(self) -> Theme | None:
        """Theme of the first slide master (the deck's primary theme)."""
        return self.themes[0] if self.themes else None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["theme"] = data["themes"][0] if data["themes"] else None
        data["template"] = data["templates"][0] if data["templates"] else None
        for slide, raw in zip(self.slides, data["slides"]):
            for block, raw_block in zip(slide.texts, raw["texts"]):
                raw_block["text"] = block.text
        return data

    def to_json(self, **kwargs: Any) -> str:
        kwargs.setdefault("ensure_ascii", False)
        return json.dumps(self.to_dict(), **kwargs)


# --- theme -----------------------------------------------------------------------------


def _color_value(slot: etree._Element) -> str | None:
    """Resolve a ``<a:dk1>``-style element to ``#RRGGBB``."""
    for child in slot:
        tag = etree.QName(child).localname
        if tag == "srgbClr" and child.get("val"):
            return "#" + child.get("val").upper()
        if tag == "sysClr" and child.get("lastClr"):
            return "#" + child.get("lastClr").upper()
        if tag == "scrgbClr":  # linear percentages in 1/1000 % -> approximate sRGB bytes
            try:
                rgb = [round(int(child.get(k, "0")) / 100000 * 255) for k in ("r", "g", "b")]
            except ValueError:
                return None
            return "#" + "".join(f"{max(0, min(255, v)):02X}" for v in rgb)
    return None


def _font(parent: etree._Element | None) -> FontSpec:
    if parent is None:
        return FontSpec()

    def face(tag: str) -> str | None:
        el = parent.find(f"a:{tag}", _NS)
        value = el.get("typeface") if el is not None else None
        return value or None

    return FontSpec(latin=face("latin"), east_asian=face("ea"), complex_script=face("cs"))


def parse_theme_xml(blob: bytes) -> Theme:
    """Parse a DrawingML theme part (``ppt/theme/themeN.xml``)."""
    root = etree.fromstring(blob)
    scheme = root.find(".//a:themeElements/a:clrScheme", _NS)
    colors: dict[str, str] = {}
    if scheme is not None:
        for slot in scheme:
            name = etree.QName(slot).localname
            value = _color_value(slot)
            if value:
                colors[name] = value
    fonts = root.find(".//a:themeElements/a:fontScheme", _NS)
    return Theme(
        name=root.get("name"),
        color_scheme=scheme.get("name") if scheme is not None else None,
        colors=colors,
        font_scheme=fonts.get("name") if fonts is not None else None,
        major_font=_font(fonts.find("a:majorFont", _NS) if fonts is not None else None),
        minor_font=_font(fonts.find("a:minorFont", _NS) if fonts is not None else None),
    )


def _master_theme(master: Any) -> Theme | None:
    try:
        part = master.part.part_related_by(RT.THEME)
    except KeyError:
        return None
    return parse_theme_xml(part.blob)


# --- template (master background, text styles, logo) ----------------------------------

_SCHEME_ALIASES = {"bg1": "lt1", "tx1": "dk1", "bg2": "lt2", "tx2": "dk2"}


def _apply_modifiers(hex_color: str, el: etree._Element) -> str:
    """Apply DrawingML lumMod/lumOff/tint/shade (1/100000 units) to a colour."""
    r, g, b = (int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    for mod in el:
        name, val = etree.QName(mod).localname, mod.get("val")
        if val is None:
            continue
        v = int(val) / 100000
        if name == "lumMod":
            l *= v
        elif name == "lumOff":
            l += v
        elif name == "tint":  # towards white
            l = l + (1 - l) * (1 - v)
        elif name == "shade":  # towards black
            l *= v
    r, g, b = colorsys.hls_to_rgb(h, max(0.0, min(1.0, l)), s)
    return "#" + "".join(f"{round(c * 255):02X}" for c in (r, g, b))


def _resolve_color(container: etree._Element | None, colors: dict[str, str], clr_map: dict[str, str]) -> str | None:
    """Resolve the first colour child of ``container`` (srgb/scheme/sys/scrgb) to #RRGGBB."""
    if container is None:
        return None
    for el in container:
        tag = etree.QName(el).localname
        base: str | None = None
        if tag == "srgbClr":
            base = "#" + el.get("val", "").upper()
        elif tag == "sysClr" and el.get("lastClr"):
            base = "#" + el.get("lastClr").upper()
        elif tag == "scrgbClr":
            rgb = [round(int(el.get(k, "0")) / 100000 * 255) for k in ("r", "g", "b")]
            base = "#" + "".join(f"{max(0, min(255, v)):02X}" for v in rgb)
        elif tag == "schemeClr":
            key = el.get("val", "")
            key = clr_map.get(key, _SCHEME_ALIASES.get(key, key))
            base = colors.get(key)
        if base and len(base) == 7:
            return _apply_modifiers(base, el)
    return None


def _luminance(hex_color: str) -> float:
    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def _background(element: etree._Element, colors: dict[str, str], clr_map: dict[str, str]) -> tuple[str | None, str]:
    """Background of a master/layout/slide ``<p:cSld>`` owner: (colour, kind)."""
    bg = element.find("p:cSld/p:bg", _NS)
    if bg is None:
        return None, "none"
    ref = bg.find("p:bgRef", _NS)
    if ref is not None:
        return _resolve_color(ref, colors, clr_map), "solid"
    pr = bg.find("p:bgPr", _NS)
    if pr is None:
        return None, "none"
    solid = pr.find("a:solidFill", _NS)
    if solid is not None:
        return _resolve_color(solid, colors, clr_map), "solid"
    grad = pr.find("a:gradFill/a:gsLst", _NS)
    if grad is not None:
        stops = sorted(grad.findall("a:gs", _NS), key=lambda gs: int(gs.get("pos", "0")))
        return (_resolve_color(stops[0], colors, clr_map) if stops else None), "gradient"
    if pr.find("a:blipFill", _NS) is not None:
        return None, "image"
    if pr.find("a:pattFill", _NS) is not None:
        return _resolve_color(pr.find("a:pattFill/a:bgClr", _NS), colors, clr_map), "pattern"
    return None, "none"


def _text_style(master_el: etree._Element, kind: str, colors, clr_map, theme: Theme | None):
    lvl = master_el.find(f"p:txStyles/p:{kind}/a:lvl1pPr/a:defRPr", _NS)
    if lvl is None:
        return None, None, None
    color = _resolve_color(lvl.find("a:solidFill", _NS), colors, clr_map)
    size = int(lvl.get("sz")) / 100 if lvl.get("sz") else None
    latin = lvl.find("a:latin", _NS)
    face = latin.get("typeface") if latin is not None else None
    if face in ("+mj-lt", "+mn-lt") and theme is not None:
        face = (theme.major_font if face == "+mj-lt" else theme.minor_font).latin
    return color, size, face or None


def _master_template(master: Any, theme: Theme | None, slide_w: int, slide_h: int, image_dir: Path | None) -> Template:
    el = master._element
    colors = theme.colors if theme else {}
    map_el = el.find("p:clrMap", _NS)
    clr_map = dict(map_el.attrib) if map_el is not None else {}
    background, kind = _background(el, colors, clr_map)
    if background is None and kind in ("none", "image"):
        background = colors.get(clr_map.get("bg1", "lt1"))
    title_color, title_size, title_font = _text_style(el, "titleStyle", colors, clr_map, theme)
    body_color, body_size, body_font = _text_style(el, "bodyStyle", colors, clr_map, theme)
    logo = None
    for shape in master.shapes:
        if not isinstance(shape, Picture) or not slide_w or not slide_h:
            continue
        w, h = (shape.width or 0) / slide_w, (shape.height or 0) / slide_h
        if 0 < w <= 0.35 and 0 < h <= 0.25:  # small picture on the master: a logo, not a backdrop
            image = _image(shape, 0, 1, None)
            if image is None:
                continue
            if image_dir is not None:
                target = image_dir / f"template-logo.{image.ext}"
                target.write_bytes(shape.image.blob)
                image.saved_path = str(target)
            logo = TemplateLogo(image, (shape.left or 0) / slide_w, (shape.top or 0) / slide_h, w, h)
            break
    return Template(
        background=background,
        background_kind=kind,
        title_color=title_color,
        body_color=body_color,
        title_font=title_font,
        body_font=body_font,
        title_size_pt=title_size,
        body_size_pt=body_size,
        color_map=clr_map,
        dark=bool(background) and _luminance(background) < 0.3,
        logo=logo,
    )


# --- shapes ----------------------------------------------------------------------------


def _box(shape: Any) -> Box:
    def get(attr: str) -> int | None:
        try:
            value = getattr(shape, attr)
        except (AttributeError, ValueError):
            return None
        return int(value) if value is not None else None

    return Box(get("left"), get("top"), get("width"), get("height"))


def _iter_shapes(shapes: Any) -> Iterator[Any]:
    """Yield shapes in document order, descending into group shapes."""
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _iter_shapes(shape.shapes)
        else:
            yield shape


def _placeholder_type(shape: Any) -> Any | None:
    if not shape.is_placeholder:
        return None
    try:
        return shape.placeholder_format.type
    except ValueError:
        return None


def _role(ph_type: Any | None) -> str:
    if ph_type in _TITLE_TYPES:
        return "title"
    if ph_type == PP_PLACEHOLDER.SUBTITLE:
        return "subtitle"
    if ph_type is not None:
        return "body"
    return "text"


def _alt_text(shape: Any) -> str:
    found = shape._element.xpath("./*[1]/p:cNvPr")  # nvPicPr / nvSpPr / ... -> cNvPr
    return (found[0].get("descr") or "") if found else ""


def _text_block(shape: Any) -> TextBlock | None:
    paragraphs = [
        Paragraph(text=p.text, level=p.level) for p in shape.text_frame.paragraphs
    ]
    # Drop trailing empty paragraphs, keep intentional blank lines in between.
    while paragraphs and not paragraphs[-1].text.strip():
        paragraphs.pop()
    if not paragraphs:
        return None
    ph_type = _placeholder_type(shape)
    return TextBlock(
        shape_id=shape.shape_id,
        name=shape.name,
        role=_role(ph_type),
        placeholder=ph_type.name if ph_type is not None else None,
        paragraphs=paragraphs,
        box=_box(shape),
    )


def _table(shape: Any) -> Table:
    tbl = shape.table
    rows: list[list[TableCell]] = []
    for row in tbl.rows:
        cells = []
        for cell in row.cells:
            cells.append(
                TableCell(
                    text=cell.text,
                    row_span=cell.span_height if cell.is_merge_origin else 1,
                    col_span=cell.span_width if cell.is_merge_origin else 1,
                    is_spanned=cell.is_spanned,
                )
            )
        rows.append(cells)
    return Table(
        shape_id=shape.shape_id,
        name=shape.name,
        rows=rows,
        first_row_is_header=bool(tbl.first_row),
        box=_box(shape),
    )


def _image(shape: Any, slide_index: int, counter: int, image_dir: Path | None) -> Image | None:
    try:
        img = shape.image
    except (ValueError, KeyError) as exc:  # linked (not embedded) picture, or broken rel
        log.warning("Slide %d: skipping picture %r: %s", slide_index, shape.name, exc)
        return None
    blob = img.blob
    try:
        width_px, height_px = img.size
    except Exception:  # unreadable/unsupported header (e.g. some EMF/WMF)
        width_px = height_px = None
    saved: str | None = None
    if image_dir is not None:
        target = image_dir / f"slide{slide_index:02d}-image{counter:02d}.{img.ext}"
        target.write_bytes(blob)
        saved = str(target)
    return Image(
        shape_id=shape.shape_id,
        name=shape.name,
        alt_text=_alt_text(shape),
        content_type=img.content_type,
        ext=img.ext,
        width_px=width_px,
        height_px=height_px,
        size_bytes=len(blob),
        sha1=hashlib.sha1(blob).hexdigest(),
        box=_box(shape),
        saved_path=saved,
    )


def _notes(slide: Any) -> str:
    # Accessing ``slide.notes_slide`` would *create* a notes slide; check first.
    if not slide.has_notes_slide:
        return ""
    frame = slide.notes_slide.notes_text_frame
    return frame.text.strip() if frame is not None else ""


def _sections(prs: Any) -> list[tuple[str, list[int]]]:
    """Return ``(name, [slide_id, ...])`` for each slide section, in order."""
    result = []
    for sec in prs.part._element.findall(".//p14:sectionLst/p14:section", _NS):
        ids = [int(el.get("id")) for el in sec.findall("p14:sldIdLst/p14:sldId", _NS)]
        result.append((sec.get("name") or "", ids))
    return result


# --- entry point -----------------------------------------------------------------------


def _open(path: Path) -> Any:
    if not path.is_file():
        raise FileNotFoundError(f"No such file: {path}")
    try:
        return Presentation(str(path))
    except (PackageNotFoundError, zipfile.BadZipFile, KeyError) as exc:
        raise PptxParseError(f"Not a readable .pptx file: {path} ({exc})") from exc


def parse_pptx(
    path: str | os.PathLike[str],
    image_dir: str | os.PathLike[str] | None = None,
) -> ParsedPresentation:
    """Parse a ``.pptx`` file.

    :param path: presentation file.
    :param image_dir: when given, every embedded picture is written there as
        ``slideNN-imageMM.<ext>`` and :attr:`Image.saved_path` is filled in.
    :raises FileNotFoundError: if ``path`` does not exist.
    :raises PptxParseError: if ``path`` is not a valid presentation.
    """
    src = Path(path)
    prs = _open(src)
    out_dir: Path | None = None
    if image_dir is not None:
        out_dir = Path(image_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

    masters = list(prs.slide_masters)
    master_themes = [_master_theme(m) for m in masters]
    themes = [t for t in master_themes if t is not None]
    slide_w, slide_h = int(prs.slide_width or 0), int(prs.slide_height or 0)
    templates = [_master_template(m, t, slide_w, slide_h, out_dir) for m, t in zip(masters, master_themes)]
    master_ids = {id(m.part): i for i, m in enumerate(masters)}

    slides: list[Slide] = []
    for index, sld in enumerate(prs.slides, start=1):
        layout = sld.slide_layout
        title_shape = sld.shapes.title
        slide = Slide(
            index=index,
            slide_id=sld.slide_id,
            layout=layout.name,
            master_index=master_ids.get(id(layout.slide_master.part), 0),
            hidden=sld._element.get("show") in ("0", "false"),
            title=(title_shape.text_frame.text.strip() or None)
            if title_shape is not None and title_shape.has_text_frame
            else None,
            notes=_notes(sld),
        )
        master_i = slide.master_index
        m_theme = master_themes[master_i] if master_i < len(master_themes) else None
        if m_theme is not None:
            slide.background = _background(sld._element, m_theme.colors, templates[master_i].color_map)[0]
        image_counter = 0
        for shape in _iter_shapes(sld.shapes):
            if shape.has_table:
                slide.tables.append(_table(shape))
            elif isinstance(shape, Picture):  # includes filled picture placeholders
                image_counter += 1
                image = _image(shape, index, image_counter, out_dir)
                if image is not None:
                    slide.images.append(image)
            elif shape.has_text_frame:
                block = _text_block(shape)
                if block is not None:
                    slide.texts.append(block)
        slides.append(slide)

    index_by_id = {s.slide_id: s.index for s in slides}
    sections: list[Section] = []
    for name, ids in _sections(prs):
        indices = [index_by_id[i] for i in ids if i in index_by_id]
        sections.append(Section(name=name, slides=indices))
        for i in indices:
            slides[i - 1].section = name

    core = prs.core_properties
    return ParsedPresentation(
        source=str(src),
        slide_width=int(prs.slide_width) if prs.slide_width is not None else None,
        slide_height=int(prs.slide_height) if prs.slide_height is not None else None,
        core={
            "title": core.title or None,
            "author": core.author or None,
            "subject": core.subject or None,
        },
        themes=themes,
        slides=slides,
        sections=sections,
        templates=templates,
    )
