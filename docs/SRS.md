# Software Requirements Specification (SRS)
# IFT Incident Ticket Chatbot

## 1. Introduction

### 1.1 Purpose

Specify functional and non-functional requirements for the Streamlit chatbot that queries IFT incident tracker data from Excel (future: PostgreSQL), implemented under `src/` and `app.py`.

### 1.2 Definitions

| Term | Meaning |
|------|---------|
| Frame | In-memory `pandas.DataFrame` after `load_excel` / `clean_frame` |
| Whitelist | Columns and aggregations allowed in `run_query` and LLM tools |
| Local path | `engine.answer` → `run_query` without OpenAI |
| LLM path | `router.answer` → OpenAI with `query_rows` tool only |

## 2. System overview

```
app.py              → Streamlit UI, session state, upload/default file, chart render
src/load.py         → Excel read, normalization (vendor, zone, SLA_Status)
src/schema.py       → Column and aggregation whitelist
src/query.py        → Filter / group / aggregate runner (no eval)
src/year_scope.py   → Default Year=current calendar year when omitted
src/engine.py       → Pattern-based NL → query spec → formatted reply
src/charts.py       → Week/month ticket/compliance charts; ticket + compliance % **forecast** overlay (FR-P05)
src/compliance_forecast.py → MTTR compliance % forecast (Phase B), text + chart dispatch
src/chart_period.py → Week & month range parsing for charts
src/forecast.py     → Ticket count forecast engine, text format (`format_forecast_text`, `format_backtest_narrative_id`)
src/chart_response.py → ChartResponse(summary, figure) for UI
src/router.py       → Local first; optional OpenAI tool-calling fallback
src/rca_share_forecast.py → RCA label share % forecast (Phase D pilar 1)
src/rca_text_classify.py  → TF-IDF + logistic text classify (Phase D pilar 2; needs scikit-learn)
src/rca_topic_trends.py   → Phrase/topic trends on chronology (Phase D pilar 3)
src/rca_trend_chart.py    → Descriptive RCA composition trend charts (stacked ticket counts)
src/scope_guard.py  → Out-of-scope / predictive misfire guard (FR-E33)
```

## 3. Functional requirements

### 3.1 Data loading (`load.py`)

| ID | Requirement |
|----|-------------|
| FR-L01 | Read first worksheet of `.xlsx` via `openpyxl`. |
| FR-L02 | Trim column names; drop all-empty rows. |
| FR-L03 | Map `MTTR_NSA` → `MTTR_Hours` (hours); `NOC_Response_Time` → `NOC_Response_Minutes`. |
| FR-L04 | Parse `Date` from Excel serial or string. |
| FR-L05 | Normalize `SLA_Status` to `Meet SLA` / `Exceed SLA` when aliases match (case-insensitive). |
| FR-L06 | Expose `column_catalog(frame)` limited to `ALLOWED_COLUMNS` present in frame. |
| FR-L07 | Coerce `Year` to nullable integer (`Int64`); do **not** run `Year` through `_clean_text` (keeps numeric filters reliable). |
| FR-L08 | Normalize **Vendor** to canonical labels **Famika**, **Mandau**, **Lintasarta**, **Sentratel** (case-insensitive; typo aliases e.g. `Lintas Arta`, `Sentra Tel`). |
| FR-L09 | Normalize **Zone** aliases (`java`/`jawa` → `Java`; `non java` variants → `Non Java`). |

### 3.2 Schema enforcement (`schema.py`)

| ID | Requirement |
|----|-------------|
| FR-S01 | **LOOKUP_COLUMNS:** `CUST_TT_Number`, `Vendor_TT_Number`, `IFT_Segment_ID`. |
| FR-S02 | **FILTER_COLUMNS:** Vendor, Month, Year, Week, Zone, Circle, Region, Serpo, NSA_SA, Category, Root_Cause, Sub_Cause1, Action_Taken, SLA_Status. |
| FR-S03 | **MEASURE_COLUMNS:** MTTR_Hours, NOC_Response_Minutes, Exclude_MTTR. |
| FR-S04 | **BRIEF_COLUMNS:** selectable on row lookup only (not in aggregate whitelist): CUST_TT_Title, Segment_Name_MFD, Cut_OTDR, Action_Taken, Root_Cause, Chronology, Rectification_Status. |
| FR-S05 | **ALLOWED_AGGS:** `count`, `mean`, `nunique`. |
| FR-S06 | **mean** only on `MEAN_COLUMNS` (`MTTR_Hours`, `NOC_Response_Minutes`). |
| FR-S07 | **FILTER_OPS:** `eq`, `in`, `contains`, `gte`, `lte`. |

### 3.3 Query engine (`query.py`)

| ID | Requirement |
|----|-------------|
| FR-Q01 | Accept a JSON-like `spec`: `filters`, `group_by`, `agg`, `limit` (1–50), `sort` (`asc`/`desc`), optional `select`. |
| FR-Q02 | Reject unknown columns with `QueryError`. |
| FR-Q03 | Return structured dict: `kind` (`count` \| `rows` \| `aggregate`), `row_count`, `records`. |
| FR-Q04 | Float measures rounded to 2 decimal places in records. |
| FR-Q05 | No `eval`, no arbitrary code execution, no access to non-whitelisted columns in aggregates. |

