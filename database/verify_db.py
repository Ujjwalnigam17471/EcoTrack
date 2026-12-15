
import sqlite3
from pathlib import Path

DATABASE_PATH = Path(__file__).resolve().parent / "ecotrack.db"

connection = sqlite3.connect(DATABASE_PATH)

print("\n===== ECOTRACK DATABASE VERIFICATION =====")

tables = connection.execute("""
    SELECT name FROM sqlite_master
    WHERE type = 'table'
    AND name NOT LIKE 'sqlite_%'
    ORDER BY name
""").fetchall()

print("\nDATABASE TABLES:")
for i, table in enumerate(tables, 1):
    print(f"{i}. {table[0]}")

print("\nTotal tables:", len(tables))

categories = connection.execute("""
    SELECT category_name, recyclable_status
    FROM Waste_Categories
""").fetchall()

print("\nWASTE CATEGORIES:")
for category in categories:
    print(category)

print("\nTotal categories:", len(categories))

errors = []
for (table_name,) in tables:
    errors.extend(
        connection.execute(
            f'PRAGMA foreign_key_check("{table_name}")'
        ).fetchall()
    )

print("\nForeign key check:")
print("All relationships valid!" if not errors else errors)

if len(tables) == 15 and len(categories) == 6 and not errors:
    print("\nECOTRACK DATABASE VERIFIED SUCCESSFULLY!")
else:
    print("\nPLEASE CHECK DATABASE STRUCTURE.")

connection.close()
