"""Serve the web interface and its SQLite-backed JSON API."""

from __future__ import annotations

from dataclasses import asdict
from functools import partial
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import parse_qs, unquote, urlsplit

from database import LostFoundDatabase


WEB_ROOT = Path(__file__).resolve().parent / "web"


class LostFoundRequestHandler(BaseHTTPRequestHandler):
    def __init__(
        self,
        *args: object,
        database: LostFoundDatabase,
        web_root: Path,
        **kwargs: object,
    ):
        self.database = database
        self.web_root = web_root
        super().__init__(*args, **kwargs)

    def _send_json(self, payload: object, status: int = 200) -> None:
        content = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def _read_json(self) -> dict[str, object]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValueError("Invalid request body length.") from error
        if length <= 0 or length > 1_000_000:
            raise ValueError("Request body must be between 1 byte and 1 MB.")
        try:
            payload = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ValueError("Request body must contain valid JSON.") from error
        if not isinstance(payload, dict):
            raise ValueError("Request body must be a JSON object.")
        return payload

    def _item_id(self, path: str) -> int | None:
        match = re.fullmatch(r"/api/items/(\d+)", path)
        return int(match.group(1)) if match else None

    def do_GET(self) -> None:
        request = urlsplit(self.path)
        if request.path == "/api/items":
            search_term = parse_qs(request.query).get("search", [""])[0]
            self._send_json([asdict(item) for item in self.database.list_items(search_term)])
            return
        if request.path == "/api/matches":
            self._send_json([asdict(match) for match in self.database.find_matches()])
            return
        if request.path == "/api/stats":
            self._send_json({"reunited": self.database.count_reunions()})
            return
        self._serve_static(request.path)

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        if path not in ("/api/items", "/api/matches"):
            self._send_json({"error": "Route not found."}, 404)
            return
        try:
            payload = self._read_json()
            if path == "/api/matches":
                lost_item_id = payload.get("lost_item_id")
                found_item_id = payload.get("found_item_id")
                if type(lost_item_id) is not int or type(found_item_id) is not int:
                    raise ValueError("Lost and found item IDs must be integers.")
                self.database.mark_matched(lost_item_id, found_item_id)
                self._send_json({"matched": True}, 201)
                return
            item = self.database.create_item(
                item_type=str(payload.get("item_type", "")),
                item_name=str(payload.get("item_name", "")),
                category=str(payload.get("category", "")),
                description=str(payload.get("description", "")),
                location=str(payload.get("location", "")),
                item_date=str(payload.get("item_date", "")),
                contact=str(payload.get("contact", "")),
            )
        except ValueError as error:
            self._send_json({"error": str(error)}, 400)
        except sqlite3.DatabaseError as error:
            self._send_json({"error": f"Database error: {error}"}, 500)
        else:
            self._send_json(asdict(item), 201)

    def do_PATCH(self) -> None:
        path = urlsplit(self.path).path
        item_id = self._item_id(path)
        if item_id is None:
            self._send_json({"error": "Route not found."}, 404)
            return
        try:
            payload = self._read_json()
            status = payload.get("status")
            if not isinstance(status, str):
                raise ValueError("Status must be a string.")
            self.database.update_status(item_id, status)
        except ValueError as error:
            self._send_json({"error": str(error)}, 400)
        except sqlite3.DatabaseError as error:
            self._send_json({"error": f"Database error: {error}"}, 500)
        else:
            self._send_json(asdict(self.database.get_item(item_id)))

    def do_DELETE(self) -> None:
        item_id = self._item_id(urlsplit(self.path).path)
        if item_id is None:
            self._send_json({"error": "Route not found."}, 404)
            return
        try:
            self.database.delete_item(item_id)
        except ValueError as error:
            self._send_json({"error": str(error)}, 404)
        except sqlite3.DatabaseError as error:
            self._send_json({"error": f"Database error: {error}"}, 500)
        else:
            self._send_json({"deleted": True})

    def _serve_static(self, request_path: str) -> None:
        relative_path = unquote(request_path).lstrip("/") or "index.html"
        target = (self.web_root / relative_path).resolve()
        if not target.is_relative_to(self.web_root.resolve()) or not target.is_file():
            self.send_error(404, "File not found.")
            return
        content = target.read_bytes()
        content_type = {
            ".css": "text/css; charset=utf-8",
            ".html": "text/html; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
        }.get(target.suffix, "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format_string: str, *args: object) -> None:
        print(f"{self.address_string()} - {format_string % args}")


def create_server(host: str = "127.0.0.1", port: int = 8000) -> HTTPServer:
    database_path = Path(__file__).resolve().parent / "database" / "lost_found.db"
    database = LostFoundDatabase(database_path)
    handler = partial(
        LostFoundRequestHandler,
        database=database,
        web_root=WEB_ROOT,
    )
    server = HTTPServer((host, port), handler)
    server.database = database
    return server


def main() -> None:
    server = create_server()
    print(f"Campus Lost & Found is running at http://{server.server_address[0]}:{server.server_port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping the server.")
    finally:
        server.server_close()
        server.database.close()


if __name__ == "__main__":
    main()