### 3.4 Rule engine (`engine.py`)

| ID | Requirement |
|----|-------------|
| FR-E01 | Ticket ID regex: `INC-\d{8}-\d+` or `TT\d{4}-\d+` → row lookup (`run_query` with `select` brief fields); **no** default calendar year (FR-E15 skipped via `is_ticket_lookup_spec`). |
| FR-E22 | Ticket lookup reply: header `Ditemukan N Ticket(s) untuk {id}`; up to 3 matching rows; per row emit labeled lines only for non-blank fields: Title, CUST TT Number, Vendor TT Number, Vendor, Month / Year, Zone, Region, Circle, Root Cause, Sub Cause (`Sub_Cause1`), Action Taken (`Action_Taken`), Rectification Status, MTTR (2 decimal hours). Empty/null fields omitted. |
| FR-E23 | `INC-…` prefers `CUST_TT_Number`; `TT…` prefers `Vendor_TT_Number`; fallback to `CUST_TT_Number` if preferred column missing. Not found → `Tiket {id} tidak ada di data yang dimuat.` |
| FR-E02 | Detect week filter: `week` / `minggu` / `w` + number, or token `w49` / `W49` → `Week` = `W{nn}` (e.g. W06, W49). |
| FR-E03 | Month tokens (ID/EN) → `Month` filter; 4-digit year → `Year` filter. |
| FR-E04 | Substring / alias / fuzzy match for Vendor, Zone, Region, Circle, Root_Cause, Category, NSA_SA against distinct values in frame; explicit `region`/`zone`/`circle` prefixes; `Region Jawa` → Zone Java. |
| FR-E16 | After `vendor` / `untuk`, parse multiple vendor names separated by `dan` / `and` / comma; resolve each segment (whole-word, fuzzy); filter with `Vendor` op `in`; combined count and compliance answers + per-vendor breakdown when two or more named. |
| FR-E15 | **Default calendar year (all local intents):** If the user does **not** explicitly name a year (`20xx`, `tahun 20xx`, `year 20xx`), add `Year=date.today().year` before aggregation for count, Top N, mean MTTR, compliance, **week/month-range charts**, geo/vendor/week/month filters, and global totals. Never mix multiple years in one answer unless the user named a year. Implemented in `src/year_scope.py` (`apply_default_year_filters`). Skip when `Year` column missing; skip for ticket-ID lookup. Show `Tahun yyyy` in scope labels and chart captions. Clear message when current year has no rows in scope. **All new local features MUST reuse this helper** — see also FR-R07. |
| FR-E05 | Top-N via `top` / `teratas` + number; default limit 10 when ranking. |
| FR-E06 | Group-by hints: vendor, region, circle, category, root cause, month, week. |
| FR-E07 | MTTR mean when question mentions rata/average/mttr and `mttr` in text. |
| FR-E08 | Return `None` when pattern not recognized (delegates to router LLM path). Must **not** run a count aggregate when the only scope is implicit `Year=current` (FR-E15) without count/TOP/group/explicit-year/filter intent. |
| FR-E09 | All numeric answers MUST come from `run_query` results only. |
| FR-E33 | **Out-of-scope guard (`scope_guard.py`):** Before aggregates, detect meta/dev asks (slide, prompt, Cursor/Claude, repo/commit) and low-confidence predictive misfires (`predict` without ticket/compliance/MTTR forecast cues). Reply in Indonesian with supported examples; slide/prompt edits → `docs/prompt-slide-predictive-analytics-claude.md` via Cursor/Claude, not this app. Implemented in `engine.answer` (early) + `router` fallback when local engine declines. |

**MTTR / SLA compliance % (local engine):**

| ID | Requirement | Status |
|----|-------------|--------|
| FR-E10 | Compliance % = tickets with `SLA_Status == "Meet SLA"` ÷ tickets in scope × 100; round to 1 decimal. | Implemented (`_compliance`) |
| FR-E11 | Compute via two `run_query` count calls: all filters for denominator; same filters + `SLA_Status` eq `Meet SLA` for numerator. | Implemented |
| FR-E12 | Trigger when question includes `compliance` / `kepatuhan`, or `meet sla`, or `sla` with `persen` / `percent` / `%`. | Implemented |
| FR-E13 | Reply includes scope label: `Week {Wnn}`, `Tahun {yyyy}`, `Bulan {Mon}`, plus other active filters (vendor, region, …). | Implemented (`_compliance_scope`) |
| FR-E14 | When user specifies a calendar year (`20xx`), add `Year` filter together with week/month/vendor filters; required because duplicate `Week` values exist across years (e.g. 2025 and 2026). | Implemented (`_filters`) |

**Week/month-range charts (local engine, `src/charts.py`, `src/chart_period.py`):**

