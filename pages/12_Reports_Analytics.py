from datetime import date

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from modules.reports import (
    get_area_summary,
    get_category_summary,
    get_collection_rows,
    get_collection_vs_recycling,
    get_completed_missed_summary,
    get_daily_collection_trend,
    get_escalation_rows,
    get_missed_rows,
    get_recycling_rows,
    get_worker_summary,
)
from utils.helpers import require_login

require_login(("Admin", "Supervisor"))

st.title("Reports and Analytics")
range_columns = st.columns(2)
with range_columns[0]:
    date_from = st.date_input("From", date.today().replace(day=1), key="reports_from")
with range_columns[1]:
    date_to = st.date_input("To", date.today(), key="reports_to")
if date_from > date_to:
    st.error("The start date must be on or before the end date.")
    st.stop()
start, end = date_from.isoformat(), date_to.isoformat()

areas = get_area_summary(start, end)
categories = get_category_summary(start, end)
trend = get_daily_collection_trend(start, end)
completion = get_completed_missed_summary(start, end)
workers = get_worker_summary(start, end)
dashboard = get_collection_vs_recycling(start, end)

st.subheader("Key measures")
metrics = st.columns(5)
metrics[0].metric("Collected", f"{dashboard['total_collected_kg']:,.2f} kg")
metrics[1].metric("Recyclable identified", f"{dashboard['recyclable_identified_kg']:,.2f} kg")
metrics[2].metric("Sent", f"{dashboard['sent_kg']:,.2f} kg")
metrics[3].metric("Accepted", f"{dashboard['accepted_kg']:,.2f} kg")
metrics[4].metric("Rejected", f"{dashboard['rejected_kg']:,.2f} kg")
st.caption(
    f"Unconfirmed recycling quantity: {dashboard['unconfirmed_kg']:,.2f} kg · "
    f"Dispatch percentage: {dashboard['dispatch_percent']:.1f}%"
)

charts = st.columns(2)
with charts[0]:
    if areas and any(row["waste_kg"] for row in areas):
        frame = pd.DataFrame([dict(row) for row in areas])
        fig, ax = plt.subplots()
        ax.bar(frame["area_name"], frame["waste_kg"], color="#2e7d32")
        ax.set_title("Area-wise waste collection")
        ax.set_ylabel("kg")
        ax.tick_params(axis="x", rotation=25)
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.info("No area-wise collection data for this date range.")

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
        st.info("No waste weights are available for the selected range.")

charts = st.columns(2)
with charts[0]:
    if trend:
        frame = pd.DataFrame([dict(row) for row in trend])
        fig, ax = plt.subplots()
        ax.plot(frame["collection_date"], frame["waste_kg"], marker="o",
                color="#388e3c")
        ax.set_title("Daily collection trend")
        ax.set_ylabel("kg")
        ax.tick_params(axis="x", rotation=30)
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.info("No daily collection data for the selected range.")

with charts[1]:
    if completion:
        frame = pd.DataFrame([dict(row) for row in completion])
        fig, ax = plt.subplots()
        ax.bar(frame["status"], frame["pickup_count"],
               color=["#2e7d32" if value == "Completed" else "#ef6c00"
                      for value in frame["status"]])
        ax.set_title("Completed versus missed pickups")
        ax.set_ylabel("Pickups")
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.info("No completed or missed pickups for the selected range.")

recycling = get_recycling_rows(start, end)
if recycling:
    recycling_frame = pd.DataFrame([dict(row) for row in recycling])
    recycling_totals = recycling_frame[
        ["quantity_sent", "quantity_accepted", "quantity_rejected"]
    ].sum()
    fig, ax = plt.subplots()
    ax.bar(
        ["Sent", "Accepted", "Rejected"],
        [
            recycling_totals["quantity_sent"],
            recycling_totals["quantity_accepted"],
            recycling_totals["quantity_rejected"],
        ],
        color=["#66bb6a", "#2e7d32", "#ef6c00"],
    )
    ax.set_title("Recycling quantities")
    ax.set_ylabel("kg")
    st.pyplot(fig)
    plt.close(fig)
else:
    st.info("No recycling transactions for the selected range.")

if workers:
    worker_frame = pd.DataFrame([dict(row) for row in workers])
    fig, ax = plt.subplots()
    ax.bar(worker_frame["worker_name"], worker_frame["completed_pickups"],
           color="#2e7d32")
    ax.set_title("Worker performance")
    ax.set_ylabel("Completed pickups")
    ax.tick_params(axis="x", rotation=25)
    st.pyplot(fig)
    plt.close(fig)
else:
    st.info("No worker performance data for the selected range.")

st.subheader("Detailed reports")
daily_tab, weekly_tab, monthly_tab, area_tab, worker_tab, missed_tab, escalation_tab, recycling_tab = st.tabs(
    [
        "Daily", "Weekly", "Monthly", "Area-wise", "Worker-wise",
        "Missed pickups", "Escalations", "Recycling",
    ]
)

collections = get_collection_rows(start, end)
collection_frame = pd.DataFrame([dict(row) for row in collections])
if not collection_frame.empty:
    collection_frame["collection_date"] = pd.to_datetime(
        collection_frame["collection_date"]
    )
with daily_tab:
    if not collection_frame.empty:
        st.dataframe(
            collection_frame.groupby("collection_date", as_index=False).agg(
                pickups=("pickup_name", "count"),
                waste_kg=("total_weight_kg", "sum"),
            ),
            hide_index=True,
            width="stretch",
        )
    else:
        st.info("No daily collection records.")
with weekly_tab:
    if not collection_frame.empty:
        weekly = collection_frame.copy()
        weekly["week"] = weekly["collection_date"].dt.to_period("W").astype(str)
        st.dataframe(
            weekly.groupby("week", as_index=False).agg(
                pickups=("pickup_name", "count"),
                waste_kg=("total_weight_kg", "sum"),
            ),
            hide_index=True,
            width="stretch",
        )
    else:
        st.info("No weekly collection records.")
with monthly_tab:
    if not collection_frame.empty:
        monthly = collection_frame.copy()
        monthly["month"] = monthly["collection_date"].dt.to_period("M").astype(str)
        st.dataframe(
            monthly.groupby("month", as_index=False).agg(
                pickups=("pickup_name", "count"),
                waste_kg=("total_weight_kg", "sum"),
            ),
            hide_index=True,
            width="stretch",
        )
    else:
        st.info("No monthly collection records.")
with area_tab:
    if areas:
        st.dataframe(pd.DataFrame([dict(row) for row in areas]),
                     hide_index=True, width="stretch")
    else:
        st.info("No area records.")
with worker_tab:
    if workers:
        st.dataframe(pd.DataFrame([dict(row) for row in workers]),
                     hide_index=True, width="stretch")
    else:
        st.info("No worker records.")
with missed_tab:
    missed = get_missed_rows(start, end)
    if missed:
        st.dataframe(pd.DataFrame([dict(row) for row in missed]),
                     hide_index=True, width="stretch")
    else:
        st.info("No missed pickups in this date range.")
with escalation_tab:
    escalations = get_escalation_rows(start, end)
    if escalations:
        st.dataframe(pd.DataFrame([dict(row) for row in escalations]),
                     hide_index=True, width="stretch")
    else:
        st.info("No escalations in this date range.")
with recycling_tab:
    if recycling:
        st.dataframe(recycling_frame, hide_index=True, width="stretch")
    else:
        st.info("No recycling records in this date range.")
