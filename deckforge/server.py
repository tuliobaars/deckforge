"""Local DeckForge server: serves the homepage (root ``index.html``), the web player,
and a JSON API for the presentation library.

API (JSON; mutating calls require the header ``X-DeckForge-Request: 1`` so that other
websites cannot drive the local server)::

    GET    /api/health
    GET    /api/styles                        looks, recreate modes and notes modes
    GET    /api/examples
    GET    /api/presentations                 summaries, most recently used first
    POST   /api/presentations?theme=&title=&notes=&max_minutes=
                                              body: raw .pptx bytes, header X-Filename
    GET    /api/presentations/<id>            full deck
    PATCH  /api/presentations/<id>            {"theme", "title", "notes", "max_minutes", "section_budgets"}
    POST   /api/presentations/<id>/opened     records "last opened"
    DELETE /api/presentations/<id>
    GET    /api/presentations/<id>/extraction.json   (= deckforge parse)
    GET    /api/presentations/<id>/standalone.zip    (= deckforge build)
    POST   /api/tools/parse                   body: raw .pptx -> extraction JSON
    POST   /api/tools/examples                (= deckforge examples)
    POST   /api/tools/demo                    (= deckforge demo)
    POST   /api/tools/brand                   (= deckforge brand)
    GET    /api/tools/check                   (= deckforge check)
    GET    /api/tools/demos                   (= deckforge demos)
    GET    /api/tools/deck.zip                (= deckforge export)
    PUT    /api/decks/<library|examples>/<id>/notes          {"updates": {index: text|null}}
    PUT    /api/decks/<library|examples>/<id>/times          {"updates": {index: minutes|null}}
    PATCH  /api/decks/<library|examples>/<id>/settings       {"theme", "title", "notes", "max_minutes", "section_budgets"}
    POST   /api/decks/<library|examples>/<id>/notes/suggest  {"index": n} -> generated notes
    GET    /api/decks/<library|examples>/<id>/notes.md       all notes as Markdown
    GET    /api/decks/<library|examples>/<id>/with-notes.pptx  original .pptx + current notes

Static files come from the repository root; ``/library/...`` maps to the library folder.
Dot-files (``.git`` …) are never served.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import webbrowser
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import tempfile
import threading

from .builder import DEFAULT_THEME, THEMES
from .deck import deck_demos, missing_references
from .export import standalone_zip, zip_folder
from .library import MAX_UPLOAD_BYTES, Library, LibraryError
from .pptx_parser import PptxParseError, parse_pptx
from .styling import LOOKS, MODES, NOTES_MODES
from .paths import examples_dir, library_dir, repo_root

CSRF_HEADER = "X-DeckForge-Request"


class DeckRequestHandler(SimpleHTTPRequestHandler):
    server: "DeckServer"

    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".css": "text/css",
        ".json": "application/json",
        ".mp3": "audio/mpeg",
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".vtt": "text/vtt",
        ".svg": "image/svg+xml",
        ".webp": "image/webp",
        ".wasm": "application/wasm",
        ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    }

    # --- routing -----------------------------------------------------------------------
    def _parts(self) -> list[str]:
        return [unquote(p) for p in urlsplit(self.path).path.strip("/").split("/") if p]

    def do_GET(self) -> None:  # noqa: N802
        path = urlsplit(self.path).path
        if path.startswith("/api/"):
            self._dispatch("GET")
        elif self._is_hidden(path):
            self.send_error(HTTPStatus.NOT_FOUND)
        elif self.headers.get("Range") and Path(self.translate_path(self.path)).is_file():
            self._send_range(Path(self.translate_path(self.path)), self.headers["Range"])
        else:
            super().do_GET()

    def do_HEAD(self) -> None:  # noqa: N802
        if self._is_hidden(urlsplit(self.path).path):
            self.send_error(HTTPStatus.NOT_FOUND)
        else:
            super().do_HEAD()

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def do_PATCH(self) -> None:  # noqa: N802
        self._dispatch("PATCH")

    def do_PUT(self) -> None:  # noqa: N802
        self._dispatch("PUT")

    def do_DELETE(self) -> None:  # noqa: N802
        self._dispatch("DELETE")

    def _dispatch(self, method: str) -> None:
        parts = self._parts()
        if method != "GET" and self.headers.get(CSRF_HEADER) != "1":
            return self._send_json({"ok": False, "error": f"Missing {CSRF_HEADER} header"}, HTTPStatus.FORBIDDEN)
        try:
            self._route(method, parts)
        except LibraryError as exc:
            status = HTTPStatus.NOT_FOUND if str(exc).startswith("Unknown presentation") else HTTPStatus.BAD_REQUEST
            self._send_json({"ok": False, "error": str(exc)}, status)

    def _route(self, method: str, parts: list[str]) -> None:
        lib = self.server.library
        if parts == ["api", "health"] and method == "GET":
            return self._send_json({"ok": True, "app": "deckforge"})
        if parts in (["api", "themes"], ["api", "styles"]) and method == "GET":
            return self._send_json({
                "ok": True, "themes": THEMES, "looks": LOOKS, "modes": MODES,
                "notes": NOTES_MODES, "default": DEFAULT_THEME,
            })
        if parts[:2] == ["api", "tools"] and len(parts) == 3:
            return self._tool(method, parts[2])
        if parts[:2] == ["api", "decks"] and len(parts) >= 5:
            return self._deck_route(method, parts[2], parts[3], parts[4:])
        if parts == ["api", "examples"] and method == "GET":
            index = self.server.examples_root / "index.json"
            items = json.loads(index.read_text(encoding="utf-8")) if index.is_file() else []
            return self._send_json({"ok": True, "presentations": items})
        if parts[:2] == ["api", "presentations"]:
            if len(parts) == 2 and method == "GET":
                return self._send_json({"ok": True, "presentations": lib.list()})
            if len(parts) == 2 and method == "POST":
                return self._upload(lib)
            if len(parts) == 3 and method == "GET":
                return self._send_json({"ok": True, "deck": lib.get(parts[2])})
            if len(parts) == 3 and method == "PATCH":
                settings = self._read_json()
                if not isinstance(settings, dict):
                    raise LibraryError("Expected a JSON object")
                return self._send_json({"ok": True, "presentation": lib.update(parts[2], **settings)})
            if len(parts) == 3 and method == "DELETE":
                lib.remove(parts[2])
                return self._send_json({"ok": True})
            if len(parts) == 4 and parts[3] == "opened" and method == "POST":
                return self._send_json({"ok": True, "presentation": lib.mark_opened(parts[2])})
            if len(parts) == 4 and parts[3] == "extraction.json" and method == "GET":
                parsed = parse_pptx(lib.path(parts[2]) / "source.pptx")
                data = json.dumps(parsed.to_dict(), ensure_ascii=False, indent=2).encode("utf-8")
                return self._send_bytes(data, "application/json; charset=utf-8", f"{parts[2]}.json")
            if len(parts) == 4 and parts[3] == "standalone.zip" and method == "GET":
                deck = lib.get(parts[2])
                archive = standalone_zip(lib.path(parts[2]), parts[2], deck["title"])
                return self._send_file(archive, "application/zip", f"{parts[2]}-standalone.zip", delete=True)
        self._send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)

    # --- per-deck notes (library and examples) ------------------------------------------
    def _deck_route(self, method: str, prefix: str, deck_id: str, rest: list[str]) -> None:
        lib = self.server.libraries.get(prefix)
        if lib is None:
            raise LibraryError(f"Unknown presentation: {prefix}/{deck_id}")
        if rest == ["notes"] and method == "PUT":
            body = self._read_json()
            if not isinstance(body, dict) or not isinstance(body.get("updates"), dict):
                raise LibraryError('Expected {"updates": {index: text}}')
            return self._send_json({"ok": True, "slides": lib.set_notes(deck_id, body["updates"])})
        if rest == ["times"] and method == "PUT":
            body = self._read_json()
            if not isinstance(body, dict) or not isinstance(body.get("updates"), dict):
                raise LibraryError('Expected {"updates": {index: minutes}}')
            return self._send_json({"ok": True, **lib.set_times(deck_id, body["updates"])})
        if rest == ["settings"] and method == "PATCH":
            settings = self._read_json()
            if not isinstance(settings, dict):
                raise LibraryError("Expected a JSON object")
            summary = lib.update(deck_id, **settings)
            return self._send_json({"ok": True, "presentation": summary, **lib._timing(lib.get(deck_id))})
        if rest == ["notes", "suggest"] and method == "POST":
            body = self._read_json()
            index = body.get("index") if isinstance(body, dict) else None
            if not isinstance(index, int):
                raise LibraryError('Expected {"index": n}')
            return self._send_json({"ok": True, "index": index, "notes": lib.suggest_notes(deck_id, index)})
        if rest == ["notes.md"] and method == "GET":
            data = lib.notes_markdown(deck_id).encode("utf-8")
            return self._send_bytes(data, "text/markdown; charset=utf-8", f"{deck_id}-notes.md")
        if rest == ["with-notes.pptx"] and method == "GET":
            data = lib.pptx_with_notes(deck_id)
            ctype = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
            return self._send_bytes(data, ctype, f"{deck_id}-with-notes.pptx")
        self._send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)

    # --- tools (the CLI as buttons) ---------------------------------------------------
    def _tool(self, method: str, name: str) -> None:
        srv = self.server
        if name == "parse" and method == "POST":
            data = self._read_body(MAX_UPLOAD_BYTES)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "upload.pptx"
                path.write_bytes(data)
                try:
                    parsed = parse_pptx(path)
                except PptxParseError as exc:
                    raise LibraryError(str(exc)) from exc
            stem = Path(unquote(self.headers.get("X-Filename", "presentation.pptx"))).stem or "presentation"
            parsed.source = f"{stem}.pptx"
            body = json.dumps(parsed.to_dict(), ensure_ascii=False, indent=2).encode("utf-8")
            return self._send_bytes(body, "application/json; charset=utf-8", f"{stem}.json")
        if name == "examples" and method == "POST":
            from .examples import build_examples

            with srv.tool_lock:
                items = build_examples(srv.examples_root)
            return self._send_json({"ok": True, "presentations": items})
        if name == "demo" and method == "POST":
            from .demo import build_demo_pages

            with srv.tool_lock:
                pages = build_demo_pages(srv.root / "demo")
            return self._send_json({"ok": True, "pages": [p.relative_to(srv.root).as_posix() for p in pages]})
        if name == "brand" and method == "POST":
            from .brand import build_brand

            with srv.tool_lock:
                files = build_brand([srv.root / "deck" / "assets" / "brand", srv.root / "app" / "assets" / "brand"])
            return self._send_json({"ok": True, "files": [p.relative_to(srv.root).as_posix() for p in files]})
        if name == "check" and method == "GET":
            page = srv.root / "deck" / "index.html"
            return self._send_json({"ok": True, "page": "deck/index.html", "missing": missing_references(page)})
        if name == "demos" and method == "GET":
            items = [
                {"name": d.name, "size_mb": d.size_mb, "url": f"deck/demos/{d.name}"}
                for d in deck_demos(srv.root / "deck")
            ]
            return self._send_json({"ok": True, "demos": items})
        if name == "deck.zip" and method == "GET":
            archive = zip_folder(srv.root / "deck", "DeckForge-standalone", compress=False)
            return self._send_file(archive, "application/zip", "DeckForge-standalone.zip", delete=True)
        self._send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)

    def _send_bytes(self, data: bytes, content_type: str, filename: str) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_file(self, path: Path, content_type: str, filename: str, delete: bool = False) -> None:
        try:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(path.stat().st_size))
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            with open(path, "rb") as fh:
                shutil.copyfileobj(fh, self.wfile)
        finally:
            if delete:
                path.unlink(missing_ok=True)

    # --- request bodies ----------------------------------------------------------------
    def _read_body(self, limit: int) -> bytes:
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            raise LibraryError("Content-Length header is required") from None
        if length <= 0:
            raise LibraryError("Empty request body")
        if length > limit:
            raise LibraryError("Request body is too large")
        return self.rfile.read(length)

    def _read_json(self) -> Any:
        try:
            return json.loads(self._read_body(1024 * 1024))
        except json.JSONDecodeError as exc:
            raise LibraryError(f"Invalid JSON: {exc}") from None

    def _upload(self, lib: Library) -> None:
        query = parse_qs(urlsplit(self.path).query)
        filename = Path(unquote(self.headers.get("X-Filename", "presentation.pptx"))).name
        if not filename.lower().endswith(".pptx"):
            raise LibraryError("Only .pptx files are supported")
        data = self._read_body(MAX_UPLOAD_BYTES)
        max_raw = query.get("max_minutes", [""])[0]
        try:
            max_minutes = float(max_raw) if max_raw else None
        except ValueError:
            raise LibraryError("max_minutes must be a number") from None
        summary = lib.add(
            data,
            filename,
            theme=query.get("theme", [DEFAULT_THEME])[0],
            title=(query.get("title", [""])[0] or None),
            notes=query.get("notes", ["missing"])[0],
            max_minutes=max_minutes,
        )
        self._send_json({"ok": True, "presentation": summary}, HTTPStatus.CREATED)

    # --- static files ------------------------------------------------------------------
    def translate_path(self, path: str) -> str:
        clean = urlsplit(path).path
        if clean == "/library" or clean.startswith("/library/"):
            rel = clean[len("/library") :]
            base = SimpleHTTPRequestHandler.translate_path(self, rel or "/")
            # translate_path resolved against the repo root; re-base onto the library.
            return str(self.server.library.root / Path(base).relative_to(self.directory))
        return super().translate_path(path)

    def end_headers(self) -> None:
        if not urlsplit(self.path).path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def _send_range(self, path: Path, header: str) -> None:
        """Serve a single ``bytes=`` range (needed for seeking in audio/video)."""
        size = path.stat().st_size
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
        if not match or not any(match.groups()):
            return super().do_GET()
        first, last = match.groups()
        if first:
            start, end = int(first), min(int(last) if last else size - 1, size - 1)
        else:  # suffix range: the last N bytes
            start, end = max(0, size - int(last)), size - 1
        if start >= size or start > end:
            self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(HTTPStatus.PARTIAL_CONTENT)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with open(path, "rb") as fh:
            fh.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                chunk = fh.read(min(1 << 16, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    @staticmethod
    def _is_hidden(path: str) -> bool:
        return any(part.startswith(".") for part in unquote(path).split("/") if part)

    def _send_json(self, payload: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        if self.server.verbose:
            super().log_message(format, *args)


class DeckServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        address: tuple[str, int],
        root: Path,
        library: Library,
        examples_root: Path,
        verbose: bool = False,
    ) -> None:
        self.root = root
        self.library = library
        self.examples_root = examples_root
        self.verbose = verbose
        self.tool_lock = threading.Lock()
        self.libraries = {"library": library, "examples": Library(examples_root, url_prefix="examples")}
        super().__init__(address, partial(DeckRequestHandler, directory=str(root)))

    @property
    def url(self) -> str:
        host, port = self.server_address[:2]
        return f"http://{host}:{port}/"


def make_server(
    host: str = "127.0.0.1",
    port: int | None = None,
    root: str | os.PathLike[str] | None = None,
    library: Library | str | os.PathLike[str] | None = None,
    verbose: bool = False,
) -> DeckServer:
    """Create (but do not start) the server. ``port=None`` picks a free port."""
    root_dir = Path(root).resolve() if root else repo_root()
    if not (root_dir / "index.html").is_file():
        raise FileNotFoundError(f"Primary entry point not found: {root_dir / 'index.html'}")
    if not isinstance(library, Library):
        library = Library(Path(library) if library else library_dir())
    library.root.mkdir(parents=True, exist_ok=True)
    if not (library.root / "index.js").is_file():
        library.write_index()
    examples = root_dir / "examples" if root else examples_dir()
    return DeckServer((host, port or 0), root_dir, library, examples, verbose=verbose)


def run_app(
    host: str = "127.0.0.1",
    port: int | None = None,
    open_browser: bool = False,
    library: Library | str | os.PathLike[str] | None = None,
    verbose: bool = False,
) -> None:
    """Serve the homepage until interrupted (Ctrl+C)."""
    server = make_server(host=host, port=port, library=library, verbose=verbose)
    print(f"DeckForge running at {server.url}  (Ctrl+C to stop)", file=sys.stderr)
    print(f"Library: {server.library.root}", file=sys.stderr)
    if open_browser:
        webbrowser.open(server.url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
