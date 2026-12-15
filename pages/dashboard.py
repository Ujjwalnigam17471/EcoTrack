
from datetime import date

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from config import APP_SUBTITLE
from modules.missed_pickups import get_all_missed_pickups
from modules.collections import get_all_collection_records, get_pending_pickups
from modules.escalations import get_escalations
from modules.reports import (
    get_area_summary,
    get_category_summary,
    get_collection_rows,
    get_completed_missed_summary,
    get_daily_collection_trend,
    get_dashboard_data,
    get_worker_summary,
)
from utils.helpers import require_login

user = require_login()

st.title("♻️ EcoTrack")
st.caption(APP_SUBTITLE)

if user["role"] == "Worker":
    from modules.scheduling import get_all_schedules

    st.subheader("My assigned schedules")
    schedules = get_all_schedules(worker_id=user["worker_id"])
    if schedules:
        st.dataframe(
            pd.DataFrame([dict(row) for row in schedules]),
            hide_index=True,
            width="stretch",
        )
    else:
        st.info("No schedules are currently assigned to your worker account.")
    st.subheader("Pickups awaiting my action")
    pending = get_pending_pickups(worker_id=user["worker_id"])
    if pending:
        st.dataframe(
            pd.DataFrame([dict(row) for row in pending]),
            hide_index=True,
            width="stretch",
        )
    else:
        st.info("There are no pending pickups assigned to you.")
    st.subheader("My collection activity")
    activity = get_all_collection_records(worker_id=user["worker_id"])
    if activity:
        st.dataframe(
            pd.DataFrame([dict(row) for row in activity]),
            hide_index=True,
            width="stretch",
        )
    else:
        st.info("No collection activity has been recorded for your account.")
    missed = get_all_missed_pickups(worker_id=user["worker_id"])
    st.subheader("My missed pickups")
    if missed:
        st.dataframe(pd.DataFrame([dict(row) for row in missed]),
                     hide_index=True, width="stretch")
    else:
        st.info("No missed pickups are associated with your schedules.")
    st.stop()

today = date.today()
filter_start, filter_end = st.columns(2)
with filter_start:
    date_from = st.date_input("From", today.replace(day=1), key="dashboard_from")
with filter_end:
    date_to = st.date_input("To", today, key="dashboard_to")
if date_from > date_to:
    st.error("The start date must be on or before the end date.")
    st.stop()

data = get_dashboard_data(date_from.isoformat(), date_to.isoformat())
st.subheader("Operations overview")
metric_rows = [
    [
        ("Areas", data["areas"]),
        ("Pickup locations", data["pickup_locations"]),
        ("Routes", data["routes"]),
        ("Workers", data["workers"]),
    ],
    [
        ("Scheduled pickups", data["scheduled_pickups"]),
        ("Completed pickups", data["completed_pickups"]),
        ("Missed pickups", data["missed_pickups"]),
        ("Pending escalations", data["pending_escalations"]),
    ],
    [
        ("Waste collected", f"{data['total_waste_kg']:,.2f} kg"),
        ("Recyclable identified", f"{data['recyclable_identified_kg']:,.2f} kg"),
        ("Sent to partners", f"{data['recycling_sent_kg']:,.2f} kg"),
        ("Accepted by partners", f"{data['recycling_accepted_kg']:,.2f} kg"),
    ],
]
for row in metric_rows:
    columns = st.columns(len(row))
    for column, (label, value) in zip(columns, row):
        column.metric(label, value)
st.progress(min(data["completion_percent"] / 100, 1.0))
st.caption(f"Collection completion: {data['completion_percent']:.1f}%")
st.progress(min(data["recycling_dispatch_percent"] / 100, 1.0))
st.caption(f"Recycling dispatch: {data['recycling_dispatch_percent']:.1f}%")

st.subheader("Collection and recycling insights")
charts = st.columns(2)

areas = get_area_summary(date_from.isoformat(), date_to.isoformat())
with charts[0]:
    if areas and any(row["waste_kg"] for row in areas):
        frame = pd.DataFrame([dict(row) for row in areas])
        fig, ax = plt.subplots()
        ax.bar(frame["area_name"], frame["waste_kg"], color="#2e7d32")
        ax.set_ylabel("kg")
        ax.set_title("Area-wise waste collected")
        ax.tick_params(axis="x", rotation=25)
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.info("No collection data is available for this date range.")

