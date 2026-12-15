import json
from datetime import date

from database.db import get_connection


def _validate_quantities(quantity_sent, quantity_accepted, quantity_rejected):
    try:
        sent = float(quantity_sent)
        accepted = float(quantity_accepted)
        rejected = float(quantity_rejected)
    except (TypeError, ValueError) as error:
        raise ValueError("Recycling quantities must be valid numbers.") from error
    if sent <= 0:
        raise ValueError("Quantity sent must be greater than zero.")
    if accepted < 0 or rejected < 0:
        raise ValueError("Accepted and rejected quantities cannot be negative.")
    if accepted + rejected > sent:
        raise ValueError("Accepted and rejected quantities cannot exceed sent quantity.")
    return sent, accepted, rejected


def get_recyclable_categories():
    connection = get_connection()
    try:
        return connection.execute(
            """
            SELECT category_id, category_name
            FROM Waste_Categories
            WHERE recyclable_status = 1
            ORDER BY category_name
            """
        ).fetchall()
    finally:
        connection.close()


def get_active_partners():
    connection = get_connection()
    try:
        return connection.execute(
            """
            SELECT partner_id, partner_name, accepted_categories
            FROM Recycling_Partners
            WHERE status = 'Active'
            ORDER BY partner_name COLLATE NOCASE
            """
        ).fetchall()
    finally:
        connection.close()


def get_recyclable_stock(category_id=None):
    connection = get_connection()
    try:
        query = """
            SELECT wc.category_id, wc.category_name,
                   COALESCE(SUM(ww.weight_kg), 0) AS identified_kg,
                   COALESCE((
                       SELECT SUM(rr.quantity_sent)
                       FROM Recycling_Records rr
                       WHERE rr.category_id = wc.category_id
                   ), 0) AS sent_kg
            FROM Waste_Categories wc
            LEFT JOIN Waste_Weights ww ON ww.category_id = wc.category_id
            LEFT JOIN Collection_Records cr ON cr.collection_id = ww.collection_id
            WHERE wc.recyclable_status = 1
              AND (cr.status IS NULL OR cr.status IN ('Completed', 'Partially Completed'))
        """
        params = []
        if category_id is not None:
            query += " AND wc.category_id = ?"
            params.append(category_id)
        query += " GROUP BY wc.category_id, wc.category_name ORDER BY wc.category_name"
        rows = connection.execute(query, params).fetchall()
        return [
            {
                "category_id": row["category_id"],
                "category_name": row["category_name"],
                "identified_kg": float(row["identified_kg"]),
                "sent_kg": float(row["sent_kg"]),
                "remaining_kg": max(
                    0.0, float(row["identified_kg"]) - float(row["sent_kg"])
                ),
            }
            for row in rows
        ]
    finally:
        connection.close()


def _validate_dispatch(connection, partner_id, category_id, sent, excluded_id=None):
    partner = connection.execute(
        """
        SELECT accepted_categories FROM Recycling_Partners
        WHERE partner_id = ? AND status = 'Active'
        """,
        (partner_id,),
    ).fetchone()
    if not partner:
        raise ValueError("Select an active recycling partner.")
    category = connection.execute(
        """
        SELECT recyclable_status FROM Waste_Categories WHERE category_id = ?
        """,
        (category_id,),
    ).fetchone()
    if not category or not category["recyclable_status"]:
        raise ValueError("Only recyclable waste categories may be dispatched.")
    raw_categories = partner["accepted_categories"] or ""
    try:
        parsed_categories = json.loads(raw_categories)
    except (ValueError, TypeError):
        parsed_categories = raw_categories.split(",")
    accepted_ids = set()
    accepted_names = set()
    for item in parsed_categories if isinstance(parsed_categories, list) else []:
        if isinstance(item, int) or str(item).isdigit():
            accepted_ids.add(int(item))
        else:
            accepted_names.add(str(item).strip().casefold())
    if not isinstance(parsed_categories, list):
        for item in parsed_categories:
            item = str(item).strip()
            if item.isdigit():
                accepted_ids.add(int(item))
            elif item:
                accepted_names.add(item.casefold())
    if accepted_ids or accepted_names:
        category_name = connection.execute(
            "SELECT category_name FROM Waste_Categories WHERE category_id = ?",
            (category_id,),
        ).fetchone()["category_name"]
    else:
        category_name = None
    if (accepted_ids or accepted_names) and (
        category_id not in accepted_ids
        and category_name.casefold() not in accepted_names
    ):
        raise ValueError("This partner does not accept the selected category.")
    stock = connection.execute(
        """
        SELECT
            COALESCE((
                SELECT SUM(ww.weight_kg)
                FROM Waste_Weights ww
                JOIN Collection_Records cr ON cr.collection_id = ww.collection_id
                WHERE ww.category_id = ?
                  AND cr.status IN ('Completed', 'Partially Completed')
            ), 0) AS identified,
            COALESCE((
                SELECT SUM(quantity_sent) FROM Recycling_Records
                WHERE category_id = ? AND (? IS NULL OR recycling_id != ?)
            ), 0) AS sent
        """,
        (category_id, category_id, excluded_id, excluded_id),
    ).fetchone()
    available = float(stock["identified"]) - float(stock["sent"])
    if sent > available + 1e-9:
        raise ValueError(
            f"Only {max(available, 0):.2f} kg of this category remains available."
        )


