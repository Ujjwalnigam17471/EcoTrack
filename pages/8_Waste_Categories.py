import pandas as pd
import streamlit as st

from modules.waste_management import (
    add_waste_category,
    get_waste_categories,
    update_waste_category,
)
from utils.helpers import require_login

require_login(("Admin", "Supervisor"))

st.title("Waste Categories and Weights")
st.caption("Manage waste classifications. Collection weights are recorded in Waste Collection Records.")

categories = get_waste_categories()
add_tab, view_tab, edit_tab = st.tabs(["Add category", "View categories", "Edit category"])

with add_tab:
    with st.form("add_waste_category"):
        category_name = st.text_input("Category name")
        recyclable = st.checkbox("Recyclable", value=False)
        submitted = st.form_submit_button("Add category")
    if submitted:
        try:
            add_waste_category(category_name, recyclable)
            st.success("Waste category added.")
            st.rerun()
        except Exception as error:
            st.error(f"Unable to add category: {error}")

with view_tab:
    if categories:
        st.dataframe(
            pd.DataFrame([
                {
                    "Category ID": row["category_id"],
                    "Category": row["category_name"],
                    "Recyclable": "Yes" if row["recyclable_status"] else "No",
                }
                for row in categories
            ]),
            hide_index=True,
            width="stretch",
        )
    else:
        st.info("No waste categories are configured.")

with edit_tab:
    if categories:
        options = {
            f"{row['category_name']} (ID {row['category_id']})": row
            for row in categories
        }
        selected = st.selectbox("Select category", list(options))
        category = options[selected]
        with st.form("edit_waste_category"):
            new_name = st.text_input("Category name", value=category["category_name"])
            new_recyclable = st.checkbox(
                "Recyclable",
                value=bool(category["recyclable_status"]),
            )
            submitted = st.form_submit_button("Save category")
        if submitted:
            try:
                update_waste_category(
                    category["category_id"], new_name, new_recyclable
                )
                st.success("Waste category updated.")
                st.rerun()
            except Exception as error:
                st.error(f"Unable to update category: {error}")
    else:
        st.info("Add a category before editing.")
