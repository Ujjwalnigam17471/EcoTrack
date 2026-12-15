import pandas as pd
import streamlit as st

from modules.recycling_partners import (
    add_partner,
    get_all_partners,
    get_categories,
    parse_accepted_categories,
    update_partner,
    update_partner_status,
)
from utils.helpers import require_login

require_login(("Admin", "Supervisor"))

st.title("Recycling Partner Management")
categories = get_categories()
category_labels = {row["category_name"]: row["category_id"] for row in categories}
add_tab, list_tab, edit_tab = st.tabs(["Add partner", "Partners", "Edit partner"])

with add_tab:
    if not category_labels:
        st.warning("Create at least one recyclable waste category first.")
    else:
        with st.form("add_recycling_partner"):
            name = st.text_input("Partner name")
            contact = st.text_input("Contact person")
            phone = st.text_input("Phone number")
            address = st.text_area("Address")
            accepted = st.multiselect("Accepted recyclable categories", list(category_labels))
            submitted = st.form_submit_button("Add partner")
        if submitted:
            try:
                partner_id = add_partner(
                    name, contact, phone, address,
                    [category_labels[label] for label in accepted],
                )
                st.success(f"Partner #{partner_id} added.")
                st.rerun()
            except Exception as error:
                st.error(f"Unable to add partner: {error}")

with list_tab:
    search = st.text_input("Search partners")
    status_filter = st.selectbox("Status", ["All", "Active", "Inactive"])
    partners = get_all_partners(
        status=None if status_filter == "All" else status_filter,
        search=search or None,
    )
    if partners:
        category_names = {
            row["category_id"]: row["category_name"] for row in categories
        }
        data = []
        for partner in partners:
            ids = parse_accepted_categories(partner["accepted_categories"])
            accepted_names = [
                category_names.get(item, str(item)) if isinstance(item, int) else item
                for item in ids
            ]
            data.append({
                "Partner ID": partner["partner_id"],
                "Partner": partner["partner_name"],
                "Contact": partner["contact_person"],
                "Phone": partner["phone"],
                "Address": partner["address"],
                "Accepted categories": ", ".join(accepted_names),
                "Status": partner["status"],
            })
        st.dataframe(pd.DataFrame(data), hide_index=True, width="stretch")
    else:
        st.info("No partners match the selected filters.")

with edit_tab:
    partners = get_all_partners()
    if not partners:
        st.info("Add a recycling partner before editing.")
    elif not category_labels:
        st.warning("No recyclable categories are available.")
    else:
        options = {
            f"{row['partner_name']} (ID {row['partner_id']})": row
            for row in partners
        }
        label = st.selectbox("Select partner", list(options))
        partner = options[label]
        old_ids = parse_accepted_categories(partner["accepted_categories"])
        defaults = [
            name for name, category_id in category_labels.items()
            if category_id in old_ids
        ]
        with st.form("edit_recycling_partner"):
            name = st.text_input("Partner name", value=partner["partner_name"])
            contact = st.text_input("Contact person", value=partner["contact_person"] or "")
            phone = st.text_input("Phone number", value=partner["phone"] or "")
            address = st.text_area("Address", value=partner["address"] or "")
            accepted = st.multiselect(
                "Accepted recyclable categories",
                list(category_labels),
                default=defaults,
            )
            submitted = st.form_submit_button("Save partner details")
        if submitted:
            try:
                update_partner(
                    partner["partner_id"], name, contact, phone, address,
                    [category_labels[item] for item in accepted],
                )
                st.success("Partner details updated.")
                st.rerun()
            except Exception as error:
                st.error(f"Unable to update partner: {error}")
        new_status = st.selectbox(
            "Partner status",
            ["Active", "Inactive"],
            index=0 if partner["status"] == "Active" else 1,
        )
        if st.button("Update partner status"):
            try:
                update_partner_status(partner["partner_id"], new_status)
                st.success("Partner status updated.")
                st.rerun()
            except Exception as error:
                st.error(f"Unable to update partner status: {error}")
