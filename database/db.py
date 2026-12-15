
import sqlite3
from pathlib import Path

# Database folder location
DATABASE_DIR = Path(__file__).resolve().parent

# SQLite database file
DATABASE_PATH = DATABASE_DIR / "ecotrack.db"

# SQL schema file
SCHEMA_PATH = DATABASE_DIR / "schema.sql"


def get_connection():
    """Create and return a database connection."""

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    # Enable foreign key relationships
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def initialize_database():
    """Create all database tables using schema.sql."""

    if not SCHEMA_PATH.exists():
        raise FileNotFoundError("Database schema file not found!")

    with get_connection() as connection:
        schema = SCHEMA_PATH.read_text(encoding="utf-8")
        connection.executescript(schema)

    print("EcoTrack database initialized successfully!")
    print(f"Database location: {DATABASE_PATH}")


if __name__ == "__main__":
    initialize_database()
