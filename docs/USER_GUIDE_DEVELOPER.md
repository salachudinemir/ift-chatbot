> **Bookmark redirect:** This document was formerly named `USER_GUIDE.md`.

# User Guide (Developer)
# IFT Incident Ticket Chatbot

**Untuk semua pengguna (operator, vendor, analyst):** baca dulu **[USER_GUIDE_NOC.md](USER_GUIDE_NOC.md)** (Bahasa Indonesia, bahasa awam).  
**Lembar cepat:** [QUICK_REFERENCE.md](QUICK_REFERENCE.md).

Di bawah ini panduan **teknis** untuk menjalankan aplikasi, variabel lingkungan, dan detail engine (developer / admin).

**Cakupan chat:** pertanyaan tentang prompt slide, Cursor/Claude, atau repo dijawab penolakan sopan (FR-E33); edit materi slide → `docs/prompt-slide-predictive-analytics-claude.md` di luar app Streamlit ini.

## Prerequisites

- Python 3.11 or newer
- Windows, macOS, or Linux
- **`scikit-learn`** (via `requirements.txt`) for Phase D RCA text classify (TF-IDF + `LogisticRegression`) and topic trends (**NMF**; chronology TF-IDF via `make_tfidf_vectorizer_for_topic_chronology` is **internal** — `_corpus_top_terms` / matrix for NMF, not listed in chat output)

## Quick start (local)

1. Clone or copy the project to your machine.
2. Create a virtual environment and install dependencies:

```powershell
cd D:\Python\chatbot
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

3. Place your tracker workbook as `Master_Tracker_Analysis.xlsx` in the project root (same folder as `app.py`), **or** upload any compatible `.xlsx` in the sidebar.

   Sample workbooks are **not** stored in Git. Keep them on your machine only.

4. (Optional) For analytical questions outside local patterns, create `.env`:

```env
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
```

Never commit `.env`.

5. Run the app:

```powershell
streamlit run app.py
```

Open the URL shown (usually `http://localhost:8501`).

## Using the UI

| Area | Action |
|------|--------|
| Sidebar → Workbook Excel | Upload `.xlsx` to replace data |
| Sidebar → column table | Allowed columns detected in your file |
| Chat | Type questions in Indonesian or English |
| Pills | Example questions when chat is empty |

The main caption states that metrics are computed from loaded data (not fabricated). In v1 the source is the **Excel workbook in session** (`load_excel` → in-memory `DataFrame`), not a live external DB connection.

## Contoh perintah resmi (canonical examples)

