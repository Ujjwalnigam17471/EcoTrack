import pandas as pd
import streamlit as st

from modules.escalations import (
    PRIORITIES,
    STATUSES,
    create_escalation,
    get_escalations,
    get_open_missed_pickups,
    get_supervisors,
    update_escalation,
)
from utils.helpers import require_login

require_login(("Admin", "Supervisor"))

st.title("Escalation Management")
st.caption("Assign corrective actions and preserve resolution history for missed pickups.")

create_tab, history_tab, update_tab = st.tabs(
    ["Create escalation", "Escalation history", "Update escalation"]
)

with create_tab:
    missed = get_open_missed_pickups()
    supervisors = get_supervisors()
    if not missed:
        st.info("There are no unresolved missed pickups to escalate.")
    elif not supervisors:
        st.warning("Add an active Admin or Supervisor account before assigning escalations.")
    else:
        missed_options = {
            f"#{row['missed_id']} | {row['collection_date']} | "
            f"{row['area_name']} | {row['pickup_name']} — {row['reason']}":
                row["missed_id"]
            for row in missed
        }
        supervisor_options = {
            f"{row['username']} ({row['role']})": row["user_id"]
            for row in supervisors
        }
        with st.form("create_escalation"):
            selected_missed = st.selectbox("Missed pickup", list(missed_options))
            priority = st.selectbox("Priority", PRIORITIES, index=1)
            assignee = st.selectbox("Assign to", list(supervisor_options))
            action = st.text_area("Initial corrective action")
            submitted = st.form_submit_button("Create escalation")
        if submitted:
            try:
                escalation_id = create_escalation(
                    missed_options[selected_missed],
                    supervisor_options[assignee],
                    priority,
                    action,
                )
                st.success(f"Escalation #{escalation_id} created.")
                st.rerun()
            except Exception as error:
                st.error(f"Unable to create escalation: {error}")

with history_tab:
    status_filter = st.selectbox("Filter by status", ["All", *STATUSES])
    priority_filter = st.selectbox("Filter by priority", ["All", *PRIORITIES])
    history = get_escalations(
        status=None if status_filter == "All" else status_filter,
        priority=None if priority_filter == "All" else priority_filter,
    )
    if history:
        st.dataframe(pd.DataFrame([dict(row) for row in history]),
                     hide_index=True, width="stretch")
    else:
        st.info("No escalation records match these filters.")

with update_tab:
    records = get_escalations()
    if records:
        record_options = {
            f"#{row['escalation_id']} | {row['pickup_name']} | "
            f"{row['status']} — {row['assignee']}": row
            for row in records
        }
        label = st.selectbox("Select escalation", list(record_options))
        record = record_options[label]
        with st.form("update_escalation"):
            new_status = st.selectbox(
                "Status", STATUSES, index=STATUSES.index(record["status"])
            )
            new_priority = st.selectbox(
                "Priority", PRIORITIES, index=PRIORITIES.index(record["priority"])
            )
            action_taken = st.text_area(
                "Corrective action / resolution",
                value=record["action_taken"] or "",
            )
            submitted = st.form_submit_button("Save escalation")
        if submitted:
            try:
                update_escalation(
                    record["escalation_id"],
                    new_status,
                    action_taken,
                    new_priority,
                )
                st.success("Escalation and missed-pickup status updated.")
                st.rerun()
            except Exception as error:
                st.error(f"Unable to update escalation: {error}")
    else:
        st.info("Create an escalation before updating it.")
