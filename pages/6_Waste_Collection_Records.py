
import streamlit as st
import pandas as pd
from utils.helpers import require_login

from modules.collections import (
    get_pending_pickups,
    get_waste_categories,
    add_collection_record,
    get_all_collection_records,
    get_collection_weights,
    add_collection_weights
)

user = require_login(("Admin", "Supervisor", "Worker"))

st.title("♻️ Waste Collection Records")
st.write("Record waste collection activities, collection status and waste weights.")

st.divider()

tab1, tab2, tab3 = st.tabs([
    "Add Collection Record",
    "View Collection Records",
    "Add Missing Waste Weights"
])

try:
    worker_filter = user["worker_id"] if user["role"] == "Worker" else None
    pending_pickups = get_pending_pickups(worker_filter)
    categories = get_waste_categories()
    records = get_all_collection_records(worker_filter)

except Exception as error:
    st.error(f"Unable to load collection data: {error}")
    st.stop()


# --------------------------------------------------
# TAB 1: ADD COLLECTION RECORD
# --------------------------------------------------

with tab1:

    st.subheader("Record a New Waste Collection")

    if not pending_pickups:

        st.info("No scheduled pickups are currently available.")

    else:

        pickup_options = {
            (
                f"Schedule {p['schedule_id']} | "
                f"{p['pickup_name']} | "
                f"{p['collection_date']} {p['collection_time']}"
            ): p["schedule_pickup_id"]
            for p in pending_pickups
        }

        with st.form("collection_record_form"):

            selected_pickup = st.selectbox(
                "Select Scheduled Pickup",
                list(pickup_options.keys())
            )

            selected_details = next(
                p for p in pending_pickups
                if p["schedule_pickup_id"] == pickup_options[selected_pickup]
            )

            st.write("**Pickup Details**")
            st.write(f"Route: {selected_details['route_name']}")
            st.write(f"Worker: {selected_details['worker_name']}")
            st.write(f"Location: {selected_details['address']}")

            status = st.selectbox(
                "Collection Status",
                [
                    "Completed",
                    "Partially Completed",
                    "Rescheduled"
                ]
            )

            st.divider()
            st.subheader("Waste Category and Weight")

            weight_inputs = {}

            if status in ["Completed", "Partially Completed"]:

                for category in categories:

                    weight_inputs[category["category_id"]] = st.number_input(
                        f"{category['category_name']} (kg)",
                        min_value=0.0,
                        value=0.0,
                        step=0.5,
                        key=f"new_weight_{category['category_id']}"
                    )

            else:

                st.info(
                    "Waste weights are not required for missed or rescheduled pickups."
                )

            remarks = st.text_area(
                "Collection Remarks",
                placeholder="Enter collection details or reasons for missed pickup..."
            )

            submitted = st.form_submit_button(
                "Save Collection Record",
                width="stretch"
            )

            if submitted:

                waste_weights = [
                    (category_id, weight)
                    for category_id, weight in weight_inputs.items()
                    if weight > 0
                ]

                try:

                    collection_id = add_collection_record(
                        pickup_options[selected_pickup],
                        status,
                        remarks,
                        waste_weights,
                        assigned_worker_id=worker_filter,
                    )

                    if collection_id is None:
                        st.success("Pickup marked for rescheduling.")
                    else:
                        st.success(
                            f"Collection record saved successfully! "
                            f"Collection ID: {collection_id}"
                        )

                    st.rerun()

                except Exception as error:

                    st.error(f"Unable to save collection record: {error}")


# --------------------------------------------------
# TAB 2: VIEW COLLECTION RECORDS
# --------------------------------------------------

