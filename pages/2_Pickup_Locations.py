
import streamlit as st
import pandas as pd

from modules.pickup_locations import (
    add_pickup_location,
    get_all_pickup_locations,
    get_active_areas,
    update_pickup_location,
    update_pickup_status
)

st.set_page_config(
    page_title="Pickup Locations | EcoTrack",
    page_icon="♻️",
    layout="wide"
)

st.title("📍 Pickup Locations Management")
st.write("Register and manage community waste pickup points.")

st.divider()

tab1, tab2, tab3 = st.tabs([
    "Add Location",
    "View Locations",
    "Manage Locations"
])

# Retrieve database records
areas = get_active_areas()
locations = get_all_pickup_locations()

area_options = {
    area["area_name"]: area["area_id"]
    for area in areas
}

location_types = [
    "Residential",
    "Commercial",
    "Public Area",
    "Community Center",
    "Other"
]

# TAB 1: Add Location
with tab1:
    st.subheader("Register a New Pickup Location")

    if not areas:
        st.warning("Please register an active area first.")

    else:
        with st.form("add_location_form"):

            selected_area = st.selectbox(
                "Select Community Area",
                list(area_options.keys())
            )

            pickup_name = st.text_input("Pickup Location Name")
            address = st.text_area("Full Address")

            location_type = st.selectbox(
                "Location Type",
                location_types
            )

            submitted = st.form_submit_button(
                "Add Pickup Location"
            )

            if submitted:
                if not pickup_name.strip():
                    st.error("Please enter a pickup location name.")

                elif not address.strip():
                    st.error("Please enter the address.")

                else:
                    try:
                        add_pickup_location(
                            area_options[selected_area],
                            pickup_name.strip(),
                            address.strip(),
                            location_type
                        )

                        st.success("Pickup location added successfully!")
                        st.rerun()

                    except Exception as error:
                        st.error(f"Unable to add location: {error}")


# TAB 2: View Locations
with tab2:
    st.subheader("Registered Pickup Locations")

    if locations:
        location_data = [
            {
                "Pickup ID": location["pickup_id"],
                "Area": location["area_name"],
                "Location Name": location["pickup_name"],
                "Address": location["address"],
                "Type": location["location_type"],
                "Status": location["status"]
            }
            for location in locations
        ]

        st.dataframe(
            pd.DataFrame(location_data),
            use_container_width=True,
            hide_index=True
        )

        st.write(f"Total pickup locations: {len(locations)}")

    else:
        st.info("No pickup locations registered yet.")


# TAB 3: Manage Locations
with tab3:
    st.subheader("Update Pickup Location")

    if not locations:
        st.info("Add a pickup location before managing it.")

    else:
        location_options = {
            f"{location['pickup_name']} (ID: {location['pickup_id']})": location
            for location in locations
        }

        selected_label = st.selectbox(
            "Select Pickup Location",
            list(location_options.keys())
        )

        selected_location = location_options[selected_label]

        if not areas:
            st.warning("No active community areas available.")

        else:
            area_names = list(area_options.keys())

            current_area = selected_location["area_id"]

            current_area_name = next(
                (
                    area["area_name"]
                    for area in areas
                    if area["area_id"] == current_area
                ),
                area_names[0]
            )

            with st.form("update_location_form"):

                new_area = st.selectbox(
                    "Community Area",
                    area_names,
                    index=area_names.index(current_area_name)
                )

                new_name = st.text_input(
                    "Location Name",
                    value=selected_location["pickup_name"]
                )

                new_address = st.text_area(
                    "Address",
                    value=selected_location["address"]
                )

                new_type = st.selectbox(
                    "Location Type",
                    location_types,
                    index=(
                        location_types.index(selected_location["location_type"])
                        if selected_location["location_type"] in location_types
                        else 0
                    )
                )

                update_submitted = st.form_submit_button(
                    "Update Location"
                )

                if update_submitted:
                    if not new_name.strip() or not new_address.strip():
                        st.error("Name and address cannot be empty.")

                    else:
                        try:
                            update_pickup_location(
                                selected_location["pickup_id"],
                                area_options[new_area],
                                new_name.strip(),
                                new_address.strip(),
                                new_type
                            )

                            st.success("Pickup location updated successfully!")
                            st.rerun()

                        except Exception as error:
                            st.error(f"Unable to update location: {error}")

            st.divider()
            st.subheader("Change Location Status")

            current_status = selected_location["status"]

            new_status = st.selectbox(
                "Location Status",
                ["Active", "Inactive"],
                index=0 if current_status == "Active" else 1
            )

            if st.button("Update Location Status"):
                try:
                    update_pickup_status(
                        selected_location["pickup_id"],
                        new_status
                    )

                    st.success("Location status updated successfully!")
                    st.rerun()

                except Exception as error:
                    st.error(f"Unable to update status: {error}")
