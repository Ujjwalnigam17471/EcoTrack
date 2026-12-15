
from database.db import get_connection
from modules.scheduling import refresh_schedule_status


# Get scheduled pickups that can be recorded
def get_pending_pickups(worker_id=None):
    connection = get_connection()

    try:
        query = """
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
                s.collection_time,
                s.worker_id,
                a.area_name
            FROM Schedule_Pickups sp
            JOIN Schedules s
                ON sp.schedule_id = s.schedule_id
            JOIN Pickup_Locations p
                ON sp.pickup_id = p.pickup_id
            JOIN Areas a ON p.area_id = a.area_id
            JOIN Routes r
                ON s.route_id = r.route_id
            JOIN Workers w
                ON s.worker_id = w.worker_id
            WHERE sp.status IN ('Scheduled', 'Rescheduled')
              AND s.status IN ('Scheduled', 'In Progress')
              AND NOT EXISTS (
                  SELECT 1 FROM Collection_Records cr
                  WHERE cr.schedule_pickup_id = sp.schedule_pickup_id
              )
              AND NOT EXISTS (
                  SELECT 1 FROM Missed_Pickups mp
                  WHERE mp.schedule_pickup_id = sp.schedule_pickup_id
              )
        """
        params = []
        if worker_id is not None:
            query += " AND s.worker_id = ?"
            params.append(worker_id)
        query += " ORDER BY s.collection_date, s.collection_time"
        return connection.execute(query, params).fetchall()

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
    waste_weights,
    assigned_worker_id=None,
):
    allowed_statuses = ["Completed", "Partially Completed", "Rescheduled"]

    if status not in allowed_statuses:
        if status == "Missed":
            raise ValueError(
                "Report missed pickups through Missed Pickup Management."
            )
        raise ValueError("Invalid collection status.")
    normalized_weights = []
    seen_category_ids = set()
    for category_id, weight_kg in waste_weights or ():
        try:
            category_id = int(category_id)
            weight_kg = float(weight_kg)
        except (TypeError, ValueError) as error:
            raise ValueError("Waste category and weight must be valid numbers.") from error
        if category_id in seen_category_ids:
            raise ValueError("Each waste category can be entered only once.")
        if weight_kg < 0:
            raise ValueError("Waste weight cannot be negative.")
        seen_category_ids.add(category_id)
        if weight_kg > 0:
            normalized_weights.append((category_id, weight_kg))
    connection = get_connection()

    try:
        pickup = connection.execute(
            """
            SELECT sp.status, sp.schedule_id, s.worker_id, s.status AS schedule_status
            FROM Schedule_Pickups sp
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            WHERE sp.schedule_pickup_id = ?
            """,
            (schedule_pickup_id,),
        ).fetchone()
        if not pickup:
            raise ValueError("Scheduled pickup does not exist.")
        if pickup["status"] not in ("Scheduled", "Rescheduled"):
            raise ValueError(
                f"Pickup cannot be recorded from status '{pickup['status']}'."
            )
        if pickup["schedule_status"] not in ("Scheduled", "In Progress"):
            raise ValueError("This schedule is not open for collection work.")
        if assigned_worker_id is not None and pickup["worker_id"] != assigned_worker_id:
            raise ValueError("You can only record pickups assigned to you.")

        if status == "Rescheduled":
            if normalized_weights:
                raise ValueError("A rescheduled pickup cannot include waste weights.")
            connection.execute(
                """
                UPDATE Schedule_Pickups SET status = 'Rescheduled'
                WHERE schedule_pickup_id = ?
                """,
                (schedule_pickup_id,),
            )
            refresh_schedule_status(connection, pickup["schedule_id"])
            connection.commit()
            return None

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
        if connection.execute(
            "SELECT 1 FROM Missed_Pickups WHERE schedule_pickup_id = ?",
            (schedule_pickup_id,),
        ).fetchone():
            raise ValueError("This pickup has already been reported as missed.")

        cursor = connection.execute(
            """
            INSERT INTO Collection_Records
            (schedule_pickup_id, completion_time, status, remarks)
            VALUES (?, CURRENT_TIMESTAMP, ?, ?)
            """,
            (schedule_pickup_id, status, remarks)
        )

        collection_id = cursor.lastrowid

        if status in ["Completed", "Partially Completed"]:
            for category_id, weight_kg in normalized_weights:
                category = connection.execute(
                    """
                    SELECT recyclable_status FROM Waste_Categories
                    WHERE category_id = ?
                    """,
                    (category_id,),
                ).fetchone()
                if not category:
                    raise ValueError(f"Waste category {category_id} does not exist.")
                connection.execute(
                    """
                    INSERT INTO Waste_Weights
                    (collection_id, category_id, weight_kg)
                    VALUES (?, ?, ?)
                    """,
                    (collection_id, category_id, weight_kg)
                )

        connection.execute(
            """
            UPDATE Schedule_Pickups
            SET status = ?
            WHERE schedule_pickup_id = ?
            """,
            (status, schedule_pickup_id)
        )
        refresh_schedule_status(connection, pickup["schedule_id"])

        connection.commit()

        return collection_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# View all collection records
