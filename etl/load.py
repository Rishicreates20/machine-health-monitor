"""Load: write the transformed data to PostgreSQL."""

import os
from pathlib import Path

from sqlalchemy import create_engine, text

SCHEMA_FILE = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"


def get_db():
    """Connect using the DATABASE_URL environment variable."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("Set DATABASE_URL first. The README shows how.")
    return create_engine(url)


def create_tables(connection):
    """Create any table or view that does not exist yet."""
    connection.execute(text(SCHEMA_FILE.read_text(encoding="utf-8")))


def load(readings, true_rul, db):
    """Replace the FD001 rows in PostgreSQL. Safe to run again and again.

    Deleting the old rows before inserting is what makes the load idempotent.
    db.begin() puts every step in one transaction: if anything fails, all of it
    is undone and the previous data is still there.
    """
    with db.begin() as connection:
        create_tables(connection)
        connection.execute(text("DELETE FROM engine_readings"))
        connection.execute(text("DELETE FROM test_rul"))
        readings.to_sql(
            "engine_readings",
            connection,
            if_exists="append",
            index=False,
            chunksize=5000,
        )
        true_rul.to_sql("test_rul", connection, if_exists="append", index=False)
