
from database.db import get_connection


def add_route(route_name, description):
    """Create a new waste collection route."""

    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO Routes (route_name, description, status)
            VALUES (?, ?, ?)
            """,
            (route_name, description, "Active")
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_all_routes():
    """Retrieve all collection routes."""

    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT route_id, route_name, description, status, created_at
            FROM Routes
            ORDER BY route_id
            """
        ).fetchall()

    finally:
        connection.close()


def get_active_pickups():
    """Retrieve all active pickup locations."""

    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                pickup_id,
                pickup_name,
                area_id,
                address
            FROM Pickup_Locations
            WHERE status = 'Active'
            ORDER BY pickup_name
            """
        ).fetchall()

    finally:
        connection.close()


def get_route_pickups(route_id):
    """Retrieve pickup locations assigned to a route."""

    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                rp.route_pickup_id,
                rp.sequence_number,
                p.pickup_id,
                p.pickup_name,
                p.address
            FROM Route_Pickups rp
            JOIN Pickup_Locations p
                ON rp.pickup_id = p.pickup_id
            WHERE rp.route_id = ?
            ORDER BY rp.sequence_number
            """,
            (route_id,)
        ).fetchall()

    finally:
        connection.close()


def add_pickup_to_route(route_id, pickup_id, sequence_number):
    """Assign a pickup location to a route."""

    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO Route_Pickups
            (route_id, pickup_id, sequence_number)
            VALUES (?, ?, ?)
            """,
            (route_id, pickup_id, sequence_number)
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def update_route(route_id, route_name, description):
    """Update route information."""

    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE Routes
            SET route_name = ?, description = ?
            WHERE route_id = ?
            """,
            (route_name, description, route_id)
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def update_route_status(route_id, status):
    """Activate or deactivate a route."""

    if status not in ("Active", "Inactive"):
        raise ValueError("Invalid route status.")

    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE Routes
            SET status = ?
            WHERE route_id = ?
            """,
            (status, route_id)
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
