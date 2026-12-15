from io import BytesIO
from numbers import Integral, Real

import pandas as pd

from database.db import get_connection
from modules.reports import (
    get_collection_rows,
    get_missed_rows,
    get_recycling_rows,
)

IMPORT_COLUMNS = {
    "Pickup locations": (
        "area_name", "pickup_name", "address", "location_type",
    ),
    "Workers": ("worker_name", "phone", "shift"),
    "Recycling partners": (
        "partner_name", "contact_person", "phone", "address",
        "accepted_categories",
    ),
}


def _text(value):
    if value is None or (not isinstance(value, (list, dict)) and pd.isna(value)):
        return ""
    if isinstance(value, Integral) and not isinstance(value, bool):
        return str(int(value))
    if isinstance(value, Real) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def preview_import(uploaded_file, data_type):
    if data_type not in IMPORT_COLUMNS:
        raise ValueError("Unsupported import type.")
    try:
        uploaded_file.seek(0)
        sheets = pd.read_excel(uploaded_file, sheet_name=None, engine="openpyxl")
    except Exception as error:
        raise ValueError(f"Unable to read Excel workbook: {error}") from error
    if len(sheets) != 1:
        raise ValueError("Excel workbook must contain exactly one worksheet.")
    frame = next(iter(sheets.values()))
    frame.columns = [str(column).strip().lower() for column in frame.columns]
    required = set(IMPORT_COLUMNS[data_type])
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))
    if frame.empty:
        raise ValueError("The worksheet contains no rows.")
    frame = frame.where(pd.notna(frame), None)
    rows = frame.to_dict(orient="records")
    errors = _validate_import_rows(data_type, rows)
    return {
        "preview": frame,
        "rows": rows,
        "errors": errors,
        "valid": not errors,
    }


def _validate_import_rows(data_type, rows):
    errors = []
    connection = get_connection()
    seen = set()
    try:
        categories = {
            row["category_name"].strip().casefold(): row["category_id"]
            for row in connection.execute(
                """
                SELECT category_id, category_name FROM Waste_Categories
                WHERE recyclable_status = 1
                """
            )
        }
        areas = {
            row["area_name"].strip().casefold(): row["area_id"]
            for row in connection.execute("SELECT area_id, area_name FROM Areas")
        }
        for index, row in enumerate(rows, start=2):
            text_fields = {
                "Pickup locations": (
                    "area_name", "pickup_name", "address", "location_type",
                ),
                "Workers": ("worker_name", "shift"),
                "Recycling partners": (
                    "partner_name", "contact_person", "address",
                    "accepted_categories",
                ),
            }[data_type]
            for field in text_fields:
                value = row.get(field)
                if value is not None and not pd.isna(value) and not isinstance(value, str):
                    errors.append(f"Row {index}: {field} must contain text.")
            normalized = {
                str(key).strip().lower(): _text(value)
                for key, value in row.items()
            }
            if data_type == "Pickup locations":
                key = (normalized.get("area_name", "").casefold(),
                       normalized.get("pickup_name", "").casefold())
                if key[0] not in areas:
                    errors.append(f"Row {index}: area_name does not match an existing area.")
                for field in ("pickup_name", "address"):
                    if not normalized.get(field):
                        errors.append(f"Row {index}: {field} is required.")
                if key in seen:
                    errors.append(f"Row {index}: duplicate pickup location in this file.")
                seen.add(key)
                if key[0] in areas and connection.execute(
                    """
                    SELECT 1 FROM Pickup_Locations
                    WHERE area_id = ? AND lower(pickup_name) = lower(?)
                    """,
                    (areas[key[0]], normalized.get("pickup_name", "")),
                ).fetchone():
                    errors.append(f"Row {index}: pickup location already exists.")
            elif data_type == "Workers":
                phone = str(normalized.get("phone") or "").strip()
                key = phone.casefold()
                if not normalized.get("worker_name"):
                    errors.append(f"Row {index}: worker_name is required.")
                if not phone:
                    errors.append(f"Row {index}: phone is required.")
                if normalized.get("shift") not in ("Morning", "Afternoon", "Night"):
                    errors.append(f"Row {index}: shift must be Morning, Afternoon or Night.")
                if key in seen:
                    errors.append(f"Row {index}: duplicate phone number in this file.")
                seen.add(key)
                if phone and connection.execute(
                    "SELECT 1 FROM Workers WHERE phone = ?", (phone,)
                ).fetchone():
                    errors.append(f"Row {index}: phone number already exists.")
            else:
                name = str(normalized.get("partner_name") or "").strip()
                key = name.casefold()
                if not name:
                    errors.append(f"Row {index}: partner_name is required.")
                if key in seen:
                    errors.append(f"Row {index}: duplicate partner name in this file.")
                seen.add(key)
                if name and connection.execute(
                    "SELECT 1 FROM Recycling_Partners WHERE lower(partner_name) = lower(?)",
                    (name,),
                ).fetchone():
                    errors.append(f"Row {index}: partner name already exists.")
                accepted = [
                    item.strip().casefold()
                    for item in normalized.get("accepted_categories", "").split(",")
                    if item.strip()
                ]
                if not accepted:
                    errors.append(f"Row {index}: accepted_categories is required.")
                unknown = sorted(set(accepted) - set(categories))
                if unknown:
                    errors.append(
                        f"Row {index}: unknown or non-recyclable categories: "
                        + ", ".join(unknown)
                    )
        return errors
    finally:
        connection.close()


