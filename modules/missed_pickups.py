
from database.db import get_connection
from modules.scheduling import refresh_schedule_status


def get_pending_pickups(worker_id=None):
    connection = get_connection()
    try:
        query = """
            SELECT
                sp.schedule_pickup_id,
                sp.status AS pickup_status,
                s.schedule_id,
                s.collection_date,
                s.collection_time,
                r.route_name,
                p.pickup_name,
                p.address,
                a.area_name,
                w.worker_name,
                s.worker_id
            FROM Schedule_Pickups sp
            JOIN Schedules s ON sp.schedule_id = s.schedule_id
            JOIN Routes r ON s.route_id = r.route_id
            JOIN Pickup_Locations p ON sp.pickup_id = p.pickup_id
            JOIN Areas a ON p.area_id = a.area_id
            JOIN Workers w ON s.worker_id = w.worker_id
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
        query += " ORDER BY s.collection_date, s.collection_time, sp.schedule_pickup_id"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def report_missed_pickup(schedule_pickup_id, reason, worker_id=None):
    reason = reason.strip() if isinstance(reason, str) else ""
    if not reason:
        raise ValueError("A reason is required to report a missed pickup.")
    connection = get_connection()
    try:
        pickup = connection.execute(
            """
            SELECT sp.status, s.worker_id, s.status AS schedule_status
            FROM Schedule_Pickups sp
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            WHERE sp.schedule_pickup_id = ?
            """,
            (schedule_pickup_id,),
        ).fetchone()
        if not pickup:
            raise ValueError("Scheduled pickup does not exist.")
        if worker_id is not None and pickup["worker_id"] != worker_id:
            raise ValueError("You can only report pickups assigned to you.")
        if pickup["status"] not in ("Scheduled", "Rescheduled"):
            raise ValueError(
                f"Pickup cannot be reported as missed from status "
                f"'{pickup['status']}'."
            )
        if pickup["schedule_status"] not in ("Scheduled", "In Progress"):
            raise ValueError("This schedule is not open for pickup reporting.")
        if connection.execute(
            "SELECT 1 FROM Collection_Records WHERE schedule_pickup_id = ?",
            (schedule_pickup_id,),
        ).fetchone():
            raise ValueError("A collection record already exists for this pickup.")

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
        schedule_id = connection.execute(
            "SELECT schedule_id FROM Schedule_Pickups WHERE schedule_pickup_id = ?",
            (schedule_pickup_id,),
        ).fetchone()["schedule_id"]
        refresh_schedule_status(connection, schedule_id)
        connection.commit()
        return True
    except Exception as error:
        connection.rollback()
        if getattr(error, "sqlite_errorcode", None) == 19:
            raise ValueError(
                "This pickup has already been reported as missed."
            ) from error
        raise

    finally:
        connection.close()


def get_all_missed_pickups(
    area_id=None, worker_id=None, status=None, date_from=None, date_to=None
):
    connection = get_connection()
    try:
        query = """
            SELECT
                mp.missed_id,
                mp.schedule_pickup_id,
                mp.reason,
                mp.reported_at,
                mp.status,
                p.pickup_name,
                a.area_name,
                r.route_name,
                w.worker_name,
                s.collection_date,
                s.worker_id,
                s.schedule_id
            FROM Missed_Pickups mp
            JOIN Schedule_Pickups sp
                ON mp.schedule_pickup_id = sp.schedule_pickup_id
            JOIN Schedules s
                ON sp.schedule_id = s.schedule_id
            JOIN Pickup_Locations p
                ON sp.pickup_id = p.pickup_id
            JOIN Areas a ON p.area_id = a.area_id
            JOIN Routes r
                ON s.route_id = r.route_id
            JOIN Workers w
                ON s.worker_id = w.worker_id
            WHERE 1 = 1
        """
        params = []
        for value, clause in (
            (area_id, " AND p.area_id = ?"),
            (worker_id, " AND s.worker_id = ?"),
            (status, " AND mp.status = ?"),
            (date_from, " AND s.collection_date >= ?"),
            (date_to, " AND s.collection_date <= ?"),
        ):
            if value is not None:
                query += clause
                params.append(value)
        query += " ORDER BY mp.reported_at DESC, mp.missed_id DESC"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def update_missed_pickup_status(missed_id, status):
    allowed_statuses = ["Open", "Under Review", "Resolved"]

    if status not in allowed_statuses:
        raise ValueError("Invalid missed pickup status.")

    connection = get_connection()
    try:
        if status == "Open" and connection.execute(
            """
            SELECT 1 FROM Escalations
            WHERE missed_id = ? AND status != 'Resolved'
            LIMIT 1
            """,
            (missed_id,),
        ).fetchone():
            raise ValueError(
                "A missed pickup with an unresolved escalation must remain Under Review."
            )
        cursor = connection.execute(
            """
            UPDATE Missed_Pickups
            SET status = ?
            WHERE missed_id = ?
            """,
            (status, missed_id)
        )
        if cursor.rowcount == 0:
            raise ValueError("Missed pickup does not exist.")
        if status == "Resolved":
            connection.execute(
                """
                UPDATE Escalations
                SET status = 'Resolved',
                    resolution_date = COALESCE(resolution_date, CURRENT_TIMESTAMP)
                WHERE missed_id = ? AND status != 'Resolved'
                """,
                (missed_id,),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
