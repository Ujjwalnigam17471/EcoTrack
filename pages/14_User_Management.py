import pandas as pd
import streamlit as st

from modules.workers import get_all_workers
from utils.auth import get_all_users, register_user, update_user_status
from utils.helpers import require_login

current_user = require_login(("Admin",))

st.title("User Management")
create_tab, manage_tab = st.tabs(["Create account", "Manage accounts"])

with create_tab:
    active_workers = [row for row in get_all_workers() if row["status"] == "Active"]
    with st.form("create_user_account"):
        username = st.text_input("Username")
        password = st.text_input("Temporary password", type="password")
        role = st.selectbox("Role", ["Admin", "Supervisor", "Worker"])
        worker_options = {
            f"{row['worker_name']} (ID {row['worker_id']})": row["worker_id"]
            for row in active_workers
        }
        worker_label = None
        if role == "Worker":
            if worker_options:
                worker_label = st.selectbox("Linked worker", list(worker_options))
            else:
                st.warning("Add an active worker before creating a Worker account.")
        submitted = st.form_submit_button(
            "Create account",
            disabled=role == "Worker" and not worker_options,
        )
    if submitted:
        try:
            register_user(
                username,
                password,
                role,
                worker_options[worker_label] if role == "Worker" else None,
            )
            st.success("User account created.")
            st.rerun()
        except Exception as error:
            st.error(f"Unable to create account: {error}")

with manage_tab:
    users = get_all_users()
    if users:
        st.dataframe(pd.DataFrame([
            {
                "User ID": row["user_id"],
                "Username": row["username"],
                "Role": row["role"],
                "Worker": row["worker_name"],
                "Status": row["status"],
                "Created": row["created_at"],
            }
            for row in users
        ]), hide_index=True, width="stretch")
        options = {
            f"{row['username']} ({row['role']}, {row['status']})": row
            for row in users
        }
        label = st.selectbox("Select account", list(options))
        target = options[label]
        status = st.selectbox(
            "Account status",
            ["Active", "Inactive"],
            index=0 if target["status"] == "Active" else 1,
        )
        if st.button("Update account status"):
            try:
                update_user_status(
                    target["user_id"],
                    status,
                    actor_id=current_user["user_id"],
                )
                st.success("Account status updated.")
                st.rerun()
            except Exception as error:
                st.error(f"Unable to update account status: {error}")
    else:
        st.info("No user accounts are configured.")
