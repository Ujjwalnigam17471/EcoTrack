
from database.db import get_connection


def add_worker(worker_name, phone, shift):
    """Register a new collection worker."""

    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO Workers
            (worker_name, phone, shift, status)
            VALUES (?, ?, ?, ?)
            """,
            (worker_name, phone, shift, "Active")
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_all_workers():
    """Retrieve all registered workers."""

    connection = get_connection()

    try:
        workers = connection.execute(
            """
            SELECT
                worker_id,
                worker_name,
                phone,
                shift,
                status,
                created_at
            FROM Workers
            ORDER BY worker_id
            """
        ).fetchall()

        return workers

    finally:
        connection.close()


def update_worker(worker_id, worker_name, phone, shift):
    """Update worker information."""

    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE Workers
            SET worker_name = ?,
                phone = ?,
                shift = ?
            WHERE worker_id = ?
            """,
            (worker_name, phone, shift, worker_id)
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def update_worker_status(worker_id, status):
    """Activate or deactivate a worker."""

    if status not in ("Active", "Inactive"):
        raise ValueError("Invalid worker status.")

    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE Workers
            SET status = ?
            WHERE worker_id = ?
            """,
            (status, worker_id)
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
