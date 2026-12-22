"""Answer locally first. Call a model only when the pattern engine declines."""

from __future__ import annotations

import json
import os

import pandas as pd
from dotenv import load_dotenv

from src.chart_response import ChartResponse
from src.engine import answer as local_answer
from src.query import QueryError, run_query
from src.year_scope import apply_default_year_to_spec
from src.schema import ALLOWED_AGGS, ALLOWED_COLUMNS, FILTER_OPS, MEAN_COLUMNS

load_dotenv()

SYSTEM = """You answer questions about a fiber-cut ticket table.
You must call the query_rows tool for every number, ranking, or ticket lookup.
Copy figures only from the tool result. If the tool returns no rows, say so.
Do not invent counts, MTTR, vendors, or causes.
MTTR SA and MTTR NSA are separate metrics (columns MTTR_SA_Hours and MTTR_Hours); do not filter NSA_SA unless the user explicitly asks for SA vs NSA ticket counts.
Unless the user names a calendar year (20xx, tahun 20xx, year 20xx), scope counts and aggregates to the current calendar year only; the server adds Year=current year to tool queries (ticket-ID lookup by INC/TT number is exempt).
Reply in the same language as the user. Keep the reply short.
"""


def answer(frame: pd.DataFrame, text: str) -> str | ChartResponse:
    local = local_answer(frame, text)
    if local is not None:
        return local
    if _local_forecast_intent(text):
        return (
            "Pertanyaan prediktif hanya dijawab lewat modul forecast lokal. "
            "Coba misalnya: «Prediksi jumlah tiket W51-W52» atau «Forecast tiket 2 minggu ke depan». "
            "Forecast kepatuhan MTTR: coba «Forecast MTTR compliance minggu depan» "
            "atau «Grafik prediksi MTTR compliance W51-W52»."
        )
    from src.scope_guard import out_of_scope_refusal

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return out_of_scope_refusal(include_slide_hint=False)
    return _model_answer(frame, text, api_key)


def _local_forecast_intent(text: str) -> bool:
    """Predictive phrasing that maps to a local forecast module (not bare «predict»)."""
    from src.compliance_forecast import wants_compliance_forecast
    from src.forecast import wants_ticket_forecast
    from src.mttr_duration_forecast import wants_mttr_duration_forecast
    from src.rca_share_forecast import wants_rca_share_forecast
    from src.rca_text_classify import wants_rca_text_classify
    from src.rca_topic_trends import wants_rca_topic_trends

    return (
        wants_rca_share_forecast(text)
        or wants_rca_text_classify(text)
        or wants_rca_topic_trends(text)
        or wants_ticket_forecast(text)
        or wants_compliance_forecast(text)
        or wants_mttr_duration_forecast(text)
    )


def _model_answer(frame: pd.DataFrame, text: str, api_key: str) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=api_key)
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    tools = [
        {
            "type": "function",
            "function": {
                "name": "query_rows",
                "description": "Filter and aggregate the loaded ticket table. Only allowed columns.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "filters": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "column": {"type": "string", "enum": list(ALLOWED_COLUMNS)},
                                    "op": {"type": "string", "enum": list(FILTER_OPS)},
                                    "value": {},
                                },
                                "required": ["column", "op", "value"],
                            },
                        },
                        "group_by": {
                            "type": "array",
                            "items": {"type": "string", "enum": list(ALLOWED_COLUMNS)},
                        },
                        "agg": {
                            "type": "object",
                            "properties": {
                                "fn": {"type": "string", "enum": list(ALLOWED_AGGS)},
                                "column": {"type": "string"},
                            },
                            "required": ["fn"],
                        },
                        "limit": {"type": "integer"},
                        "sort": {"type": "string", "enum": ["asc", "desc"]},
                    },
                },
            },
        }
    ]
    messages = [
        {"role": "system", "content": SYSTEM + f" mean() only on {', '.join(MEAN_COLUMNS)}."},
        {"role": "user", "content": text},
    ]
    completion = client.chat.completions.create(
        model=model,
        messages=messages,
        tools=tools,
        tool_choice="auto",
    )
    message = completion.choices[0].message
    if not message.tool_calls:
        return (
            "Model tidak memanggil query, jadi tidak ada angka yang bisa dilaporkan. "
            "Coba rumuskan ulang dengan vendor, bulan, atau nomor tiket."
        )

    tool_messages = []
    for call in message.tool_calls:
        try:
            spec = json.loads(call.function.arguments or "{}")
            spec, year_notice = apply_default_year_to_spec(frame, text, spec)
            if year_notice:
                payload = {"error": year_notice}
            else:
                payload = run_query(frame, spec)
        except (json.JSONDecodeError, QueryError) as exc:
            payload = {"error": str(exc)}
        tool_messages.append(
            {
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(payload, default=str),
            }
        )

    follow = client.chat.completions.create(
        model=model,
        messages=messages + [message.model_dump()] + tool_messages,
    )
    return follow.choices[0].message.content or "Tidak ada jawaban."
