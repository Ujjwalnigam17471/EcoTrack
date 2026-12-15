from contextlib import ExitStack
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


class NavigationTests(unittest.TestCase):
    def test_signed_out_users_only_get_sign_in(self):
        with patch("utils.auth.ensure_demo_account"):
            app = AppTest.from_file(str(APP_PATH)).run()

        self.assertFalse(app.exception)
        self.assertEqual(
            ["Sign in"],
            [page["page_name"] for page in app._registered_pages.values()],
        )
        self.assertEqual(["EcoTrack sign in"], [title.value for title in app.title])
        self.assertIn("demo", app.info[0].value)
        self.assertIn("EcoTrackDemo1!", app.info[0].value)

    def test_workers_only_get_work_pages_after_sign_in(self):
        worker = {
            "user_id": 7,
            "worker_id": 3,
            "username": "worker",
            "role": "Worker",
        }
        with ExitStack() as stack:
            stack.enter_context(patch("utils.auth.ensure_demo_account"))
            stack.enter_context(
                patch("utils.auth.get_active_user", return_value=worker)
            )
            stack.enter_context(
                patch("utils.helpers.get_active_user", return_value=worker)
            )
            stack.enter_context(
                patch("modules.scheduling.get_all_schedules", return_value=[])
            )
            stack.enter_context(
                patch(
                    "modules.collections.get_all_collection_records",
                    return_value=[],
                )
            )
            stack.enter_context(
                patch("modules.collections.get_pending_pickups", return_value=[])
            )
            stack.enter_context(
                patch(
                    "modules.missed_pickups.get_all_missed_pickups",
                    return_value=[],
                )
            )
            app = AppTest.from_file(str(APP_PATH))
            app.session_state["ecotrack_user"] = {"user_id": worker["user_id"]}
            app.run()

        self.assertFalse(app.exception)
        self.assertEqual(
            ["Dashboard", "Collection Records", "Missed Pickups"],
            [page["page_name"] for page in app._registered_pages.values()],
        )


if __name__ == "__main__":
    unittest.main()
