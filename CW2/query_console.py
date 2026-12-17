import argparse
import csv
from contextlib import closing
import re
import sqlite3
import sys
import time
from pathlib import Path


MAX_QUERY_LENGTH = 4000
MAX_QUERY_ROWS = 100
QUERY_TIMEOUT_SECONDS = 2
DATABASE_PATH = Path(__file__).with_name("university_data.db")


def run_read_only_query(query, database_file=DATABASE_PATH):
    if len(query) > MAX_QUERY_LENGTH:
        raise ValueError(f"Queries must be {MAX_QUERY_LENGTH} characters or fewer.")
    if not re.match(r"(?:SELECT|WITH)\b", query.lstrip(), re.IGNORECASE):
        raise ValueError("Only SELECT queries (including WITH queries) are allowed.")

    database_uri = f"{Path(database_file).resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(database_uri, uri=True, timeout=5)) as connection:
        deadline = time.monotonic() + QUERY_TIMEOUT_SECONDS
        connection.set_progress_handler(
            lambda: int(time.monotonic() >= deadline),
            1000,
        )
        cursor = connection.execute(query)
        if cursor.description is None:
            raise ValueError("The query did not return any columns.")

        columns = [column[0] for column in cursor.description]
        fetched_rows = cursor.fetchmany(MAX_QUERY_ROWS + 1)
        return columns, fetched_rows[:MAX_QUERY_ROWS], len(fetched_rows) > MAX_QUERY_ROWS


def run_and_print_query(query, database_file):
    try:
        columns, rows, truncated = run_read_only_query(query, database_file)
    except (ValueError, sqlite3.Error) as exc:
        print(f"Could not run query: {exc}", file=sys.stderr)
        return False

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(
        [value if value is not None else "NULL" for value in row]
        for row in rows
    )
    if truncated:
        print(
            f"Showing the first {MAX_QUERY_ROWS} rows; additional results were omitted.",
            file=sys.stderr,
        )
    return True


def main(argv=None, database_file=DATABASE_PATH):
    parser = argparse.ArgumentParser(
        description="Run read-only SELECT or WITH queries against the university database."
    )
    parser.add_argument(
        "query",
        nargs="?",
        help="SQL query to run; omit it to enter interactive mode.",
    )
    args = parser.parse_args(argv)

    if args.query is not None:
        return 0 if run_and_print_query(args.query, database_file) else 1

    print("Read-only query console. Enter 'quit' to exit.")
    while True:
        try:
            query = input("sql> ").strip()
        except EOFError:
            break
        if query.lower() in {"quit", "exit"}:
            break
        if query:
            run_and_print_query(query, database_file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
