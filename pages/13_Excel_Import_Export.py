from datetime import date
import hashlib

import streamlit as st

from modules.excel_operations import (
    IMPORT_COLUMNS,
    commit_import,
    export_report,
    preview_import,
)
from utils.helpers import require_login

require_login(("Admin", "Supervisor"))

st.title("Excel Import and Export")
import_tab, export_tab = st.tabs(["Import records", "Export reports"])

with import_tab:
    data_type = st.selectbox("Import type", list(IMPORT_COLUMNS))
    st.caption("Required columns: " + ", ".join(IMPORT_COLUMNS[data_type]))
    uploaded_file = st.file_uploader(
        "Upload one .xlsx workbook with a single worksheet",
        type=["xlsx"],
        key="ecotrack_excel_upload",
    )
    if uploaded_file:
        signature = hashlib.sha256(uploaded_file.getvalue()).hexdigest()
        signature = f"{data_type}:{uploaded_file.name}:{signature}"
        if st.button("Validate and preview", key="validate_excel"):
            try:
                result = preview_import(uploaded_file, data_type)
                st.session_state["excel_import_preview"] = {
                    "signature": signature,
                    "rows": result["rows"],
                    "errors": result["errors"],
                    "frame": result["preview"],
                }
            except Exception as error:
                st.session_state.pop("excel_import_preview", None)
                st.error(f"Unable to validate workbook: {error}")
        preview = st.session_state.get("excel_import_preview")
        if preview and preview["signature"] == signature:
            st.subheader("Preview")
            st.dataframe(preview["frame"], hide_index=True, width="stretch")
            if preview["errors"]:
                st.error("Import blocked. Correct these issues and upload the workbook again.")
                for message in preview["errors"]:
                    st.write(f"- {message}")
            else:
                st.success(f"{len(preview['rows'])} rows passed validation.")
                if st.button("Import validated rows", key="commit_excel_import"):
                    try:
                        inserted = commit_import(data_type, preview["rows"])
                        st.success(f"Imported {inserted} records. Existing data was preserved.")
                        st.session_state.pop("excel_import_preview", None)
                        st.rerun()
                    except Exception as error:
                        st.error(f"Import failed; no rows were committed: {error}")
    else:
        st.info("Choose an Excel workbook to begin.")

with export_tab:
    report_type = st.selectbox(
        "Report",
        [
            "Daily collection", "Monthly collection", "Area-wise",
            "Worker-wise", "Missed pickups", "Recycling",
        ],
    )
    columns = st.columns(2)
    start = columns[0].date_input("From", date.today().replace(day=1), key="excel_from")
    end = columns[1].date_input("To", date.today(), key="excel_to")
    if start > end:
        st.error("The start date must be on or before the end date.")
    else:
        try:
            workbook = export_report(report_type, start.isoformat(), end.isoformat())
            st.download_button(
                "Download Excel report",
                data=workbook,
                file_name=f"ecotrack-{report_type.lower().replace(' ', '-')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        except Exception as error:
            st.error(f"Unable to create report: {error}")
