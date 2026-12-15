
import streamlit as st

from modules.missed_pickups import (
    get_pending_pickups,
    report_missed_pickup,
    get_all_missed_pickups,
    update_missed_pickup_status
)

st.set_page_config(
    page_title="Missed Pickup Management",
    page_icon="⚠️",
    layout="wide"
)

st.title("⚠️ Missed Pickup Management")
st.write("Report and manage missed waste collection pickups.")

tab1, tab2, tab3 = st.tabs([
    "Report Missed Pickup",
    "View Missed Pickups",
    "Update Status"
])

with tab1:
    st.subheader("Report a Missed Pickup")

    pickups = get_pending_pickups()

    if pickups:
        pickup_options = {
            f"Pickup {p['schedule_pickup_id']} - {p['pickup_name']} | "
            f"{p['route_name']} | {p['collection_date']}": p["schedule_pickup_id"]
            for p in pickups
        }

        selected_pickup = st.selectbox(
            "Select Scheduled Pickup",
            list(pickup_options.keys())
        )

        reason = st.text_area("Reason for Missed Pickup")

        if st.button("Submit Missed Pickup Report"):
            if not reason.strip():
                st.warning("Please enter a reason.")
            else:
                try:
                    report_missed_pickup(
                        pickup_options[selected_pickup],
                        reason.strip()
                    )
                    st.success("Missed pickup reported successfully!")
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
    else:
        st.info("No scheduled pickups are available to report.")

with tab2:
    st.subheader("All Missed Pickup Records")

    records = get_all_missed_pickups()

    if records:
        st.dataframe(
            [dict(record) for record in records],
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No missed pickups have been reported yet.")

with tab3:
    st.subheader("Update Missed Pickup Status")

    records = get_all_missed_pickups()

    if records:
        record_options = {
            f"Missed ID {r['missed_id']} - {r['pickup_name']} "
            f"({r['status']})": r["missed_id"]
            for r in records
        }

        selected_record = st.selectbox(
            "Select Missed Pickup",
            list(record_options.keys())
        )

        new_status = st.selectbox(
            "New Status",
            ["Open", "Under Review", "Resolved"]
        )

        if st.button("Update Missed Pickup Status"):
            update_missed_pickup_status(
                record_options[selected_record],
                new_status
            )
            st.success("Missed pickup status updated!")
            st.rerun()
    else:
        st.info("No missed pickup records available.")

st.divider()
st.caption("EcoTrack | Missed Pickup Management")
