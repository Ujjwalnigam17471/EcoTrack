
import sqlite3
from contextlib import contextmanager

from config import DATABASE_PATH

SCHEMA_PATH = DATABASE_PATH.parent / "schema.sql"


def get_connection(db_path=None):
    """Create a connection to the single configured application database."""
    connection = sqlite3.connect(db_path or DATABASE_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def transaction(db_path=None):
    """Yield a connection and commit or roll back the complete operation."""
    connection = get_connection(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(db_path=None):
    """Create missing tables without replacing existing database records."""
    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(f"Database schema file not found: {SCHEMA_PATH}")
    connection = get_connection(db_path)
    try:
        schema = SCHEMA_PATH.read_text(encoding="utf-8")
        connection.executescript(schema)
    finally:
        connection.close()


if __name__ == "__main__":
    initialize_database()
