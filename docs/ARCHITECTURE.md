# Architecture
# RAIAGRID Incident Ticket Chatbot and AI Assistant

## 1. Current architecture (v1)

High-level data and request flow:

```mermaid
flowchart LR
  subgraph ui [Presentation]
    APP[app.py Streamlit]
  end
  subgraph core [Application core]
    R[router.answer]
    E[engine.answer]
    C[charts.try_chart_answer]
    Y[year_scope]
    Q[run_query]
  end
  subgraph data [Data]
    L[load_excel / clean_frame]
    X[(Excel .xlsx)]
  end
  subgraph optional [Optional]
    OAI[OpenAI API]
  end
  X --> L
  L --> DF[(DataFrame in session)]
  APP --> DF
  APP --> R
  R --> E
  E --> C
  E --> Y
  C --> Y
  C --> Q
  E --> Q
  DF --> Q
  R -->|no local match| OAI
  OAI -->|query_rows tool| Q
```

### 1.1 Layer responsibilities

| Layer | File(s) | Role |
|-------|---------|------|
| UI | `app.py` | Upload, default `Master_Tracker_Analysis.xlsx`, chat history, sidebar catalog, `ChartResponse` → `st.pyplot` |
| Router | `src/router.py` | Local-first dispatch; guarded LLM fallback |
| NL patterns | `src/engine.py` | Regex and keyword mapping → query `spec` or chart dispatch |
| Year scope | `src/year_scope.py` | Default `Year=date.today().year` when omitted (all aggregates; see SRS FR-E15, FR-R07) |
| Charts | `src/charts.py`, `src/chart_response.py` | Week-range ticket/compliance trends → matplotlib figure + summary |
| Query | `src/query.py` | Whitelist filters and aggregations |
| Schema | `src/schema.py` | Single source of allowed columns/ops |
| Load | `src/load.py` | Ingestion and cleansing |

### 1.2 Trust boundary

All quantitative answers cross **`run_query`**. The LLM never receives raw dataframe rows for free-form summarization of numbers; it receives **tool JSON** only. The system prompt reinforces this contract.

### 1.3 Session model

- One `DataFrame` per Streamlit session (`st.session_state.frame`).
- Replacing the workbook clears chat messages.
- No server-side persistence in v1.

## 2. Query spec (internal contract)

Example specs produced by `engine` or LLM tool:

```json
{
  "filters": [{"column": "Week", "op": "eq", "value": "W06"}],
  "group_by": ["Vendor"],
  "agg": {"fn": "count"},
  "limit": 5,
  "sort": "desc"
}
```

Mean MTTR:

```json
{
  "filters": [{"column": "Vendor", "op": "eq", "value": "Vendor A"}],
  "agg": {"fn": "mean", "column": "MTTR_Hours"}
}
```

**Compliance % (`engine._compliance`):**

1. `filters` = scope (week, year, vendor, …) → `agg` count → denominator
2. Same filters + `SLA_Status` eq `Meet SLA` → `agg` count → numerator
3. `pct = round(numer / denom * 100, 1)`; scope string from `_compliance_scope` (Week, Tahun, Bulan, other filters)

**Week-range charts (`charts.try_chart_answer`):**

1. Parse chart kind (ticket trend vs compliance trend) and week range (`W36–W49`, `sampai`, etc.).
2. Build scope filters via `engine._filters(..., include_single_week=False)` + **`apply_default_year_filters`** (never mix 2025/2026 unless user named a year).
3. For each week in range: `run_query` count (ticket bar) or meet/total % (compliance line).
4. Return `ChartResponse(summary, Figure)` → `app.py` uses `st.markdown` + `st.pyplot`.

## 3. Future voice layer (high level)

Voice does not change the core query contract; it adds an input/output adapter:

```mermaid
flowchart TB
  MIC[Microphone] --> STT[Speech-to-text]
  STT --> TXT[Text utterance]
  TXT --> R[router.answer]
  R --> Q[run_query]
  Q --> REP[Text reply]
  REP --> TTS[Text-to-speech optional]
  TTS --> SPK[Speaker]
```

| Component | Options (product decision later) |
|-----------|----------------------------------|
| STT | Browser Web Speech API, or cloud STT |
| TTS | Browser speechSynthesis or cloud TTS |
| Commands | Same `engine` patterns + extended intents for compliance % |

Placement: thin `voice/` or Streamlit component wrapping existing `answer(frame, text)` — **no duplicate business logic**.

## 4. Future data layer (PostgreSQL)

```mermaid
flowchart LR
  PG[(PostgreSQL)]
  REPO[Data access module]
  DF[(DataFrame)]
  PG --> REPO
  REPO --> DF
  EX[Excel upload] --> L[load_excel]
  L --> DF
```

- **Unified interface:** `get_frame()` returns a cleaned `DataFrame` whether sourced from SQL or Excel.
- **Schema parity:** DB columns align with `DATA_DICTIONARY.md` and `schema.py` whitelist.
- **Sync (optional):** Batch job Excel → PG; chatbot reads PG in production, Excel in dev.

## 5. Deployment sketch (v1)

- Developer laptop: `streamlit run app.py`
- Production (future): container with env vars, no `.xlsx` in image; data from mount or PG

## 6. Related documents

- [SRS.md](SRS.md)
- [PRD.md](PRD.md)