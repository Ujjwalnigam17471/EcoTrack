import sys
from pathlib import Path

EXPECTED_TABLES = {
    "Areas",
    "Pickup_Locations",
    "Routes",
    "Route_Pickups",
    "Workers",
    "Schedules",
    "Schedule_Pickups",
    "Collection_Records",
    "Waste_Categories",
    "Waste_Weights",
    "Missed_Pickups",
    "Escalations",
    "Recycling_Partners",
    "Recycling_Records",
    "Users",
}


def verify_database():
    project_root = Path(__file__).resolve().parents[1]
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    from config import DATABASE_PATH
    from database.db import get_connection

    connection = get_connection()
    try:
        tables = {
            row["name"]
            for row in connection.execute(
                """
                SELECT name FROM sqlite_master
                WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
                """
            )
        }
        missing = EXPECTED_TABLES - tables
        categories = connection.execute(
            "SELECT COUNT(*) FROM Waste_Categories"
        ).fetchone()[0] if "Waste_Categories" in tables else 0
        foreign_key_errors = connection.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()
        print(f"Database: {DATABASE_PATH}")
        print(f"Tables found: {len(tables)}")
        for table in sorted(tables):
            print(f"- {table}")
        print(f"Waste categories: {categories}")
        print(f"Missing required tables: {sorted(missing)}")
        print(f"Foreign key errors: {len(foreign_key_errors)}")
        for error in foreign_key_errors:
            print(tuple(error))
        return not missing and not foreign_key_errors
    finally:
        connection.close()


def main():
    if not verify_database():
        raise SystemExit(1)
    print("Database integrity verified.")


if __name__ == "__main__":
    main()
