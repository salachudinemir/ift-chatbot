"""JSON filter/groupby runner. No eval, no arbitrary column access."""

from __future__ import annotations

import pandas as pd

from src.schema import (
    ALLOWED_AGGS,
    ALLOWED_COLUMNS,
    FILTER_OPS,
    MEAN_COLUMNS,
)


class QueryError(ValueError):
    pass


def run_query(frame: pd.DataFrame, spec: dict) -> dict:
    if not isinstance(spec, dict):
        raise QueryError("Query must be an object.")

    data = _apply_filters(frame, spec.get("filters") or [])
    select = spec.get("select")
    group_by = spec.get("group_by") or []
    agg = spec.get("agg")
    limit = _limit(spec.get("limit", 20))
    sort = spec.get("sort") or "desc"

    if select:
        columns = _check_columns(select, allow_brief=True)
        rows = data.loc[:, [c for c in columns if c in data.columns]].head(limit)
        return {
            "kind": "rows",
            "row_count": int(len(data)),
            "shown": int(len(rows)),
            "records": _records(rows),
        }

    if group_by or agg:
        grouped = _aggregate(data, group_by, agg, sort, limit)
        return {
            "kind": "aggregate",
            "row_count": int(len(data)),
            "records": _records(grouped),
        }

    return {
        "kind": "count",
        "row_count": int(len(data)),
        "records": [{"Ticket_Count": int(len(data))}],
    }


def _apply_filters(frame: pd.DataFrame, filters: list) -> pd.DataFrame:
    data = frame
    for item in filters:
        if not isinstance(item, dict):
            raise QueryError("Each filter must be an object.")
        column = item.get("column")
        op = item.get("op")
        value = item.get("value")
        _check_columns([column])
        if op not in FILTER_OPS:
            raise QueryError(f"Operator not allowed: {op}")
        if column not in data.columns:
            raise QueryError(f"Column is not in this file: {column}")
        series = data[column]
        if op == "eq" and column == "Year":
            numeric = pd.to_numeric(series, errors="coerce")
            mask = numeric == int(value)
        elif op == "eq":
            mask = series.astype(str).str.casefold() == str(value).casefold()
        elif op == "in":
            if not isinstance(value, list):
                raise QueryError("Operator 'in' needs a list.")
            wanted = {str(v).casefold() for v in value}
            mask = series.astype(str).str.casefold().isin(wanted)
        elif op == "contains":
            mask = series.astype(str).str.contains(str(value), case=False, na=False, regex=False)
        elif op == "gt":
            mask = pd.to_numeric(series, errors="coerce") > float(value)
        elif op == "gte":
            mask = pd.to_numeric(series, errors="coerce") >= float(value)
        else:
            mask = pd.to_numeric(series, errors="coerce") <= float(value)
        data = data.loc[mask]
    return data


def _aggregate(data, group_by, agg, sort, limit) -> pd.DataFrame:
    groups = _check_columns(group_by)
    for name in groups:
        if name not in data.columns:
            raise QueryError(f"Column is not in this file: {name}")

    fn = "count"
    column = "Ticket_Count"
    if isinstance(agg, dict) and agg:
        fn = agg.get("fn") or "count"
        column = agg.get("column") or "Ticket_Count"
    if fn not in ALLOWED_AGGS:
        raise QueryError(f"Aggregation not allowed: {fn}")
    if fn == "mean":
        _check_columns([column])
        if column not in MEAN_COLUMNS:
            raise QueryError(f"mean is only allowed on {', '.join(MEAN_COLUMNS)}")
        if column not in data.columns:
            raise QueryError(f"Column is not in this file: {column}")
        series = pd.to_numeric(data[column], errors="coerce")
        if groups:
            result = series.groupby([data[name] for name in groups], dropna=False).mean()
            result = result.reset_index(name=f"mean_{column}")
        else:
            result = pd.DataFrame([{f"mean_{column}": float(series.mean()) if len(series) else None}])
    elif fn == "nunique":
        _check_columns([column])
        if column not in data.columns:
            raise QueryError(f"Column is not in this file: {column}")
        if groups:
            result = data.groupby(groups, dropna=False)[column].nunique().reset_index(name=f"nunique_{column}")
        else:
            result = pd.DataFrame([{f"nunique_{column}": int(data[column].nunique(dropna=True))}])
    else:
        if groups:
            result = data.groupby(groups, dropna=False).size().reset_index(name="Ticket_Count")
        else:
            result = pd.DataFrame([{"Ticket_Count": int(len(data))}])

    value_cols = [c for c in result.columns if c not in groups]
    if value_cols and sort in ("asc", "desc"):
        result = result.sort_values(value_cols[0], ascending=sort == "asc", na_position="last")
    return result.head(limit)


def _check_columns(names, allow_brief: bool = False) -> list[str]:
    from src.schema import BRIEF_COLUMNS

    allowed = set(ALLOWED_COLUMNS)
    if allow_brief:
        allowed.update(BRIEF_COLUMNS)
    checked = []
    for name in names or []:
        if name not in allowed:
            raise QueryError(f"Column is not allowed: {name}")
        checked.append(name)
    return checked


def _limit(value) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise QueryError("limit must be an integer") from exc
    return max(1, min(number, 50))


def _records(frame: pd.DataFrame) -> list[dict]:
    safe = frame.copy()
    for column in safe.columns:
        if pd.api.types.is_float_dtype(safe[column]):
            safe[column] = safe[column].round(2)
    return safe.where(safe.notna(), None).to_dict(orient="records")
