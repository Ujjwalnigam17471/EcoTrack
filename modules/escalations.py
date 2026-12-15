from database.db import get_connection

PRIORITIES = ("Low", "Medium", "High")
STATUSES = ("Pending", "In Progress", "Resolved")


def get_supervisors():
    connection = get_connection()
    try:
        return connection.execute(
            """
            SELECT user_id, username, role
            FROM Users
            WHERE role IN ('Admin', 'Supervisor') AND status = 'Active'
            ORDER BY role, username COLLATE NOCASE
            """
        ).fetchall()
    finally:
        connection.close()


def get_open_missed_pickups():
    connection = get_connection()
    try:
        return connection.execute(
            """
            SELECT mp.missed_id, mp.reason, mp.reported_at, p.pickup_name,
                   a.area_name, r.route_name, s.collection_date
            FROM Missed_Pickups mp
            JOIN Schedule_Pickups sp ON sp.schedule_pickup_id = mp.schedule_pickup_id
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            JOIN Pickup_Locations p ON p.pickup_id = sp.pickup_id
            JOIN Areas a ON a.area_id = p.area_id
            JOIN Routes r ON r.route_id = s.route_id
            WHERE mp.status != 'Resolved'
            ORDER BY mp.reported_at DESC, mp.missed_id DESC
            """
        ).fetchall()
    finally:
        connection.close()


def create_escalation(missed_id, supervisor_id, priority, action_taken=""):
    if priority not in PRIORITIES:
        raise ValueError("Invalid escalation priority.")
    connection = get_connection()
    try:
        missed = connection.execute(
            "SELECT status FROM Missed_Pickups WHERE missed_id = ?",
            (missed_id,),
        ).fetchone()
        if not missed or missed["status"] == "Resolved":
            raise ValueError("Select an unresolved missed pickup.")
        supervisor = connection.execute(
            """
            SELECT 1 FROM Users
            WHERE user_id = ? AND role IN ('Admin', 'Supervisor')
              AND status = 'Active'
            """,
            (supervisor_id,),
        ).fetchone()
        if not supervisor:
            raise ValueError("Assignee must be an active Admin or Supervisor.")
        cursor = connection.execute(
            """
            INSERT INTO Escalations
                (missed_id, supervisor_id, priority, action_taken, status)
            VALUES (?, ?, ?, ?, 'Pending')
            """,
            (missed_id, supervisor_id, priority, (action_taken or "").strip()),
        )
        connection.execute(
            "UPDATE Missed_Pickups SET status = 'Under Review' WHERE missed_id = ?",
            (missed_id,),
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_escalations(status=None, priority=None, missed_id=None):
    connection = get_connection()
    try:
        query = """
            SELECT e.escalation_id, e.missed_id, e.supervisor_id,
                   e.priority, e.escalation_date, e.action_taken,
                   e.resolution_date, e.status, u.username AS assignee,
                   u.role AS assignee_role, mp.reason AS missed_reason,
                   mp.status AS missed_status, p.pickup_name, a.area_name,
                   r.route_name, w.worker_name, s.collection_date
            FROM Escalations e
            JOIN Users u ON u.user_id = e.supervisor_id
            JOIN Missed_Pickups mp ON mp.missed_id = e.missed_id
            JOIN Schedule_Pickups sp ON sp.schedule_pickup_id = mp.schedule_pickup_id
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            JOIN Pickup_Locations p ON p.pickup_id = sp.pickup_id
            JOIN Areas a ON a.area_id = p.area_id
            JOIN Routes r ON r.route_id = s.route_id
            JOIN Workers w ON w.worker_id = s.worker_id
            WHERE 1 = 1
        """
        params = []
        for value, clause in (
            (status, " AND e.status = ?"),
            (priority, " AND e.priority = ?"),
            (missed_id, " AND e.missed_id = ?"),
        ):
            if value is not None:
                query += clause
                params.append(value)
        query += " ORDER BY e.escalation_date DESC, e.escalation_id DESC"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def update_escalation(escalation_id, status, action_taken, priority=None):
    if status not in STATUSES:
        raise ValueError("Invalid escalation status.")
    if priority is not None and priority not in PRIORITIES:
        raise ValueError("Invalid escalation priority.")
    connection = get_connection()
    try:
        escalation = connection.execute(
            "SELECT missed_id, status FROM Escalations WHERE escalation_id = ?",
            (escalation_id,),
        ).fetchone()
        if not escalation:
            raise ValueError("Escalation does not exist.")
        if escalation["status"] == "Resolved" and status != "Resolved":
            raise ValueError(
                "Resolved escalations remain in history; create a new escalation instead."
            )
        if priority is None:
            connection.execute(
                """
                UPDATE Escalations
                SET status = ?, action_taken = ?,
                    resolution_date = CASE WHEN ? = 'Resolved'
                        THEN COALESCE(resolution_date, CURRENT_TIMESTAMP)
                        ELSE resolution_date END
                WHERE escalation_id = ?
                """,
                (status, (action_taken or "").strip(), status, escalation_id),
            )
        else:
            connection.execute(
                """
                UPDATE Escalations
                SET status = ?, action_taken = ?, priority = ?,
                    resolution_date = CASE WHEN ? = 'Resolved'
                        THEN COALESCE(resolution_date, CURRENT_TIMESTAMP)
                        ELSE resolution_date END
                WHERE escalation_id = ?
                """,
                (
                    status,
                    (action_taken or "").strip(),
                    priority,
                    status,
                    escalation_id,
                ),
            )
        unresolved = connection.execute(
            """
            SELECT 1 FROM Escalations
            WHERE missed_id = ? AND status != 'Resolved'
            LIMIT 1
            """,
            (escalation["missed_id"],),
        ).fetchone()
        missed_status = "Under Review" if unresolved else "Resolved"
        connection.execute(
            "UPDATE Missed_Pickups SET status = ? WHERE missed_id = ?",
            (missed_status, escalation["missed_id"]),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()