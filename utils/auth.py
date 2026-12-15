
import sqlite3
import hashlib

from config import DATABASE_PATH


# Create a password hash
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


# Register a new user
def register_user(username, password, role, worker_id=None):

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        connection.execute(
            """
            INSERT INTO Users
            (worker_id, username, password_hash, role, status)
            VALUES (?, ?, ?, ?, 'Active')
            """,
            (
                worker_id,
                username,
                hash_password(password),
                role
            )
        )

        connection.commit()
        return True

    except sqlite3.IntegrityError:
        connection.rollback()
        raise ValueError("Username already exists or user data is invalid.")

    finally:
        connection.close()


# Verify login credentials
def login_user(username, password):

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    try:
        user = connection.execute(
            """
            SELECT user_id, username, role, status
            FROM Users
            WHERE username = ?
            AND password_hash = ?
            AND status = 'Active'
            """,
            (username, hash_password(password))
        ).fetchone()

        return dict(user) if user else None

    finally:
        connection.close()
