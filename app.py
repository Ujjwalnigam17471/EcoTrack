
import streamlit as st
import sqlite3

from config import APP_TITLE, APP_SUBTITLE, DATABASE_PATH

# Page configuration
st.set_page_config(
    page_title=APP_TITLE,
    page_icon="♻️",
    layout="wide"
)

# Database connection and dashboard data
def get_dashboard_data():

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        total_areas = connection.execute(
            "SELECT COUNT(*) FROM Areas"
        ).fetchone()[0]

        total_pickups = connection.execute(
            "SELECT COUNT(*) FROM Pickup_Locations"
        ).fetchone()[0]

        total_workers = connection.execute(
            "SELECT COUNT(*) FROM Workers"
        ).fetchone()[0]

        total_waste = connection.execute(
            "SELECT COALESCE(SUM(weight_kg), 0) FROM Waste_Weights"
        ).fetchone()[0]

        return total_areas, total_pickups, total_workers, total_waste

    finally:
        connection.close()


# Application heading
st.title("♻️ EcoTrack")
st.subheader(APP_SUBTITLE)

st.divider()

# Welcome section
st.header("Welcome to EcoTrack")

st.write(
    "EcoTrack is a Community Waste Pickup and Recycling "
    "Operations Management System."
)

st.info(
    "Manage pickup locations, routes, workers, schedules, "
    "waste collections, recycling activities and reports "
    "from one centralized platform."
)

# Dashboard overview
st.subheader("System Overview")

try:
    areas, pickups, workers, waste = get_dashboard_data()

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Total Areas", areas)

    with col2:
        st.metric("Pickup Locations", pickups)

    with col3:
        st.metric("Total Workers", workers)

    with col4:
        st.metric("Waste Collected", f"{waste:,.2f} kg")

except sqlite3.Error as error:
    st.error(f"Database error: {error}")

st.divider()

st.caption("EcoTrack | Community Waste Management System")
