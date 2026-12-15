import hashlib
import sqlite3
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import database.db as database
from modules.collections import (
    add_collection_record,
    add_collection_weights,
    get_all_collection_records,
    get_collection_weights,
    get_pending_pickups,
)
from modules.areas import add_area, get_all_areas, update_area, update_area_status
from modules.escalations import create_escalation, get_escalations, update_escalation
from modules.excel_operations import commit_import, export_report, preview_import
from modules.missed_pickups import (
    get_all_missed_pickups,
    get_pending_pickups as get_pending_missed_pickups,
    report_missed_pickup,
    update_missed_pickup_status,
)
from modules.recycling_partners import (
    add_partner,
    update_partner,
    update_partner_status,
)
from modules.recycling_records import (
    add_recycling_record,
    get_recyclable_stock,
    get_recycling_records,
    update_recycling_record,
)
from modules.reports import get_dashboard_data
from modules.pickup_locations import add_pickup_location, get_all_pickup_locations
from modules.routes import (
    add_pickup_to_route,
    add_route,
    get_all_routes,
    get_route_pickups,
)
from modules.scheduling import create_schedule, get_all_schedules, get_schedule_pickups
from modules.workers import add_worker, get_all_workers, update_worker_status
from modules.waste_management import (
    add_waste_category,
    get_waste_categories,
    update_waste_category,
)
from utils.auth import (
    DEMO_PASSWORD,
    DEMO_USERNAME,
    ensure_demo_account,
    hash_password,
    login_user,
    register_user,
    update_user_status,
)


class EcoTrackOperationsTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "ecotrack-test.db"
        self.database_path_patch = patch.object(database, "DATABASE_PATH", self.db_path)
        self.database_path_patch.start()
        database.initialize_database(db_path=self.db_path)
        self.area_id = self._insert(
            "INSERT INTO Areas (area_name, description) VALUES (?, ?)",
            ("Test Area", "Test records"),
        )
        self.pickup_id = self._insert(
            """
            INSERT INTO Pickup_Locations (area_id, pickup_name, address, location_type)
            VALUES (?, ?, ?, ?)
            """,
            (self.area_id, "Test Gate", "Test address", "Residential"),
        )
        self.route_id = self._insert(
            "INSERT INTO Routes (route_name) VALUES (?)", ("Test Route",)
        )
        self._execute(
            """
            INSERT INTO Route_Pickups (route_id, pickup_id, sequence_number)
            VALUES (?, ?, 1)
            """,
            (self.route_id, self.pickup_id),
        )
        self.worker_id = self._insert(
            """
            INSERT INTO Workers (worker_name, phone, shift)
            VALUES (?, ?, ?)
            """,
            ("Test Worker", "5550001", "Morning"),
        )
        self.admin_id = self._insert(
            """
            INSERT INTO Users (username, password_hash, role)
            VALUES (?, ?, 'Admin')
            """,
            ("admin", hashlib.sha256(b"legacy-pass").hexdigest()),
        )
        self.categories = self._rows(
            "SELECT category_id, category_name, recyclable_status FROM Waste_Categories"
        )
        self.plastic_id = next(row["category_id"] for row in self.categories if row["category_name"] == "Plastic")
        self.paper_id = next(row["category_id"] for row in self.categories if row["category_name"] == "Paper")
        self.organic_id = next(row["category_id"] for row in self.categories if row["category_name"] == "Organic/Wet Waste")

    def tearDown(self):
        self.database_path_patch.stop()
        self.temp_dir.cleanup()

    def _connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _execute(self, sql, params=()):
        connection = self._connect()
        try:
            connection.execute(sql, params)
            connection.commit()
            return connection.execute("SELECT last_insert_rowid()").fetchone()[0]
        finally:
            connection.close()

    def _insert(self, sql, params=()):
        return self._execute(sql, params)

    def _rows(self, sql, params=()):
        connection = self._connect()
        try:
            return connection.execute(sql, params).fetchall()
        finally:
            connection.close()

    def _schedule(self, day):
        return create_schedule(self.route_id, self.worker_id, day, "09:00")

    def test_schema_initialization_and_foreign_key_integrity(self):
        database.initialize_database(db_path=self.db_path)
        connection = self._connect()
        try:
            tables = {
                row["name"] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' "
                    "AND name NOT LIKE 'sqlite_%'"
                )
            }
            self.assertEqual(len(tables), 15)
            self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])
            indexes = {
                row["name"] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'index'"
                )
            }
            self.assertIn("idx_schedule_pickup_status", indexes)
            self.assertIn("idx_escalation_status_missed", indexes)
            self.assertIn("idx_recycling_partner_category", indexes)
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM Areas").fetchone()[0], 1
            )
        finally:
            connection.close()

    def test_collection_weights_and_dashboard_calculations(self):
        schedule_id = self._schedule("2026-12-10")
        schedule_pickup_id = self._rows(
            "SELECT schedule_pickup_id FROM Schedule_Pickups WHERE schedule_id = ?",
            (schedule_id,),
        )[0]["schedule_pickup_id"]
        collection_id = add_collection_record(
            schedule_pickup_id,
            "Completed",
            "Collected",
            [(self.plastic_id, 4), (self.paper_id, 1)],
        )
        self.assertEqual(len(get_collection_weights(collection_id)), 2)
        self.assertEqual(len(get_all_collection_records()), 1)
        dashboard = get_dashboard_data("2026-12-10", "2026-12-10")
        self.assertEqual(dashboard["scheduled_pickups"], 1)
        self.assertEqual(dashboard["completed_pickups"], 1)
        self.assertEqual(dashboard["total_waste_kg"], 5)
        self.assertEqual(dashboard["recyclable_identified_kg"], 5)
        self.assertEqual(dashboard["completion_percent"], 100)
        add_collection_weights(collection_id, [(self.organic_id, 2)])
        self.assertEqual(len(get_collection_weights(collection_id)), 3)
        with self.assertRaisesRegex(ValueError, "already has a weight"):
            add_collection_weights(collection_id, [(self.plastic_id, 1)])

    def test_existing_master_data_modules(self):
        add_area("Second Area", "Service extension")
        area_id = next(
            row["area_id"] for row in get_all_areas()
            if row["area_name"] == "Second Area"
        )
        update_area(area_id, "Second Area Updated", "Updated description")
        update_area_status(area_id, "Inactive")
        self.assertEqual(
            next(row for row in get_all_areas() if row["area_id"] == area_id)["status"],
            "Inactive",
        )
        add_pickup_location(self.area_id, "Second Gate", "Second address", "Public Area")
        pickup_id = next(
            row["pickup_id"] for row in get_all_pickup_locations()
            if row["pickup_name"] == "Second Gate"
        )
        add_route("Second Route", "Route description")
        route_id = next(
            row["route_id"] for row in get_all_routes()
            if row["route_name"] == "Second Route"
        )
        add_pickup_to_route(route_id, pickup_id, 1)
        self.assertEqual(len(get_route_pickups(route_id)), 1)
        add_worker("Second Worker", "5550003", "Afternoon")
        worker_id = next(
            row["worker_id"] for row in get_all_workers()
            if row["worker_name"] == "Second Worker"
        )
        update_worker_status(worker_id, "Inactive")
        self.assertEqual(
            next(row for row in get_all_workers() if row["worker_id"] == worker_id)["status"],
            "Inactive",
        )
        category_id = add_waste_category("Batteries", True)
        update_waste_category(category_id, "Batteries and cells", True)
        category = next(
            row for row in get_waste_categories()
            if row["category_id"] == category_id
        )
        self.assertEqual(category["category_name"], "Batteries and cells")

    def test_rescheduling_keeps_pickup_available_without_duplicate_record(self):
        schedule_id = self._schedule("2026-12-10")
        schedule_pickup_id = get_schedule_pickups(schedule_id)[0]["schedule_pickup_id"]
        with self.assertRaisesRegex(ValueError, "assigned to you"):
            add_collection_record(
                schedule_pickup_id, "Completed", "", [(self.plastic_id, 1)],
                assigned_worker_id=99999,
            )
        result = add_collection_record(
            schedule_pickup_id,
            "Rescheduled",
            "Vehicle unavailable",
            [],
            assigned_worker_id=self.worker_id,
        )
        self.assertIsNone(result)
        self.assertEqual(
            get_pending_pickups(worker_id=self.worker_id)[0]["schedule_pickup_id"],
            schedule_pickup_id,
        )
        self.assertEqual(get_pending_pickups(worker_id=99999), [])
        self.assertEqual(get_all_collection_records(), [])
        self.assertEqual(len(get_all_schedules(worker_id=self.worker_id)), 1)

    def test_schedule_status_reflects_all_pickups(self):
        add_pickup_location(
            self.area_id, "Second Gate", "Second address", "Residential"
        )
        second_pickup = next(
            row["pickup_id"] for row in get_all_pickup_locations()
            if row["pickup_name"] == "Second Gate"
        )
        add_pickup_to_route(self.route_id, second_pickup, 2)
        schedule_id = self._schedule("2026-12-17")
        pickups = get_schedule_pickups(schedule_id)
        add_collection_record(
            pickups[0]["schedule_pickup_id"],
            "Completed",
            "",
            [(self.plastic_id, 1)],
        )
        status = self._rows(
            "SELECT status FROM Schedules WHERE schedule_id = ?", (schedule_id,)
        )[0]["status"]
        self.assertEqual(status, "In Progress")
        report_missed_pickup(pickups[1]["schedule_pickup_id"], "Road closure")
        status = self._rows(
            "SELECT status FROM Schedules WHERE schedule_id = ?", (schedule_id,)
        )[0]["status"]
        self.assertEqual(status, "Partially Completed")

    def test_missed_pickup_visibility_duplicate_protection_and_status(self):
        schedule_id = self._schedule("2026-12-11")
        schedule_pickup_id = self._rows(
            "SELECT schedule_pickup_id FROM Schedule_Pickups WHERE schedule_id = ?",
            (schedule_id,),
        )[0]["schedule_pickup_id"]
        report_missed_pickup(schedule_pickup_id, "Vehicle issue")
        records = get_all_missed_pickups(area_id=self.area_id)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["area_name"], "Test Area")
        self.assertEqual(records[0]["reason"], "Vehicle issue")
        self.assertEqual(get_pending_missed_pickups(), [])
        self.assertEqual(
            self._rows(
                "SELECT status FROM Schedule_Pickups WHERE schedule_pickup_id = ?",
                (schedule_pickup_id,),
            )[0]["status"],
            "Missed",
        )
        with self.assertRaisesRegex(ValueError, "status"):
            report_missed_pickup(schedule_pickup_id, "Duplicate")

    def test_completed_pickup_cannot_be_reported_as_missed(self):
        schedule_id = self._schedule("2026-12-12")
        schedule_pickup_id = self._rows(
            "SELECT schedule_pickup_id FROM Schedule_Pickups WHERE schedule_id = ?",
            (schedule_id,),
        )[0]["schedule_pickup_id"]
        add_collection_record(
            schedule_pickup_id, "Completed", "", [(self.plastic_id, 1)]
        )
        with self.assertRaisesRegex(ValueError, "status"):
            report_missed_pickup(schedule_pickup_id, "Not applicable")

    def test_cancelled_schedule_cannot_be_recorded_or_reported(self):
        schedule_id = self._schedule("2026-12-12")
        schedule_pickup_id = get_schedule_pickups(schedule_id)[0]["schedule_pickup_id"]
        connection = self._connect()
        try:
            connection.execute(
                "UPDATE Schedules SET status = 'Cancelled' WHERE schedule_id = ?",
                (schedule_id,),
            )
            connection.commit()
        finally:
            connection.close()
        with self.assertRaisesRegex(ValueError, "not open"):
            add_collection_record(
                schedule_pickup_id, "Completed", "", [(self.plastic_id, 1)]
            )
        with self.assertRaisesRegex(ValueError, "not open"):
            report_missed_pickup(schedule_pickup_id, "Cancelled route")

    def test_escalation_history_resolution_and_assignee_validation(self):
        schedule_id = self._schedule("2026-12-13")
        schedule_pickup_id = self._rows(
            "SELECT schedule_pickup_id FROM Schedule_Pickups WHERE schedule_id = ?",
            (schedule_id,),
        )[0]["schedule_pickup_id"]
        report_missed_pickup(schedule_pickup_id, "Vehicle issue")
        missed_id = get_all_missed_pickups()[0]["missed_id"]
        with self.assertRaisesRegex(ValueError, "active Admin or Supervisor"):
            create_escalation(missed_id, 99999, "High")
        first = create_escalation(missed_id, self.admin_id, "High", "Call vendor")
        second = create_escalation(missed_id, self.admin_id, "Medium")
        self.assertEqual(len(get_escalations(missed_id=missed_id)), 2)
        with self.assertRaisesRegex(ValueError, "must remain Under Review"):
            update_missed_pickup_status(missed_id, "Open")
        update_escalation(first, "Resolved", "Vehicle repaired")
        self.assertEqual(
            self._rows("SELECT status FROM Missed_Pickups WHERE missed_id = ?", (missed_id,))[0]["status"],
            "Under Review",
        )
        update_escalation(second, "Resolved", "Route cleared")
        self.assertEqual(
            self._rows("SELECT status FROM Missed_Pickups WHERE missed_id = ?", (missed_id,))[0]["status"],
            "Resolved",
        )
        self.assertTrue(
            self._rows(
                "SELECT resolution_date FROM Escalations WHERE escalation_id = ?",
                (second,),
            )[0]["resolution_date"]
        )

    def test_recycling_validations_and_unconfirmed_quantity(self):
        schedule_id = self._schedule("2026-12-14")
        schedule_pickup_id = self._rows(
            "SELECT schedule_pickup_id FROM Schedule_Pickups WHERE schedule_id = ?",
            (schedule_id,),
        )[0]["schedule_pickup_id"]
        add_collection_record(
            schedule_pickup_id, "Completed", "", [(self.plastic_id, 5)]
        )
        partner_id = add_partner(
            "Recycler", "Contact", "5551234", "Address", [self.plastic_id]
        )
        update_partner(
            partner_id, "Recycler Updated", "New Contact", "5552345",
            "New Address", [self.plastic_id],
        )
        update_partner_status(partner_id, "Inactive")
        update_partner_status(partner_id, "Active")
        record_id = add_recycling_record(
            partner_id, self.plastic_id, 3, 2, 0.5, "2026-12-15", "Dispatch"
        )
        self.assertEqual(
            get_recycling_records()[0]["quantity_unconfirmed"], 0.5
        )
        plastic_stock = next(
            row for row in get_recyclable_stock()
            if row["category_id"] == self.plastic_id
        )
        self.assertEqual(plastic_stock["remaining_kg"], 2)
        with self.assertRaisesRegex(ValueError, "cannot exceed"):
            add_recycling_record(
                partner_id, self.plastic_id, 1, 0.7, 0.4, "2026-12-15"
            )
        with self.assertRaisesRegex(ValueError, "Only recyclable"):
            add_recycling_record(
                partner_id, self.organic_id, 1, 0, 0, "2026-12-15"
            )
        with self.assertRaisesRegex(ValueError, "remains available"):
            add_recycling_record(
                partner_id, self.plastic_id, 3, 0, 0, "2026-12-15"
            )
        self.assertEqual(
            self._rows(
                "SELECT COUNT(*) FROM Recycling_Records WHERE recycling_id = ?",
                (record_id,),
            )[0][0],
            1,
        )
        update_recycling_record(
            record_id, partner_id, self.plastic_id, 4, 3, 0.5,
            "2026-12-16", "Updated response",
        )
        self.assertEqual(
            get_recycling_records()[0]["quantity_unconfirmed"], 0.5
        )

    def test_excel_preview_import_and_export(self):
        workbook = BytesIO()
        with pd.ExcelWriter(workbook, engine="openpyxl") as writer:
            pd.DataFrame(
                [{"worker_name": "Imported Worker", "phone": "5550002", "shift": "Night"}]
            ).to_excel(writer, index=False)
        workbook.seek(0)
        result = preview_import(workbook, "Workers")
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(commit_import("Workers", result["rows"]), 1)
        self.assertEqual(
            self._rows("SELECT COUNT(*) FROM Workers")[0][0], 2
        )
        exported = export_report("Daily collection", "2026-12-01", "2026-12-31")
        self.assertTrue(exported.startswith(b"PK"))

    def test_excel_duplicate_and_foreign_key_validation(self):
        workbook = BytesIO()
        with pd.ExcelWriter(workbook, engine="openpyxl") as writer:
            pd.DataFrame(
                [
                    {
                        "area_name": "Unknown Area",
                        "pickup_name": "New Gate",
                        "address": "Address",
                        "location_type": "Residential",
                    }
                ]
            ).to_excel(writer, index=False)
        workbook.seek(0)
        result = preview_import(workbook, "Pickup locations")
        self.assertFalse(result["valid"])
        self.assertTrue(any("area_name" in error for error in result["errors"]))
        with self.assertRaisesRegex(ValueError, "validation failed"):
            commit_import("Pickup locations", result["rows"])
        self.assertEqual(self._rows("SELECT COUNT(*) FROM Pickup_Locations")[0][0], 1)

    def test_excel_partner_import_resolves_recyclable_categories(self):
        workbook = BytesIO()
        with pd.ExcelWriter(workbook, engine="openpyxl") as writer:
            pd.DataFrame(
                [{
                    "partner_name": "Imported Recycler",
                    "contact_person": "Contact",
                    "phone": "5550004",
                    "address": "Address",
                    "accepted_categories": "Plastic, Paper",
                }]
            ).to_excel(writer, index=False)
        workbook.seek(0)
        result = preview_import(workbook, "Recycling partners")
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(
            commit_import("Recycling partners", result["rows"]), 1
        )

    def test_legacy_password_upgrade_and_role_validation(self):
        user = login_user("admin", "legacy-pass")
        self.assertEqual(user["role"], "Admin")
        password_hash = self._rows(
            "SELECT password_hash FROM Users WHERE user_id = ?", (self.admin_id,)
        )[0]["password_hash"]
        self.assertTrue(password_hash.startswith("pbkdf2_sha256$"))
        self.assertIsNone(login_user("admin", "wrong"))
        register_user("supervisor", "new-pass", "Supervisor")
        self.assertTrue(
            self._rows(
                "SELECT password_hash FROM Users WHERE username = 'supervisor'"
            )[0]["password_hash"].startswith("pbkdf2_sha256$")
        )
        with self.assertRaisesRegex(ValueError, "last active Admin"):
            update_user_status(self.admin_id, "Inactive", actor_id=999)
        self.assertEqual(len(hash_password("new-pass").split("$")), 4)

    def test_demo_account_is_created_once_without_changing_admin(self):
        admin_before = self._rows(
            "SELECT password_hash FROM Users WHERE user_id = ?", (self.admin_id,)
        )[0]["password_hash"]

        self.assertTrue(ensure_demo_account())
        self.assertFalse(ensure_demo_account())
        demo_user = login_user(DEMO_USERNAME, DEMO_PASSWORD)
        self.assertEqual(demo_user["role"], "Supervisor")
        self.assertEqual(
            self._rows(
                "SELECT password_hash FROM Users WHERE user_id = ?", (self.admin_id,)
            )[0]["password_hash"],
            admin_before,
        )

    def test_worker_account_requires_and_tracks_an_active_worker(self):
        register_user("field-worker", "field-pass", "Worker", self.worker_id)
        user = login_user("field-worker", "field-pass")
        self.assertEqual(user["worker_id"], self.worker_id)
        update_worker_status(self.worker_id, "Inactive")
        self.assertIsNone(login_user("field-worker", "field-pass"))
        with self.assertRaisesRegex(ValueError, "active worker"):
            register_user("unlinked-worker", "field-pass", "Worker", 99999)


if __name__ == "__main__":
    unittest.main()
