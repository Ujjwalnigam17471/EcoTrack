
from database.db import get_connection


# Get scheduled pickups that can be recorded
def get_pending_pickups():
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                sp.schedule_pickup_id,
                sp.schedule_id,
                sp.pickup_id,
                sp.status AS pickup_status,
                p.pickup_name,
                p.address,
                r.route_name,
                w.worker_name,
                s.collection_date,
                s.collection_time
            FROM Schedule_Pickups sp
            JOIN Schedules s
                ON sp.schedule_id = s.schedule_id
            JOIN Pickup_Locations p
                ON sp.pickup_id = p.pickup_id
            JOIN Routes r
                ON s.route_id = r.route_id
            JOIN Workers w
                ON s.worker_id = w.worker_id
            WHERE sp.status IN ('Scheduled', 'Rescheduled')
            ORDER BY s.collection_date, s.collection_time
            """
        ).fetchall()

    finally:
        connection.close()


# Get all available waste categories
def get_waste_categories():
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT category_id, category_name, recyclable_status
            FROM Waste_Categories
            ORDER BY category_id
            """
        ).fetchall()

    finally:
        connection.close()


# Record a waste collection
def add_collection_record(
    schedule_pickup_id,
    status,
    remarks,
    waste_weights
):
    allowed_statuses = [
        "Completed",
        "Missed",
        "Partially Completed",
        "Rescheduled"
    ]

    if status not in allowed_statuses:
        raise ValueError("Invalid collection status.")

    connection = get_connection()

    try:
        # Prevent duplicate collection records
        existing = connection.execute(
            """
            SELECT collection_id
            FROM Collection_Records
            WHERE schedule_pickup_id = ?
            """,
            (schedule_pickup_id,)
        ).fetchone()

        if existing:
            raise ValueError(
                "A collection record already exists for this pickup."
            )

        # Insert collection record
        cursor = connection.execute(
            """
            INSERT INTO Collection_Records
            (schedule_pickup_id, completion_time, status, remarks)
            VALUES (?, CURRENT_TIMESTAMP, ?, ?)
            """,
            (schedule_pickup_id, status, remarks)
        )

        collection_id = cursor.lastrowid

        # Insert waste weights
        if status in ["Completed", "Partially Completed"]:
            for category_id, weight_kg in waste_weights:
                weight_kg = float(weight_kg)

                if weight_kg < 0:
                    raise ValueError(
                        "Waste weight cannot be negative."
                    )

                if weight_kg > 0:
                    connection.execute(
                        """
                        INSERT INTO Waste_Weights
                        (collection_id, category_id, weight_kg)
                        VALUES (?, ?, ?)
                        """,
                        (collection_id, category_id, weight_kg)
                    )

        # Update scheduled pickup status
        connection.execute(
            """
            UPDATE Schedule_Pickups
            SET status = ?
            WHERE schedule_pickup_id = ?
            """,
            (status, schedule_pickup_id)
        )

        connection.commit()

        return collection_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# View all collection records
def get_all_collection_records():
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                cr.collection_id,
                p.pickup_name,
                r.route_name,
                w.worker_name,
                s.collection_date,
                cr.completion_time,
                cr.status,
                cr.remarks
            FROM Collection_Records cr
            JOIN Schedule_Pickups sp
                ON cr.schedule_pickup_id = sp.schedule_pickup_id
            JOIN Schedules s
                ON sp.schedule_id = s.schedule_id
            JOIN Pickup_Locations p
                ON sp.pickup_id = p.pickup_id
            JOIN Routes r
                ON s.route_id = r.route_id
            JOIN Workers w
                ON s.worker_id = w.worker_id
            ORDER BY cr.collection_id DESC
            """
        ).fetchall()

    finally:
        connection.close()


# View waste weights for a collection record
def get_collection_weights(collection_id):
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                wc.category_name,
                ww.weight_kg,
                wc.recyclable_status
            FROM Waste_Weights ww
            JOIN Waste_Categories wc
                ON ww.category_id = wc.category_id
            WHERE ww.collection_id = ?
            ORDER BY wc.category_name
            """,
            (collection_id,)
        ).fetchall()

    finally:
        connection.close()


# Add waste weights to an existing collection record
def add_collection_weights(collection_id, waste_weights):
    connection = get_connection()

    try:
        existing_weights = connection.execute(
            """
            SELECT category_id
            FROM Waste_Weights
            WHERE collection_id = ?
            """,
            (collection_id,)
        ).fetchall()

        existing_category_ids = {
            row["category_id"] for row in existing_weights
        }

        for category_id, weight_kg in waste_weights:
            weight_kg = float(weight_kg)

            if weight_kg < 0:
                raise ValueError("Weight cannot be negative.")

            if weight_kg == 0:
                continue

            if category_id in existing_category_ids:
                raise ValueError(
                    f"Category ID {category_id} already has a weight recorded."
                )

            connection.execute(
                """
                INSERT INTO Waste_Weights
                (collection_id, category_id, weight_kg)
                VALUES (?, ?, ?)
                """,
                (collection_id, category_id, weight_kg)
            )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
