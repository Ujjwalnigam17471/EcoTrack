
from database.db import get_connection


def add_pickup_location(area_id, pickup_name, address, location_type):
    """Register a new pickup location."""

    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO Pickup_Locations
            (area_id, pickup_name, address, location_type, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                area_id,
                pickup_name,
                address,
                location_type,
                "Active"
            )
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_all_pickup_locations():
    """Retrieve pickup locations with their area names."""

    connection = get_connection()

    try:
        locations = connection.execute(
            """
            SELECT
                p.pickup_id,
                p.area_id,
                a.area_name,
                p.pickup_name,
                p.address,
                p.location_type,
                p.status,
                p.created_at
            FROM Pickup_Locations p
            JOIN Areas a ON p.area_id = a.area_id
            ORDER BY p.pickup_id
            """
        ).fetchall()

        return locations

    finally:
        connection.close()


def get_active_areas():
    """Retrieve active community areas."""

    connection = get_connection()

    try:
        areas = connection.execute(
            """
            SELECT area_id, area_name
            FROM Areas
            WHERE status = 'Active'
            ORDER BY area_name
            """
        ).fetchall()

        return areas

    finally:
        connection.close()


def update_pickup_location(
    pickup_id,
    area_id,
    pickup_name,
    address,
    location_type
):
    """Update pickup location information."""

    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE Pickup_Locations
            SET area_id = ?,
                pickup_name = ?,
                address = ?,
                location_type = ?
            WHERE pickup_id = ?
            """,
            (
                area_id,
                pickup_name,
                address,
                location_type,
                pickup_id
            )
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def update_pickup_status(pickup_id, status):
    """Activate or deactivate a pickup location."""

    if status not in ("Active", "Inactive"):
        raise ValueError("Invalid pickup location status.")

    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE Pickup_Locations
            SET status = ?
            WHERE pickup_id = ?
            """,
            (status, pickup_id)
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
