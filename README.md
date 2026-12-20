# RAIAGRID Incident Ticket Chatbot

Natural-language chat over **IFT master tracker** incident data (Excel today; PostgreSQL planned). Built with **Streamlit** and a restricted query engine so counts, **MTTR compliance %**, MTTR averages, week-range **charts**, vendor/geo slices, and ticket lookup come from loaded data—not invented text.

**Repository:** [github.com/salachudinemir/ift-chatbot](https://github.com/salachudinemir/ift-chatbot)

### Panduan untuk semua user

| Doc | Untuk siapa | Isi |
|-----|-------------|-----|
| **[USER_GUIDE_NOC.md](docs/USER_GUIDE_NOC.md)** | NOC, vendor, analyst, manajemen | Bahasa Indonesia; perintah resmi, MTTR teks/grafik, kode demo deck A–J |
| **[QUICK_REFERENCE.md](docs/QUICK_REFERENCE.md)** | Semua user | Satu halaman, salin blok perintah dari USER_GUIDE_NOC |
| **[USER_GUIDE_DEVELOPER.md](docs/USER_GUIDE_DEVELOPER.md)** | Admin / developer | Install, `.env`, modul engine — **bukan** duplikat daftar perintah |

**Contoh perintah resmi:** [USER_GUIDE_NOC § Contoh perintah resmi](docs/USER_GUIDE_NOC.md#contoh-perintah-resmi) · traceability FR: [SRS Appendix A](docs/SRS.md#appendix-a--contoh-perintah-resmi-acceptance-examples).

## Documentation

| Document | Description |
|----------|-------------|
| [docs/USER_GUIDE_NOC.md](docs/USER_GUIDE_NOC.md) | **Panduan utama** untuk operator, vendor, analyst |
| [docs/QUICK_REFERENCE.md](docs/QUICK_REFERENCE.md) | Referensi cepat satu halaman |
| [docs/USER_GUIDE_DEVELOPER.md](docs/USER_GUIDE_DEVELOPER.md) | Instalasi lokal, env vars, detail teknis engine |
| [docs/PRD.md](docs/PRD.md) | Product requirements (text chat now, voice + DB future) |
| [docs/SRS.md](docs/SRS.md) | Software requirements and module traceability |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Current design and future voice/data layers |
| [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) | Tracker columns and SLA/MTTR rules |
| [docs/LINK_AVAILABILITY.md](docs/LINK_AVAILABILITY.md) | Link availability formula and Circle/Zone mapping (dashboard spec) |
| [docs/PREDICTIVE_ANALYTICS.md](docs/PREDICTIVE_ANALYTICS.md) | Predictive analytics scope proposal (v2, not implemented in v1) |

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
  charts.py            # Week/month ticket/compliance charts
  chart_period.py      # Week & month range parsing for charts
  mttr_sa_nsa.py       # MTTR SA/NSA duration text + grouped charts
  link_avail.py        # Link availability trends (MFD or segment proxy)
  chart_response.py    # ChartResponse for UI
  router.py            # Local first, then LLM query_rows
docs/                  # PRD, SRS, architecture, guides
```

## Greenfield

This repository is standalone and does not depend on other internal projects.

## License

Internal / team use unless otherwise specified by the product owner.