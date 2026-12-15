from pathlib import Path

import streamlit as st

from config import APP_TITLE
from utils.auth import (
    DEMO_PASSWORD,
    DEMO_USERNAME,
    ensure_demo_account,
    get_active_user,
)
from utils.helpers import render_login

st.set_page_config(page_title=APP_TITLE, page_icon="♻️", layout="wide")
ensure_demo_account()

PAGES_DIRECTORY = Path(__file__).parent / "pages"


def _page(filename, title, icon):
    return st.Page(str(PAGES_DIRECTORY / filename), title=title, icon=icon)


def _pages_for_role(role):
    dashboard = _page("dashboard.py", "Dashboard", "🏠")
    if role == "Worker":
        return {
            "My Work": [
                dashboard,
                _page("6_Waste_Collection_Records.py", "Collection Records", "🗑️"),
                _page("7_Missed_Pickup_Management.py", "Missed Pickups", "⚠️"),
            ]
        }

    pages = {
        "Overview": [dashboard],
        "Operations": [
            _page("1_Areas_Management.py", "Areas", "🗺️"),
            _page("2_Pickup_Locations.py", "Pickup Locations", "📍"),
            _page("3_Route_Management.py", "Routes", "🛣️"),
            _page("4_Worker_Management.py", "Workers", "👷"),
            _page("5_Collection_Scheduling.py", "Scheduling", "📅"),
            _page("6_Waste_Collection_Records.py", "Collection Records", "🗑️"),
            _page("8_Waste_Categories.py", "Waste Categories", "♻️"),
        ],
        "Follow-up": [
            _page("7_Missed_Pickup_Management.py", "Missed Pickups", "⚠️"),
            _page("9_Escalations.py", "Escalations", "🚨"),
        ],
        "Recycling": [
            _page("10_Recycling_Partners.py", "Recycling Partners", "🤝"),
            _page("11_Recycling_Records.py", "Recycling Records", "♻️"),
        ],
        "Reports": [
            _page("12_Reports_Analytics.py", "Reports and Analytics", "📊"),
            _page("13_Excel_Import_Export.py", "Excel Import and Export", "📄"),
        ],
    }
    if role == "Admin":
        pages["Administration"] = [
            _page("14_User_Management.py", "User Management", "👤")
        ]
    return pages


session_user = st.session_state.get("ecotrack_user")
user = None
if isinstance(session_user, dict) and session_user.get("user_id") is not None:
    user = get_active_user(session_user["user_id"])
    if user is None:
        st.session_state.pop("ecotrack_user", None)
        st.warning("Your account is inactive. Sign in with an active account.")
else:
    st.session_state.pop("ecotrack_user", None)

if user is None:
    navigation = st.navigation(
        [st.Page(render_login, title="Sign in", icon="🔐", default=True)],
        position="hidden",
    )
elif user["role"] in ("Admin", "Supervisor", "Worker"):
    navigation = st.navigation(_pages_for_role(user["role"]), position="sidebar")
else:
    st.error("Your account has an unsupported role. Contact an Admin.")
    st.stop()

navigation.run()