**Single source of truth:** the full copy-paste list (20 commands), **month equivalents** (`Setara bulan`), category notes, and Indonesian explanations live only in **[USER_GUIDE_NOC.md § Contoh perintah resmi](USER_GUIDE_NOC.md#contoh-perintah-resmi)** and **[§ Minggu dan bulan](USER_GUIDE_NOC.md#minggu-dan-bulan-kolom-week--month)**. [QUICK_REFERENCE.md](QUICK_REFERENCE.md) mirrors the same block for one-page printing. Update **USER_GUIDE_NOC** first when adding or changing chat commands; then sync QUICK_REFERENCE and SRS Appendix A.

Engine mapping notes (no duplicate command list here):

- **No year in text** → `Year = current calendar year` (e.g. 2026); see [Default calendar year](#default-calendar-year-all-answers) (FR-E15).
- **Famika Mandau** (without `dan` between them) → vendors **Famika** and **Mandau** (FR-E16).
- **`INC-20261203-00004272`** → ticket lookup only (FR-E01, FR-E22); no default year filter.

## Example questions (local engine)

These patterns are handled without OpenAI:

| Topic | Example |
|-------|---------|
| Total count | `Berapa jumlah tiket?` |
| Top vendors | `Top 5 vendor terbanyak` |
| MTTR by vendor | `Rata-rata MTTR per vendor` |
| Week filter | `Berapa jumlah tiket week 6?` / `minggu 6` / `W49` |
| Month filter | `Berapa jumlah tiket November?` / `Nov` / `bulan 11` / `Jul - Nov` (column `Month`; SRS **FR-E30**) |
| Year filter | Explicit: `… januari 2025`, `… tahun 2026`, or any `20xx` in the question |
| Zone / Circle / Region | `jumlah tiket zone Java`, `compliance circle JAVA`, `tiket region JBRO`, `Region Jawa` → **Zone Java** |
| MTTR compliance | `Berapa MTTR compliance di W49` (current year implied) or `… W49 tahun 2025` |
| Week + multiple vendors | `Berapa total TT di W49 untuk Famika dan Sentratel` → `Week=W49`, default year, union of listed vendors; answer shows **total** plus `Vendor=…` per vendor. Colloquial **Famika Mandau** (without `dan` between them) resolves to **Famika** and **Mandau**. |
| Week + multi-vendor compliance | `Berapa MTTR Compliance di W49 untuk Famika dan Sentratel?` → combined % plus `Vendor=…` per-vendor lines |
| Ticket lookup | `INC-20250101-1` or `TT2025-1234` — see [Ticket lookup output](#ticket-lookup-output) |
| **Ticket trend chart** | `Grafik trend tiket W36 sampai W49` / `Grafik trend tiket Jul - Nov` (month axis) |
| **Compliance trend chart** | `Grafik MTTR compliance W36 sampai W49` / `Grafik MTTR compliance Jul - Nov` (month axis) |
| **Link availability trend** | `Grafik trend link availability W36 sampai W49 Java` / `… Non Java` |
| **MTTR SA / NSA duration** | `Grafik MTTR SA W40-W49` / `Grafik MTTR NSA …` / `Grafik MTTR SA & NSA …` (+ optional vendors) |

Week values in data look like `W01`, `W06`, `W49`, etc. The engine maps “week 6” or `W06` → filter `Week=W06`.

### Charts in chat (local engine)

Charts are drawn in the chat panel with **matplotlib** (`st.pyplot`). Ticket trend and MTTR compliance use **`run_query`**; link availability uses **`src/link_avail.py`** on `Downtime` with denominators from **`IFT_MFD_Inventory.xlsx`** when present (else distinct `IFT_Segment_ID` on tracker rows). Multi-vendor link availability filters MFD rows by **`Vendor_MS`** (tracker **Sentratel** → **`SENTRATEL`**; SRS **FR-E28**). The model is not used for chart numbers.

| Chart | What you ask | What you get |
|-------|----------------|---------------|
| **Ticket trend** | `grafik`, `chart`, or `ticket trend` + **week or month range** | Blue vertical bars per **Week** or **Month** (FR-E31). Week: title `Ticket Trend W36 - W49`. Month: `Ticket Trend Jul - Nov`, X = `Jul` … `Nov`. |
| **MTTR compliance trend** | `grafik MTTR compliance`, `compliance trend`, etc. + week or month range | Red line per Week or Month; dashed **95%** reference. Titles `MTTR Compliance W36 - W49` or `MTTR Compliance Jul - Nov`. |
| **Link availability trend** | `grafik trend link availability` + week or month range + **Java** or **Non Java** | **Week** or **Month** axis (FR-E31). Month: `Link Availability … Jul - Nov`, X = `Jul` … `Nov`; caption may note underlying week span (`data minggu Wn - Wm`). Green bars with **2-decimal `%` labels** on each bar (FR-E26), references **≥99.7%** / **≥99.5%**. See [LINK_AVAILABILITY.md](LINK_AVAILABILITY.md). |
| **MTTR SA / NSA (hours)** | `Grafik MTTR SA …` / `MTTR NSA …` / `SA & NSA …` + week or month range | **Week** or **Month** axis; month → title `MTTR SA & NSA Jul - Nov`, X = bulan. Means on rows with value **&gt; 0** only (no `NSA_SA`). **Grouped** side-by-side bars for SA & NSA (not stacked); `h:mm`, references **4:00** / **8:00**. Multi-period chart **summary** = arithmetic mean of bar values—see [USER_GUIDE_NOC § MTTR rules](USER_GUIDE_NOC.md#mttr-durasi--aturan-angka-teks--grafik). |
| **RCA composition trend (descriptive)** | `grafik trend rca` / `komposisi root cause` + week or month range | **`src/rca_trend_chart.py`** → stacked **ticket counts** (not %); segment count labels + bold **total** above each bar; y-axis `Jumlah tiket`. Distinct from share forecast and phrase trends. SRS **FR-E34**. |
| **MTTR SA / NSA (text)** | `Berapa MTTR NSA di W43?` / `Berapa MTTR SA …` (+ vendor, year) | Same mean rule as charts; reply includes **`dari N tiket`** (denominator count); **`h:mm`** (≥ 1 h) or minutes only (&lt; 1 h); references **4:00** / **8:00**—never implicit `NSA_SA=NSA`. Bar label for the same week/month + filters **matches** text. See [USER_GUIDE_NOC § MTTR SA/NSA](USER_GUIDE_NOC.md#rata-rata-durasi-mttr-sa--nsa-jam). |
| **Ticket forecast (Phase A)** | `Prediksi jumlah tiket …` / `Grafik prediksi tiket …` (+ week or month horizon) | **Text:** `src/forecast.py` → `format_forecast_text` (80%/95% CI, holdout RMSE/MAE/MSE/MAPE) + `format_backtest_narrative_id` (**Arti skor backtest**); series/training use full scoped history, OLS `window_n` default **8**. **Chart:** `try_ticket_forecast_chart` trims history with `_trim_chart_display_history` (default **12** periods via `FORECAST_CHART_DISPLAY_WINDOW_N_WEEK` / `_MONTH`) then `plot_ticket_forecast` with **90%** band and `_annotate_forecast_ci_bounds` (`↓`/`↑` labels)—no backtest block on the figure. SRS **FR-P02**, **FR-P05**, **FR-P07**. |
| **Compliance % forecast (Phase B)** | `Forecast MTTR compliance …` / `Prediksi kepatuhan …` / `Grafik prediksi mttr compliance …` | **Text:** `src/compliance_forecast.py` → `try_compliance_forecast_answer` → `format_compliance_forecast_text` (FR-E10 % per period; backtest MAE in **poin %**). **Chart:** `try_compliance_forecast_chart` → same display-window trim as ticket charts → `plot_compliance_forecast` (line %, dashed forecast, **90%** band, dashed **95%** reference). Dispatched from `engine.answer` **before** descriptive `_compliance`. User-facing: [USER_GUIDE_NOC § Fitur prediktif](USER_GUIDE_NOC.md#fitur-prediktif--tersedia-fase-ad), [PREDICTIVE_ANALYTICS §4.4](PREDICTIVE_ANALYTICS.md#44-interval-kepercayaan-ci-vs-skor-backtest--jangan-dicampur). |
| **Mean MTTR duration forecast (Phase B)** | `Prediksi rata-rata durasi MTTR …` / `Grafik prediksi rata-rata durasi mttr …` | **Text/chart:** `src/mttr_duration_forecast.py`; labels **MTTR SA** / **MTTR NSA** via `mttr_sa_nsa.py`. SRS **FR-P01**–**P08**. |
| **RCA share % forecast (Phase D)** | `Prediksi proporsi root cause …` / `Forecast share sub cause …` | **Text:** `src/rca_share_forecast.py` → `try_rca_share_forecast_answer` → `format_rca_share_forecast_text` — per label **`N tiket (X%)`**, per horizon **`Total proyeksi: N tiket`** (top-K + **Lainnya**; extra RCA disclaimer). SRS **FR-P09**–**P11**. Dispatched after scope guard, before ticket forecast. |
| **RCA text classify (Phase D)** | `Klasifikasi root cause dari chronology …` / `Prediksi sub cause dari judul …` | **Text:** `src/rca_text_classify.py` → `try_rca_text_classify_answer` (TF-IDF + multinomial logistic; requires **scikit-learn**). Checked **before** share forecast in `engine.answer`. SRS **FR-P12**–**P13**. Shared helpers: `src/rca_text_common.py`, `src/rca_text_preprocess.py` (clean + stopwords + vectorizer), `rca_label_column` from `rca_share_forecast.py`. |
| **RCA phrase/topic trends (Phase D)** | `Tren frasa kronologi …` / `Cluster chronology …` | **Text:** `src/rca_topic_trends.py` → `try_rca_topic_trends_answer` — **user-facing:** rule categories via `rca_rule_categories.map_detailed_rca` + optional NMF topic groups; **internal:** TF-IDF in `rca_text_preprocess.py` (`TALA_INDONESIAN_STOPWORDS`, `STOPWORDS_ALARM_VENDOR`) for NMF and `_corpus_top_terms` (see `tests/test_rca_topic_trends.py`; `format_topic_trends` does not render TF-IDF phrase rankings). Descriptive only. SRS **FR-P14**–**P15**. |

**Week range syntax:** `W36-W49`, `w36-w49`, `W36 sampai W49`, `w36 s/d w49`, or two week tokens (e.g. `compliance trend w36 w49`). Weeks are sorted numerically.

**Month range syntax (when no week range):** `Jul - Nov`, `Juli sampai November`, `bulan 7-11`, `November` / `bulan 11`. Explicit week range **wins** over month. All trend charts bucket by **Month** when the user gives a month range; summary may note **`data minggu Wn - Wm`** for the underlying week filter (SRS **FR-E30**, **FR-E31**).

**Optional vendors:** same as count queries — `untuk Famika dan Sentratel`, comma lists, etc.

Each chart includes a short **text summary** (week and/or month span, filters) and an italic **caption** under the plot with scope (including **`Tahun yyyy`**).

#### Chart examples: implied current year vs explicit year

| Command | Year scope |
|---------|------------|
| `Grafik trend tiket W36 sampai W49` | **`Year` = current calendar year only** (e.g. Tahun 2026) |
| `Grafik trend tiket Jul - Nov` | Months Jul–Nov, default year; **month axis** |
| `Grafik MTTR compliance W36–W49` | Same default year |
| `Grafik MTTR compliance Jul - Nov` | Months Jul–Nov, default year; **month axis** |
| `ticket trend w36-w49 vendor Famika, Mandau` | Default year + listed vendors |
| `grafik trend tiket W36-W49 tahun 2025` | **`Year = 2025` only** (historical) |
| `Grafik MTTR compliance W36 sampai W49 tahun 2026` | **`Year = 2026` only** |

The default-year rule is identical to counts and compliance (see below). Charts **never** blend 2025 and 2026 when you omit the year.

### Default calendar year (all answers)

**Rule:** If your question does **not** explicitly name a year (`20xx`, `tahun 20xx`, or `year 20xx`), every count, ranking, MTTR average, compliance %, **chart**, vendor/zone breakdown, and LLM-backed `query_rows` call is scoped to **`Year` = current calendar year** only (`date.today().year` on the server — e.g. **2026** now). Implementation: `src/year_scope.py` (SRS **FR-E15**, **FR-R07**). The bot never mixes 2025 and 2026 in one answer unless you name the year. Replies and chart captions show **`Tahun yyyy`**.

**Exceptions:** ticket lookup by ID (`INC-…` / `TT…`) searches the full loaded file (no default year). If the workbook has no `Year` column, the default is skipped.

| You ask | Effective scope (example) |
|---------|---------------------------|
| `Berapa jumlah tiket?` | `Year=2026` only |
| `Top 5 vendor terbanyak` | `Year=2026`, grouped by vendor |
| `Berapa MTTR compliance W49?` | `Week=W49`, `Year=2026` |
| `berapa jumlah tiket W49` | `Week=W49`, `Year=2026` |
| `compliance W49 Region Jawa` | `Week=W49`, `Year=2026`, `Zone=Java` |
| `total TT W49 untuk Famika dan Sentratel` | `Week=W49`, `Year=2026`, `Vendor` in Famika + Sentratel |
| `Grafik trend tiket W36 sampai W49` | Weeks W36–W49, `Year=2026` only; one count per week |
| `Grafik trend tiket Jul - Nov` | Months Jul–Nov, `Year=2026` only; one count per month |
| `Grafik MTTR compliance W36–W49 tahun 2025` | Weeks W36–W49, `Year=2025` only |
| `Grafik trend link availability Jul - Nov Java` | Distinct weeks in Jul–Nov data, Java, default year |
| `Grafik trend link availability W36–W49 Java` | Weeks W36–W49, Java circles JAYA+JAVA, default year |
| `Grafik trend link availability W36–W49 Non Java tahun 2025` | Weeks W36–W49, SMTR+KSMP, `Year=2025` only |

Canonical vendor names: **Famika**, **Mandau**, **Lintasarta**, **Sentratel**. List vendors after **`untuk`** or **`vendor`**, separated by **`dan`**, **`and`**, or commas. Each segment is matched by longest whole-word hit (so **Famika Mandau** in one segment means Famika **and** Mandau). Multi-vendor count answers include a **total** and one line per vendor.

To query a **historical year**, say it explicitly: `tahun 2025`, `year 2025`, or any `20xx` in the text (e.g. `W49 tahun 2025`).

If there is **no data** for the current year (or none after your other filters), the bot returns a short message instead of a zero-number guess.

## Ticket lookup output

Patterns: `INC-\d{8}-\d+` → `CUST_TT_Number`; `TT\d{4}-\d+` → `Vendor_TT_Number` (SRS **FR-E01**, **FR-E22**, **FR-E23**).

- **No default year** — search spans the full loaded workbook.
- Up to **3** rows returned if duplicates exist.
- Non-empty fields only; values from `run_query` `select` + `BRIEF_COLUMNS`.

| Label in chat | Source column |
|---------------|---------------|
| Title | `CUST_TT_Title` |
| CUST TT Number | `CUST_TT_Number` |
| Vendor TT Number | `Vendor_TT_Number` |
| Vendor | `Vendor` |
| Month / Year | `Month`, `Year` |
| Zone | `Zone` |
| Region | `Region` |
| Circle | `Circle` |
| Root Cause | `Root_Cause` |
| Sub Cause | `Sub_Cause1` |
| Action Taken | `Action_Taken` |
| Rectification Status | `Rectification_Status` |
| MTTR | `MTTR_Hours` (hours, 2 decimals) |

Plain-language examples: [USER_GUIDE_NOC.md](USER_GUIDE_NOC.md) § lookup nomor tiket.

## MTTR compliance (local engine)

**Definition:** percentage of tickets in scope where `SLA_Status` is **Meet SLA**.

```
Compliance % = (Meet SLA tickets in scope) / (all tickets in scope) × 100
```

Handled **without OpenAI** when the question mentions compliance / kepatuhan / meet SLA (see PRD).

| Example question | What gets filtered |
|------------------|-------------------|
| `Berapa MTTR compliance di W49 tahun 2026?` | `Week=W49`, `Year=2026` |
| `MTTR compliance week 49 tahun 2025` | `Week=W49`, `Year=2025` |
| `MTTR compliance W49` | `Week=W49`, `Year=2026` (default current year) |
| `MTTR Compliance W49 untuk Famika dan Sentratel` | `Week=W49`, `Year=2026`, both vendors; combined % + `Vendor=…` lines |

**Sample answer shape:**

`MTTR Compliance Week W49, Tahun 2026: 95.2% (296/311 tiket Meet SLA)`

Numbers always come from `run_query` on the loaded workbook (not from model guesswork).

### MTTR SA/NSA duration — code paths and regression checks

User-facing behavior (deck codes D1/H2/I1, text vs bar): **[USER_GUIDE_NOC.md § MTTR durasi](USER_GUIDE_NOC.md#mttr-durasi--aturan-angka-teks--grafik)** — canonical for operators; this subsection is for maintainers.

| Concern | Module / artifact |
|---------|-------------------|
| Single mean for text + chart bars | `src/mttr_sa_nsa.py` → `mean_mttr_duration_hours`, `format_mttr_duration_text`, `mttr_mean_chart_label`, `answer_mttr_duration_mean`, `mttr_duration_chart` |
| NL dispatch from `engine.answer` | `src/engine.py` → MTTR duration phrases; `_mttr_chart_filters` drops inferred `NSA_SA` |
| Week vs month axis for charts | `src/chart_period.py` → `ChartPeriod`; explicit week range wins; month range → one bucket per `Month`; cross-year month+year sequences → `parse_month_year_buckets` |
| **RCA composition trend chart** | `grafik trend rca …` → `src/rca_trend_chart.py` (stacked **ticket counts** by Root/Sub Cause or rule category); distinct from predictive share (`rca_share_forecast`) and phrase trends (`rca_topic_trends`). SRS **FR-E34**. |
| Month-range **text** (full Jul–Nov aggregate, not first month only) | `src/engine.py` → `_filters` + `Month` op `in`; compliance/count/MTTR text share month parser (SRS **FR-E30**) |

**Smoke tests** (require local `Master_Tracker_Analysis.xlsx` when integration cases run):

```powershell
python scripts/smoke_charts.py
python scripts/smoke_forecast.py
python scripts/smoke_compliance_forecast.py
python scripts/smoke_mttr_duration_forecast.py
python scripts/smoke_rca_share_forecast.py
python scripts/smoke_rca_text_nlp.py
```

`smoke_charts.py` asserts: W43 / November / vendor W43 MTTR NSA **text** equals matching **bar labels**; Jul–Nov compliance text aggregates full month range (**C4**-style); MTTR SA & NSA charts are **grouped** (bar bottom at 0); link availability bar labels end with `%`.

`smoke_forecast.py` asserts (synthetic + workbook): disclaimer; **Arti skor backtest** content and order after **Skor backtest**; forecast chart **90%** band `↓`/`↑` labels; monthly grain narrative uses **bulan**.

`smoke_compliance_forecast.py` asserts: `Forecast MTTR compliance minggu depan` text (disclaimer, % CI, backtest); `Grafik prediksi mttr compliance w51 w52` returns `ChartResponse`; explicit `tahun 2026` scope on P5-style query.

`smoke_mttr_duration_forecast.py` asserts mean MTTR hour forecasts (disclaimer, CI, backtest, SA/NSA labels).

`smoke_rca_share_forecast.py` asserts `wants_rca_share_forecast` routing and end-to-end share answer when workbook present.

`smoke_rca_text_nlp.py` asserts `wants_rca_text_classify` / `wants_rca_topic_trends` intent detection (unit-level; full classify needs labeled rows + sklearn).

Unit tests: `pytest tests/test_rca_share_forecast.py tests/test_rca_text_classify.py tests/test_rca_text_preprocess.py tests/test_rca_topic_trends.py`.

**Manual check (conceptual):**

1. Apply scope filters (`Week`, `Year`, vendor, …) → count = denominator.
2. Same filters + `SLA_Status` = `Meet SLA` → count = numerator.
3. Compliance % = 100 × numerator / denominator.

## When answers are limited

If you see a message that the question is outside local patterns:

- Rephrase using vendor, week, month, ticket ID, or MTTR keywords, or
- Set `OPENAI_API_KEY` in `.env` and restart Streamlit.

## Troubleshooting

| Issue | What to do |
|-------|------------|
| “Belum ada data” | Upload Excel or add default file next to `app.py` |
| Column missing | Workbook must match IFT master tracker layout; see [DATA_DICTIONARY.md](DATA_DICTIONARY.md) |
| Slow first load | Large files are read fully into memory — normal for ~15k rows |
| Wrong SLA labels | Loader normalizes common aliases to `Meet SLA` / `Exceed SLA` |

## Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENAI_API_KEY` | No | Enables LLM fallback with tool calling |
| `OPENAI_MODEL` | No | Default `gpt-4o-mini` |

## See also

- [USER_GUIDE_NOC.md](USER_GUIDE_NOC.md) — panduan utama untuk semua user
- [QUICK_REFERENCE.md](QUICK_REFERENCE.md) — cheat sheet satu halaman
- [PRD.md](PRD.md) — product scope and roadmap
- [README.md](../README.md) — repository quick links