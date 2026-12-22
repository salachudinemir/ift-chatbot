"""Rule answers for clear questions. Numbers come only from run_query."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

import pandas as pd

from src.chart_response import ChartResponse
from src.query import QueryError, run_query
from src.year_scope import apply_default_year_filters, question_has_explicit_year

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
VENDOR_LIST_RE = re.compile(r"(?:\buntuk\s+)?\bvendor\s+(.+)$", re.IGNORECASE)
UNTUK_TAIL_RE = re.compile(r"\buntuk\s+(.+)$", re.IGNORECASE)
VENDOR_SPLIT_RE = re.compile(r"\s+(?:dan|and)\s+|,\s*", re.IGNORECASE)
REGION_JAVA_RE = re.compile(r"\b(?:region|regional)\s+(jawa|java)\b", re.IGNORECASE)
GEO_PREFIX_RES = (
    (re.compile(r"\b(?:region|regional)\s+([a-z0-9][\w-]*(?:\s+[\w-]+)?)", re.IGNORECASE), "Region"),
    (re.compile(r"\b(?:zone|zona)\s+([a-z0-9][\w-]*(?:\s+[\w-]+)?)", re.IGNORECASE), "Zone"),
    (re.compile(r"\b(?:circle|lingkaran)\s+([a-z0-9][\w-]*)", re.IGNORECASE), "Circle"),
)

COLUMN_ALIASES: dict[str, dict[str, str]] = {
    "Zone": {
        "jawa": "Java",
        "java": "Java",
        "non java": "Non Java",
        "non-java": "Non Java",
        "nonjawa": "Non Java",
        "non jawa": "Non Java",
    },
}

DIMENSION_COLUMNS = (
    "Vendor",
    "Zone",
    "Region",
    "Circle",
    "Root_Cause",
    "Category",
    "NSA_SA",
)

def answer(frame: pd.DataFrame, text: str) -> str | ChartResponse | None:
    """Return a local answer, or None when the question is not a known pattern."""
    question = _normalize(text)
    if not question:
        return "Tulis pertanyaan tentang tiket, vendor, bulan, atau MTTR."

    from src.scope_guard import try_scope_refusal

    scope_refusal = try_scope_refusal(text)
    if scope_refusal is not None:
        return scope_refusal

    ticket = _ticket_id(text)
    if ticket:
        return _lookup(frame, ticket)

    from src.rca_text_classify import try_rca_text_classify_answer
    from src.rca_share_forecast import try_rca_share_forecast_answer

    rca_classify = try_rca_text_classify_answer(frame, text)
    if rca_classify is not None:
        return rca_classify

    rca_share = try_rca_share_forecast_answer(frame, text)
    if rca_share is not None:
        return rca_share

    from src.rca_topic_trends import try_rca_topic_trends_answer

    rca_topics = try_rca_topic_trends_answer(frame, text)
    if rca_topics is not None:
        return rca_topics

    from src.forecast import try_ticket_forecast_answer

    forecast_result = try_ticket_forecast_answer(frame, text)
    if forecast_result is not None:
        return forecast_result

    from src.compliance_forecast import try_compliance_forecast_answer

    compliance_forecast = try_compliance_forecast_answer(frame, text)
    if compliance_forecast is not None:
        return compliance_forecast

    from src.mttr_duration_forecast import try_mttr_duration_forecast_answer

    mttr_duration_forecast = try_mttr_duration_forecast_answer(frame, text)
    if mttr_duration_forecast is not None:
        return mttr_duration_forecast

    from src.charts import try_chart_answer

    chart_result = try_chart_answer(frame, text)
    if chart_result is not None:
        return chart_result

    filters, year_notice = apply_default_year_filters(
        frame, question, _filters(frame, question)
    )
    limit = _top_n(question)
    group = _group(question, filters)

    wants_compliance = _wants_compliance(question)
    wants_mean = any(word in question for word in ("rata", "average", "avg", "mttr"))
    wants_count = any(
        word in question
        for word in ("berapa", "jumlah", "count", "banyak", "total tiket", "how many")
    ) or bool(re.search(r"\btotal\b", question))
    wants_rank = limit is not None or any(
        word in question for word in ("terbanyak", "paling", "ranking", "top")
    )

    if wants_compliance:
        if year_notice:
            return year_notice
        return _compliance(frame, filters)

    multi_vendors = _vendor_in_values(filters)

    if not (
        wants_mean
        or wants_count
        or wants_rank
        or group
        or _has_user_scope(filters, question)
    ):
        return None

    if year_notice:
        return year_notice

    if multi_vendors and wants_count and not wants_rank and not wants_mean:
        return _format_multi_vendor_count(frame, filters, multi_vendors)

    from src.mttr_sa_nsa import answer_mttr_duration_mean, parse_mttr_duration_chart_kind

    mttr_duration_kind = parse_mttr_duration_chart_kind(question)
    if wants_mean and mttr_duration_kind:
        return answer_mttr_duration_mean(frame, filters, mttr_duration_kind)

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


def _has_user_scope(filters: list[dict], question: str) -> bool:
    """User-named scope beyond the implicit current-year default from year_scope."""
    if any(item.get("column") != "Year" for item in filters):
        return True
    return question_has_explicit_year(question)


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
    lines = [f"MTTR Compliance{scope}: {pct}% ({meet}/{total} tiket Meet SLA)"]
    multi = _vendor_in_values(filters)
    if multi:
        lines.extend(_compliance_per_vendor_lines(frame, filters, multi))
    return "\n".join(lines)


_MONTH_SCOPE_ORDER = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def _month_scope_label(month_filter: dict) -> str:
    op = month_filter.get("op")
    value = month_filter.get("value")
    if op == "in" and isinstance(value, list) and value:
        idx = {name: i for i, name in enumerate(_MONTH_SCOPE_ORDER)}
        ordered = sorted((str(v) for v in value), key=lambda m: idx.get(m, 99))
        if len(ordered) == 1:
            return ordered[0]
        return f"{ordered[0]} - {ordered[-1]}"
    if value is not None:
        return str(value)
    return ""


def _compliance_scope(filters: list[dict]) -> str:
    if not filters:
        return ""
    parts: list[str] = []
    week = next((f["value"] for f in filters if f.get("column") == "Week"), None)
    year = next((f["value"] for f in filters if f.get("column") == "Year"), None)
    month_filter = next((f for f in filters if f.get("column") == "Month"), None)
    if week:
        parts.append(f"Week {week}")
    if year is not None:
        parts.append(f"Tahun {year}")
    if month_filter:
        label = _month_scope_label(month_filter)
        if label:
            parts.append(f"Bulan {label}")
    for item in filters:
        col = item.get("column")
        if col in ("Week", "Year", "Month"):
            continue
        value = item.get("value")
        if item.get("op") == "in" and isinstance(value, list):
            parts.append(f"{col}={', '.join(str(v) for v in value)}")
        else:
            parts.append(f"{col}={value}")
    return " " + ", ".join(parts)


def _lookup_blank(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


def _lookup_field_lines(row: dict) -> list[str]:
    lines: list[str] = []

    def add(emoji_label: str, value: object) -> None:
        if _lookup_blank(value):
            return
        lines.append(f"{emoji_label}: {value}")

    add("📌 Title", row.get("CUST_TT_Title"))
    add("🎫 CUST TT Number", row.get("CUST_TT_Number"))
    add("🔖 Vendor TT Number", row.get("Vendor_TT_Number"))
    add("🏢 Vendor", row.get("Vendor"))

    month, year = row.get("Month"), row.get("Year")
    if not _lookup_blank(month) or not _lookup_blank(year):
        period_parts: list[str] = []
        if not _lookup_blank(month):
            period_parts.append(str(month).strip())
        if not _lookup_blank(year):
            year_text = year
            if isinstance(year, float) and not pd.isna(year):
                year_text = int(year)
            period_parts.append(str(year_text))
        lines.append(f"📅 Month / Year: {' '.join(period_parts)}")

    add("🗺️ Zone", row.get("Zone"))
    add("📍 Region", row.get("Region"))
    add("🎯 Circle", row.get("Circle"))
    add("🔍 Root Cause", row.get("Root_Cause"))
    add("🔎 Sub Cause", row.get("Sub_Cause1"))
    add("🛠️ Action Taken", row.get("Action_Taken"))
    add("✅ Rectification Status", row.get("Rectification_Status"))

    mttr = row.get("MTTR_Hours")
    if not _lookup_blank(mttr):
        try:
            hours = float(mttr)
            lines.append(f"⏱️ MTTR: {hours:.2f} Hours")
        except (TypeError, ValueError):
            pass

    return lines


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
            "Zone",
            "Region",
            "Circle",
            "Root_Cause",
            "Sub_Cause1",
            "Action_Taken",
            "Rectification_Status",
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
    count = result["row_count"]
    noun = "Ticket" if count == 1 else "Tiket"
    parts = [f"Ditemukan {count} {noun} untuk {ticket}:"]
    blocks = ["\n".join(_lookup_field_lines(row)) for row in result["records"]]
    parts.append("\n".join(block for block in blocks if block))
    return "\n".join(parts)


def _filters(
    frame: pd.DataFrame,
    question: str,
    *,
    include_single_week: bool = True,
    include_single_month: bool = True,
) -> list[dict]:
    filters: list[dict] = []
    if include_single_week:
        week = WEEK_RE.search(question)
        if week and "Week" in frame.columns:
            filters.append(
                {"column": "Week", "op": "eq", "value": f"W{int(week.group(1)):02d}"}
            )
    if include_single_month and "Month" in frame.columns:
        from src.chart_period import (
            month_filters_for_scope,
            parse_month_range,
            parse_week_range,
        )

        explicit_weeks = parse_week_range(question) if include_single_week else None
        single_week = bool(include_single_week and WEEK_RE.search(question))
        if not explicit_weeks and not single_week:
            months = parse_month_range(question)
            if months:
                filters.extend(month_filters_for_scope(months))
    year = re.search(r"\b(20\d{2})\b", question)
    if year and "Year" in frame.columns:
        filters.append({"column": "Year", "op": "eq", "value": int(year.group(1))})

    geo_filters, geo_used = _geo_filters(frame, question)
    filters.extend(geo_filters)

    vendor_filter_list = _vendor_filter_specs(frame, question)
    if vendor_filter_list:
        filters.extend(vendor_filter_list)

    from src.mttr_sa_nsa import parse_mttr_duration_chart_kind as _mttr_kind

    mttr_sa_nsa_phrase = _mttr_kind(question) is not None
    for column in DIMENSION_COLUMNS:
        if column not in frame.columns or column in geo_used:
            continue
        if column == "Vendor" and vendor_filter_list:
            continue
        if column == "NSA_SA" and mttr_sa_nsa_phrase:
            continue
        match = _dimension_value_match(frame, column, question)
        if match:
            filters.append({"column": column, "op": "eq", "value": match})
    return filters


def _vendor_filter_specs(frame: pd.DataFrame, question: str) -> list[dict]:
    """Build Vendor filter(s) from explicit multi-vendor lists or whole-word vendor mentions."""
    vendors = _resolve_vendors_from_question(frame, question)
    if not vendors:
        vendors = _vendors_as_whole_words(frame, question)
    if vendors:
        return [_vendor_filter_for_labels(vendors)]
    match = _dimension_value_match(frame, "Vendor", question)
    if match:
        return [{"column": "Vendor", "op": "eq", "value": match}]
    return []


def _vendor_filter_for_labels(vendors: list[str]) -> dict:
    if len(vendors) == 1:
        return {"column": "Vendor", "op": "eq", "value": vendors[0]}
    return {"column": "Vendor", "op": "in", "value": vendors}


def _vendor_in_values(filters: list[dict]) -> list[str] | None:
    for item in filters:
        if item.get("column") != "Vendor":
            continue
        if item.get("op") == "in":
            value = item.get("value")
            if isinstance(value, list) and len(value) >= 2:
                return list(value)
    return None


def _vendor_blob_from_question(question: str) -> str | None:
    match = VENDOR_LIST_RE.search(question)
    if match:
        blob = match.group(1)
    else:
        tail = UNTUK_TAIL_RE.search(question)
        if not tail:
            return None
        blob = tail.group(1)
        if re.match(r"^\s*vendor\s+", blob, re.IGNORECASE):
            blob = re.sub(r"^\s*vendor\s+", "", blob, flags=re.IGNORECASE)
    blob = re.sub(r"[?.!,;:]+$", "", blob).strip()
    if blob:
        return blob
    week_match = WEEK_RE.search(question)
    if week_match:
        tail = question[week_match.end() :].strip()
        tail = re.sub(r"[?.!,;:]+$", "", tail).strip()
        if tail:
            return tail
    return None


def _resolve_vendors_from_question(frame: pd.DataFrame, question: str) -> list[str] | None:
    blob = _vendor_blob_from_question(question)
    if not blob:
        return None
    if not _blob_looks_like_vendor_list(frame, blob):
        return None
    phrases = [p.strip() for p in VENDOR_SPLIT_RE.split(blob) if p.strip()]
    if not phrases:
        return None
    resolved: list[str] = []
    for phrase in phrases:
        segment_vendors = _resolve_vendor_segment(frame, phrase)
        if not segment_vendors:
            return None
        for label in segment_vendors:
            if label not in resolved:
                resolved.append(label)
    return resolved if resolved else None


def _blob_looks_like_vendor_list(frame: pd.DataFrame, blob: str) -> bool:
    if VENDOR_SPLIT_RE.search(blob):
        return True
    return bool(_resolve_vendor_segment(frame, blob))


def _resolve_vendor_segment(frame: pd.DataFrame, phrase: str) -> list[str]:
    """Map one list segment to one or more canonical vendor labels (longest whole-word matches)."""
    values = _distinct_values(frame, "Vendor")
    phrase_norm = re.sub(r"\s+", " ", phrase.casefold()).strip()
    if not phrase_norm:
        return []
    whole_word = _vendor_labels_as_whole_words(phrase_norm, values)
    if whole_word:
        return whole_word
    for label in values:
        if label.casefold() == phrase_norm:
            return [label]
    fuzzy = _resolve_dimension_value(
        frame, "Vendor", phrase, values=values, fuzzy_threshold=0.72
    )
    return [fuzzy] if fuzzy else []


def _vendor_labels_as_whole_words(text: str, values: list[str]) -> list[str]:
    hits: list[tuple[int, str]] = []
    for label in values:
        match = re.search(rf"(?<!\w){re.escape(label.casefold())}(?!\w)", text)
        if match:
            hits.append((match.start(), label))
    hits.sort(key=lambda item: item[0])
    return [label for _, label in hits]


def _vendors_as_whole_words(frame: pd.DataFrame, question: str) -> list[str]:
    """All known vendor labels mentioned as whole words (longest labels checked first)."""
    values = _distinct_values(frame, "Vendor")
    return _vendor_labels_as_whole_words(question, values)


def _resolve_vendor_phrase(frame: pd.DataFrame, phrase: str) -> str | None:
    segment = _resolve_vendor_segment(frame, phrase)
    if len(segment) == 1:
        return segment[0]
    return None


def _compliance_per_vendor_lines(
    frame: pd.DataFrame, filters: list[dict], vendors: list[str]
) -> list[str]:
    lines: list[str] = []
    meet_extra = [{"column": "SLA_Status", "op": "eq", "value": "Meet SLA"}]
    for vendor in vendors:
        vendor_filters = _filters_with_single_vendor(filters, vendor)
        try:
            total = int(
                run_query(frame, {"filters": vendor_filters, "agg": {"fn": "count"}})["records"][
                    0
                ]["Ticket_Count"]
            )
            meet = int(
                run_query(
                    frame,
                    {"filters": vendor_filters + meet_extra, "agg": {"fn": "count"}},
                )["records"][0]["Ticket_Count"]
            )
        except QueryError as exc:
            lines.append(f"Vendor={vendor}: {exc}")
            continue
        if total == 0:
            lines.append(f"Vendor={vendor}: tidak ada tiket")
            continue
        pct = round(meet / total * 100, 1)
        lines.append(f"Vendor={vendor}: {pct}% ({meet}/{total} tiket Meet SLA)")
    return lines


def _filters_with_single_vendor(filters: list[dict], vendor: str) -> list[dict]:
    replaced: list[dict] = []
    vendor_done = False
    for item in filters:
        if item.get("column") == "Vendor":
            if vendor_done:
                continue
            replaced.append({"column": "Vendor", "op": "eq", "value": vendor})
            vendor_done = True
        else:
            replaced.append(dict(item))
    return replaced


def _format_multi_vendor_count(
    frame: pd.DataFrame, filters: list[dict], vendors: list[str]
) -> str:
    try:
        total_result = run_query(frame, {"filters": filters, "agg": {"fn": "count"}})
        breakdown = run_query(
            frame,
            {
                "filters": filters,
                "agg": {"fn": "count"},
                "group_by": ["Vendor"],
                "limit": len(vendors) + 5,
                "sort": "asc",
            },
        )
    except QueryError as exc:
        return str(exc)
    total = int(total_result["records"][0]["Ticket_Count"])
    scope = _scope_label(filters)
    lines = [f"Jumlah tiket{scope} — total: {total}."]
    by_vendor = {
        row["Vendor"]: int(row["Ticket_Count"])
        for row in breakdown["records"]
        if row.get("Vendor") is not None
    }
    for vendor in vendors:
        lines.append(f"Vendor={vendor}: {by_vendor.get(vendor, 0)}.")
    return "\n".join(lines)


def _geo_filters(frame: pd.DataFrame, question: str) -> tuple[list[dict], set[str]]:
    filters: list[dict] = []
    used: set[str] = set()

    if REGION_JAVA_RE.search(question) and "Zone" in frame.columns:
        filters.append({"column": "Zone", "op": "eq", "value": "Java"})
        used.add("Zone")

    for pattern, column in GEO_PREFIX_RES:
        if column not in frame.columns or column in used:
            continue
        match = pattern.search(question)
        if not match:
            continue
        phrase = match.group(1).strip()
        if column == "Region" and phrase.casefold() in {"jawa", "java"}:
            continue
        value = _resolve_dimension_value(frame, column, phrase)
        if value:
            filters.append({"column": column, "op": "eq", "value": value})
            used.add(column)
    return filters, used


def _dimension_value_match(frame: pd.DataFrame, column: str, question: str) -> str | None:
    values = _distinct_values(frame, column)
    if column == "Vendor":
        mentioned = _vendors_as_whole_words(frame, question)
        if len(mentioned) == 1:
            return mentioned[0]
        return None
    if column in {"Zone", "Circle", "Region"}:
        return _best_geo_substring(question, column, values)
    for label in values:
        if len(label) < 3:
            continue
        if label.casefold() in question:
            return label
    return None


def _best_geo_substring(question: str, column: str, values: list[str]) -> str | None:
    hits: list[tuple[str, str]] = []
    for label in values:
        if len(label) < 2:
            continue
        key = label.casefold()
        if key in question:
            hits.append((column, label))
            continue
        for alias, target in COLUMN_ALIASES.get(column, {}).items():
            if alias in question and target == label:
                hits.append((column, label))
                break
    if not hits:
        for alias, target in COLUMN_ALIASES.get(column, {}).items():
            if alias in question:
                return target
        best_label = None
        best_score = 0.0
        for label in values:
            score = SequenceMatcher(None, label.casefold(), question).ratio()
            if score > best_score:
                best_score = score
                best_label = label
        if best_label and best_score >= 0.88:
            return best_label
        return None
    if len(hits) == 1:
        return hits[0][1]
    return hits[0][1]


def _resolve_dimension_value(
    frame: pd.DataFrame | None,
    column: str,
    phrase: str,
    values: list[str] | None = None,
    fuzzy_threshold: float = 0.72,
) -> str | None:
    if values is None:
        if frame is None:
            return None
        values = _distinct_values(frame, column)
    phrase_norm = re.sub(r"\s+", " ", phrase.casefold()).strip()
    aliases = COLUMN_ALIASES.get(column, {})
    if phrase_norm in aliases:
        return aliases[phrase_norm]
    for label in values:
        if label.casefold() == phrase_norm:
            return label
    best_label = None
    best_score = 0.0
    for label in values:
        score = SequenceMatcher(None, phrase_norm, label.casefold()).ratio()
        if score > best_score:
            best_score = score
            best_label = label
    if best_label and best_score >= fuzzy_threshold:
        return best_label
    return None


def _distinct_values(frame: pd.DataFrame, column: str) -> list[str]:
    return sorted(
        {str(raw).strip() for raw in frame[column].dropna().unique() if str(raw).strip()},
        key=len,
        reverse=True,
    )


def _group(question: str, filters: list[dict] | None = None) -> list[str]:
    if any(word in question for word in ("root cause", "penyebab", "rca")):
        return ["Root_Cause"]
    if "zone" in question or "zona" in question:
        return ["Zone"]
    if ("region" in question or "regional" in question) and not REGION_JAVA_RE.search(question):
        return ["Region"]
    if REGION_JAVA_RE.search(question):
        return ["Zone"] if "per" in question or "tiap" in question else []
    if "circle" in question:
        return ["Circle"]
    if "kategori" in question or "category" in question:
        return ["Category"]
    if "vendor" in question:
        if filters and _vendor_in_values(filters):
            if not any(
                hint in question
                for hint in ("per vendor", "tiap vendor", "breakdown", "masing-masing", "masing")
            ):
                return []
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
    cleaned = re.sub(r"\s+", " ", text.casefold()).strip()
    return re.sub(r"[?.!,;:]+$", "", cleaned).strip()


def _format(result: dict, spec: dict) -> str:
    records = result["records"]
    if not records:
        return "Tidak ada baris yang cocok dengan filter itu."
    if result["kind"] == "count" or (
        len(records) == 1 and "Ticket_Count" in records[0] and len(records[0]) == 1
    ):
        scope = _scope_label(spec.get("filters") or [])
        return f"Jumlah tiket{scope}: {records[0]['Ticket_Count']}."
    if (
        spec.get("agg", {}).get("fn") == "mean"
        and len(records) == 1
        and len(records[0]) == 1
    ):
        value = next(iter(records[0].values()))
        scope = _scope_label(spec.get("filters") or [])
        return f"Rata-rata MTTR{scope}: {value} jam (dari {result['row_count']} tiket)."
    header = ", ".join(records[0].keys())
    scope = _scope_label(spec.get("filters") or [])
    lines = [f"Dari {result['row_count']} baris setelah filter{scope}. Kolom: {header}."]
    for row in records:
        lines.append("- " + ", ".join(f"{key}={value}" for key, value in row.items()))
    if spec.get("agg", {}).get("fn") == "mean":
        lines.append("MTTR dalam jam.")
    return "\n".join(lines)


def _scope_label(filters: list[dict]) -> str:
    label = _compliance_scope(filters)
    return label if label else ""


def _filter_label(filters: list[dict]) -> str:
    return _scope_label(filters)