def get_all_collection_records(worker_id=None):
    connection = get_connection()

    try:
        query = """
            SELECT
                cr.collection_id,
                cr.schedule_pickup_id,
                p.pickup_name,
                r.route_name,
                w.worker_name,
                s.worker_id,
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
            WHERE 1 = 1
        """
        params = []
        if worker_id is not None:
            query += " AND s.worker_id = ?"
            params.append(worker_id)
        query += " ORDER BY cr.collection_id DESC"
        return connection.execute(query, params).fetchall()

    finally:
        connection.close()


# View waste weights for a collection record
def get_collection_weights(collection_id, worker_id=None):
    connection = get_connection()

    try:
        query = """
            SELECT
                wc.category_name,
                ww.weight_kg,
                wc.recyclable_status
            FROM Waste_Weights ww
            JOIN Waste_Categories wc
                ON ww.category_id = wc.category_id
            JOIN Collection_Records cr ON cr.collection_id = ww.collection_id
            JOIN Schedule_Pickups sp ON sp.schedule_pickup_id = cr.schedule_pickup_id
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            WHERE ww.collection_id = ?
        """
        params = [collection_id]
        if worker_id is not None:
            query += " AND s.worker_id = ?"
            params.append(worker_id)
        query += " ORDER BY wc.category_name"
        return connection.execute(query, params).fetchall()

    finally:
        connection.close()


# Add waste weights to an existing collection record
def add_collection_weights(collection_id, waste_weights, assigned_worker_id=None):
    connection = get_connection()

    try:
        collection = connection.execute(
            """
            SELECT cr.status, s.worker_id
            FROM Collection_Records cr
            JOIN Schedule_Pickups sp ON sp.schedule_pickup_id = cr.schedule_pickup_id
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            WHERE cr.collection_id = ?
            """,
            (collection_id,),
        ).fetchone()
        if not collection or collection["status"] not in ("Completed", "Partially Completed"):
            raise ValueError("Weights can only be added to a completed collection.")
        if assigned_worker_id is not None and collection["worker_id"] != assigned_worker_id:
            raise ValueError("You can only update collections assigned to you.")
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
            try:
                category_id = int(category_id)
                weight_kg = float(weight_kg)
            except (TypeError, ValueError) as error:
                raise ValueError("Waste category and weight must be valid numbers.") from error

            if weight_kg < 0:
                raise ValueError("Weight cannot be negative.")

            if weight_kg == 0:
                continue

            if category_id in existing_category_ids:
                raise ValueError(
                    f"Category ID {category_id} already has a weight recorded."
                )
            if not connection.execute(
                "SELECT 1 FROM Waste_Categories WHERE category_id = ?",
                (category_id,),
            ).fetchone():
                raise ValueError(f"Waste category {category_id} does not exist.")

            connection.execute(
                """
                INSERT INTO Waste_Weights
                (collection_id, category_id, weight_kg)
                VALUES (?, ?, ?)
                """,
                (collection_id, category_id, weight_kg)
            )
            existing_category_ids.add(category_id)

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
