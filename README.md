# IFT Incident Ticket Chatbot

Natural-language chat over **IFT master tracker** incident data (Excel today; PostgreSQL planned). Built with **Streamlit** and a restricted query engine so counts, **MTTR compliance %**, MTTR averages, and rankings come from loaded data—not invented text.

**Repository:** [github.com/salachudinemir/ift-chatbot](https://github.com/salachudinemir/ift-chatbot)

## Documentation

| Document | Description |
|----------|-------------|
| [docs/PRD.md](docs/PRD.md) | Product requirements (text chat now, voice + DB future) |
| [docs/SRS.md](docs/SRS.md) | Software requirements and module traceability |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Current design and future voice/data layers |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Run locally, env vars, example questions |
| [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) | Tracker columns and SLA/MTTR rules |

## Quick start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Place `Master_Tracker_Analysis.xlsx` in this directory (optional; or upload in the app). **Workbooks are not committed to Git**—keep sample data local.

```powershell
streamlit run app.py
```

Optional `.env` for broader questions via OpenAI tool calling:

```env
OPENAI_API_KEY=your-key
OPENAI_MODEL=gpt-4o-mini
```

## Project layout

```
app.py              # Streamlit UI
src/
  load.py           # Excel ingest & cleansing
  schema.py         # Column / agg whitelist
  query.py          # Filter & aggregate runner
  engine.py         # Local NL patterns
  router.py         # Local first, then LLM
docs/               # PRD, SRS, architecture, guides
```

## Greenfield

This repository is standalone and does not depend on other internal projects.

## License

Internal / team use unless otherwise specified by the product owner.