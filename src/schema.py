"""Columns and aggregations the chat is allowed to touch."""

LOOKUP_COLUMNS = (
    "CUST_TT_Number",
    "Vendor_TT_Number",
    "IFT_Segment_ID",
)

FILTER_COLUMNS = (
    "Vendor",
    "Month",
    "Year",
    "Week",
    "Zone",
    "Circle",
    "Region",
    "Serpo",
    "NSA_SA",
    "Category",
    "Root_Cause",
    "Sub_Cause1",
    "Action_Taken",
    "SLA_Status",
)

MEASURE_COLUMNS = (
    "MTTR_Hours",
    "MTTR_SA_Hours",
    "NOC_Response_Minutes",
    "Exclude_MTTR",
)

BRIEF_COLUMNS = (
    "CUST_TT_Title",
    "Segment_Name_MFD",
    "Cut_OTDR",
    "Action_Taken",
    "Root_Cause",
    "Chronology",
    "Rectification_Status",
)

ALLOWED_COLUMNS = LOOKUP_COLUMNS + FILTER_COLUMNS + MEASURE_COLUMNS + ("Ticket_Count",)

ALLOWED_AGGS = ("count", "mean", "nunique")

MEAN_COLUMNS = ("MTTR_Hours", "MTTR_SA_Hours", "NOC_Response_Minutes")

FILTER_OPS = ("eq", "in", "contains", "gt", "gte", "lte")