| ID | Requirement | Status |
|----|-------------|--------|
| FR-E17 | Recognize chart intents: `grafik` / `chart` / `graph` / `plot`, `ticket trend` / `grafik trend tiket`, `MTTR compliance` trend / `compliance trend`, with week range `W36-W49`, `W36 sampai W49`, or two+ week tokens; or **month range** when no week range (`Jul - Nov`, `bulan 7-11`) — see FR-E31. | Implemented |
| FR-E18 | **Ticket trend:** per Week in range, `run_query` count with scope filters + `Year` (FR-E15) + optional vendors (same multi-vendor parsing as counts); vertical bar chart, value labels, title `Ticket Trend W{n} - W{m}`. | Implemented |
| FR-E19 | **Compliance trend:** per Week, meet SLA count ÷ total × 100 (FR-E10/11); line chart with point labels, dashed red **95%** reference line labeled `Reference 95%`, title `MTTR Compliance W{n} - W{m}`. | Implemented |
| FR-E20 | Chart path MUST NOT use LLM; return `ChartResponse` (summary text + matplotlib `Figure`); `app.py` renders via `st.pyplot`. Short text summary includes week span, **`Tahun yyyy`**, vendors when filtered. | Implemented |
| FR-E21 | Week list sorted numerically; single-week `Week` eq filter from NL parser disabled for charts (`include_single_week=False`) so range is not collapsed to one week. | Implemented |
| FR-E24 | **Link availability trend:** recognize `grafik` + `link availability` / `link avail` + week range + **Java** or **Non Java**; optional explicit year (FR-E15). | Implemented |
| FR-E25 | **Link availability formula:** per Week, `Availability % = (1 − downtime_hours / link_hours) × 100`, clamp 0–100, 2 decimals; downtime = sum of `Downtime` in scope; link_hours = MFD inventory link count × **168** h/week when `IFT_MFD_Inventory.xlsx` is beside the app, else fallback distinct `IFT_Segment_ID` proxy on tracker fact rows (see `docs/LINK_AVAILABILITY.md` §2.1). **Java** = circles `JAYA`+`JAVA`; **Non Java** = `SMTR`+`KSMP` (Zone/Circle NL filters stripped for this chart). | Implemented |
| FR-E26 | **Link availability chart:** vertical bar per week or month, value labels (**2 decimals + `%` suffix**, e.g. `99.67%`), y-axis ~98–100%, dashed reference **≥99.7%** (Java) or **≥99.5%** (Non Java); titles `Link Availability JAVA (JAYA & JAVA)` / `Link Availability Non Java (SMTR & KSMP)`. | Implemented |
| FR-E27 | **MTTR SA/NSA duration charts:** `Grafik MTTR SA` / `MTTR NSA` / `MTTR SA & NSA` + week range; per Week mean `MTTR_SA_Hours` (kolom `MTTR_SA`) and/or mean `MTTR_Hours` (kolom `MTTR_NSA`) **only on tickets where that column > 0**—scope is Week/Year/Vendor/… filters **without** `NSA_SA`; **grouped** side-by-side bars (orange SA, blue NSA), y-axis `h:mm`, references **4:00** (SA) and **8:00** (NSA) per metric—not stacked sum; optional multi-vendor (FR-E16). Chart text does not treat `NSA_SA` as an implicit filter from phrases like “MTTR NSA”. | Implemented |
| FR-E29 | **MTTR SA/NSA duration text:** `Berapa MTTR SA` / `MTTR NSA` (+ Week, vendor, year, …); same means as FR-E27 (`MTTR_SA_Hours` / `MTTR_Hours` on rows with value **> 0** only)—**not** `NSA_SA` from NL “NSA”; reply states count in denominator (e.g. `dari 329 tiket`); labels **MTTR SA** / **MTTR NSA**; durations **`h:mm`** when ≥ 1 hour, else **minutes only**; references **4:00** / **8:00**; no `NSA_SA=NSA` in duration phrasing. Both metrics in one question when user asks SA & NSA. **Canonical:** text answers define the displayed duration; chart bar labels for a given week/month use the same `mean_mttr_duration_hours` + formatting (`mttr_mean_chart_label`). | Implemented |
| FR-E28 | **Link availability multi-vendor:** same `Vendor` op `in` parsing as counts (`vendor …`, `untuk vendor …`, Famika Mandau phrase); denominator = MFD `Vendor_MS` rows (`Sentratel` → `SENTRATEL`) when inventory file loaded, else distinct `IFT_Segment_ID` proxy after Vendor + Year + band circles. | Implemented |
| FR-E30 | **Month scope (text):** parse single month or range (`Jul - Nov`, `Juli sampai November`, `bulan 7-11`, `Nov`) → filter `Month` eq or `in`; scope label `Bulan Jul - Nov` (not raw list). **Month range** aggregates the **full range** in one text answer (compliance %, counts, MTTR means)—not only the first month; acceptance: `Berapa MTTR compliance Jul - Nov` must not read as “Bulan Jul:” only. Same default year rules as week (FR-E15). | Implemented (`engine._filters`, `chart_period`) |
| FR-E31 | **Month scope (charts):** charts accept month range when week range absent; **all** trend charts (ticket, compliance, MTTR duration, link availability) use **month axis** (one bucket per month, labels `Jul` … `Nov`). Summary/caption may include **`data minggu Wn - Wm`** from distinct weeks in scoped data. Explicit week range still wins (week axis). Chart path disables single-month NL filter duplication (`include_single_month=False`). | Implemented (`src/chart_period.py`, `charts.py`, `mttr_sa_nsa.py`, `link_avail.py`) |
| FR-E32 | **Compliance trend chart summary (multi bucket):** line plot = % per Week or Month (FR-E10 per bucket). Footer shows **aggregate** compliance % = total Meet SLA ÷ total tickets in range **with those counts** (must match text C4 for same filters). If bucket count > 1, also state **arithmetic mean of per-bucket line values** separately—not paired with aggregate counts (mirror `mttr_sa_nsa._duration_summary_extra`). Single bucket: one % + counts aligned with text. | Implemented (`charts._compliance_summary_extra`) |
| FR-E34 | **RCA composition trend chart:** `grafik` + `trend`/`tren`/`komposisi` + `rca` / root cause / akar penyebab — **not** predictive share forecast, **not** phrase-topic text (`rca_trend_chart.py`). Week range or month buckets; **cross-year months** when user names years per segment (`Oct Nov Dec 2025 Jan Feb 2026` via `parse_month_year_buckets`). **Stacked bar ticket counts** per period (y-axis **Jumlah tiket**): top-K `Root_Cause` or `Sub_Cause1` + **Lainnya** (optional rule **kategori aturan** on chronology+title). Segment labels show integer counts when large enough; **bold total** atop each bar; summary cites stacked counts + **Total tiket di rentang**. Multi-vendor FR-E16. | Implemented (`tests/test_rca_trend_chart.py`) |

