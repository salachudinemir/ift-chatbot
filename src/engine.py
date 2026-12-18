"""Rule answers for clear questions. Numbers come only from run_query."""

from __future__ import annotations

import re

from src.query import QueryError, run_query

MONTHS = {
    "jan": "Jan",
    "januari": "Jan",
    "january": "Jan",
    "feb": "Feb",
    "februari": "Feb",
    "february": "Feb",
    "mar": "Mar",
    "maret": "Mar",
    "march": "Mar",
    "apr": "Apr",
    "april": "Apr",
    "mei": "May",
    "may": "May",
    "jun": "Jun",
    "juni": "Jun",
    "june": "Jun",
    "jul": "Jul",
    "juli": "Jul",
    "july": "Jul",
    "agu": "Aug",
    "agus": "Aug",
    "agustus": "Aug",
    "aug": "Aug",
    "august": "Aug",
    "sep": "Sep",
    "sept": "Sep",
    "september": "Sep",
    "okt": "Oct",
    "oktober": "Oct",
    "oct": "Oct",
    "october": "Oct",
    "nov": "Nov",
    "november": "Nov",
    "des": "Dec",
    "desember": "Dec",
    "dec": "Dec",
    "december": "Dec",
}

TICKET_RE = re.compile(r"\b(INC-\d{8}-\d+|TT\d{4}-\d+)\b", re.IGNORECASE)
TOP_RE = re.compile(r"\b(?:top|teratas)\s*(\d{1,2})\b", re.IGNORECASE)
WEEK_RE = re.compile(r"\b(?:w|week|minggu)\s*0*(\d{1,2})\b", re.IGNORECASE)


def answer(frame: pd.DataFrame, text: str) -> str | None:
    """Return a local answer, or None when the question is not a known pattern."""
    question = _normalize(text)
    if not question:
        return "Tulis pertanyaan tentang tiket, vendor, bulan, atau MTTR."

    ticket = _ticket_id(text)
    if ticket:
        return _lookup(frame, ticket)

    filters = _filters(frame, question)
    limit = _top_n(question)
    group = _group(question)

    wants_compliance = _wants_compliance(question)
    wants_mean = any(word in question for word in ("rata", "average", "avg", "mttr"))
    wants_count = any(
        word in question
        for word in ("berapa", "jumlah", "count", "banyak", "total tiket", "how many")
    )
    wants_rank = limit is not None or any(
        word in question for word in ("terbanyak", "paling", "ranking", "top")
    )

    if wants_compliance:
        return _compliance(frame, filters)

    if not (wants_mean or wants_count or wants_rank or filters):
        return None

    spec: dict = {"filters": filters, "limit": limit or 10, "sort": "desc"}
    if wants_mean and "mttr" in question:
        spec["agg"] = {"fn": "mean", "column": "MTTR_Hours"}
        spec["group_by"] = group
    elif wants_rank or group:
        spec["agg"] = {"fn": "count"}
        spec["group_by"] = group or ["Vendor"]
    else:
        spec["agg"] = {"fn": "count"}

    try:
        result = run_query(frame, spec)
    except QueryError as exc:
        return str(exc)
    return _format(result, spec)


def _wants_compliance(question: str) -> bool:
    if "compliance" in question or "kepatuhan" in question:
        return True
    if "meet sla" in question or "meet_sla" in question:
        return True
    if "sla" in question and any(
        word in question for word in ("persen", "percent", "%", "compliance", "kepatuhan")
    ):
        return True
    return False


def _compliance(frame: pd.DataFrame, filters: list[dict]) -> str:
    if "SLA_Status" not in frame.columns:
        return "Kolom SLA_Status tidak ada di file yang dimuat."
    try:
        total_result = run_query(frame, {"filters": filters, "agg": {"fn": "count"}})
        meet_filters = list(filters) + [
            {"column": "SLA_Status", "op": "eq", "value": "Meet SLA"}
        ]
        meet_result = run_query(frame, {"filters": meet_filters, "agg": {"fn": "count"}})
    except QueryError as exc:
        return str(exc)

    total = int(total_result["records"][0]["Ticket_Count"])
    meet = int(meet_result["records"][0]["Ticket_Count"])
    if total == 0:
        return "Tidak ada tiket untuk filter itu, jadi MTTR Compliance tidak dihitung."
    pct = round(meet / total * 100, 1)
    scope = _compliance_scope(filters)
    return f"MTTR Compliance{scope}: {pct}% ({meet}/{total} tiket Meet SLA)"


