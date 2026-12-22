import unittest
from datetime import date, timedelta
from tempfile import TemporaryDirectory

from database import LostFoundDatabase, normalize_date


class LostFoundDatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.database = LostFoundDatabase(":memory:")

    def tearDown(self) -> None:
        self.database.close()

    def add_item(self, item_type: str, **overrides: str):
        values = {
            "item_type": item_type,
            "item_name": "Blue Water Bottle",
            "category": "Bottle",
            "description": "Blue bottle with a silver cap",
            "location": "College Library",
            "item_date": "20-12-2026",
            "contact": "student@example.edu",
        }
        values.update(overrides)
        return self.database.create_item(**values)

    def test_create_and_search_items(self) -> None:
        item = self.add_item("Lost")
        self.assertEqual(item.item_date, "2026-12-20")
        self.assertEqual([result.id for result in self.database.list_items("library")], [item.id])
        self.assertEqual(self.database.list_items("not present"), [])

    def test_finds_similar_lost_and_found_items(self) -> None:
        lost = self.add_item("Lost")
        found = self.add_item(
            "Found",
            item_name="Water Bottle Blue",
            description="Blue water bottle",
            contact="",
        )
        matches = self.database.find_matches()
        self.assertEqual(len(matches), 1)
        self.assertEqual((matches[0].lost_item.id, matches[0].found_item.id), (lost.id, found.id))
        self.assertGreaterEqual(matches[0].score, 0.4)

    def test_recovered_items_are_excluded_from_matches(self) -> None:
        lost = self.add_item("Lost")
        self.add_item("Found")
        self.database.update_status(lost.id, "Recovered")
        self.assertEqual(self.database.find_matches(), [])

    def test_matching_and_reunion_count_once_per_pair(self) -> None:
        lost = self.add_item("Lost")
        found = self.add_item("Found")
        self.database.mark_matched(lost.id, found.id)
        self.assertEqual(self.database.count_reunions(), 0)

        self.database.update_status(lost.id, "Recovered")
        self.assertEqual(self.database.get_item(found.id).status, "Recovered")
        self.assertEqual(self.database.count_reunions(), 1)

        self.database.update_status(found.id, "Recovered")
        self.assertEqual(self.database.count_reunions(), 1)

        standalone = self.add_item("Found", item_name="Unpaired keys")
        self.database.update_status(standalone.id, "Recovered")
        self.assertEqual(self.database.count_reunions(), 2)

    def test_startup_migrates_legacy_recovered_pairs(self) -> None:
        with TemporaryDirectory() as directory:
            database_path = f"{directory}/legacy.db"
            legacy_database = LostFoundDatabase(database_path)
            common = {
                "category": "Water bottles",
                "location": "Library",
                "item_date": date.today().isoformat(),
            }
            lost = legacy_database.create_item(
                item_type="Lost",
                item_name="Blue Water Bottle",
                description="Blue bottle with silver cap",
                **common,
            )
            found = legacy_database.create_item(
                item_type="Found",
                item_name="Water Bottle",
                description="Blue water bottle",
                **common,
            )
            legacy_database.update_status(lost.id, "Recovered")
            legacy_database.update_status(found.id, "Recovered")
            legacy_database.close()

            migrated_database = LostFoundDatabase(database_path)
            try:
                self.assertEqual(migrated_database.count_reunions(), 1)
            finally:
                migrated_database.close()

    def test_already_matched_items_are_excluded_from_suggestions(self) -> None:
        lost = self.add_item("Lost")
        self.add_item("Found")
        self.database.update_status(lost.id, "Matched")
        self.assertEqual(self.database.find_matches(), [])

    def test_status_update_and_delete(self) -> None:
        item = self.add_item("Found")
        self.database.update_status(item.id, "Matched")
        self.assertEqual(self.database.get_item(item.id).status, "Matched")
        self.database.delete_item(item.id)
        self.assertIsNone(self.database.get_item(item.id))

    def test_invalid_inputs_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "valid date"):
            normalize_date("not a date")
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        with self.assertRaisesRegex(ValueError, "future"):
            normalize_date(tomorrow)
        with self.assertRaisesRegex(ValueError, "item name"):
            self.add_item("Lost", item_name=" ")
        with self.assertRaisesRegex(ValueError, "Status"):
            self.database.update_status(1, "Unknown")


if __name__ == "__main__":
    unittest.main()
