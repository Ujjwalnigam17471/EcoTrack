
import streamlit as st
import pandas as pd

from modules.scheduling import (
    get_active_routes,
    get_active_workers,
    create_schedule,
    get_all_schedules,
    get_schedule_pickups
)

st.set_page_config(
    page_title="Collection Scheduling | EcoTrack",
    page_icon="♻️",
    layout="wide"
)

st.title("📅 Collection Scheduling")
st.write("Schedule waste collection activities and assign workers.")

st.divider()

tab1, tab2 = st.tabs([
    "Create Schedule",
    "View Schedules"
])

routes = get_active_routes()
workers = get_active_workers()
schedules = get_all_schedules()

# TAB 1: Create Schedule
with tab1:
    st.subheader("Create a New Collection Schedule")

    if not routes:
        st.warning("Register an active route first.")

    elif not workers:
        st.warning("Register an active worker first.")

    else:
        route_options = {
            route["route_name"]: route["route_id"]
            for route in routes
        }

        worker_options = {
            worker["worker_name"]: worker["worker_id"]
            for worker in workers
        }

        with st.form("create_schedule_form"):

            selected_route = st.selectbox(
                "Select Collection Route",
                list(route_options.keys())
            )

            selected_worker = st.selectbox(
                "Assign Collection Worker",
                list(worker_options.keys())
            )

            collection_date = st.date_input(
                "Collection Date"
            )

            collection_time = st.time_input(
                "Collection Time"
            )

            submitted = st.form_submit_button(
                "Create Collection Schedule"
            )

            if submitted:
                try:
                    schedule_id = create_schedule(
                        route_options[selected_route],
                        worker_options[selected_worker],
                        collection_date.isoformat(),
                        collection_time.strftime("%H:%M")
                    )

                    st.success(
                        f"Schedule created successfully! Schedule ID: {schedule_id}"
                    )

                    st.rerun()

                except Exception as error:
                    st.error(f"Unable to create schedule: {error}")


# TAB 2: View Schedules
with tab2:
    st.subheader("Registered Collection Schedules")

    if schedules:

        schedule_data = [
            {
                "Schedule ID": schedule["schedule_id"],
                "Route": schedule["route_name"],
                "Worker": schedule["worker_name"],
                "Date": schedule["collection_date"],
                "Time": schedule["collection_time"],
                "Status": schedule["status"]
            }
            for schedule in schedules
        ]

        st.dataframe(
            pd.DataFrame(schedule_data),
            use_container_width=True,
            hide_index=True
        )

        st.write(f"Total schedules: {len(schedules)}")

        st.divider()
        st.subheader("Scheduled Pickup Locations")

        schedule_options = {
            f"Schedule {s['schedule_id']} - {s['route_name']} ({s['collection_date']})": s["schedule_id"]
            for s in schedules
        }

        selected_schedule = st.selectbox(
            "Select Schedule",
            list(schedule_options.keys())
        )

        schedule_id = schedule_options[selected_schedule]

        pickups = get_schedule_pickups(schedule_id)

        if pickups:
            pickup_data = [
                {
                    "Pickup Location": p["pickup_name"],
                    "Address": p["address"],
                    "Status": p["status"]
                }
                for p in pickups
            ]

            st.dataframe(
                pd.DataFrame(pickup_data),
                use_container_width=True,
                hide_index=True
            )

        else:
            st.info("No pickup locations are assigned to this schedule.")

    else:
        st.info("No collection schedules created yet.")