def _compliance_scope(filters: list[dict]) -> str:
    if not filters:
        return ""
    parts: list[str] = []
    week = next((f["value"] for f in filters if f.get("column") == "Week"), None)
    year = next((f["value"] for f in filters if f.get("column") == "Year"), None)
    month = next((f["value"] for f in filters if f.get("column") == "Month"), None)
    if week:
        parts.append(f"Week {week}")
    if year is not None:
        parts.append(f"Tahun {year}")
    if month:
        parts.append(f"Bulan {month}")
    for item in filters:
        col = item.get("column")
        if col in ("Week", "Year", "Month"):
            continue
        parts.append(f"{col}={item.get('value')}")
    return " " + ", ".join(parts)


def _lookup(frame: pd.DataFrame, ticket: str) -> str:
    column = "Vendor_TT_Number" if ticket.upper().startswith("TT") else "CUST_TT_Number"
    if column not in frame.columns:
        column = "CUST_TT_Number"
    spec = {
        "filters": [{"column": column, "op": "eq", "value": ticket}],
        "select": [
            "CUST_TT_Number",
            "Vendor_TT_Number",
            "Vendor",
            "Month",
            "Year",
            "Region",
            "Root_Cause",
            "Action_Taken",
            "MTTR_Hours",
            "CUST_TT_Title",
        ],
        "limit": 3,
    }
    try:
        result = run_query(frame, spec)
    except QueryError as exc:
        return str(exc)
    if result["row_count"] == 0:
        return f"Tiket {ticket} tidak ada di data yang dimuat."
    lines = [f"Ditemukan {result['row_count']} baris untuk {ticket}."]
    for row in result["records"]:
        parts = [f"{key}: {value}" for key, value in row.items() if value not in (None, "")]
        lines.append("- " + "; ".join(parts))
    return "\n".join(lines)


def _filters(frame: pd.DataFrame, question: str) -> list[dict]:
    filters = []
    week = WEEK_RE.search(question)
    if week and "Week" in frame.columns:
        filters.append({"column": "Week", "op": "eq", "value": f"W{int(week.group(1)):02d}"})
    for token, month in MONTHS.items():
        if re.search(rf"\b{re.escape(token)}\b", question):
            filters.append({"column": "Month", "op": "eq", "value": month})
            break
    year = re.search(r"\b(20\d{2})\b", question)
    if year and "Year" in frame.columns:
        filters.append({"column": "Year", "op": "eq", "value": int(year.group(1))})
    for column in ("Vendor", "Region", "Circle", "Root_Cause", "Category", "NSA_SA"):
        if column not in frame.columns:
            continue
        for raw in frame[column].dropna().unique():
            label = str(raw).strip()
            if len(label) < 3:
                continue
            if label.casefold() in question:
                filters.append({"column": column, "op": "eq", "value": label})
                break
    return filters


def _group(question: str) -> list[str]:
    if any(word in question for word in ("root cause", "penyebab", "rca")):
        return ["Root_Cause"]
    if "region" in question or "regional" in question:
        return ["Region"]
    if "circle" in question:
        return ["Circle"]
    if "kategori" in question or "category" in question:
        return ["Category"]
    if "vendor" in question:
        return ["Vendor"]
    if "bulan" in question or "month" in question:
        return ["Month"]
    if "per minggu" in question or "per week" in question:
        return ["Week"]
    return []


def _top_n(question: str) -> int | None:
    match = TOP_RE.search(question)
    if match:
        return int(match.group(1))
    return None


def _ticket_id(text: str) -> str | None:
    match = TICKET_RE.search(text)
    return match.group(1) if match else None


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.casefold()).strip()


def _format(result: dict, spec: dict) -> str:
    records = result["records"]
    if not records:
        return "Tidak ada baris yang cocok dengan filter itu."
    if result["kind"] == "count" or (
        len(records) == 1 and "Ticket_Count" in records[0] and len(records[0]) == 1
    ):
        return f"Jumlah tiket: {records[0]['Ticket_Count']}."
    if (
        spec.get("agg", {}).get("fn") == "mean"
        and len(records) == 1
        and len(records[0]) == 1
    ):
        value = next(iter(records[0].values()))
        scope = _filter_label(spec.get("filters") or [])
        return f"Rata-rata MTTR{scope}: {value} jam (dari {result['row_count']} tiket)."
    header = ", ".join(records[0].keys())
    lines = [f"Dari {result['row_count']} baris setelah filter. Kolom: {header}."]
    for row in records:
        lines.append("- " + ", ".join(f"{key}={value}" for key, value in row.items()))
    if spec.get("agg", {}).get("fn") == "mean":
        lines.append("MTTR dalam jam.")
    return "\n".join(lines)


def _filter_label(filters: list[dict]) -> str:
    parts = []
    for item in filters:
        parts.append(f"{item.get('column')}={item.get('value')}")
    return f" ({', '.join(parts)})" if parts else ""
