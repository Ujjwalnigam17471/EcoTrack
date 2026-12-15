
import streamlit as st
import pandas as pd

from modules.areas import (
    add_area,
    get_all_areas,
    update_area,
    update_area_status
)

st.set_page_config(
    page_title="Areas Management | EcoTrack",
    page_icon="♻️",
    layout="wide"
)

st.title("📍 Areas Management")
st.write("Add, view, update and manage community areas.")

st.divider()

# Create tabs
tab1, tab2, tab3 = st.tabs([
    "Add Area",
    "View Areas",
    "Manage Areas"
])

# TAB 1: Add Area
with tab1:
    st.subheader("Register a New Area")

    with st.form("add_area_form"):
        area_name = st.text_input("Area Name")
        description = st.text_area("Area Description")

        submitted = st.form_submit_button("Add Area")

        if submitted:
            if not area_name.strip():
                st.error("Please enter an area name.")
            else:
                try:
                    add_area(area_name.strip(), description.strip())
                    st.success("Area added successfully!")
                    st.rerun()
                except Exception as error:
                    st.error(f"Unable to add area: {error}")

# Retrieve areas
areas = get_all_areas()

# TAB 2: View Areas
with tab2:
    st.subheader("Registered Community Areas")

    if areas:
        area_data = [
            {
                "Area ID": area["area_id"],
                "Area Name": area["area_name"],
                "Description": area["description"],
                "Status": area["status"],
                "Created At": area["created_at"]
            }
            for area in areas
        ]

        st.dataframe(
            pd.DataFrame(area_data),
            use_container_width=True,
            hide_index=True
        )

        st.write(f"Total registered areas: {len(areas)}")

    else:
        st.info("No areas registered yet. Add your first area.")

# TAB 3: Manage Areas
with tab3:
    st.subheader("Update Area Details")

    if areas:
        area_options = {
            f"{area['area_name']} (ID: {area['area_id']})": area
            for area in areas
        }

        selected_label = st.selectbox(
            "Select an area",
            list(area_options.keys())
        )

        selected_area = area_options[selected_label]

        with st.form("update_area_form"):
            new_name = st.text_input(
                "Area Name",
                value=selected_area["area_name"]
            )

            new_description = st.text_area(
                "Description",
                value=selected_area["description"] or ""
            )

            update_submitted = st.form_submit_button(
                "Update Area"
            )

            if update_submitted:
                if not new_name.strip():
                    st.error("Area name cannot be empty.")
                else:
                    try:
                        update_area(
                            selected_area["area_id"],
                            new_name.strip(),
                            new_description.strip()
                        )
                        st.success("Area updated successfully!")
                        st.rerun()
                    except Exception as error:
                        st.error(f"Unable to update area: {error}")

        st.divider()
        st.subheader("Change Area Status")

        current_status = selected_area["status"]

        new_status = st.selectbox(
            "Select status",
            ["Active", "Inactive"],
            index=0 if current_status == "Active" else 1
        )

        if st.button("Update Status"):
            try:
                update_area_status(
                    selected_area["area_id"],
                    new_status
                )
                st.success("Area status updated successfully!")
                st.rerun()
            except Exception as error:
                st.error(f"Unable to update status: {error}")

    else:
        st.info("Add an area before managing it.")