with tab2:

    st.subheader("Registered Collection Records")

    if records:

        record_data = [
            {
                "Collection ID": record["collection_id"],
                "Pickup Location": record["pickup_name"],
                "Route": record["route_name"],
                "Worker": record["worker_name"],
                "Collection Date": record["collection_date"],
                "Completion Time": record["completion_time"],
                "Status": record["status"],
                "Remarks": record["remarks"]
            }
            for record in records
        ]

        st.dataframe(
            pd.DataFrame(record_data),
            width="stretch",
            hide_index=True
        )

        st.write(f"Total collection records: {len(records)}")

        st.divider()
        st.subheader("Waste Weight Details")

        record_options = {
            f"Collection {r['collection_id']} - {r['pickup_name']}": r["collection_id"]
            for r in records
        }

        selected_record = st.selectbox(
            "Select Collection Record",
            list(record_options.keys()),
            key="view_collection_record"
        )

        collection_id = record_options[selected_record]

        weights = get_collection_weights(collection_id, worker_filter)

        if weights:

            weight_data = [
                {
                    "Waste Category": item["category_name"],
                    "Weight (kg)": item["weight_kg"],
                    "Recyclable": (
                        "Yes" if item["recyclable_status"] else "No"
                    )
                }
                for item in weights
            ]

            st.dataframe(
                pd.DataFrame(weight_data),
                width="stretch",
                hide_index=True
            )

            total_weight = sum(item["weight_kg"] for item in weights)

            st.metric(
                "Total Waste Collected",
                f"{total_weight:,.2f} kg"
            )

        else:

            st.info("No waste weight details recorded for this collection.")


    else:

        st.info("No collection records have been registered yet.")


# --------------------------------------------------
# TAB 3: ADD MISSING WASTE WEIGHTS
# --------------------------------------------------

with tab3:

    st.subheader("Add Waste Weights to an Existing Collection")

    if not records:

        st.info("Create a collection record first.")

    else:

        eligible_records = [
            r for r in records
            if r["status"] in ["Completed", "Partially Completed"]
        ]

        if not eligible_records:

            st.info("No completed or partially completed records are available.")

        else:

            record_options = {
                f"Collection {r['collection_id']} - {r['pickup_name']}": r["collection_id"]
                for r in eligible_records
            }

            selected_record = st.selectbox(
                "Select Existing Collection",
                list(record_options.keys()),
                key="add_weights_record"
            )

            collection_id = record_options[selected_record]

            existing_weights = get_collection_weights(collection_id, worker_filter)

            existing_category_names = {
                item["category_name"] for item in existing_weights
            }

            st.write("**Already Recorded Weights**")

            if existing_weights:

                st.dataframe(
                    pd.DataFrame([
                        {
                            "Category": item["category_name"],
                            "Weight (kg)": item["weight_kg"]
                        }
                        for item in existing_weights
                    ]),
                    width="stretch",
                    hide_index=True
                )

            else:

                st.info("No waste weights have been entered yet.")

            remaining_categories = [
                category for category in categories
                if category["category_name"] not in existing_category_names
            ]

            if not remaining_categories:

                st.success("All waste categories have already been recorded.")

            else:

                st.divider()
                st.write("**Enter Additional Waste Weights**")

                with st.form("add_missing_weights_form"):

                    additional_weights = {}

                    for category in remaining_categories:

                        additional_weights[category["category_id"]] = st.number_input(
                            f"{category['category_name']} (kg)",
                            min_value=0.0,
                            value=0.0,
                            step=0.5,
                            key=f"additional_weight_{category['category_id']}"
                        )

                    save_weights = st.form_submit_button(
                        "Save Additional Waste Weights",
                        width="stretch"
                    )

                    if save_weights:

                        weight_list = [
                            (category_id, weight)
                            for category_id, weight in additional_weights.items()
                            if weight > 0
                        ]

                        if not weight_list:

                            st.warning("Enter at least one weight greater than zero.")

                        else:

                            try:

                                add_collection_weights(
                                    collection_id,
                                    weight_list,
                                    assigned_worker_id=worker_filter,
                                )

                                st.success(
                                    f"Waste weights added successfully to "
                                    f"Collection ID {collection_id}!"
                                )

                                st.rerun()

                            except Exception as error:

                                st.error(
                                    f"Unable to add waste weights: {error}"
                                )
