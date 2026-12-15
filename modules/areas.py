
from database.db import get_connection


def add_area(area_name, description):
    """Add a new community area to the database."""

    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO Areas (area_name, description, status)
            VALUES (?, ?, ?)
            """,
            (area_name, description, "Active")
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_all_areas():
    """Retrieve all community areas."""

    connection = get_connection()

    try:
        areas = connection.execute(
            """
            SELECT area_id, area_name, description, status, created_at
            FROM Areas
            ORDER BY area_id
            """
        ).fetchall()

        return areas

    finally:
        connection.close()


def update_area(area_id, area_name, description):
    """Update an existing area's details."""

    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE Areas
            SET area_name = ?, description = ?
            WHERE area_id = ?
            """,
            (area_name, description, area_id)
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def update_area_status(area_id, status):
    """Activate or deactivate an area."""

    if status not in ("Active", "Inactive"):
        raise ValueError("Invalid area status.")

    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE Areas
            SET status = ?
            WHERE area_id = ?
            """,
            (status, area_id)
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
