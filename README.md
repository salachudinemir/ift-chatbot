# RAIAGRID Incident Ticket Chatbot

Natural-language chat over **IFT master tracker** incident data (Excel today; PostgreSQL planned). Built with **Streamlit** and a restricted query engine so counts, **MTTR compliance %**, MTTR averages, week-range **charts**, vendor/geo slices, and ticket lookup come from loaded data—not invented text.

**Repository:** [github.com/salachudinemir/ift-chatbot](https://github.com/salachudinemir/ift-chatbot)

### Panduan untuk semua user

**[docs/PANDUAN_PENGGUNA.md](docs/PANDUAN_PENGGUNA.md)** — cara pakai chat, aturan tahun, grafik (Bahasa Indonesia, non-teknis). **Sumber tunggal** daftar perintah resmi (20 contoh salin-tempel).  
**Contoh perintah resmi:** [PANDUAN § Contoh perintah resmi](docs/PANDUAN_PENGGUNA.md#contoh-perintah-resmi) · cetak cepat: [QUICK_REFERENCE](docs/QUICK_REFERENCE.md) · traceability FR: [SRS Appendix A](docs/SRS.md#appendix-a--contoh-perintah-resmi-acceptance-examples).

## Documentation

| Document | Description |
|----------|-------------|
| [docs/PANDUAN_PENGGUNA.md](docs/PANDUAN_PENGGUNA.md) | **Panduan utama** untuk operator, vendor, analyst |
| [docs/QUICK_REFERENCE.md](docs/QUICK_REFERENCE.md) | Referensi cepat satu halaman |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Instalasi lokal, env vars, detail teknis engine |
| [docs/PRD.md](docs/PRD.md) | Product requirements (text chat now, voice + DB future) |
| [docs/SRS.md](docs/SRS.md) | Software requirements and module traceability |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Current design and future voice/data layers |
| [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) | Tracker columns and SLA/MTTR rules |
| [docs/LINK_AVAILABILITY.md](docs/LINK_AVAILABILITY.md) | Link availability formula and Circle/Zone mapping (dashboard spec) |

## Quick start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Place `Master_Tracker_Analysis.xlsx` in this directory (optional; or upload in the app). For link availability denominators aligned with the BOD dashboard, also place **`IFT_MFD_Inventory.xlsx`** here. **Workbooks are not committed to Git**—keep sample data local.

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
app.py                 # Streamlit UI (upload, chat, st.pyplot charts)
src/
  load.py              # Excel ingest, vendor/zone/SLA normalization
  schema.py            # Column / agg whitelist
  query.py             # Filter & aggregate runner (run_query)
  year_scope.py        # Default calendar year when omitted
  engine.py            # Local NL patterns, compliance, lookup
  charts.py            # Week-range ticket/compliance charts
  chart_response.py    # ChartResponse for UI
  router.py            # Local first, then LLM query_rows
docs/                  # PRD, SRS, architecture, guides
```

## Greenfield

This repository is standalone and does not depend on other internal projects.

## License

Internal / team use unless otherwise specified by the product owner.