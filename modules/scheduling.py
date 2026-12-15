
from database.db import get_connection


# Get all active routes
def get_active_routes():
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT route_id, route_name
            FROM Routes
            WHERE status = 'Active'
            ORDER BY route_name
            """
        ).fetchall()

    finally:
        connection.close()


# Get all active workers
def get_active_workers():
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT worker_id, worker_name
            FROM Workers
            WHERE status = 'Active'
            ORDER BY worker_name
            """
        ).fetchall()

    finally:
        connection.close()


# Create a new collection schedule
def create_schedule(route_id, worker_id, collection_date, collection_time):
    connection = get_connection()

    try:
        # Insert the schedule
        cursor = connection.execute(
            """
            INSERT INTO Schedules
            (route_id, worker_id, collection_date, collection_time, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                route_id,
                worker_id,
                collection_date,
                collection_time,
                "Scheduled"
            )
        )

        schedule_id = cursor.lastrowid

        # Get pickup locations assigned to the selected route
        route_pickups = connection.execute(
            """
            SELECT pickup_id
            FROM Route_Pickups
            WHERE route_id = ?
            ORDER BY sequence_number
            """,
            (route_id,)
        ).fetchall()

        # Add each pickup location to the schedule
        for pickup in route_pickups:
            connection.execute(
                """
                INSERT INTO Schedule_Pickups
                (schedule_id, pickup_id, status)
                VALUES (?, ?, ?)
                """,
                (
                    schedule_id,
                    pickup["pickup_id"],
                    "Scheduled"
                )
            )

        connection.commit()

        return schedule_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# Get all collection schedules
def get_all_schedules():
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                s.schedule_id,
                r.route_name,
                w.worker_name,
                s.collection_date,
                s.collection_time,
                s.status
            FROM Schedules s
            JOIN Routes r
                ON s.route_id = r.route_id
            JOIN Workers w
                ON s.worker_id = w.worker_id
            ORDER BY
                s.collection_date DESC,
                s.collection_time
            """
        ).fetchall()

    finally:
        connection.close()


# Get pickup locations belonging to a schedule
def get_schedule_pickups(schedule_id):
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                sp.schedule_pickup_id,
                sp.status,
                p.pickup_name,
                p.address
            FROM Schedule_Pickups sp
            JOIN Pickup_Locations p
                ON sp.pickup_id = p.pickup_id
            WHERE sp.schedule_id = ?
            ORDER BY sp.schedule_pickup_id
            """,
            (schedule_id,)
        ).fetchall()

    finally:
        connection.close()