### 3.5 Predictive analytics (forecast engine)

Modules `src/forecast.py`, `src/compliance_forecast.py`, `src/mttr_duration_forecast.py`, `src/rca_share_forecast.py`, `src/rca_text_classify.py`, `src/rca_topic_trends.py` + hooks in `engine.py` / `charts.py`. **Phase A–D** live: ticket count, compliance %, mean MTTR hours, last-period anomaly flag, RCA share %, text classify, phrase/topic trends. **Dependency:** `scikit-learn` in `requirements.txt` for FR-P13 / FR-P15 (TF-IDF, `LogisticRegression`, NMF). Product detail: [PREDICTIVE_ANALYTICS.md](PREDICTIVE_ANALYTICS.md).

| ID | Requirement | Status |
|----|-------------|--------|
| FR-P01 | **Predictive intent detection:** recognize NL phrases (`prediksi`, `forecast`, `proyeksi`, `perkiraan`, `ramalan`, `predict`) with horizon (e.g. next week, `W51-W52`, “minggu depan”, `4 minggu ke depan`; or month names / `Jul-Nov`, `bulan Desember`, `bulan depan`); week tokens take precedence over month; **compliance %** when predictive + (`compliance` / `kepatuhan` / `mttr` without duration wording / SLA+%); **mean MTTR hours** when predictive + `mttr` + (`durasi`, `rata-rata`, `mean`, `jam`, …) **or** explicit `mttr sa` / `mttr nsa`; ticket count when ticket/jumlah wording; distinguish from descriptive intents. **Duration forecast labels:** user-facing **MTTR SA** / **MTTR NSA** (never ambiguous bare “MTTR” when column is `MTTR_Hours`); column map `MTTR_SA_Hours` / `MTTR_Hours` per `mttr_sa_nsa.py`. | **Implemented** (ticket + compliance % + mean MTTR hours) |
| FR-P02 | **Forecast engine module:** build **weekly** (primary) or **monthly** aggregate series via existing `run_query` + filters; compute point forecast using **rolling mean + linear trend** on last **N** periods (default N=8 weeks or 8 months); optional **seasonal naive** when history ≥52 weeks / ≥12 months in scope year and better holdout RMSE (lag 52 / 12); monthly path uses minimum **6** bulan riwayat; expose structured result (points, ci80/ci90/ci95, backtest metrics on last holdout periods, method, scope label, grain). | **Implemented** (ticket + compliance % + **mean MTTR hours** via `forecast_from_array`) |
| FR-P03 | **Scoped filters:** before series build, apply **FR-E15** (`year_scope`) and **FR-E16** (multi-vendor `Vendor` op `in`) parity with descriptive paths; reject or message when history &lt; minimum weeks (e.g. 12) or months (e.g. 6) in scope. | **Implemented** (all predictive series) |
| FR-P04 | **Disclaimer text:** every predictive reply includes mandatory warning (projection not fact; based on loaded historical data; accuracy not guaranteed)—standard copy in PREDICTIVE_ANALYTICS.md §5. | **Implemented** |
| FR-P07 | **Backtest narrative (text):** when holdout backtest metrics are shown, append concise Indonesian **Arti skor backtest** (plain-language MAPE/MAE/RMSE, one-line conclusion, operational pegangan with seasonality disclaimer; not SLA certification). | **Implemented** |
| FR-P05 | **Chart overlay forecast:** when user requests predictive chart, render **historical** period solid (existing styles) and **forecast** period dashed line; shaded **90%** prediction band with **readable numeric labels** on lower/upper band bounds at each forecast period (so users need not read the y-axis); summary cites `Tahun yyyy` and vendors like FR-E20. Text replies keep **80% / 95%** intervals per FR-P02. **Chart UX (history tail):** plot at most the **last 12** weeks or months of history (`FORECAST_CHART_DISPLAY_WINDOW_N_WEEK` / `FORECAST_CHART_DISPLAY_WINDOW_N_MONTH` in `forecast.py`, default 12) via `_trim_chart_display_history` before `plot_ticket_forecast` / compliance chart path—**does not** change FR-P02 training `window_n` (default **8**). Forecast math, text answers, and backtest use full scoped series. | **Implemented** (ticket + compliance % + **mean MTTR** `plot_mttr_duration_forecast`) |
| FR-P06 | **No hallucination:** all forecast numbers, intervals, and scope labels MUST come from forecast module output only; LLM path (if any) may paraphrase but MUST NOT invent metrics (same rule as FR-E09 / FR-R04). | **Implemented** (`router` blocks LLM for unmatched predictive) |
| FR-P08 | **Last-period anomaly flag:** on ticket, compliance %, or mean MTTR **text** forecasts (and optionally chart summary), if the **last historical** week/month actual lies outside the **one-step 95%** band, append a short Indonesian **Anomali terdeteksi** block naming the period; no external alerting. | **Implemented** |
| FR-P09 | **RCA share forecast intent:** when predictive + (`root cause`, `akar penyebab`, `sub cause`, `rca`, `share`, `proporsi`, `komposisi`), route to `rca_share_forecast` **before** generic ticket forecast; column **Sub_Cause1** when sub-cause wording present, else **Root_Cause**. | **Implemented** (text path) |
| FR-P10 | **Compositional share engine:** weekly/monthly series of label **counts** (top-K by total in scope, default K=5; remainder **Lainnya** including blanks); forecast counts via `forecast_from_array`; normalize projected counts per horizon to **~100%** proportions; same min history as FR-P03 (12 weeks / 6 months). **Text per horizon:** bullet `- {label}: {n} tiket ({pct}%)` (1 or 2 decimal % when shares small); line `Total proyeksi: {sum} tiket`. | **Implemented** |
| FR-P11 | **RCA disclaimer:** in addition to FR-P04, state that output is historical **label proportion projection**, **not** automatic disaster root-cause classification (`PREDICTIVE_ANALYTICS.md` §9.6). | **Implemented** |
| FR-P12 | **RCA text classify intent:** `wants_rca_text_classify` — «klasifikasi», audit sample, atau prediksi label dari chronology/judul (**not** share forecast); in `engine.answer`, dispatch `try_rca_text_classify_answer` **before** `try_rca_share_forecast_answer` (disjoint intents). | **Implemented** |
| FR-P13 | **RCA text classifier:** TF-IDF (uni+bi-gram) + multinomial logistic on concat `Chronology` + `CUST_TT_Title`; target `Root_Cause` or `Sub_Cause1` via `rca_label_column`; min **30** rows, **2** labels, **≥5** samples/class — polite refusal with counts; optional user snippet top-3; holdout audit when «audit»; disclaimer not official RCA. **Acceptance (operasional):** panduan scope merekomendasikan klasifikasi/audit pada scope lebar (tahun + minggu/bulan) **tanpa** filter vendor default; filter vendor tunggal hanya untuk audit kontraktor dengan periode panjang — tolerant label langka & normalisasi per §9.7 / `PREDICTIVE_ANALYTICS.md` §9.7.1 & `USER_GUIDE_NOC`. | **Implemented** |
| FR-P14 | **RCA topic trends intent:** `wants_rca_topic_trends` — tren frasa / cluster / topik / kategori RCA kronologi within scoped week/month; descriptive only (**not** label share forecast). | **Implemented** |
| FR-P15 | **RCA topic engine:** rule-based **Kategori Utama / Sub-Kategori** via `map_detailed_rca` on chronology+title (`rca_rule_categories.py`); chat bullets for category + sub-category counts; optional **NMF** topic groups when cluster/topik asked; min **8** narratives ≥12 chars; **no** ranked TF-IDF phrase list in user-facing text (TF-IDF internal for NMF / `_corpus_top_terms` in tests); `CATEGORY_DISCLAIMER` + `TOPIC_DISCLAIMER` (indicative; not official RCA; numeric-anomaly note without product phase labels); dense embeddings deferred per PREDICTIVE_ANALYTICS.md §9.8. | **Implemented** |

