"""Command line interface: ``python -m deckforge <command>`` (or ``deckforge <command>``)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .builder import DEFAULT_THEME, NOTES_MODES, STYLES
from .deck import deck_demos, export_deck, missing_references, open_in_browser
from .library import Library, LibraryError
from .paths import library_dir
from .pptx_parser import PptxParseError, parse_pptx
from .server import run_app


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="deckforge",
        description="DeckForge: PowerPoint → themed HTML presentations with a presenter console.",
    )
    parser.add_argument("--version", action="version", version=f"deckforge {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    themes = list(STYLES)

    def import_options(p: argparse.ArgumentParser) -> None:
        p.add_argument("--theme", choices=themes, default=DEFAULT_THEME, metavar="STYLE",
                       help="look (e.g. neue-dark, pptx) or recreate mode (journey, acme-template)")
        p.add_argument("--notes", choices=list(NOTES_MODES), default="missing",
                       help="write speaker notes: missing (default), all, off")
        p.add_argument("--max-minutes", type=float, default=None, help="cap the total suggested time")

    p = sub.add_parser("serve", help="run the homepage (import & present), player and API locally")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=None, help="default: a free port")
    p.add_argument("--no-browser", action="store_true", help="do not open a browser")
    p.add_argument("--library", type=Path, help="library folder (default: ./library)")
    p.add_argument("--verbose", action="store_true", help="log every HTTP request")

    p = sub.add_parser("open", help="open the homepage (or FILE) without a server")
    p.add_argument("file", nargs="?", help="path relative to the repository root")

    p = sub.add_parser("add", help="import a .pptx into the library (recreate, notes, timing)")
    p.add_argument("pptx", type=Path)
    import_options(p)
    p.add_argument("--title")
    p.add_argument("--library", type=Path)

    p = sub.add_parser("list", help="list presentations in the library")
    p.add_argument("--library", type=Path)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("remove", help="remove a presentation from the library")
    p.add_argument("id")
    p.add_argument("--library", type=Path)

    p = sub.add_parser("build", help="build a standalone presentation folder (player + deck) from a .pptx")
    p.add_argument("pptx", type=Path)
    p.add_argument("out", type=Path)
    import_options(p)
    p.add_argument("--deck-only", action="store_true", help="write only the deck folder (no player)")

    sub.add_parser("styles", help="list looks and recreate modes")
    sub.add_parser("schema", help="write deckforge/schemas/deck.schema.json")

    p = sub.add_parser("parse", help="extract theme, sections, text, tables, images and notes as JSON")
    p.add_argument("pptx", type=Path)
    p.add_argument("-o", "--output", type=Path, help="write JSON here instead of stdout")
    p.add_argument("--images", type=Path, metavar="DIR", help="also save embedded images")
    p.add_argument("--indent", type=int, default=2)

    sub.add_parser("examples", help="regenerate the ten example presentations")
    sub.add_parser("demo", help="regenerate the demo pages (one per visual language)")
    sub.add_parser("demos", help="list the handcrafted deck's standalone HTML demos")
    sub.add_parser("brand", help="regenerate the Acme brand images (logos, cover, agenda bar)")

    p = sub.add_parser("export", help="copy the handcrafted deck folder")
    p.add_argument("dest", nargs="?", default="DeckForge-standalone")
    p.add_argument("--overwrite", action="store_true")

    p = sub.add_parser("check", help="report missing files referenced by an HTML page")
    p.add_argument("html", nargs="?", type=Path, help="default: deck/index.html")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        return _dispatch(args)
    except (FileNotFoundError, FileExistsError, PptxParseError, LibraryError, ValueError) as exc:  # incl. IngestError
        print(f"deckforge: error: {exc}", file=sys.stderr)
        return 1


def _library(args: argparse.Namespace) -> Library:
    return Library(args.library or library_dir())


def _dispatch(args: argparse.Namespace) -> int:
    cmd = args.command
    if cmd == "serve":
        run_app(host=args.host, port=args.port, open_browser=not args.no_browser,
                library=args.library, verbose=args.verbose)
    elif cmd == "open":
        print(open_in_browser(args.file))
    elif cmd == "add":
        summary = _library(args).add(
            args.pptx, theme=args.theme, title=args.title, notes=args.notes, max_minutes=args.max_minutes
        )
        print(
            f"added {summary['id']}: {summary['title']} ({summary['slides']} slides, "
            f"{summary['duration_min']:g} min, {summary['notes_written']} notes written)"
        )
    elif cmd == "list":
        items = _library(args).list()
        if args.json:
            print(json.dumps(items, indent=2, ensure_ascii=False))
        for s in [] if args.json else items:
            print(f"{s['id']:<36} {s['slides']:>3} slides  {s['duration_min']:>5g} min  {s['title']}")
    elif cmd == "remove":
        _library(args).remove(args.id)
        print(f"removed {args.id}")
    elif cmd == "build":
        from .ingest import ingest

        result = ingest(args.pptx, args.out, theme=args.theme, notes=args.notes,
                        max_minutes=args.max_minutes, standalone=not args.deck_only)
        deck = result.deck
        print(f"built {args.out} ({len(deck['slides'])} slides, {deck['duration_min']:g} min, "
              f"{sum(1 for s in deck['slides'] if s['notes_auto'])} notes written)")
    elif cmd == "schema":
        from .schema import write_schema_file

        print(write_schema_file())
    elif cmd == "styles":
        for key, label in STYLES.items():
            print(f"{key:<16} {label}")
    elif cmd == "parse":
        result = parse_pptx(args.pptx, image_dir=args.images)
        text = result.to_json(indent=args.indent or None)
        if args.output:
            args.output.write_text(text + "\n", encoding="utf-8")
        else:
            print(text)
    elif cmd == "examples":
        from .examples import build_examples

        for s in build_examples():
            print(f"example {s['id']}: {s['slides']} slides, {len(s['sections'])} sections")
    elif cmd == "demo":
        from .demo import build_demo_pages

        for page in build_demo_pages():
            print(page)
    elif cmd == "brand":
        from .brand import build_brand

        for path in build_brand():
            print(path)
    elif cmd == "demos":
        for d in deck_demos():
            print(f"{d.size_mb:6.2f} MB  {d.name}")
    elif cmd == "export":
        print(export_deck(args.dest, overwrite=args.overwrite))
    elif cmd == "check":
        missing = missing_references(args.html)
        for ref in missing:
            print(f"missing: {ref}")
        if missing:
            print(f"{len(missing)} missing reference(s)", file=sys.stderr)
            return 1
        print("all local references resolve")
    return 0
