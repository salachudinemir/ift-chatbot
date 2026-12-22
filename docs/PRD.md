# Product Requirements Document (PRD)
# RAIAGRID Incident Ticket Chatbot and AI Assistant

| Field | Value |
|-------|-------|
| Product | IFT Incident Ticket Chatbot |
| Version | 1.0 (current release) |
| Status | Active — text chat over Excel |
| Greenfield | Yes — no dependency on other internal projects |

## 1. Vision

Give operations and reporting teams a **fast, trustworthy way to ask questions** about fiber incident tickets (IFT master tracker data) in natural language—Indonesian or English—without opening pivot tables or writing formulas. Answers must be **grounded in loaded data**, especially counts, rankings, MTTR, and SLA-related metrics.

## 2. Problem statement

IFT incident data lives in large Excel workbooks (e.g. `IFT_Master_tracker` / `Master_Tracker_Analysis.xlsx`) with dozens of columns. Analysts repeatedly need:

- Ticket counts by vendor, week, region, root cause
- Top-N vendors or causes
- Average MTTR (hours) by dimension
- Lookup by customer or vendor ticket ID
- **MTTR / SLA compliance** as a percentage of tickets that **Meet SLA** within a scope (e.g. a given week)

Manual filtering is slow and error-prone; generic chatbots invent numbers. This product computes figures **only from the dataset in memory**.

## 3. Users and personas

| Persona | Goal |
|---------|------|
| NOC / field coordinator | Quick ticket lookup and slice by week or vendor |
| Vendor manager | Rankings and MTTR by vendor |
| Reporting analyst | Counts and compliance-style metrics by week/month |
| Product / engineering | Extend to voice and database-backed data later |

## 4. Current product scope (v1)

### 4.1 Data input

- **Primary format:** Excel `.xlsx`, first sheet, same column layout as `Master_Tracker_Analysis.xlsx` (IFT master tracker).
- **Default load:** If `Master_Tracker_Analysis.xlsx` sits next to `app.py`, it loads automatically on startup.
- **Upload:** User can replace data via sidebar file uploader; chat history resets on new upload.

### 4.2 Interaction

- **Text chat** (Streamlit chat UI) with example pill suggestions when the session is empty.
- **Bilingual-friendly** questions (Indonesian / English) for common patterns handled by a local rule engine.
- **Optional LLM fallback** when `OPENAI_API_KEY` is set: model must call a restricted `query_rows` tool; it must not invent metrics.

### 4.3 Core capabilities (today)

