# User Guide
# IFT Incident Ticket Chatbot

**Untuk semua pengguna (operator, vendor, analyst):** baca dulu **[PANDUAN_PENGGUNA.md](PANDUAN_PENGGUNA.md)** (Bahasa Indonesia, bahasa awam).  
**Lembar cepat:** [QUICK_REFERENCE.md](QUICK_REFERENCE.md).

Di bawah ini panduan **teknis** untuk menjalankan aplikasi, variabel lingkungan, dan detail engine (developer / admin).

## Prerequisites

- Python 3.11 or newer
- Windows, macOS, or Linux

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

**Single source of truth:** the full copy-paste list (20 commands), category notes, and Indonesian explanations live only in **[PANDUAN_PENGGUNA.md § Contoh perintah resmi](PANDUAN_PENGGUNA.md#contoh-perintah-resmi)**. [QUICK_REFERENCE.md](QUICK_REFERENCE.md) mirrors the same block for one-page printing. Update **PANDUAN** first when adding or changing chat commands; then sync QUICK_REFERENCE and SRS Appendix A.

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
| Year filter | Explicit: `… januari 2025`, `… tahun 2026`, or any `20xx` in the question |
| Zone / Circle / Region | `jumlah tiket zone Java`, `compliance circle JAVA`, `tiket region JBRO`, `Region Jawa` → **Zone Java** |
| MTTR compliance | `Berapa MTTR compliance di W49` (current year implied) or `… W49 tahun 2025` |
| Week + multiple vendors | `Berapa total TT di W49 untuk Famika dan Sentratel` → `Week=W49`, default year, union of listed vendors; answer shows **total** plus `Vendor=…` per vendor. Colloquial **Famika Mandau** (without `dan` between them) resolves to **Famika** and **Mandau**. |
| Week + multi-vendor compliance | `Berapa MTTR Compliance di W49 untuk Famika dan Sentratel?` → combined % plus `Vendor=…` per-vendor lines |
| Ticket lookup | `INC-20250101-1` or `TT2025-1234` — see [Ticket lookup output](#ticket-lookup-output) |
| **Ticket trend chart** | `Grafik trend tiket W36 sampai W49` / `ticket trend w36-w49` |
| **Compliance trend chart** | `Grafik MTTR compliance W36 sampai W49` / `compliance trend w36 w49` |
| **Link availability trend** | `Grafik trend link availability W36 sampai W49 Java` / `… Non Java` |
| **MTTR SA / NSA duration** | `Grafik MTTR SA W40-W49` / `Grafik MTTR NSA …` / `Grafik MTTR SA & NSA …` (+ optional vendors) |

Week values in data look like `W01`, `W06`, `W49`, etc. The engine maps “week 6” or `W06` → filter `Week=W06`.

### Charts in chat (local engine)

Charts are drawn in the chat panel with **matplotlib** (`st.pyplot`). Ticket trend and MTTR compliance use **`run_query`**; link availability uses **`src/link_avail.py`** on `Downtime` and segment IDs. The model is not used for chart numbers.

| Chart | What you ask | What you get |
|-------|----------------|---------------|
| **Ticket trend** | `grafik`, `chart`, or `ticket trend` + week range | Blue vertical bars: X = Week, Y = ticket count, value label on each bar. Title e.g. `Ticket Trend W36 - W49`. |
| **MTTR compliance trend** | `grafik MTTR compliance`, `compliance trend`, etc. + week range | Red line with markers: compliance % per Week; dashed **95%** line labeled `Reference 95%`. Title e.g. `MTTR Compliance W36 - W49`. |
| **Link availability trend** | `grafik trend link availability` + week range + **Java** or **Non Java** | Green bars: availability % per Week (2 decimals on bars); dashed reference **≥99.7%** (Java) or **≥99.5%** (Non Java). Titles `Link Availability JAVA (JAYA & JAVA)` / `Link Availability Non Java (SMTR & KSMP)`. Optional multi-vendor: `vendor Famika Mandau Sentratel` or `untuk vendor …` (denominator = distinct `IFT_Segment_ID` on filtered fact rows). See [LINK_AVAILABILITY.md](LINK_AVAILABILITY.md). |
| **MTTR SA / NSA (hours)** | `Grafik MTTR SA …` / `Grafik MTTR NSA …` / `Grafik MTTR SA & NSA …` + week range | Per Week: mean kolom Excel `MTTR_SA` → `MTTR_SA_Hours` and mean `MTTR_NSA` → `MTTR_Hours` for all tickets in scope (vendor/year/week filters only). Stacked chart: orange SA + blue NSA, y-axis `h:mm`, dashed **4:00** (SA) and **8:00** (total), segment labels. |
| **MTTR SA / NSA (text)** | `Berapa MTTR NSA di W43?` / `Berapa MTTR SA …` (+ vendor, year) | Same columns as charts; scope label includes `Week` + `Tahun yyyy`; durations use chart-style **`h:mm`** (≥ 1 h) or **minutes only** (&lt; 1 h); references **4:00** / **8:00**—never implicit `NSA_SA=NSA`. See [PANDUAN § MTTR SA/NSA](PANDUAN_PENGGUNA.md#rata-rata-durasi-mttr-sa--nsa-jam). |

**Week range syntax:** `W36-W49`, `w36-w49`, `W36 sampai W49`, `w36 s/d w49`, or two week tokens (e.g. `compliance trend w36 w49`). Weeks are sorted numerically.

**Optional vendors:** same as count queries — `untuk Famika dan Sentratel`, comma lists, etc.

Each chart includes a short **text summary** (week span, filters) and an italic **caption** under the plot with scope (including **`Tahun yyyy`**).

#### Chart examples: implied current year vs explicit year

| Command | Year scope |
|---------|------------|
| `Grafik trend tiket W36 sampai W49` | **`Year` = current calendar year only** (e.g. Tahun 2026) |
| `Grafik MTTR compliance W36–W49` | Same default year |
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
| `Grafik MTTR compliance W36–W49 tahun 2025` | Weeks W36–W49, `Year=2025` only |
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

Plain-language examples: [PANDUAN_PENGGUNA.md](PANDUAN_PENGGUNA.md) § lookup nomor tiket.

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

- [PANDUAN_PENGGUNA.md](PANDUAN_PENGGUNA.md) — panduan utama untuk semua user
- [QUICK_REFERENCE.md](QUICK_REFERENCE.md) — cheat sheet satu halaman
- [PRD.md](PRD.md) — product scope and roadmap
- [README.md](../README.md) — repository quick links