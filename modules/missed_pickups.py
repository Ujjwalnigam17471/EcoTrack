
import sqlite3

from config import DATABASE_PATH


def get_pending_pickups():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    try:
        return connection.execute(
            """
            SELECT
                sp.schedule_pickup_id,
                s.collection_date,
                s.collection_time,
                r.route_name,
                p.pickup_name,
                w.worker_name
            FROM Schedule_Pickups sp
            JOIN Schedules s ON sp.schedule_id = s.schedule_id
            JOIN Routes r ON s.route_id = r.route_id
            JOIN Pickup_Locations p ON sp.pickup_id = p.pickup_id
            JOIN Workers w ON s.worker_id = w.worker_id
            WHERE sp.status = 'Scheduled'
            ORDER BY s.collection_date, s.collection_time
            """
        ).fetchall()
    finally:
        connection.close()


def report_missed_pickup(schedule_pickup_id, reason):
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        connection.execute(
            """
            INSERT INTO Missed_Pickups
            (schedule_pickup_id, reason, status)
            VALUES (?, ?, 'Open')
            """,
            (schedule_pickup_id, reason)
        )

        connection.execute(
            """
            UPDATE Schedule_Pickups
            SET status = 'Missed'
            WHERE schedule_pickup_id = ?
            """,
            (schedule_pickup_id,)
        )

        connection.commit()
        return True

    except sqlite3.IntegrityError as error:
        connection.rollback()
        raise ValueError(
            "This pickup may already be reported as missed."
        ) from error

    finally:
        connection.close()


def get_all_missed_pickups():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    try:
        return connection.execute(
            """
            SELECT
                mp.missed_id,
                mp.schedule_pickup_id,
                mp.reason,
                mp.reported_at,
                mp.status,
                p.pickup_name,
                r.route_name,
                w.worker_name,
                s.collection_date
            FROM Missed_Pickups mp
            JOIN Schedule_Pickups sp
                ON mp.schedule_pickup_id = sp.schedule_pickup_id
            JOIN Schedules s
                ON sp.schedule_id = s.schedule_id
            JOIN Pickup_Locations p
                ON sp.pickup_id = p.pickup_id
            JOIN Routes r
                ON s.route_id = r.route_id
            JOIN Workers w
                ON s.worker_id = w.worker_id
            ORDER BY mp.missed_id DESC
            """
        ).fetchall()
    finally:
        connection.close()


def update_missed_pickup_status(missed_id, status):
    allowed_statuses = ["Open", "Under Review", "Resolved"]

    if status not in allowed_statuses:
        raise ValueError("Invalid missed pickup status.")

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        connection.execute(
            """
            UPDATE Missed_Pickups
            SET status = ?
            WHERE missed_id = ?
            """,
            (status, missed_id)
        )
        connection.commit()
    finally:
        connection.close()
