from database.db import get_connection


def _append_date_filter(query, params, column, date_from, date_to):
    if date_from is not None:
        query += f" AND {column} >= ?"
        params.append(str(date_from))
    if date_to is not None:
        query += f" AND {column} <= ?"
        params.append(str(date_to))
    return query


def get_dashboard_data(date_from=None, date_to=None):
    connection = get_connection()
    try:
        result = {}
        for key, table in (
            ("areas", "Areas"),
            ("pickup_locations", "Pickup_Locations"),
            ("routes", "Routes"),
            ("workers", "Workers"),
        ):
            result[key] = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

        schedule_query = """
            SELECT COUNT(*),
                   SUM(CASE WHEN sp.status = 'Completed' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN sp.status = 'Missed' THEN 1 ELSE 0 END)
            FROM Schedule_Pickups sp
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            WHERE s.status != 'Cancelled'
        """
        schedule_params = []
        schedule_query = _append_date_filter(
            schedule_query, schedule_params, "s.collection_date", date_from, date_to
        )
        total, completed, missed = connection.execute(
            schedule_query, schedule_params
        ).fetchone()
        result["scheduled_pickups"] = total or 0
        result["completed_pickups"] = completed or 0
        result["missed_pickups"] = missed or 0
        result["completion_percent"] = (
            result["completed_pickups"] * 100.0 / result["scheduled_pickups"]
            if result["scheduled_pickups"] else 0.0
        )

        collection_query = """
            SELECT COALESCE(SUM(ww.weight_kg), 0),
                   COALESCE(SUM(CASE WHEN wc.recyclable_status = 1
                                     THEN ww.weight_kg ELSE 0 END), 0)
            FROM Waste_Weights ww
            JOIN Waste_Categories wc ON wc.category_id = ww.category_id
            JOIN Collection_Records cr ON cr.collection_id = ww.collection_id
            JOIN Schedule_Pickups sp ON sp.schedule_pickup_id = cr.schedule_pickup_id
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            WHERE cr.status IN ('Completed', 'Partially Completed')
        """
        collection_params = []
        collection_query = _append_date_filter(
            collection_query, collection_params, "s.collection_date", date_from, date_to
        )
        total_waste, recyclable = connection.execute(
            collection_query, collection_params
        ).fetchone()
        result["total_waste_kg"] = total_waste or 0
        result["recyclable_identified_kg"] = recyclable or 0

        recycling_query = """
            SELECT COALESCE(SUM(quantity_sent), 0),
                   COALESCE(SUM(quantity_accepted), 0),
                   COALESCE(SUM(quantity_rejected), 0)
            FROM Recycling_Records WHERE 1 = 1
        """
        recycling_params = []
        recycling_query = _append_date_filter(
            recycling_query, recycling_params, "dispatch_date", date_from, date_to
        )
        sent, accepted, rejected = connection.execute(
            recycling_query, recycling_params
        ).fetchone()
        result["recycling_sent_kg"] = sent or 0
        result["recycling_accepted_kg"] = accepted or 0
        result["recycling_rejected_kg"] = rejected or 0
        result["recycling_unconfirmed_kg"] = max(
            0, result["recycling_sent_kg"] - result["recycling_accepted_kg"]
            - result["recycling_rejected_kg"]
        )
        result["recycling_dispatch_percent"] = (
            result["recycling_sent_kg"] * 100.0 / result["recyclable_identified_kg"]
            if result["recyclable_identified_kg"] else 0.0
        )
        result["pending_escalations"] = connection.execute(
            "SELECT COUNT(*) FROM Escalations WHERE status != 'Resolved'"
        ).fetchone()[0]
        return result
    finally:
        connection.close()