### 3.6 Router (`router.py`)

| ID | Requirement |
|----|-------------|
| FR-R01 | Call `engine.answer` first; if non-`None`, return immediately. |
| FR-R02 | Without `OPENAI_API_KEY`, return FR-E33 out-of-scope / supported-examples message (not silent LLM). |
| FR-R03 | With API key, use OpenAI chat completions with one tool `query_rows` whose parameters enum lists `ALLOWED_COLUMNS`, `FILTER_OPS`, `ALLOWED_AGGS`. |
| FR-R04 | System prompt: every number must come from tool; do not invent data. |
| FR-R05 | If model returns no tool calls, return safe message without fabricated metrics. |
| FR-R06 | Load env via `python-dotenv` (`.env` not committed). |
| FR-R07 | Before each `query_rows` execution, if the user did not name a year, inject `Year=date.today().year` into tool `filters` via `year_scope.apply_default_year_to_spec` (**same rules as FR-E15**, including charts and any future aggregates). Skip for ticket-ID-only lookups; return tool error JSON when current year has no rows in scope. |

### 3.7 Application (`app.py`)

| ID | Requirement |
|----|-------------|
| FR-A01 | Streamlit UI title **“RAIAGRID - Chatbot & AI Assistant”**; main caption states metrics are calculated from loaded tracker data (no fabrication). Page config title matches product branding. |
| FR-A02 | Session state: `frame`, `messages`. |
| FR-A03 | Sidebar uploader + row count + column catalog. |
| FR-A04 | Chat input; example pills when no messages and data loaded. |
| FR-A05 | Warn if user sends message without data. |
| FR-A06 | When `router.answer` returns `ChartResponse`, render `summary` as markdown and `figure` with `st.pyplot`; persist both in session message history for scroll-back. |

