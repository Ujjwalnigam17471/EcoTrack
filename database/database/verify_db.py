
import sqlite3
from pathlib import Path

DATABASE_PATH = Path(__file__).resolve().parent / "ecotrack.db"

connection = sqlite3.connect(DATABASE_PATH)

print("\n========== ECOTRACK DATABASE VERIFICATION ==========\n")

# 1. Verify all database tables
tables = connection.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    AND name NOT LIKE 'sqlite_%'
    ORDER BY name
""").fetchall()

print("1. DATABASE TABLES")
for index, table in enumerate(tables, start=1):
    print(f"{index}. {table[0]}")

print(f"\nTotal tables found: {len(tables)}")

# 2. Verify waste categories
categories = connection.execute("""
    SELECT category_id, category_name, recyclable_status
    FROM Waste_Categories
    ORDER BY category_id
""").fetchall()

print("\n2. WASTE CATEGORIES")
for category in categories:
    recyclable = "Yes" if category[2] else "No"
    print(f"{category[0]}. {category[1]} | Recyclable: {recyclable}")

print(f"\nTotal waste categories: {len(categories)}")

# 3. Verify foreign key relationships
foreign_key_errors = []

for table in tables:
    errors = connection.execute(
        f'PRAGMA foreign_key_check("{table[0]}")'
    ).fetchall()
    foreign_key_errors.extend(errors)

print("\n3. FOREIGN KEY VERIFICATION")
if foreign_key_errors:
    print("Foreign key errors found:", foreign_key_errors)
else:
    print("All foreign key relationships are valid.")

# 4. Final verification
print("\n4. FINAL RESULT")

if len(tables) == 15 and len(categories) == 6 and not foreign_key_errors:
    print("ECOTRACK DATABASE VERIFIED SUCCESSFULLY!")
else:
    print("Database verification needs attention.")

connection.close()
