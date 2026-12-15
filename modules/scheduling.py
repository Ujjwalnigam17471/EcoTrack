
from database.db import get_connection


def refresh_schedule_status(connection, schedule_id):
    statuses = [
        row["status"]
        for row in connection.execute(
            "SELECT status FROM Schedule_Pickups WHERE schedule_id = ?",
            (schedule_id,),
        )
    ]
    if not statuses:
        return
    if any(status in ("Scheduled", "Rescheduled") for status in statuses):
        status = (
            "In Progress"
            if any(item != "Scheduled" for item in statuses)
            else "Scheduled"
        )
    elif all(status == "Completed" for status in statuses):
        status = "Completed"
    elif any(status in ("Completed", "Missed", "Partially Completed") for status in statuses):
        status = "Partially Completed"
    else:
        status = "In Progress"
    connection.execute(
        "UPDATE Schedules SET status = ? WHERE schedule_id = ?",
        (status, schedule_id),
    )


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
        route = connection.execute(
            "SELECT status FROM Routes WHERE route_id = ?", (route_id,)
        ).fetchone()
        worker = connection.execute(
            "SELECT status FROM Workers WHERE worker_id = ?", (worker_id,)
        ).fetchone()
        if not route or route["status"] != "Active":
            raise ValueError("Select an active route.")
        if not worker or worker["status"] != "Active":
            raise ValueError("Select an active worker.")
        route_pickups = connection.execute(
            """
            SELECT rp.pickup_id
            FROM Route_Pickups rp
            JOIN Pickup_Locations p ON p.pickup_id = rp.pickup_id
            WHERE rp.route_id = ? AND p.status = 'Active'
            ORDER BY rp.sequence_number
            """,
            (route_id,),
        ).fetchall()
        if not route_pickups:
            raise ValueError("The route has no active pickup locations.")
        duplicate = connection.execute(
            """
            SELECT 1 FROM Schedules
            WHERE route_id = ? AND worker_id = ?
              AND collection_date = ? AND collection_time = ?
            """,
            (route_id, worker_id, collection_date, collection_time),
        ).fetchone()
        if duplicate:
            raise ValueError("This worker already has that route scheduled at this time.")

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
def get_all_schedules(worker_id=None):
    connection = get_connection()

    try:
        query = """
            SELECT
                s.schedule_id,
                s.worker_id,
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
            WHERE 1 = 1
        """
        params = []
        if worker_id is not None:
            query += " AND s.worker_id = ?"
            params.append(worker_id)
        query += " ORDER BY s.collection_date DESC, s.collection_time"
        return connection.execute(query, params).fetchall()

    finally:
        connection.close()


# Get pickup locations belonging to a schedule
def get_schedule_pickups(schedule_id, worker_id=None):
    connection = get_connection()

    try:
        query = """
            SELECT
                sp.schedule_pickup_id,
                sp.status,
                p.pickup_name,
                p.address,
                a.area_name
            FROM Schedule_Pickups sp
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            JOIN Pickup_Locations p
                ON sp.pickup_id = p.pickup_id
            JOIN Areas a ON a.area_id = p.area_id
            WHERE sp.schedule_id = ?
        """
        params = [schedule_id]
        if worker_id is not None:
            query += " AND s.worker_id = ?"
            params.append(worker_id)
        query += " ORDER BY sp.schedule_pickup_id"
        return connection.execute(query, params).fetchall()

    finally:
        connection.close()