## 4. Data rules

1. **Numbers from query only** on all answer paths that report metrics (local and LLM-after-tool).
2. **SLA / MTTR compliance %:** numerator = count where `SLA_Status` is `Meet SLA`; denominator = count in scope after all filters (week, year, vendor, …); exclude no rows from denominator unless product adds explicit exclude rules (e.g. `Exclude_MTTR`) in a future version.
3. **Week format** in cleaned data: `W01` … `W52` style strings as in source tracker.
4. **Year format:** integer column; sample tracker contains **2025** and **2026**. Duplicate `Week` labels across years require FR-E15 / FR-R07 whenever year is omitted.
5. **Default year module:** `src/year_scope.py` is the only place that decides implicit `Year`; do not duplicate logic in new modules.
6. **MTTR SA** mean uses `MTTR_SA_Hours` (`MTTR_SA` in Excel) **only where > 0**; **MTTR NSA** mean uses `MTTR_Hours` (`MTTR_NSA`) **only where > 0**. Denominator = count of those rows, not all tickets in scope. Do not combine via `NSA_SA` filter. Generic “MTTR” without SA/NSA may still mean `MTTR_Hours` (NSA column). References: **4:00** (SA), **8:00** (NSA/total). **Single implementation:** `mean_mttr_duration_hours` + `format_mttr_duration_text` / `mttr_mean_chart_label` in `mttr_sa_nsa.py` (optional Week/Month bucket); rounded to 2 decimals before display. **Acceptance:** same filters → text answer duration **equals** chart bar label for that week/month (e.g. deck **D1** global W43 NSA vs bar W43; **D3** November text vs **I1** Nov bar). Multi-period chart footers state **arithmetic mean of per-period bar values**, not one-shot mean over all tickets in the range nor single-week text. **Grouped** SA/NSA duration charts (FR-E27)—not stacked. Regression: `scripts/smoke_charts.py`.

## 5. Non-functional requirements

| ID | Category | Requirement |
|----|----------|-------------|
| NFR-01 | Security | No secrets in repo; `.env` gitignored; tool schema prevents column injection. |
| NFR-02 | Performance | Single-machine; entire sheet loaded in memory (typical ~15k rows). |
| NFR-03 | Maintainability | Small modules: load, schema, query, engine, router. |
| NFR-04 | i18n | Replies follow user language on LLM path; local messages mixed ID/EN as implemented. |
| NFR-05 | Portability | Python 3.11+; dependencies in `requirements.txt`. |

## 6. User documentation (deliverables)

| Document | Audience | Content |
|----------|----------|---------|
| `docs/USER_GUIDE_NOC.md` | All users (ID) | **Canonical** user doc (NOC/vendor/analyst/management): commands, MTTR text/chart rules, deck codes A–J, link availability; **Contoh perintah resmi** maintained here first—**not** duplicated in USER_GUIDE_DEVELOPER |
| `docs/QUICK_REFERENCE.md` | All users | One-page cheat sheet incl. **Contoh perintah resmi** |
| `docs/USER_GUIDE_DEVELOPER.md` | Admins / developers | Install, env, engine modules (`mttr_sa_nsa.py`, `chart_period.py`), smoke test—points to USER_GUIDE_NOC for commands |
| SRS Appendix A | QA / product | Acceptance example commands mapped to FR IDs |
| SRS Appendix B | QA / product | Predictive acceptance commands mapped to FR-P01–P15 |
| `docs/PREDICTIVE_ANALYTICS.md` | Product + engineering | Predictive v2 scope, method, disclaimer, phases |
| PRD §4.3.1 / USER_GUIDE_DEVELOPER | Product + engineering | Default calendar year and chart capabilities (source of truth) |

## 7. External interfaces

| Interface | Protocol |
|-----------|----------|
| User | HTTPS (Streamlit) — local dev default `localhost:8501` |
| OpenAI | HTTPS API, optional, env `OPENAI_API_KEY`, `OPENAI_MODEL` (default `gpt-4o-mini`) |
| Excel | File upload bytes or path to local `.xlsx` |
| PostgreSQL | **Future** — not implemented in v1 |

## 8. Traceability matrix (modules)