def add_recycling_record(
    partner_id, category_id, quantity_sent, quantity_accepted,
    quantity_rejected, dispatch_date, remarks="",
):
    sent, accepted, rejected = _validate_quantities(
        quantity_sent, quantity_accepted, quantity_rejected
    )
    if not dispatch_date:
        raise ValueError("Dispatch date is required.")
    try:
        date.fromisoformat(str(dispatch_date))
    except ValueError as error:
        raise ValueError("Dispatch date must use YYYY-MM-DD format.") from error
    connection = get_connection()
    try:
        _validate_dispatch(connection, partner_id, category_id, sent)
        cursor = connection.execute(
            """
            INSERT INTO Recycling_Records
                (partner_id, category_id, quantity_sent, quantity_accepted,
                 quantity_rejected, dispatch_date, remarks)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                partner_id, category_id, sent, accepted, rejected,
                str(dispatch_date), (remarks or "").strip(),
            ),
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def update_recycling_record(
    recycling_id, partner_id, category_id, quantity_sent,
    quantity_accepted, quantity_rejected, dispatch_date, remarks="",
):
    sent, accepted, rejected = _validate_quantities(
        quantity_sent, quantity_accepted, quantity_rejected
    )
    if not dispatch_date:
        raise ValueError("Dispatch date is required.")
    try:
        date.fromisoformat(str(dispatch_date))
    except ValueError as error:
        raise ValueError("Dispatch date must use YYYY-MM-DD format.") from error
    connection = get_connection()
    try:
        exists = connection.execute(
            "SELECT 1 FROM Recycling_Records WHERE recycling_id = ?",
            (recycling_id,),
        ).fetchone()
        if not exists:
            raise ValueError("Recycling record does not exist.")
        _validate_dispatch(connection, partner_id, category_id, sent, recycling_id)
        connection.execute(
            """
            UPDATE Recycling_Records
            SET partner_id = ?, category_id = ?, quantity_sent = ?,
                quantity_accepted = ?, quantity_rejected = ?,
                dispatch_date = ?, remarks = ?
            WHERE recycling_id = ?
            """,
            (
                partner_id, category_id, sent, accepted, rejected,
                str(dispatch_date), (remarks or "").strip(), recycling_id,
            ),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_recycling_records(
    partner_id=None, category_id=None, date_from=None, date_to=None
):
    connection = get_connection()
    try:
        query = """
            SELECT rr.recycling_id, rr.partner_id, rp.partner_name,
                   rr.category_id, wc.category_name, rr.quantity_sent,
                   rr.quantity_accepted, rr.quantity_rejected,
                   rr.quantity_sent - rr.quantity_accepted - rr.quantity_rejected
                       AS quantity_unconfirmed,
                   rr.dispatch_date, rr.remarks, rr.created_at
            FROM Recycling_Records rr
            JOIN Recycling_Partners rp ON rp.partner_id = rr.partner_id
            JOIN Waste_Categories wc ON wc.category_id = rr.category_id
            WHERE 1 = 1
        """
        params = []
        for value, clause in (
            (partner_id, " AND rr.partner_id = ?"),
            (category_id, " AND rr.category_id = ?"),
            (date_from, " AND rr.dispatch_date >= ?"),
            (date_to, " AND rr.dispatch_date <= ?"),
        ):
            if value is not None:
                query += clause
                params.append(value)
        query += " ORDER BY rr.dispatch_date DESC, rr.recycling_id DESC"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()