def commit_import(data_type, rows):
    if data_type not in IMPORT_COLUMNS:
        raise ValueError("Unsupported import type.")
    errors = _validate_import_rows(data_type, rows)
    if errors:
        raise ValueError("Import validation failed: " + " ".join(errors))
    connection = get_connection()
    try:
        inserted = 0
        if data_type == "Pickup locations":
            area_ids = {
                row["area_name"].strip().casefold(): row["area_id"]
                for row in connection.execute("SELECT area_id, area_name FROM Areas")
            }
            for row in rows:
                connection.execute(
                    """
                    INSERT INTO Pickup_Locations
                        (area_id, pickup_name, address, location_type, status)
                    VALUES (?, ?, ?, ?, 'Active')
                    """,
                    (
                        _lookup_area_id(area_ids, row["area_name"]),
                        _text(row["pickup_name"]),
                        _text(row["address"]),
                        _text(row.get("location_type")),
                    ),
                )
                inserted += 1
        elif data_type == "Workers":
            for row in rows:
                connection.execute(
                    """
                    INSERT INTO Workers (worker_name, phone, shift, status)
                    VALUES (?, ?, ?, 'Active')
                    """,
                    (
                        _text(row["worker_name"]),
                        _text(row["phone"]),
                        _text(row["shift"]),
                    ),
                )
                inserted += 1
        else:
            category_ids = {
                row["category_name"].strip().casefold(): row["category_id"]
                for row in connection.execute(
                    """
                    SELECT category_id, category_name FROM Waste_Categories
                    WHERE recyclable_status = 1
                    """
                )
            }
            for row in rows:
                accepted = [
                    item.strip().casefold()
                    for item in _text(row["accepted_categories"]).split(",")
                    if item.strip()
                ]
                connection.execute(
                    """
                    INSERT INTO Recycling_Partners
                        (partner_name, contact_person, phone, address,
                         accepted_categories, status)
                    VALUES (?, ?, ?, ?, ?, 'Active')
                    """,
                    (
                        _text(row["partner_name"]),
                        _text(row.get("contact_person")),
                        _text(row.get("phone")),
                        _text(row.get("address")),
                        ",".join(str(category_ids[item]) for item in accepted),
                    ),
                )
                inserted += 1
        connection.commit()
        return inserted
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _lookup_area_id(area_ids, area_name):
    key = _text(area_name).casefold()
    if key not in area_ids:
        raise ValueError(f"Unknown area: {_text(area_name)}")
    return area_ids[key]


def export_report(report_type, date_from=None, date_to=None):
    exports = {
        "Daily collection": get_collection_rows,
        "Monthly collection": get_collection_rows,
        "Area-wise": get_collection_rows,
        "Worker-wise": get_collection_rows,
        "Missed pickups": get_missed_rows,
        "Recycling": get_recycling_rows,
    }
    if report_type not in exports:
        raise ValueError("Unsupported export report.")
    rows = exports[report_type](date_from, date_to)
    frame = pd.DataFrame([dict(row) for row in rows])
    if report_type == "Daily collection" and not frame.empty:
        frame["collection_date"] = pd.to_datetime(frame["collection_date"])
        frame = frame.groupby("collection_date", as_index=False).agg(
            pickups=("pickup_name", "count"),
            total_weight_kg=("total_weight_kg", "sum"),
        )
    elif report_type == "Monthly collection" and not frame.empty:
        frame["collection_date"] = pd.to_datetime(frame["collection_date"])
        frame["month"] = frame["collection_date"].dt.to_period("M").astype(str)
        frame = frame.groupby("month", as_index=False).agg(
            pickups=("pickup_name", "count"),
            total_weight_kg=("total_weight_kg", "sum"),
        )
    elif report_type == "Area-wise" and not frame.empty:
        frame = frame.groupby("area_name", as_index=False).agg(
            pickups=("pickup_name", "count"),
            total_weight_kg=("total_weight_kg", "sum"),
        )
    elif report_type == "Worker-wise" and not frame.empty:
        frame = frame.groupby("worker_name", as_index=False).agg(
            pickups=("pickup_name", "count"),
            total_weight_kg=("total_weight_kg", "sum"),
        )
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        frame.to_excel(writer, index=False, sheet_name="EcoTrack Report")
    output.seek(0)
    return output.getvalue()