| Module | FR IDs |
|--------|--------|
| load.py | FR-L01–L09 |
| schema.py | FR-S01–S07 |
| query.py | FR-Q01–Q05 |
| year_scope.py | FR-E15, FR-R07 |
| scope_guard.py | FR-E33 |
| engine.py | FR-E01–E23, E33 (incl. E10–E14 compliance), chart dispatch to `charts.py` |
| charts.py | FR-E17–E21, FR-E24–E28, FR-P05 |
| link_avail.py | FR-E24–E25, FR-E28 |
| mttr_sa_nsa.py | FR-E27, FR-E29 |
| chart_response.py | FR-E20 |
| forecast.py | FR-P02–P04, FR-P06–P08 (ticket engine + text + anomaly helpers); `forecast_from_array` shared core |
| compliance_forecast.py | FR-P02, FR-P04, FR-P06–P08 (compliance %); charts via `try_compliance_forecast_chart` + FR-P05 |
| mttr_duration_forecast.py | FR-P01–P02, FR-P04–P08 (mean MTTR hours); charts via `try_mttr_duration_forecast_chart` + FR-P05 |
| rca_share_forecast.py | FR-P09–P11 (RCA label share %); text via `try_rca_share_forecast_answer` |
| rca_text_classify.py | FR-P12–P13 (RCA text classify); `try_rca_text_classify_answer` |
| rca_topic_trends.py | FR-P14–P15 (phrase/topic trends); `try_rca_topic_trends_answer` |
| rca_trend_chart.py | FR-E34 (descriptive RCA composition stacked-count chart) |
| engine.py (forecast dispatch) | FR-P01, FR-P09, FR-P12, FR-P14 |
| router.py | FR-R01–R07 |
| app.py | FR-A01–A06 |

## Appendix A — Contoh perintah resmi (acceptance examples)

