
import hashlib
import hmac
import secrets
import sqlite3

from database.db import get_connection

PBKDF2_ITERATIONS = 310_000
PASSWORD_SCHEME = "pbkdf2_sha256"
DEMO_USERNAME = "demo"
DEMO_PASSWORD = "EcoTrackDemo1!"


def hash_password(password):
    if not isinstance(password, str) or not password:
        raise ValueError("Password cannot be empty.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return "$".join((
        PASSWORD_SCHEME,
        str(PBKDF2_ITERATIONS),
        salt.hex(),
        digest.hex(),
    ))


def ensure_demo_account():
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT 1 FROM Users WHERE username = ? COLLATE NOCASE",
            (DEMO_USERNAME,),
        ).fetchone()
        if existing:
            connection.commit()
            return False

        connection.execute(
            """
            INSERT INTO Users (username, password_hash, role, status)
            VALUES (?, ?, 'Supervisor', 'Active')
            """,
            (DEMO_USERNAME, hash_password(DEMO_PASSWORD)),
        )
        connection.commit()
        return True
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _verify_password(password, encoded_hash):
    if not isinstance(password, str) or not encoded_hash:
        return False, False
    if encoded_hash.startswith(PASSWORD_SCHEME + "$"):
        try:
            scheme, iteration_text, salt_hex, digest_hex = encoded_hash.split("$")
            iterations = int(iteration_text)
            if scheme != PASSWORD_SCHEME or iterations < 1:
                return False, False
            expected = bytes.fromhex(digest_hex)
            actual = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex),
                iterations,
            )
            return hmac.compare_digest(actual, expected), False
        except (ValueError, TypeError):
            return False, False

    legacy_digest = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(legacy_digest, encoded_hash), True


def register_user(username, password, role, worker_id=None):
    username = username.strip() if isinstance(username, str) else ""
    if not username:
        raise ValueError("Username cannot be empty.")
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("New passwords must be at least 8 characters long.")
    if role not in ("Admin", "Supervisor", "Worker"):
        raise ValueError("Invalid user role.")
    if role == "Worker" and worker_id is None:
        raise ValueError("A worker account must be linked to a worker record.")
    if role != "Worker" and worker_id is not None:
        raise ValueError("Only worker accounts can be linked to a worker record.")

    connection = get_connection()
    try:
        if connection.execute(
            "SELECT 1 FROM Users WHERE lower(username) = lower(?)",
            (username,),
        ).fetchone():
            raise ValueError("Username already exists.")
        if role == "Worker":
            worker = connection.execute(
                "SELECT 1 FROM Workers WHERE worker_id = ? AND status = 'Active'",
                (worker_id,),
            ).fetchone()
            if not worker:
                raise ValueError("Worker accounts must link to an active worker.")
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

    except sqlite3.IntegrityError as error:
        connection.rollback()
        raise ValueError(
            "Username already exists or user data is invalid."
        ) from error

    finally:
        connection.close()


def login_user(username, password):
    connection = get_connection()
    try:
        user = connection.execute(
            """
            SELECT user_id, worker_id, username, password_hash, role, status
            FROM Users
            WHERE username = ? COLLATE NOCASE
            """,
            ((username or "").strip(),)
        ).fetchone()
        if not user or user["status"] != "Active":
            return None
        if user["role"] == "Worker":
            worker = connection.execute(
                "SELECT 1 FROM Workers WHERE worker_id = ? AND status = 'Active'",
                (user["worker_id"],),
            ).fetchone()
            if not worker:
                return None
        valid, legacy = _verify_password(password, user["password_hash"])
        if not valid:
            return None
        if legacy:
            connection.execute(
                "UPDATE Users SET password_hash = ? WHERE user_id = ?",
                (hash_password(password), user["user_id"]),
            )
            connection.commit()
        return {
            "user_id": user["user_id"],
            "worker_id": user["worker_id"],
            "username": user["username"],
            "role": user["role"],
        }

    finally:
        connection.close()


def get_all_users():
    connection = get_connection()
    try:
        return connection.execute(
            """
            SELECT u.user_id, u.worker_id, u.username, u.role, u.status,
                   w.worker_name, u.created_at
            FROM Users u
            LEFT JOIN Workers w ON w.worker_id = u.worker_id
            ORDER BY u.username COLLATE NOCASE
            """
        ).fetchall()
    finally:
        connection.close()


def get_active_user(user_id):
    connection = get_connection()
    try:
        user = connection.execute(
            """
            SELECT user_id, worker_id, username, role
            FROM Users WHERE user_id = ? AND status = 'Active'
            """,
            (user_id,),
        ).fetchone()
        if not user:
            return None
        if user["role"] == "Worker":
            worker = connection.execute(
                "SELECT 1 FROM Workers WHERE worker_id = ? AND status = 'Active'",
                (user["worker_id"],),
            ).fetchone()
            if not worker:
                return None
        return dict(user)
    finally:
        connection.close()


def update_user_status(user_id, status, actor_id=None):
    if status not in ("Active", "Inactive"):
        raise ValueError("Invalid user status.")
    connection = get_connection()
    try:
        target = connection.execute(
            "SELECT role, status FROM Users WHERE user_id = ?", (user_id,)
        ).fetchone()
        if not target:
            raise ValueError("User does not exist.")
        if actor_id == user_id and status == "Inactive":
            raise ValueError("You cannot deactivate your own account.")
        if target["role"] == "Admin" and target["status"] == "Active" and status == "Inactive":
            active_admins = connection.execute(
                "SELECT COUNT(*) FROM Users WHERE role = 'Admin' AND status = 'Active'"
            ).fetchone()[0]
            if active_admins <= 1:
                raise ValueError("The last active Admin account cannot be deactivated.")
        cursor = connection.execute(
            "UPDATE Users SET status = ? WHERE user_id = ?",
            (status, user_id),
        )
        if cursor.rowcount == 0:
            raise ValueError("User does not exist.")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
