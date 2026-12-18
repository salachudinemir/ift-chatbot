# User Guide
# IFT Incident Ticket Chatbot

Panduan singkat / Short guide for running the app and asking questions.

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

The caption on the main page states that **numbers come from the loaded file**, not from guesswork.

## Example questions (local engine)

These patterns are handled without OpenAI:

| Topic | Example |
|-------|---------|
| Total count | `Berapa jumlah tiket?` |
| Top vendors | `Top 5 vendor terbanyak` |
| MTTR by vendor | `Rata-rata MTTR per vendor` |
| Week filter | `Berapa jumlah tiket week 6?` / `minggu 6` / `W49` |
| Year filter | `… januari 2025`, `… tahun 2026` (any `20xx` in the question) |
| MTTR compliance | `Berapa MTTR compliance di W49 tahun 2026?` |
| Ticket lookup | `INC-20250101-1` or `TT2025-1234` |

Week values in data look like `W01`, `W06`, `W49`, etc. The engine maps “week 6” or `W06` → filter `Week=W06`.

The tracker includes **Year** values **2025** and **2026**. The same week label can exist in both years—always include **tahun 2025** or **tahun 2026** when you mean one calendar year.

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
| `MTTR compliance W49` | `Week=W49` only (2025 + 2026 combined) |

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

- [PRD.md](PRD.md) — product scope and roadmap
- [README.md](../README.md) — repository quick links