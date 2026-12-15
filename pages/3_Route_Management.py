
import streamlit as st
import pandas as pd

from modules.routes import (
    add_route,
    get_all_routes,
    get_active_pickups,
    get_route_pickups,
    add_pickup_to_route,
    update_route,
    update_route_status
)

st.set_page_config(
    page_title="Route Management | EcoTrack",
    page_icon="♻️",
    layout="wide"
)

st.title("🚛 Route Management")
st.write("Create collection routes and organize pickup locations.")

st.divider()

tab1, tab2, tab3, tab4 = st.tabs([
    "Add Route",
    "View Routes",
    "Assign Pickups",
    "Manage Routes"
])

# Retrieve database records
routes = get_all_routes()
pickups = get_active_pickups()

# TAB 1: Add Route
with tab1:
    st.subheader("Create a New Collection Route")

    with st.form("add_route_form"):

        route_name = st.text_input("Route Name")
        description = st.text_area("Route Description")

        submitted = st.form_submit_button("Create Route")

        if submitted:
            if not route_name.strip():
                st.error("Please enter a route name.")
            else:
                try:
                    add_route(
                        route_name.strip(),
                        description.strip()
                    )

                    st.success("Route created successfully!")
                    st.rerun()

                except Exception as error:
                    st.error(f"Unable to create route: {error}")


# TAB 2: View Routes
with tab2:
    st.subheader("Registered Collection Routes")

    if routes:
        route_data = []

        for route in routes:
            assigned = get_route_pickups(route["route_id"])

            route_data.append({
                "Route ID": route["route_id"],
                "Route Name": route["route_name"],
                "Description": route["description"],
                "Pickup Points": len(assigned),
                "Status": route["status"]
            })

        st.dataframe(
            pd.DataFrame(route_data),
            use_container_width=True,
            hide_index=True
        )

        st.write(f"Total routes: {len(routes)}")

        st.divider()
        st.subheader("Route Details")

        route_options = {
            f"{r['route_name']} (ID: {r['route_id']})": r
            for r in routes
        }

        selected_route_label = st.selectbox(
            "Select a route to view its pickup sequence",
            list(route_options.keys()),
            key="view_route"
        )

        selected_route = route_options[selected_route_label]

        assigned = get_route_pickups(selected_route["route_id"])

        if assigned:
            details = [
                {
                    "Sequence": p["sequence_number"],
                    "Pickup ID": p["pickup_id"],
                    "Pickup Location": p["pickup_name"],
                    "Address": p["address"]
                }
                for p in assigned
            ]

            st.dataframe(
                pd.DataFrame(details),
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No pickup locations assigned to this route.")

    else:
        st.info("No collection routes registered yet.")


# TAB 3: Assign Pickups
with tab3:
    st.subheader("Assign Pickup Locations to a Route")

    if not routes:
        st.warning("Create a route before assigning pickup locations.")

    elif not pickups:
        st.warning("Register active pickup locations first.")

    else:
        route_options = {
            f"{r['route_name']} (ID: {r['route_id']})": r
            for r in routes
            if r["status"] == "Active"
        }

        if not route_options:
            st.warning("No active routes are available.")

        else:
            selected_route_label = st.selectbox(
                "Select Collection Route",
                list(route_options.keys()),
                key="assign_route"
            )

            selected_route = route_options[selected_route_label]

            assigned = get_route_pickups(selected_route["route_id"])

            assigned_ids = {
                p["pickup_id"] for p in assigned
            }

            available_pickups = [
                p for p in pickups
                if p["pickup_id"] not in assigned_ids
            ]

            if assigned:
                st.write("Current pickup sequence:")

                for p in assigned:
                    st.write(
                        f"{p['sequence_number']}. {p['pickup_name']}"
                    )

            if not available_pickups:
                st.info("All active pickup locations are already assigned to this route.")

            else:
                pickup_options = {
                    f"{p['pickup_name']} - {p['address']}": p
                    for p in available_pickups
                }

                with st.form("assign_pickup_form"):

                    selected_pickup_label = st.selectbox(
                        "Select Pickup Location",
                        list(pickup_options.keys())
                    )

                    next_sequence = max(
                        [p["sequence_number"] for p in assigned],
                        default=0
                    ) + 1

                    sequence_number = st.number_input(
                        "Sequence Number",
                        min_value=1,
                        value=next_sequence,
                        step=1
                    )

                    assign_submitted = st.form_submit_button(
                        "Assign Pickup"
                    )

                    if assign_submitted:
                        try:
                            add_pickup_to_route(
                                selected_route["route_id"],
                                pickup_options[selected_pickup_label]["pickup_id"],
                                int(sequence_number)
                            )

                            st.success("Pickup location assigned successfully!")
                            st.rerun()

                        except Exception as error:
                            st.error(f"Unable to assign pickup: {error}")


# TAB 4: Manage Routes
with tab4:
    st.subheader("Update Route Information")

    if not routes:
        st.info("Create a route before managing it.")

    else:
        route_options = {
            f"{r['route_name']} (ID: {r['route_id']})": r
            for r in routes
        }

        selected_label = st.selectbox(
            "Select Collection Route",
            list(route_options.keys()),
            key="manage_route"
        )

        selected = route_options[selected_label]

        with st.form("update_route_form"):

            new_name = st.text_input(
                "Route Name",
                value=selected["route_name"]
            )

            new_description = st.text_area(
                "Description",
                value=selected["description"] or ""
            )

            update_submitted = st.form_submit_button("Update Route")

            if update_submitted:
                if not new_name.strip():
                    st.error("Route name cannot be empty.")
                else:
                    try:
                        update_route(
                            selected["route_id"],
                            new_name.strip(),
                            new_description.strip()
                        )

                        st.success("Route updated successfully!")
                        st.rerun()

                    except Exception as error:
                        st.error(f"Unable to update route: {error}")

        st.divider()
        st.subheader("Change Route Status")

        new_status = st.selectbox(
            "Route Status",
            ["Active", "Inactive"],
            index=0 if selected["status"] == "Active" else 1
        )

        if st.button("Update Route Status"):
            try:
                update_route_status(
                    selected["route_id"],
                    new_status
                )

                st.success("Route status updated successfully!")
                st.rerun()

            except Exception as error:
                st.error(f"Unable to update status: {error}")