categories = get_category_summary(date_from.isoformat(), date_to.isoformat())
with charts[1]:
    positive = [row for row in categories if row["waste_kg"] > 0]
    if positive:
        fig, ax = plt.subplots()
        ax.pie(
            [row["waste_kg"] for row in positive],
            labels=[row["category_name"] for row in positive],
            autopct="%1.1f%%",
        )
        ax.set_title("Waste by category")
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.info("No category weights are available for this date range.")

left, right = st.columns(2)
trend = get_daily_collection_trend(date_from.isoformat(), date_to.isoformat())
with left:
    if trend:
        frame = pd.DataFrame([dict(row) for row in trend])
        fig, ax = plt.subplots()
        ax.plot(frame["collection_date"], frame["waste_kg"], marker="o",
                color="#388e3c")
        ax.set_ylabel("kg")
        ax.set_title("Daily collection trend")
        ax.tick_params(axis="x", rotation=30)
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.info("No daily collection trend is available.")

completion = get_completed_missed_summary(date_from.isoformat(), date_to.isoformat())
with right:
    if completion:
        frame = pd.DataFrame([dict(row) for row in completion])
        fig, ax = plt.subplots()
        ax.bar(frame["status"], frame["pickup_count"],
               color=["#2e7d32" if s == "Completed" else "#ef6c00"
                      for s in frame["status"]])
        ax.set_title("Completed versus missed pickups")
        ax.set_ylabel("Pickups")
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.info("No completed or missed pickups for this date range.")

recycling = [
    ("Sent", data["recycling_sent_kg"]),
    ("Accepted", data["recycling_accepted_kg"]),
    ("Rejected", data["recycling_rejected_kg"]),
]
st.subheader("Recycling quantities")
if any(value for _, value in recycling):
    fig, ax = plt.subplots()
    ax.bar([label for label, _ in recycling], [value for _, value in recycling],
           color=["#66bb6a", "#2e7d32", "#ef6c00"])
    ax.set_ylabel("kg")
    st.pyplot(fig)
    plt.close(fig)
else:
    st.info("No recycling transactions are available for this date range.")

workers = get_worker_summary(date_from.isoformat(), date_to.isoformat())
st.subheader("Worker performance")
if workers:
    worker_frame = pd.DataFrame([dict(row) for row in workers])
    if worker_frame["scheduled_pickups"].sum():
        fig, ax = plt.subplots()
        ax.bar(worker_frame["worker_name"], worker_frame["completed_pickups"],
               color="#2e7d32")
        ax.set_ylabel("Completed pickups")
        ax.tick_params(axis="x", rotation=25)
        st.pyplot(fig)
        plt.close(fig)
    st.dataframe(worker_frame, hide_index=True, width="stretch")
else:
    st.info("No worker performance data is available.")

st.subheader("Recent collection activity")
recent_collections = get_collection_rows(date_from.isoformat(), date_to.isoformat())[:8]
if recent_collections:
    st.dataframe(pd.DataFrame([dict(row) for row in recent_collections]),
                 hide_index=True, width="stretch")
else:
    st.info("No collections have been recorded for this date range.")

st.subheader("Recent missed pickups")
recent_missed = get_all_missed_pickups(
    worker_id=user["worker_id"] if user["role"] == "Worker" else None
)[:8]
if recent_missed:
    st.dataframe(pd.DataFrame([dict(row) for row in recent_missed]),
                 hide_index=True, width="stretch")
else:
    st.info("No missed pickups have been reported.")

st.subheader("Pending escalation alerts")
open_escalations = (
    get_escalations(status="Pending")
    + get_escalations(status="In Progress")
)
if open_escalations:
    st.warning(f"{len(open_escalations)} escalation(s) still need attention.")
    st.dataframe(
        pd.DataFrame([dict(row) for row in open_escalations[:8]]),
        hide_index=True,
        width="stretch",
    )
else:
    st.success("There are no unresolved escalations.")

st.caption("EcoTrack | Community waste pickup and recycling operations")