def get_collection_rows(date_from=None, date_to=None):
    connection = get_connection()
    try:
        query = """
            SELECT s.collection_date, s.collection_time, a.area_name,
                   p.pickup_name, r.route_name, w.worker_name, cr.status,
                   cr.completion_time, cr.remarks,
                   COALESCE(SUM(ww.weight_kg), 0) AS total_weight_kg
            FROM Collection_Records cr
            JOIN Schedule_Pickups sp ON sp.schedule_pickup_id = cr.schedule_pickup_id
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            JOIN Pickup_Locations p ON p.pickup_id = sp.pickup_id
            JOIN Areas a ON a.area_id = p.area_id
            JOIN Routes r ON r.route_id = s.route_id
            JOIN Workers w ON w.worker_id = s.worker_id
            LEFT JOIN Waste_Weights ww ON ww.collection_id = cr.collection_id
            WHERE 1 = 1
        """
        params = []
        query = _append_date_filter(
            query, params, "s.collection_date", date_from, date_to
        )
        query += """
            GROUP BY cr.collection_id
            ORDER BY s.collection_date DESC, s.collection_time DESC
        """
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def get_missed_rows(date_from=None, date_to=None):
    connection = get_connection()
    try:
        query = """
            SELECT mp.missed_id, s.collection_date, mp.reported_at,
                   a.area_name, p.pickup_name, r.route_name,
                   w.worker_name, mp.reason, mp.status
            FROM Missed_Pickups mp
            JOIN Schedule_Pickups sp ON sp.schedule_pickup_id = mp.schedule_pickup_id
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            JOIN Pickup_Locations p ON p.pickup_id = sp.pickup_id
            JOIN Areas a ON a.area_id = p.area_id
            JOIN Routes r ON r.route_id = s.route_id
            JOIN Workers w ON w.worker_id = s.worker_id
            WHERE 1 = 1
        """
        params = []
        query = _append_date_filter(
            query, params, "s.collection_date", date_from, date_to
        )
        query += " ORDER BY s.collection_date DESC, mp.missed_id DESC"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def get_escalation_rows(date_from=None, date_to=None):
    connection = get_connection()
    try:
        query = """
            SELECT e.escalation_id, e.escalation_date, e.resolution_date,
                   e.priority, e.status, e.action_taken, u.username AS assignee,
                   mp.missed_id, p.pickup_name, a.area_name, s.collection_date
            FROM Escalations e
            JOIN Users u ON u.user_id = e.supervisor_id
            JOIN Missed_Pickups mp ON mp.missed_id = e.missed_id
            JOIN Schedule_Pickups sp ON sp.schedule_pickup_id = mp.schedule_pickup_id
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            JOIN Pickup_Locations p ON p.pickup_id = sp.pickup_id
            JOIN Areas a ON a.area_id = p.area_id
            WHERE 1 = 1
        """
        params = []
        query = _append_date_filter(
            query, params, "e.escalation_date", date_from, date_to
        )
        query += " ORDER BY e.escalation_date DESC, e.escalation_id DESC"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def get_recycling_rows(date_from=None, date_to=None):
    connection = get_connection()
    try:
        query = """
            SELECT rr.dispatch_date, rp.partner_name, wc.category_name,
                   rr.quantity_sent, rr.quantity_accepted, rr.quantity_rejected,
                   rr.quantity_sent - rr.quantity_accepted - rr.quantity_rejected
                       AS quantity_unconfirmed,
                   rr.remarks
            FROM Recycling_Records rr
            JOIN Recycling_Partners rp ON rp.partner_id = rr.partner_id
            JOIN Waste_Categories wc ON wc.category_id = rr.category_id
            WHERE 1 = 1
        """
        params = []
        query = _append_date_filter(query, params, "rr.dispatch_date", date_from, date_to)
        query += " ORDER BY rr.dispatch_date DESC, rr.recycling_id DESC"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def get_area_summary(date_from=None, date_to=None):
    connection = get_connection()
    try:
        query = """
            SELECT a.area_name, COALESCE(SUM(ww.weight_kg), 0) AS waste_kg
            FROM Areas a
            LEFT JOIN Pickup_Locations p ON p.area_id = a.area_id
            LEFT JOIN Schedule_Pickups sp ON sp.pickup_id = p.pickup_id
            LEFT JOIN Schedules s ON s.schedule_id = sp.schedule_id
            LEFT JOIN Collection_Records cr
                ON cr.schedule_pickup_id = sp.schedule_pickup_id
               AND cr.status IN ('Completed', 'Partially Completed')
            LEFT JOIN Waste_Weights ww ON ww.collection_id = cr.collection_id
            WHERE 1 = 1
        """
        params = []
        query = _append_date_filter(query, params, "s.collection_date", date_from, date_to)
        query += " GROUP BY a.area_id ORDER BY waste_kg DESC, a.area_name"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def get_category_summary(date_from=None, date_to=None):
    connection = get_connection()
    try:
        query = """
            SELECT wc.category_name, wc.recyclable_status,
                   COALESCE(SUM(ww.weight_kg), 0) AS waste_kg
            FROM Waste_Categories wc
            LEFT JOIN Waste_Weights ww ON ww.category_id = wc.category_id
            LEFT JOIN Collection_Records cr
                ON cr.collection_id = ww.collection_id
               AND cr.status IN ('Completed', 'Partially Completed')
            LEFT JOIN Schedule_Pickups sp ON sp.schedule_pickup_id = cr.schedule_pickup_id
            LEFT JOIN Schedules s ON s.schedule_id = sp.schedule_id
            WHERE 1 = 1
        """
        params = []
        query = _append_date_filter(query, params, "s.collection_date", date_from, date_to)
        query += " GROUP BY wc.category_id ORDER BY waste_kg DESC, wc.category_name"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def get_worker_summary(date_from=None, date_to=None):
    connection = get_connection()
    try:
        query = """
            SELECT w.worker_name,
                   COUNT(DISTINCT CASE WHEN sp.schedule_pickup_id IS NOT NULL
                       THEN sp.schedule_pickup_id END) AS scheduled_pickups,
                   COUNT(DISTINCT CASE WHEN sp.status = 'Completed'
                       THEN sp.schedule_pickup_id END) AS completed_pickups,
                   COUNT(DISTINCT CASE WHEN sp.status = 'Missed'
                       THEN sp.schedule_pickup_id END) AS missed_pickups,
                   COALESCE(SUM(ww.weight_kg), 0) AS waste_kg
            FROM Workers w
            LEFT JOIN Schedules s ON s.worker_id = w.worker_id
            LEFT JOIN Schedule_Pickups sp ON sp.schedule_id = s.schedule_id
            LEFT JOIN Collection_Records cr
                ON cr.schedule_pickup_id = sp.schedule_pickup_id
               AND cr.status IN ('Completed', 'Partially Completed')
            LEFT JOIN Waste_Weights ww ON ww.collection_id = cr.collection_id
            WHERE 1 = 1
        """
        params = []
        query = _append_date_filter(query, params, "s.collection_date", date_from, date_to)
        query += " GROUP BY w.worker_id ORDER BY completed_pickups DESC, w.worker_name"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def get_daily_collection_trend(date_from=None, date_to=None):
    connection = get_connection()
    try:
        query = """
            SELECT s.collection_date, COUNT(DISTINCT sp.schedule_pickup_id) AS pickups,
                   COALESCE(SUM(ww.weight_kg), 0) AS waste_kg
            FROM Schedules s
            JOIN Schedule_Pickups sp ON sp.schedule_id = s.schedule_id
            LEFT JOIN Collection_Records cr
                ON cr.schedule_pickup_id = sp.schedule_pickup_id
               AND cr.status IN ('Completed', 'Partially Completed')
            LEFT JOIN Waste_Weights ww ON ww.collection_id = cr.collection_id
            WHERE s.status != 'Cancelled'
        """
        params = []
        query = _append_date_filter(query, params, "s.collection_date", date_from, date_to)
        query += " GROUP BY s.collection_date ORDER BY s.collection_date"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def get_completed_missed_summary(date_from=None, date_to=None):
    connection = get_connection()
    try:
        query = """
            SELECT sp.status, COUNT(*) AS pickup_count
            FROM Schedule_Pickups sp
            JOIN Schedules s ON s.schedule_id = sp.schedule_id
            WHERE sp.status IN ('Completed', 'Missed')
              AND s.status != 'Cancelled'
        """
        params = []
        query = _append_date_filter(query, params, "s.collection_date", date_from, date_to)
        query += " GROUP BY sp.status ORDER BY sp.status"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def get_collection_vs_recycling(date_from=None, date_to=None):
    summary = get_dashboard_data(date_from, date_to)
    return {
        "total_collected_kg": summary["total_waste_kg"],
        "recyclable_identified_kg": summary["recyclable_identified_kg"],
        "sent_kg": summary["recycling_sent_kg"],
        "accepted_kg": summary["recycling_accepted_kg"],
        "rejected_kg": summary["recycling_rejected_kg"],
        "unconfirmed_kg": summary["recycling_unconfirmed_kg"],
        "dispatch_percent": summary["recycling_dispatch_percent"],
    }