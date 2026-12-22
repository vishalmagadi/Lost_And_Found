"""SQLite persistence for the campus lost-and-found application."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
import sqlite3
import threading

ITEM_TYPES = ("Lost", "Found")
ITEM_STATUSES = ("Pending", "Matched", "Recovered")


@dataclass(frozen=True)
class Item:
    id: int
    item_type: str
    item_name: str
    category: str
    description: str
    location: str
    item_date: str
    contact: str
    status: str
    created_at: str


@dataclass(frozen=True)
class ItemMatch:
    lost_item: Item
    found_item: Item
    score: float


def normalize_date(value: str) -> str:
    """Accept ISO or day-month-year dates and return ISO format."""
    for date_format in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            parsed_date = datetime.strptime(value.strip(), date_format).date()
        except ValueError:
            continue
        if parsed_date > date.today():
            raise ValueError("Date cannot be in the future.")
        return parsed_date.isoformat()
    raise ValueError("Enter a valid date as DD-MM-YYYY or YYYY-MM-DD.")


class LostFoundDatabase:
    """Owns the SQLite connection and all item persistence operations."""

    def __init__(self, database_path: str | Path = "database/lost_found.db"):
        if str(database_path) != ":memory:":
            database_path = Path(database_path)
            database_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(database_path), check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self._lock = threading.RLock()
        self._create_schema()
        self._link_legacy_reunions()

    def _create_schema(self) -> None:
        with self._lock, self.connection:
            self.connection.execute(
                """
                CREATE TABLE IF NOT EXISTS items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_type TEXT NOT NULL CHECK (item_type IN ('Lost', 'Found')),
                    item_name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT NOT NULL,
                    location TEXT NOT NULL,
                    item_date TEXT NOT NULL,
                    contact TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'Pending'
                        CHECK (status IN ('Pending', 'Matched', 'Recovered')),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self.connection.execute(
                """
                CREATE TABLE IF NOT EXISTS matched_pairs (
                    lost_item_id INTEGER PRIMARY KEY REFERENCES items(id) ON DELETE CASCADE,
                    found_item_id INTEGER NOT NULL UNIQUE REFERENCES items(id) ON DELETE CASCADE,
                    CHECK (lost_item_id != found_item_id)
                )
                """
            )

    def _link_legacy_reunions(self) -> None:
        from matching import match_score

        with self._lock:
            rows = self.connection.execute(
                """
                SELECT * FROM items
                WHERE status = 'Recovered'
                  AND NOT EXISTS (
                      SELECT 1 FROM matched_pairs AS pair
                      WHERE pair.lost_item_id = items.id OR pair.found_item_id = items.id
                  )
                """
            ).fetchall()
        recovered = [self._item_from_row(row) for row in rows]
        lost_items = [item for item in recovered if item.item_type == "Lost"]
        found_items = [item for item in recovered if item.item_type == "Found"]
        candidates = []
        for lost in lost_items:
            for found in found_items:
                score = match_score(lost, found)
                if score >= 0.65:
                    candidates.append((score, lost, found))
        candidates.sort(key=lambda candidate: (-candidate[0], candidate[1].id, candidate[2].id))
        paired_ids: set[int] = set()
        with self._lock, self.connection:
            for _score, lost, found in candidates:
                if lost.id in paired_ids or found.id in paired_ids:
                    continue
                self.connection.execute(
                    "INSERT OR IGNORE INTO matched_pairs (lost_item_id, found_item_id) VALUES (?, ?)",
                    (lost.id, found.id),
                )
                paired_ids.update((lost.id, found.id))

    @staticmethod
    def _item_from_row(row: sqlite3.Row) -> Item:
        return Item(**dict(row))

    def create_item(
        self,
        *,
        item_type: str,
        item_name: str,
        category: str,
        description: str,
        location: str,
        item_date: str,
        contact: str = "",
    ) -> Item:
        if item_type not in ITEM_TYPES:
            raise ValueError("Item type must be Lost or Found.")
        required = {
            "item name": item_name,
            "category": category,
            "description": description,
            "location": location,
        }
        missing = [label for label, value in required.items() if not value.strip()]
        if missing:
            raise ValueError(f"Please enter {', '.join(missing)}.")
        parsed_date = normalize_date(item_date)
        with self._lock, self.connection:
            cursor = self.connection.execute(
                """
                INSERT INTO items
                    (item_type, item_name, category, description, location, item_date, contact)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item_type,
                    item_name.strip(),
                    category.strip(),
                    description.strip(),
                    location.strip(),
                    parsed_date,
                    contact.strip(),
                ),
            )
        item = self.get_item(cursor.lastrowid)
        if item is None:
            raise sqlite3.DatabaseError("The new item could not be retrieved.")
        return item

    def get_item(self, item_id: int) -> Item | None:
        with self._lock:
            row = self.connection.execute(
                "SELECT * FROM items WHERE id = ?", (item_id,)
            ).fetchone()
        return self._item_from_row(row) if row else None

    def list_items(self, search_term: str = "") -> list[Item]:
        query = search_term.strip()
        with self._lock:
            if not query:
                rows = self.connection.execute(
                    "SELECT * FROM items ORDER BY created_at DESC, id DESC"
                ).fetchall()
            else:
                escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                pattern = f"%{escaped}%"
                rows = self.connection.execute(
                    """
                    SELECT * FROM items
                    WHERE item_name LIKE ? ESCAPE '\\'
                       OR category LIKE ? ESCAPE '\\'
                       OR description LIKE ? ESCAPE '\\'
                       OR location LIKE ? ESCAPE '\\'
                       OR item_date LIKE ? ESCAPE '\\'
                       OR item_type LIKE ? ESCAPE '\\'
                       OR status LIKE ? ESCAPE '\\'
                    ORDER BY created_at DESC, id DESC
                    """,
                    (pattern,) * 7,
                ).fetchall()
        return [self._item_from_row(row) for row in rows]

    def update_status(self, item_id: int, status: str) -> None:
        if status not in ITEM_STATUSES:
            raise ValueError(f"Status must be one of: {', '.join(ITEM_STATUSES)}.")
        with self._lock, self.connection:
            pair = self.connection.execute(
                """
                SELECT lost_item_id, found_item_id FROM matched_pairs
                WHERE lost_item_id = ? OR found_item_id = ?
                """,
                (item_id, item_id),
            ).fetchone()
            if pair:
                item_ids = (pair["lost_item_id"], pair["found_item_id"])
                if status == "Pending":
                    self.connection.execute(
                        "DELETE FROM matched_pairs WHERE lost_item_id = ?",
                        (pair["lost_item_id"],),
                    )
                self.connection.execute(
                    "UPDATE items SET status = ? WHERE id IN (?, ?)",
                    (status, *item_ids),
                )
                return
            cursor = self.connection.execute(
                "UPDATE items SET status = ? WHERE id = ?", (status, item_id)
            )
            if cursor.rowcount == 0:
                raise ValueError(f"No item exists with ID {item_id}.")

    def mark_matched(self, lost_item_id: int, found_item_id: int) -> None:
        if lost_item_id == found_item_id:
            raise ValueError("A lost item cannot be matched with itself.")
        with self._lock, self.connection:
            rows = self.connection.execute(
                "SELECT id, item_type, status FROM items WHERE id IN (?, ?)",
                (lost_item_id, found_item_id),
            ).fetchall()
            items = {row["id"]: row for row in rows}
            if lost_item_id not in items or found_item_id not in items:
                raise ValueError("Both item reports must exist before they can be matched.")
            lost_item = items[lost_item_id]
            found_item = items[found_item_id]
            if lost_item["item_type"] != "Lost" or found_item["item_type"] != "Found":
                raise ValueError("Select one lost item and one found item.")
            existing_pair = self.connection.execute(
                """
                SELECT 1 FROM matched_pairs
                WHERE lost_item_id = ? AND found_item_id = ?
                """,
                (lost_item_id, found_item_id),
            ).fetchone()
            if existing_pair:
                return
            if lost_item["status"] != "Pending" or found_item["status"] != "Pending":
                raise ValueError("Only pending reports can be matched.")
            occupied_pair = self.connection.execute(
                """
                SELECT 1 FROM matched_pairs
                WHERE lost_item_id IN (?, ?) OR found_item_id IN (?, ?)
                """,
                (lost_item_id, found_item_id, lost_item_id, found_item_id),
            ).fetchone()
            if occupied_pair:
                raise ValueError("One of these reports is already part of a match.")
            self.connection.execute(
                "INSERT INTO matched_pairs (lost_item_id, found_item_id) VALUES (?, ?)",
                (lost_item_id, found_item_id),
            )
            self.connection.execute(
                "UPDATE items SET status = 'Matched' WHERE id IN (?, ?)",
                (lost_item_id, found_item_id),
            )

    def count_reunions(self) -> int:
        with self._lock:
            row = self.connection.execute(
                """
                SELECT
                    (
                        SELECT COUNT(*)
                        FROM matched_pairs AS pair
                        JOIN items AS lost ON lost.id = pair.lost_item_id
                        JOIN items AS found ON found.id = pair.found_item_id
                        WHERE lost.status = 'Recovered' AND found.status = 'Recovered'
                    ) +
                    (
                        SELECT COUNT(*)
                        FROM items AS item
                        WHERE item.status = 'Recovered'
                          AND NOT EXISTS (
                              SELECT 1 FROM matched_pairs AS pair
                              WHERE pair.lost_item_id = item.id OR pair.found_item_id = item.id
                          )
                    ) AS reunions
                """
            ).fetchone()
        return row["reunions"]

    def delete_item(self, item_id: int) -> None:
        with self._lock, self.connection:
            cursor = self.connection.execute("DELETE FROM items WHERE id = ?", (item_id,))
        if cursor.rowcount == 0:
            raise ValueError(f"No item exists with ID {item_id}.")

    def find_matches(self, minimum_score: float = 0.4) -> list[ItemMatch]:
        from matching import match_score

        items = self.list_items()
        lost_items = [item for item in items if item.item_type == "Lost" and item.status == "Pending"]
        found_items = [item for item in items if item.item_type == "Found" and item.status == "Pending"]
        matches: list[ItemMatch] = []
        for lost_item in lost_items:
            for found_item in found_items:
                score = match_score(lost_item, found_item)
                if score >= minimum_score:
                    matches.append(ItemMatch(lost_item, found_item, score))
        return sorted(matches, key=lambda match: (-match.score, match.lost_item.id, match.found_item.id))

    def close(self) -> None:
        with self._lock:
            self.connection.close()
