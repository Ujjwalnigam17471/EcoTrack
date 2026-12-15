from database.db import get_connection


def get_waste_categories():
    connection = get_connection()
    try:
        return connection.execute(
            """
            SELECT category_id, category_name, recyclable_status
            FROM Waste_Categories
            ORDER BY category_name
            """
        ).fetchall()
    finally:
        connection.close()


def add_waste_category(category_name, recyclable_status):
    name = category_name.strip() if isinstance(category_name, str) else ""
    if not name:
        raise ValueError("Waste category name is required.")
    if recyclable_status not in (0, 1, False, True):
        raise ValueError("Recyclable status must be enabled or disabled.")
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO Waste_Categories (category_name, recyclable_status)
            VALUES (?, ?)
            """,
            (name, int(recyclable_status)),
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def update_waste_category(category_id, category_name, recyclable_status):
    name = category_name.strip() if isinstance(category_name, str) else ""
    if not name:
        raise ValueError("Waste category name is required.")
    if recyclable_status not in (0, 1, False, True):
        raise ValueError("Recyclable status must be enabled or disabled.")
    connection = get_connection()
    try:
        category = connection.execute(
            """
            SELECT recyclable_status FROM Waste_Categories
            WHERE category_id = ?
            """,
            (category_id,),
        ).fetchone()
        if not category:
            raise ValueError("Waste category does not exist.")
        if category["recyclable_status"] and not recyclable_status:
            dispatched = connection.execute(
                "SELECT 1 FROM Recycling_Records WHERE category_id = ? LIMIT 1",
                (category_id,),
            ).fetchone()
            if dispatched:
                raise ValueError(
                    "A category with recycling transaction history cannot be marked non-recyclable."
                )
        cursor = connection.execute(
            """
            UPDATE Waste_Categories
            SET category_name = ?, recyclable_status = ?
            WHERE category_id = ?
            """,
            (name, int(recyclable_status), category_id),
        )
        if cursor.rowcount == 0:
            raise ValueError("Waste category does not exist.")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_collection_weights(collection_id):
    connection = get_connection()
    try:
        return connection.execute(
            """
            SELECT wc.category_id, wc.category_name, wc.recyclable_status,
                   ww.weight_kg
            FROM Waste_Weights ww
            JOIN Waste_Categories wc ON wc.category_id = ww.category_id
            WHERE ww.collection_id = ?
            ORDER BY wc.category_name
            """,
            (collection_id,),
        ).fetchall()
    finally:
        connection.close()