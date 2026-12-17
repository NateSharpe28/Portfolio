import csv
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import app as flask_app
from query_console import MAX_QUERY_ROWS, main, run_read_only_query


class QueryConsoleTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "test.db"
        with sqlite3.connect(self.database_path) as connection:
            connection.execute("CREATE TABLE sample (value INTEGER)")
            connection.executemany(
                "INSERT INTO sample (value) VALUES (?)",
                [(value,) for value in range(MAX_QUERY_ROWS + 1)],
            )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_console_is_not_registered_or_linked_in_website(self):
        client = flask_app.test_client()

        self.assertEqual(client.get("/query-console").status_code, 404)
        self.assertNotIn(b"Query console", client.get("/").data)

    def test_select_query_returns_columns_and_limited_rows(self):
        columns, rows, truncated = run_read_only_query(
            "SELECT value FROM sample ORDER BY value",
            self.database_path,
        )

        self.assertEqual(columns, ["value"])
        self.assertEqual(len(rows), MAX_QUERY_ROWS)
        self.assertTrue(truncated)

    def test_query_cannot_modify_database(self):
        with self.assertRaises(sqlite3.Error):
            run_read_only_query(
                "WITH candidate AS (SELECT 1) DELETE FROM sample",
                self.database_path,
            )

        with sqlite3.connect(self.database_path) as connection:
            count = connection.execute("SELECT COUNT(*) FROM sample").fetchone()[0]
        self.assertEqual(count, MAX_QUERY_ROWS + 1)

    def test_non_select_query_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Only SELECT"):
            run_read_only_query("DELETE FROM sample", self.database_path)

    def test_standalone_command_outputs_csv(self):
        output = io.StringIO()
        with patch("sys.stdout", output):
            result = main(
                ["SELECT value FROM sample LIMIT 1"],
                self.database_path,
            )

        self.assertEqual(result, 0)
        self.assertEqual(list(csv.reader(io.StringIO(output.getvalue()))), [["value"], ["0"]])


if __name__ == "__main__":
    unittest.main()
