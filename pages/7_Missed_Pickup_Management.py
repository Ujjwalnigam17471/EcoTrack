
import streamlit as st
import pandas as pd
from datetime import date
from modules.areas import get_all_areas
from modules.workers import get_all_workers

from modules.missed_pickups import (
    get_pending_pickups,
    report_missed_pickup,
    get_all_missed_pickups,
    update_missed_pickup_status
)
from utils.helpers import require_login

user = require_login(("Admin", "Supervisor", "Worker"))

st.title("⚠️ Missed Pickup Management")
st.write("Report and manage missed waste collection pickups.")

tab_names = ["Report Missed Pickup", "View Missed Pickups"]
if user["role"] != "Worker":
    tab_names.append("Update Status")
tabs = st.tabs(tab_names)
tab1, tab2 = tabs[:2]

with tab1:
    st.subheader("Report a Missed Pickup")

    worker_filter = user["worker_id"] if user["role"] == "Worker" else None
    pickups = get_pending_pickups(worker_filter)

    if pickups:
        pickup_options = {
            f"{p['collection_date']} | {p['area_name']} | {p['pickup_name']} | "
            f"{p['route_name']} | {p['worker_name']}":
                p["schedule_pickup_id"]
            for p in pickups
        }

        with st.form("missed_pickup_report"):
            selected_pickup = st.selectbox(
                "Select Scheduled Pickup",
                list(pickup_options.keys())
            )
            reason = st.text_area("Reason for Missed Pickup")
            submitted = st.form_submit_button("Submit Missed Pickup Report")

        if submitted:
            if not reason.strip():
                st.warning("Please enter a reason.")
            else:
                try:
                    report_missed_pickup(
                        pickup_options[selected_pickup],
                        reason.strip(),
                        worker_id=worker_filter,
                    )
                    st.success("Missed pickup reported successfully.")
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
                except Exception as error:
                    st.error(f"Unable to report missed pickup: {error}")
    else:
        st.info("No scheduled pickups are available to report.")

with tab2:
    st.subheader("Missed Pickup Records")
    all_areas = get_all_areas()
    all_workers = get_all_workers()
    filter_columns = st.columns(4)
    if user["role"] == "Worker":
        area_id = None
        worker_id = user["worker_id"]
    else:
        area_labels = {"All areas": None}
        area_labels.update({
            row["area_name"]: row["area_id"] for row in all_areas
        })
        area_id = filter_columns[0].selectbox(
            "Area", list(area_labels), key="missed_area"
        )
        area_id = area_labels[area_id]
        worker_labels = {"All workers": None}
        worker_labels.update({
            row["worker_name"]: row["worker_id"] for row in all_workers
        })
        worker_id = filter_columns[1].selectbox(
            "Worker", list(worker_labels), key="missed_worker"
        )
        worker_id = worker_labels[worker_id]
    status = filter_columns[2].selectbox(
        "Status", ["All", "Open", "Under Review", "Resolved"],
        key="missed_status_filter"
    )
    limit_dates = filter_columns[3].checkbox(
        "Filter by collection date", value=False, key="missed_limit_dates"
    )
    date_from = date_to = None
    if limit_dates:
        date_range = filter_columns[3].date_input(
            "Collection date range",
            value=(date.today(), date.today()),
            key="missed_date_range",
        )
        if len(date_range) == 2:
            date_from = date_range[0].isoformat()
            date_to = date_range[1].isoformat()
    records = get_all_missed_pickups(
        area_id=area_id,
        worker_id=worker_id,
        status=None if status == "All" else status,
        date_from=date_from,
        date_to=date_to,
    )
    search = st.text_input("Search missed pickup records", key="missed_search")
    if search:
        needle = search.casefold()
        records = [
            row for row in records
            if any(needle in str(row[column] or "").casefold()
                   for column in (
                       "pickup_name", "area_name", "route_name", "worker_name",
                       "reason", "status",
                   ))
        ]
    if records:
        st.dataframe(
            pd.DataFrame([dict(record) for record in records]),
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No missed pickups match the selected filters.")

if user["role"] != "Worker":
    with tabs[2]:
        st.subheader("Update Missed Pickup Status")
        records = get_all_missed_pickups()
        if records:
            record_options = {
                f"Missed #{row['missed_id']} — {row['pickup_name']} "
                f"({row['status']})": row["missed_id"]
                for row in records
            }
            with st.form("update_missed_status"):
                selected_record = st.selectbox(
                    "Select Missed Pickup", list(record_options)
                )
                new_status = st.selectbox(
                    "New Status", ["Open", "Under Review", "Resolved"]
                )
                submitted = st.form_submit_button("Update Status")
            if submitted:
                try:
                    update_missed_pickup_status(
                        record_options[selected_record], new_status
                    )
                    st.success("Missed pickup status updated.")
                    st.rerun()
                except Exception as error:
                    st.error(f"Unable to update status: {error}")
        else:
            st.info("No missed pickup records are available.")

st.divider()
st.caption("EcoTrack | Missed Pickup Management")
