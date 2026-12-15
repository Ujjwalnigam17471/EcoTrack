import json

from database.db import get_connection


def _normalize_categories(categories):
    try:
        return sorted({int(category_id) for category_id in categories or ()})
    except (TypeError, ValueError) as error:
        raise ValueError("Accepted categories must be valid category IDs.") from error


def _validate_categories(connection, category_ids):
    if not category_ids:
        raise ValueError("Select at least one accepted waste category.")
    placeholders = ",".join("?" for _ in category_ids)
    found = connection.execute(
        f"""
        SELECT category_id FROM Waste_Categories
        WHERE recyclable_status = 1 AND category_id IN ({placeholders})
        """,
        category_ids,
    ).fetchall()
    if {row["category_id"] for row in found} != set(category_ids):
        raise ValueError("Accepted categories must be valid recyclable categories.")


def get_categories():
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


def get_all_partners(status=None, search=None):
    connection = get_connection()
    try:
        query = """
            SELECT partner_id, partner_name, contact_person, phone, address,
                   accepted_categories, status, created_at
            FROM Recycling_Partners WHERE 1 = 1
        """
        params = []
        if status:
            query += " AND status = ?"
            params.append(status)
        if search:
            term = f"%{search.strip()}%"
            query += """
                AND (partner_name LIKE ? OR contact_person LIKE ?
                     OR phone LIKE ? OR address LIKE ?)
            """
            params.extend((term, term, term, term))
        query += " ORDER BY partner_name COLLATE NOCASE"
        return connection.execute(query, params).fetchall()
    finally:
        connection.close()


def _validate_partner_fields(partner_name, phone):
    if not isinstance(partner_name, str) or not partner_name.strip():
        raise ValueError("Partner name is required.")
    if phone and not phone.strip():
        raise ValueError("Phone number cannot contain only whitespace.")


def add_partner(partner_name, contact_person, phone, address, category_ids):
    _validate_partner_fields(partner_name, phone)
    connection = get_connection()
    try:
        category_ids = _normalize_categories(category_ids)
        _validate_categories(connection, category_ids)
        cursor = connection.execute(
            """
            INSERT INTO Recycling_Partners
                (partner_name, contact_person, phone, address,
                 accepted_categories, status)
            VALUES (?, ?, ?, ?, ?, 'Active')
            """,
            (
                partner_name.strip(),
                (contact_person or "").strip(),
                (phone or "").strip(),
                (address or "").strip(),
                json.dumps(category_ids),
            ),
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def update_partner(
    partner_id, partner_name, contact_person, phone, address, category_ids
):
    _validate_partner_fields(partner_name, phone)
    connection = get_connection()
    try:
        category_ids = _normalize_categories(category_ids)
        _validate_categories(connection, category_ids)
        cursor = connection.execute(
            """
            UPDATE Recycling_Partners
            SET partner_name = ?, contact_person = ?, phone = ?, address = ?,
                accepted_categories = ?
            WHERE partner_id = ?
            """,
            (
                partner_name.strip(),
                (contact_person or "").strip(),
                (phone or "").strip(),
                (address or "").strip(),
                json.dumps(category_ids),
                partner_id,
            ),
        )
        if cursor.rowcount == 0:
            raise ValueError("Recycling partner does not exist.")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def update_partner_status(partner_id, status):
    if status not in ("Active", "Inactive"):
        raise ValueError("Invalid partner status.")
    connection = get_connection()
    try:
        cursor = connection.execute(
            "UPDATE Recycling_Partners SET status = ? WHERE partner_id = ?",
            (status, partner_id),
        )
        if cursor.rowcount == 0:
            raise ValueError("Recycling partner does not exist.")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def parse_accepted_categories(value):
    if not value:
        return []
    try:
        categories = json.loads(value)
        if isinstance(categories, list):
            return [int(item) for item in categories]
    except (ValueError, TypeError):
        pass
    return [item.strip() for item in value.split(",") if item.strip()]