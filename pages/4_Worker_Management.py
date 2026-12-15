
import streamlit as st
import pandas as pd

from modules.workers import (
    add_worker,
    get_all_workers,
    update_worker,
    update_worker_status
)

st.set_page_config(
    page_title="Worker Management | EcoTrack",
    page_icon="♻️",
    layout="wide"
)

st.title("👷 Worker Management")
st.write("Register, view and manage waste collection workers.")

st.divider()

tab1, tab2, tab3 = st.tabs([
    "Add Worker",
    "View Workers",
    "Manage Workers"
])

shifts = ["Morning", "Afternoon", "Night"]

workers = get_all_workers()


# TAB 1: Add Worker
with tab1:
    st.subheader("Register a New Collection Worker")

    with st.form("add_worker_form"):

        worker_name = st.text_input("Worker Name")
        phone = st.text_input("Phone Number")

        shift = st.selectbox(
            "Assigned Shift",
            shifts
        )

        submitted = st.form_submit_button("Register Worker")

        if submitted:
            if not worker_name.strip():
                st.error("Please enter the worker name.")

            elif not phone.strip():
                st.error("Please enter the phone number.")

            else:
                try:
                    add_worker(
                        worker_name.strip(),
                        phone.strip(),
                        shift
                    )

                    st.success("Worker registered successfully!")
                    st.rerun()

                except Exception as error:
                    st.error(f"Unable to register worker: {error}")


# TAB 2: View Workers
with tab2:
    st.subheader("Registered Collection Workers")

    if workers:
        worker_data = [
            {
                "Worker ID": worker["worker_id"],
                "Worker Name": worker["worker_name"],
                "Phone": worker["phone"],
                "Shift": worker["shift"],
                "Status": worker["status"]
            }
            for worker in workers
        ]

        st.dataframe(
            pd.DataFrame(worker_data),
            use_container_width=True,
            hide_index=True
        )

        st.write(f"Total registered workers: {len(workers)}")

        active_count = sum(
            1 for worker in workers
            if worker["status"] == "Active"
        )

        st.metric("Active Workers", active_count)

    else:
        st.info("No workers registered yet.")


# TAB 3: Manage Workers
with tab3:
    st.subheader("Update Worker Information")

    if not workers:
        st.info("Register a worker before managing records.")

    else:
        worker_options = {
            f"{worker['worker_name']} (ID: {worker['worker_id']})": worker
            for worker in workers
        }

        selected_label = st.selectbox(
            "Select Worker",
            list(worker_options.keys())
        )

        selected_worker = worker_options[selected_label]

        with st.form("update_worker_form"):

            new_name = st.text_input(
                "Worker Name",
                value=selected_worker["worker_name"]
            )

            new_phone = st.text_input(
                "Phone Number",
                value=selected_worker["phone"]
            )

            new_shift = st.selectbox(
                "Assigned Shift",
                shifts,
                index=(
                    shifts.index(selected_worker["shift"])
                    if selected_worker["shift"] in shifts
                    else 0
                )
            )

            update_submitted = st.form_submit_button(
                "Update Worker"
            )

            if update_submitted:
                if not new_name.strip() or not new_phone.strip():
                    st.error("Worker name and phone number are required.")

                else:
                    try:
                        update_worker(
                            selected_worker["worker_id"],
                            new_name.strip(),
                            new_phone.strip(),
                            new_shift
                        )

                        st.success("Worker information updated successfully!")
                        st.rerun()

                    except Exception as error:
                        st.error(f"Unable to update worker: {error}")

        st.divider()

        st.subheader("Change Worker Status")

        current_status = selected_worker["status"]

        new_status = st.selectbox(
            "Worker Status",
            ["Active", "Inactive"],
            index=0 if current_status == "Active" else 1
        )

        if st.button("Update Worker Status"):
            try:
                update_worker_status(
                    selected_worker["worker_id"],
                    new_status
                )

                st.success("Worker status updated successfully!")
                st.rerun()

            except Exception as error:
                st.error(f"Unable to update status: {error}")
