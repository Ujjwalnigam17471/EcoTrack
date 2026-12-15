from datetime import date

import pandas as pd
import streamlit as st

from modules.recycling_records import (
    add_recycling_record,
    get_active_partners,
    get_recyclable_categories,
    get_recyclable_stock,
    get_recycling_records,
    update_recycling_record,
)
from utils.helpers import require_login

require_login(("Admin", "Supervisor"))

st.title("Recycling Records")
categories = get_recyclable_categories()
partners = get_active_partners()
category_labels = {row["category_name"]: row["category_id"] for row in categories}
partner_labels = {row["partner_name"]: row["partner_id"] for row in partners}

stock = get_recyclable_stock()
if stock:
    st.subheader("Recyclable material availability")
    st.dataframe(pd.DataFrame([
        {
            "Category": row["category_name"],
            "Identified (kg)": row["identified_kg"],
            "Sent (kg)": row["sent_kg"],
            "Remaining (kg)": row["remaining_kg"],
        }
        for row in stock
    ]), hide_index=True, width="stretch")

create_tab, history_tab = st.tabs(["Record dispatch", "Transaction history"])
with create_tab:
    if not partners:
        st.warning("Add an active recycling partner before recording a dispatch.")
    elif not categories:
        st.warning("No recyclable waste categories are configured.")
    else:
        with st.form("add_recycling_record"):
            partner_name = st.selectbox("Recycling partner", list(partner_labels))
            category_name = st.selectbox("Waste category", list(category_labels))
            available_by_id = {row["category_id"]: row["remaining_kg"] for row in stock}
            available = available_by_id.get(category_labels[category_name], 0.0)
            st.caption(f"Available to dispatch: {available:.2f} kg")
            sent = st.number_input(
                "Quantity sent (kg)", min_value=0.01, max_value=max(available, 0.01),
                value=min(max(available, 0.01), 1.0), step=0.5,
            )
            accepted = st.number_input(
                "Quantity accepted (kg)", min_value=0.0, value=0.0, step=0.5
            )
            rejected = st.number_input(
                "Quantity rejected (kg)", min_value=0.0, value=0.0, step=0.5
            )
            dispatch_date = st.date_input("Dispatch date", value=date.today())
            remarks = st.text_area("Remarks")
            submitted = st.form_submit_button(
                "Save recycling transaction", disabled=available <= 0
            )
        if submitted:
            try:
                record_id = add_recycling_record(
                    partner_labels[partner_name],
                    category_labels[category_name],
                    sent, accepted, rejected, dispatch_date.isoformat(), remarks,
                )
                st.success(f"Recycling transaction #{record_id} recorded.")
                st.rerun()
            except Exception as error:
                st.error(f"Unable to save recycling record: {error}")

with history_tab:
    filters = st.columns(4)
    partner_filter_label = filters[0].selectbox(
        "Partner", ["All", *partner_labels.keys()], key="recycling_partner_filter"
    )
    category_filter_label = filters[1].selectbox(
        "Category", ["All", *category_labels.keys()], key="recycling_category_filter"
    )
    limit_dates = filters[2].checkbox(
        "Filter by dispatch date", value=False, key="recycling_limit_dates"
    )
    date_from = date_to = None
    if limit_dates:
        date_range = filters[3].date_input(
            "Dispatch date range",
            value=(date.today(), date.today()),
            key="recycling_date_filter",
        )
        if len(date_range) == 2:
            date_from = date_range[0].isoformat()
            date_to = date_range[1].isoformat()
    records = get_recycling_records(
        partner_id=partner_labels.get(partner_filter_label),
        category_id=category_labels.get(category_filter_label),
        date_from=date_from,
        date_to=date_to,
    )
    if records:
        st.dataframe(pd.DataFrame([dict(row) for row in records]),
                     hide_index=True, width="stretch")
        options = {
            f"#{row['recycling_id']} | {row['dispatch_date']} | {row['partner_name']}":
                row
            for row in records
        }
        selected = st.selectbox("Edit transaction", list(options))
        record = options[selected]
        active_partner_ids = {row["partner_id"] for row in partners}
        if record["partner_id"] not in active_partner_ids:
            st.info("This transaction belongs to an inactive partner and is read-only.")
        else:
            with st.form("edit_recycling_record"):
                new_partner = st.selectbox(
                    "Partner",
                    list(partner_labels),
                    index=list(partner_labels.values()).index(record["partner_id"]),
                )
                new_category = st.selectbox(
                    "Category",
                    list(category_labels),
                    index=list(category_labels.values()).index(record["category_id"]),
                )
                new_sent = st.number_input(
                    "Sent (kg)", min_value=0.01,
                    value=float(record["quantity_sent"]), step=0.5,
                )
                new_accepted = st.number_input(
                    "Accepted (kg)", min_value=0.0,
                    value=float(record["quantity_accepted"]), step=0.5,
                )
                new_rejected = st.number_input(
                    "Rejected (kg)", min_value=0.0,
                    value=float(record["quantity_rejected"]), step=0.5,
                )
                new_date = st.date_input(
                    "Dispatch date",
                    value=date.fromisoformat(record["dispatch_date"]),
                )
                new_remarks = st.text_area("Remarks", value=record["remarks"] or "")
                save = st.form_submit_button("Save transaction")
            if save:
                try:
                    update_recycling_record(
                        record["recycling_id"],
                        partner_labels[new_partner],
                        category_labels[new_category],
                        new_sent, new_accepted, new_rejected,
                        new_date.isoformat(), new_remarks,
                    )
                    st.success("Recycling transaction updated.")
                    st.rerun()
                except Exception as error:
                    st.error(f"Unable to update transaction: {error}")
    else:
        st.info("No recycling transactions match these filters.")