| Capability | Description |
|------------|-------------|
| Ticket count | Total or grouped (vendor, region, month, week, etc.) with filters |
| Top-N | e.g. “Top 5 vendor terbanyak” |
| MTTR average | Mean `MTTR_Hours` overall or per group, with optional filters (week, month, year, vendor text match) |
| **MTTR compliance %** | Local rule engine: Meet SLA ÷ tickets in scope; filters week, **year** (`2025` / `2026`), month, vendor, region, etc. |
| Ticket lookup | Patterns `INC-########-#` or `TT####-#`; formatted field list (title, geo, causes, MTTR); **no** default year filter |
| Multi-vendor NL | **Famika**, **Mandau**, **Lintasarta**, **Sentratel** — lists via `dan`/`and`/comma; normalized on Excel load |
| Geo filters | **Zone** (Java / Non Java), **Region**, **Circle**; `Region Jawa` → Zone Java |
| Column catalog | Sidebar shows allowed column names and dtypes for the loaded file |
| **Week-range charts (chat)** | Local matplotlib charts: **ticket trend** (bar), **MTTR compliance trend** (line, dashed **95%** reference), **link availability** (Java / Non Java), **MTTR SA/NSA duration**, and forecasts (§5.4). Week or month range; optional multi-vendor filters; numbers from `run_query` / `link_avail.py` only—not the LLM. |
| **Link availability MFD denominator** | When `IFT_MFD_Inventory.xlsx` is beside the app, link count = distinct inventory rows after Circle band + filters; multi-vendor uses the same NL vendor list as ticket counts (SRS **FR-E28**). Chat vendor **Sentratel** maps to MFD column `Vendor_MS` = **`SENTRATEL`** (sample inventory may add **55** Sentratel segments vs 0 before—see [DATA_DICTIONARY.md §7](DATA_DICTIONARY.md#7-ift_mfd_inventoryxlsx-mfd-link-inventory)). |
| **Predictive analytics (Phase A–D)** | Local forecast: **ticket count**, **MTTR compliance %** (FR-E10), **mean MTTR duration (hours)**; **anomaly flag** (Phase C); **RCA label share %** (teks: **N tiket (X%)** + total proyeksi), **text classify**, **phrase/topic trends** (Phase D; `scikit-learn`). Descriptive **RCA composition trend chart** (FR-E34): stacked ticket counts. Text: 80%/95% CI + backtest + disclaimer; charts: solid history (≤12 periods) + dashed forecast + **90%** band. Routing per FR-P01 / FR-P09–P15. See [USER_GUIDE_NOC § Fitur prediktif](USER_GUIDE_NOC.md#fitur-prediktif--tersedia-fase-ad). |

### 4.3.1 Default calendar year (all features)

**Single rule for product and engineering:** If the user does **not** name a calendar year (`20xx`, `tahun 20xx`, `year 20xx`), every metric path—counts, Top N, MTTR mean, compliance %, multi-vendor breakdowns, **charts**, and LLM `query_rows`—scopes data to **`Year = date.today().year` only** (server clock). The assistant **must not** mix years (e.g. 2025 + 2026) in one answer.

- **Implementation:** `src/year_scope.py` (`apply_default_year_filters`, `apply_default_year_to_spec`, `question_has_explicit_year`).
- **Requirements:** SRS **FR-E15** (local engine), **FR-R07** (LLM tool path).
- **Exceptions:** Ticket lookup by `INC-…` / `TT…` (no year filter). Skip when the workbook has no `Year` column.
- **UX:** Replies and chart captions show **`Tahun yyyy`**. Historical analysis requires an explicit year (e.g. `tahun 2025`, `W49 tahun 2025`).
- **New features:** Any future capability that aggregates tickets MUST call the same year helpers before `run_query`; do not re-document ad hoc per feature.

### 4.4 MTTR compliance (product definition)

**MTTR compliance %** (also referred to as SLA compliance % in tracker terms):

```
Compliance % = (count of tickets where SLA_Status = "Meet SLA") / (total tickets in scope) × 100
```

- **Scope** is defined by the user’s question (e.g. all data, a specific **Week** such as `W49`, **Year** such as `2026`, **Vendor**, **Month**).
- The same **Week** label can appear in more than one **Year** (e.g. W49 in 2025 and W49 in 2026). If the user says `tahun 2026`, **Year must be applied** so counts are not merged across years.
- Raw workbook values for SLA are **normalized on load** to `Meet SLA` or `Exceed SLA` where recognized (see `load.py`).
- **Local phrases (no OpenAI required):** questions mentioning `compliance`, `kepatuhan`, `meet sla`, or `sla` + `persen` / `%` trigger `_compliance` in `engine.py` (two `run_query` counts). Week-range **compliance trend charts** use the same meet/total rule per Week (see USER_GUIDE_DEVELOPER chart examples).
- **Answer format:** scope is visible in the reply, e.g. `MTTR Compliance Week W49, Tahun 2026: 95.2% (296/311 tiket Meet SLA)`.

## 5. Future scope (roadmap)

### 5.1 Voice chat and voice commands

- **Voice input:** Speech-to-text → same intent as text chat.
- **Voice output (optional):** Short spoken summaries for counts and compliance.
- **Same rules:** Numbers and compliance % still come only from query results, not model hallucination.

### 5.2 Data sources

| Source | Role |
|--------|------|
| Excel upload / sync | Current; remains supported for ad-hoc and offline use |
| PostgreSQL | Future primary store for IFT master tracker mirror; same logical schema and column whitelist |

No requirement to integrate with unrelated internal repos; DB connection and ETL are part of this product’s evolution only.

### 5.3 Enhancements (non-exhaustive)

- Compliance grouped by vendor/region in one answer; trending across weeks
- Saved sessions, export of answers, auth for multi-tenant deployment
- Scheduled Excel → DB sync

### 5.4 Predictive analytics (v2 — Phase A–D shipped)

**Shipped on main:** **Phase A** = forecast **ticket count** per week/month (text + chart). **Phase B** = forecast **MTTR compliance %** and **mean MTTR duration (hours)** on `MTTR_Hours` / `MTTR_SA_Hours` where &gt; 0. **Phase C** = optional **Anomali terdeteksi** when the last historical period’s actual lies outside a one-step **95%** band. **Phase D** = forecast **Root Cause / Sub Cause label share %** (top-K + Lainnya); **TF-IDF + logistic text classify** (`rca_text_classify.py`); **phrase/topic trends** on chronology (`rca_topic_trends.py`, requires `scikit-learn`). Modules: `src/forecast.py`, `src/compliance_forecast.py`, `src/mttr_duration_forecast.py`, `src/rca_share_forecast.py`, `src/rca_text_classify.py`, `src/rca_topic_trends.py`.

| Aspect | Product behavior |
|--------|------------------|
| Intent | `prediksi`, `forecast`, `proyeksi`, `perkiraan`, `ramalan`, `predict` + horizon (week tokens win over month) |
| Routing | RCA share %: `root cause` / `sub cause` / `rca` / `share` / `proporsi` / `komposisi` (before ticket count). Compliance %: `compliance` / `kepatuhan` / `mttr` (without `durasi`/`mean`/`jam`). Mean hours: `mttr` + duration markers. Tickets: `tiket` / `jumlah`. |
| Method | Rolling mean + linear trend (default window 8); optional seasonal naive when history long enough |
| Text output | Mandatory disclaimer; **80% / 95%** CI; holdout **skor backtest** + **Arti skor backtest**; optional **anomaly** block (FR-P08) |
| Charts | History **solid** (default **last 12** weeks/months on axis); forecast **dashed**; **90%** band; compliance chart keeps **95%** reference line |
| Scope | Same default **year** (FR-E15) and multi-vendor (FR-E16) as descriptive paths |

Specification: **[PREDICTIVE_ANALYTICS.md](PREDICTIVE_ANALYTICS.md)** · SRS **FR-P01–FR-P15** (Appendix B acceptance P1–P15).

## 6. Success metrics

| Metric | Target |
|--------|--------|
| Numeric answer accuracy | 100% match to `run_query` on same filters (no free-form numbers in local path) |
| Time to answer common question | &lt; 3 s local; &lt; 15 s with LLM |
| User trust | UI states that figures are computed from the loaded file |

## 7. Out of scope (v1)

- Predictive metrics beyond ticket/compliance/mean-duration/RCA pillars (e.g. link availability forecast; dense embedding RCA models)
- Writing or updating tickets in source systems
- Arbitrary SQL or user-defined formulas over non-whitelisted columns
- Committing customer workbook data to public repositories (sample data stays local)

## 8. References

- [SRS.md](SRS.md) — software requirements aligned to `src/`
- [PREDICTIVE_ANALYTICS.md](PREDICTIVE_ANALYTICS.md) — predictive analytics (Phase A–D live)
- [USER_GUIDE_NOC.md](USER_GUIDE_NOC.md) — operator commands and examples · [USER_GUIDE_DEVELOPER.md](USER_GUIDE_DEVELOPER.md) — run and engine
- [DATA_DICTIONARY.md](DATA_DICTIONARY.md) — tracker columns