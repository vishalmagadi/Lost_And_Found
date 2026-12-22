from functools import partial
from http.server import HTTPServer
import json
import threading
import unittest
from datetime import date, timedelta
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from database import LostFoundDatabase
from server import LostFoundRequestHandler, WEB_ROOT


class LostFoundServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.database = LostFoundDatabase(":memory:")
        handler = partial(
            LostFoundRequestHandler,
            database=self.database,
            web_root=WEB_ROOT,
        )
        self.server = HTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.database.close()

    def request(self, path: str, method: str = "GET", body: dict | None = None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = Request(
            f"{self.base_url}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def test_static_page_and_item_api_workflow(self) -> None:
        with urlopen(self.base_url) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"Findly", response.read())

        status, lost = self.request("/api/items", "POST", {
            "item_type": "Lost",
            "item_name": "Blue Bottle",
            "category": "Water bottles",
            "description": "Blue bottle with silver cap",
            "location": "Library",
            "item_date": "2026-12-20",
        })
        self.assertEqual(status, 201)

        status, found = self.request("/api/items", "POST", {
            "item_type": "Found",
            "item_name": "Blue Bottle",
            "category": "Water bottles",
            "description": "Blue bottle",
            "location": "Library",
            "item_date": "2026-12-21",
        })
        self.assertEqual(status, 201)

        status, matches = self.request("/api/matches")
        self.assertEqual(status, 200)
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["lost_item"]["id"], lost["id"])
        self.assertEqual(matches[0]["found_item"]["id"], found["id"])

        status, _ = self.request("/api/matches", "POST", {
            "lost_item_id": lost["id"],
            "found_item_id": found["id"],
        })
        self.assertEqual(status, 201)

        status, updated = self.request(f"/api/items/{lost['id']}", "PATCH", {"status": "Recovered"})
        self.assertEqual(status, 200)
        self.assertEqual(updated["status"], "Recovered")

        status, items = self.request("/api/items")
        self.assertEqual(status, 200)
        paired_item = next(item for item in items if item["id"] == found["id"])
        self.assertEqual(paired_item["status"], "Recovered")
        status, stats = self.request("/api/stats")
        self.assertEqual(status, 200)
        self.assertEqual(stats["reunited"], 1)

        self.request(f"/api/items/{found['id']}", "PATCH", {"status": "Recovered"})
        status, stats = self.request("/api/stats")
        self.assertEqual(stats["reunited"], 1)

        status, _ = self.request(f"/api/items/{found['id']}", "DELETE")
        self.assertEqual(status, 200)

    def test_validation_errors_are_returned_as_client_errors(self) -> None:
        status, payload = self.request("/api/items", "POST", {"item_type": "Lost"})
        self.assertEqual(status, 400)
        self.assertIn("item name", payload["error"])

        status, payload = self.request("/api/items", "POST", {
            "item_type": "Lost",
            "item_name": "Future item",
            "category": "Other",
            "description": "Not possible",
            "location": "Campus",
            "item_date": (date.today() + timedelta(days=1)).isoformat(),
        })
        self.assertEqual(status, 400)
        self.assertIn("future", payload["error"])


if __name__ == "__main__":
    unittest.main()