**Canonical copy-paste list (20 commands):** [USER_GUIDE_NOC.md § Contoh perintah resmi](USER_GUIDE_NOC.md#contoh-perintah-resmi). Table below maps each line to FR IDs for QA. Unless a row names a year or is ticket lookup, **FR-E15** applies (current calendar year only, e.g. 2026).

| # | Example command | Primary FR |
|---|-----------------|------------|
| 1 | `Berapa jumlah tiket?` | FR-E15, FR-E09 (global count) |
| 2 | `Berapa jumlah tiket W49` | FR-E02, FR-E15 |
| 3 | `Berapa jumlah tiket di W49 untuk Famika Mandau dan Sentratel?` | FR-E02, FR-E16, FR-E15 |
| 4 | `Top 5 vendor terbanyak` | FR-E05, FR-E06, FR-E15 |
| 5 | `Berapa MTTR compliance di W49?` | FR-E10–E14, FR-E02, FR-E15 |
| 6 | `Berapa MTTR compliance di W49 untuk Famika Mandau dan Sentratel?` | FR-E10–E14, FR-E16 |
| 7 | `Grafik trend tiket W36 sampai W49` | FR-E17, FR-E18, FR-E15 |
| 8 | `Grafik trend tiket W36 sampai W49 untuk Famika Mandau dan Sentratel` | FR-E17, FR-E18, FR-E16 |
| 9 | `Grafik MTTR compliance W36 sampai W49` | FR-E17, FR-E19, FR-E10–E11 |
| 10 | `Grafik MTTR compliance W36 sampai W49 untuk Famika Mandau dan Sentratel` | FR-E17, FR-E19, FR-E16 |
| 11 | `MTTR compliance W49 tahun 2025` | FR-E14, FR-E10–E14 |
| 12 | `MTTR compliance W49 tahun 2025 untuk Famika Mandau dan Sentratel` | FR-E14, FR-E16 |
| 13 | `Grafik trend link availability W36 sampai W49 Java` | FR-E24–E26, FR-E15 |
| 14 | `Grafik trend link availability W36 sampai W49 Non Java` | FR-E24–E26, FR-E15 |
| 15 | `Grafik trend link availability W36 - W49 Java vendor Famika Mandau Sentratel` | FR-E24–E26, FR-E28, FR-E16 |
| 16 | `Grafik trend link availability W36 - W49 Non Java vendor Famika Mandau Sentratel` | FR-E24–E26, FR-E28, FR-E16 |
| 17 | `Grafik MTTR SA W40 - W49 untuk vendor Famika Mandau dan Sentratel` | FR-E27, FR-E16 |
| 18 | `Grafik MTTR NSA W40 - W49 untuk vendor Famika Mandau dan Sentratel` | FR-E27, FR-E16 |
| 19 | `Grafik MTTR SA & NSA W40 - W49 untuk vendor Famika Mandau dan Sentratel` | FR-E27, FR-E16 |
| 20 | `INC-20261203-00004272` | FR-E01, FR-E22, FR-E23 (no FR-E15) |

**Notes:**

- Omitting year → **current calendar year** only (FR-E15, FR-R07).
- **Famika Mandau** in one phrase → vendors **Famika** and **Mandau** (FR-E16).
- Row 20 is **ticket lookup** by `CUST_TT_Number`; searches full loaded workbook.
- Extra variants (e.g. link availability `tahun 2025`) are valid but not in the canonical 20; document new primary examples in USER_GUIDE_NOC first.
- **Link availability + Sentratel (rows 15–16):** With MFD inventory loaded, denominator counts `Vendor_MS` after Circle band; chat vendor **Sentratel** must map to **`SENTRATEL`** (not legacy `SUBMARINE`). Acceptance: multi-vendor Java LA with Famika+Mandau+Sentratel includes Sentratel inventory rows when present (e.g. **55** distinct `Unique_ID` on sample MFD export—see `DATA_DICTIONARY.md` §7).

**Deck demo codes (training):** `docs/USER_GUIDE_NOC.md` § Kode demo deck maps **A–J** (B1, C4, D1–D4, H2, I1, …) to `Chatbot_Demo_Perintah_Resmi.pptx`; scope examples **D1** (global W43 NSA) vs **H2** (vendor W43 bar) may differ by filter—expected.

User docs: `docs/USER_GUIDE_NOC.md` (§ Contoh perintah resmi), `docs/QUICK_REFERENCE.md`, `docs/USER_GUIDE_DEVELOPER.md`.

## Appendix B — Contoh perintah prediktif (acceptance)

**Status:** Phase A — P1–P3b; Phase B — **P4–P5** compliance % + **P5b** mean MTTR hours; Phase C — **P7** anomaly (when data triggers); P6 insufficient-history. Copy: [PREDICTIVE_ANALYTICS.md](PREDICTIVE_ANALYTICS.md).

| # | Example command | Primary FR | Acceptance |
|---|-----------------|------------|------------|
| P1 | `Prediksi jumlah tiket W51-W52` | FR-P01, FR-P02, FR-P03, FR-P04, FR-P06, FR-P07 | **Implemented** — smoke_forecast (80/95% CI, skor backtest, **Arti skor backtest**) |
| P2 | `Forecast tiket 4 minggu ke depan untuk Famika Mandau dan Sentratel` | FR-P01, FR-P02, FR-P03, FR-P04, FR-P07, FR-E16 | **Partial** (vendor filter; no per-vendor breakdown) |
| P3 | `Grafik prediksi trend tiket W48 sampai W52` | FR-P01, FR-P05, FR-P02 | **Implemented** — smoke_forecast |
| P3b | `Prediksi jumlah tiket bulan Desember` / `Grafik prediksi tiket Jul-Nov` | FR-P01, FR-P02, FR-P05, FR-P07 (teks) | **Implemented** — smoke_forecast (monthly grain) |
| P4 | `Forecast MTTR compliance minggu depan` | FR-P01, FR-P02, FR-P04 | **Implemented** — smoke_compliance_forecast (FR-E10 %; disclaimer; MAE in poin %) |
| P5 | `Prediksi kepatuhan MTTR W50 tahun 2026` / `grafik prediksi mttr compliance w51 w52` | FR-P03, FR-P02, FR-P04, FR-P05 | **Implemented** — year scope + forecast chart (history tail + W51/W52) |
| P6 | `Prediksi jumlah tiket minggu depan` (workbook &lt; 12 weeks in scope) | FR-P03 | Clear insufficient-history message; **no** fabricated forecast values |
| P5b | `Prediksi rata-rata durasi MTTR W51-W52` (label **MTTR NSA**) / `Prediksi MTTR SA …` / `Forecast mean MTTR minggu depan` | FR-P01, FR-P02, FR-P04, FR-P07 | **Implemented** — `smoke_mttr_duration_forecast.py` (units **jam**, CI 80%/95%, backtest, SA/NSA labels) |
| P5c | `Grafik prediksi rata-rata durasi mttr w51 w52` | FR-P01, FR-P05, FR-P02 | **Implemented** — history tail ≤12 + dashed forecast + 90% band |
| P7 | Any P1/P4/P5b text forecast when last historical period is an outlier | FR-P08 | Optional block **Anomali terdeteksi** (one-step 95% band); `tests/test_forecast_anomaly.py` |
| P8 | `Prediksi proporsi root cause minggu depan` | FR-P09, FR-P10, FR-P03, FR-P04, FR-P11 | **Implemented** — top-K + Lainnya; per label **N tiket (X%)** + **Total proyeksi**; `Tahun yyyy`; `tests/test_rca_share_forecast.py` |
| P9 | `Forecast share sub cause W51-W52 tahun 2026` | FR-P09, FR-P10, FR-P03, FR-P11 | **Implemented** — `Sub_Cause1` column; multi-week horizon; ticket counts per label |
| P10 | `Proyeksi komposisi akar penyebab 4 minggu ke depan untuk Famika Mandau` | FR-P09–P11, FR-E16 | **Implemented** — vendor filter parity |
| P11 | `Prediksi share RCA` dengan riwayat &lt; 12 minggu dalam scope | FR-P03, FR-P10 | Pesan riwayat tidak cukup; **no** fabricated % |
| P12 | `Klasifikasi root cause dari chronology audit sample` | FR-P12, FR-P13, FR-E15 | **Implemented** — TF-IDF + logistic; holdout audit; `tests/test_rca_text_classify.py` |
| P13 | `Prediksi sub cause dari judul tiket kronologi` (data &lt; ambang) | FR-P13 | Tolak sopan + hitungan per label |
| P14 | `Tren frasa kronologi minggu W49` | FR-P14, FR-P15, FR-E15 | **Implemented** — ringkasan kategori + sub-kategori (aturan); tanpa daftar frasa TF-IDF di chat; `tests/test_rca_topic_trends.py` |
| P15 | `Cluster chronology minggu W49 tahun 2026` | FR-P14–P15 | **Implemented** — kategori aturan + kelompok topik NMF (indikatif); disclaimer `TOPIC_DISCLAIMER` |

**Notes:**

- Omitting year → **current calendar year** for historical series (FR-P03 / FR-E15).
- LLM-enabled deployments: after tool/module returns `ForecastResult`, model must not alter numeric fields (FR-P06 / FR-R04).