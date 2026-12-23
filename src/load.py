"""Turn a raw tracker workbook into a dataframe the chat can query."""

from __future__ import annotations

import re
from io import BytesIO
from pathlib import Path

import pandas as pd

from src.rca_label_normalize import normalize_root_cause_label
from src.schema import BRIEF_COLUMNS, FILTER_COLUMNS, LOOKUP_COLUMNS

EXCEL_EPOCH = pd.Timestamp("1899-12-30")

MFD_INVENTORY_FILENAME = "IFT_MFD_Inventory.xlsx"

CANONICAL_VENDORS = ("Famika", "Mandau", "Lintasarta", "Sentratel")
_VENDOR_CANONICAL_MAP = {name.casefold(): name for name in CANONICAL_VENDORS}

MFD_INVENTORY_COLUMNS = (
    "Unique_ID",
    "FOA_System_Key",
    "Link_ID",
    "Zone",
    "Circle",
    "Vendor_MS",
    "Region",
)


def load_excel(source: str | Path | BytesIO | bytes) -> pd.DataFrame:
    if isinstance(source, bytes):
        source = BytesIO(source)
    frame = pd.read_excel(source, sheet_name=0, engine="openpyxl")
    return clean_frame(frame)


def default_mfd_inventory_path() -> Path:
    """`IFT_MFD_Inventory.xlsx` next to `app.py` / project root (same folder as default tracker)."""
    return Path(__file__).resolve().parent.parent / MFD_INVENTORY_FILENAME


def load_mfd_inventory(source: str | Path | None = None) -> pd.DataFrame | None:
    """Load MFD link inventory; return None if the workbook is missing."""
    path = default_mfd_inventory_path() if source is None else Path(source)
    if not path.is_file():
        return None
    frame = pd.read_excel(path, sheet_name=0, engine="openpyxl")
    return clean_mfd_frame(frame)


def clean_mfd_frame(frame: pd.DataFrame) -> pd.DataFrame:
    data = frame.copy()
    data.columns = [str(name).strip() for name in data.columns]
    if "Year" in data.columns:
        data["Year"] = pd.to_numeric(data["Year"], errors="coerce").astype("Int64")
    for column in MFD_INVENTORY_COLUMNS:
        if column in data.columns:
            data[column] = data[column].apply(_clean_text)
    if "Zone" in data.columns:
        data["Zone"] = data["Zone"].map(_normalize_mfd_zone)
    data = data.dropna(how="all")
    return data.reset_index(drop=True)


def clean_frame(frame: pd.DataFrame) -> pd.DataFrame:
    data = frame.copy()
    data.columns = [str(name).strip() for name in data.columns]

    if "Date" in data.columns:
        data["Date"] = _excel_dates(data["Date"])
    if "MTTR_NSA" in data.columns:
        data["MTTR_Hours"] = _duration_hours(data["MTTR_NSA"])
    if "MTTR_SA" in data.columns:
        data["MTTR_SA_Hours"] = _duration_hours(data["MTTR_SA"])
    if "NOC_Response_Time" in data.columns:
        data["NOC_Response_Minutes"] = _duration_hours(data["NOC_Response_Time"]) * 60
    if "Exclude_MTTR" in data.columns:
        data["Exclude_MTTR"] = pd.to_numeric(data["Exclude_MTTR"], errors="coerce")
    if "Year" in data.columns:
        data["Year"] = pd.to_numeric(data["Year"], errors="coerce").astype("Int64")

    for column in LOOKUP_COLUMNS + FILTER_COLUMNS + BRIEF_COLUMNS:
        if column in data.columns and column != "Year":
            data[column] = data[column].apply(_clean_text)

    if "SLA_Status" in data.columns:
        data["SLA_Status"] = data["SLA_Status"].map(_normalize_sla_status)
    if "Zone" in data.columns:
        data["Zone"] = data["Zone"].map(_normalize_zone)
    if "Vendor" in data.columns:
        data["Vendor"] = data["Vendor"].map(_normalize_vendor)
    if "Root_Cause" in data.columns:
        data["Root_Cause"] = data["Root_Cause"].map(normalize_root_cause_label)
    if "Week" in data.columns:
        data["Week"] = data["Week"].map(_normalize_week)

    data = data.dropna(how="all")
    return data.reset_index(drop=True)


def column_catalog(frame: pd.DataFrame) -> dict[str, str]:
    """Names and dtypes the chat layer may mention."""
    from src.schema import ALLOWED_COLUMNS

    present = [name for name in ALLOWED_COLUMNS if name in frame.columns or name == "Ticket_Count"]
    catalog = {}
    for name in present:
        if name == "Ticket_Count":
            catalog[name] = "int"
        elif name in frame.columns:
            catalog[name] = str(frame[name].dtype)
    return catalog


def _duration_hours(series: pd.Series) -> pd.Series:
    if pd.api.types.is_timedelta64_dtype(series):
        return series.dt.total_seconds() / 3600
    numeric = pd.to_numeric(series, errors="coerce")
    return numeric * 24


def _excel_dates(series: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    serial = numeric.where(numeric.between(20_000, 80_000))
    from_serial = EXCEL_EPOCH + pd.to_timedelta(serial, unit="D")
    parsed = pd.to_datetime(series, errors="coerce")
    return from_serial.fillna(parsed)


def _clean_text(value) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return None
    return text


def _normalize_mfd_zone(value: str | None) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    key = re.sub(r"\s+", " ", str(value).casefold()).strip()
    if key in {"java", "jawa"}:
        return "JAVA"
    if key in {"non-java", "non java", "nonjawa", "non jawa"}:
        return "NON-JAVA"
    return value


def _normalize_zone(value: str | None) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    key = re.sub(r"\s+", " ", str(value).casefold()).strip()
    if key in {"java", "jawa"}:
        return "Java"
    if key in {"non-java", "non java", "nonjawa", "non jawa"}:
        return "Non Java"
    return value


def _normalize_week(value) -> str | None:
    """Map Excel week variants (50, 50.0, w50) to canonical W{nn} for filters."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number = int(round(float(value)))
        if 1 <= number <= 53:
            return f"W{number:02d}"
        return _clean_text(value)
    text = _clean_text(value)
    if text is None:
        return None
    compact = re.sub(r"\s+", "", text)
    match = re.fullmatch(r"(?i)w0*(\d{1,2})", compact)
    if match:
        return f"W{int(match.group(1)):02d}"
    match = re.fullmatch(r"0*(\d{1,2})(?:\.0+)?", compact)
    if match:
        number = int(match.group(1))
        if 1 <= number <= 53:
            return f"W{number:02d}"
    return text


def _normalize_vendor(value: str | None) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    key = re.sub(r"\s+", " ", str(value).casefold()).strip()
    if not key or key == "nan":
        return None
    if key in _VENDOR_CANONICAL_MAP:
        return _VENDOR_CANONICAL_MAP[key]
    compact_aliases = {
        "lintas arta": "Lintasarta",
        "lntasarta": "Lintasarta",
        "sentra tel": "Sentratel",
    }
    if key in compact_aliases:
        return compact_aliases[key]
    return value


def _normalize_sla_status(value: str | None) -> str | None:
    if value is None:
        return None
    key = re.sub(r"\s+", " ", value.casefold()).strip()
    if key in {"meet sla", "meet", "met sla", "within sla"}:
        return "Meet SLA"
    if key in {"exceed sla", "exceed", "exceeded sla", "not meet sla", "not meet"}:
        return "Exceed SLA"
    return value
