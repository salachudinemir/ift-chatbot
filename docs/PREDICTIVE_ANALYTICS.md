# Analitik Prediktif — Proposal Ruang Lingkup (v2.0)

| Field | Value |
|-------|-------|
| Produk | IFT Incident Ticket Chatbot |
| Versi dokumen | Spesifikasi v2.0 (Fase A–C live) |
| Status | **Phase A–C implemented** — tiket (`src/forecast.py`), kepatuhan % (`src/compliance_forecast.py`), **mean durasi MTTR** (`src/mttr_duration_forecast.py`), **flag anomali** (teks + ringkasan grafik) |
| Audiens | Manajemen / operator (Bahasa Indonesia) · Engineer (bagian English di bawah) |

## 1. Tujuan

Memberi tim operasi dan pelaporan **proyeksi singkat** (bukan laporan historis) atas pola tiket gangguan fiber—misalnya perkiraan jumlah tiket minggu depan atau tren kepatuhan MTTR—agar perencanaan kapasitas NOC/vendor bisa dimulai **tanpa** membuka pivot manual.

**Perbedaan dengan chat deskriptif v1 (rilis sekarang):**

| Aspek | Jalur deskriptif (aktif) | Prediktif v2 — **Fase A–B** |
|--------|-------------------------|--------------------------------------|
| Pertanyaan | “Berapa jumlah tiket W49?” → angka **faktual** dari data | “Prediksi jumlah tiket W51–W52” → angka **proyeksi** dari pola historis |
| Sumber angka | `run_query` pada baris yang ada | Modul `forecast` pada agregat mingguan historis |
| Grafik | Hanya periode dengan data aktual | Garis/batang **riwayat solid** + **forecast putus-putus** + rentang CI |
| Jaminan | 100% selaras query (SRS FR-E09) | **Tidak** dijamin akurat; disclaimer wajib |

Pertanyaan **deskriptif** (count, compliance historis, MTTR mean, lookup) **tetap tanpa** prediksi. **Fase A** = proyeksi **jumlah tiket**; **Fase B** = proyeksi **% kepatuhan MTTR** (definisi FR-E10). Anomali = Fase C. Lihat [PRD.md §5.4](PRD.md#54-predictive-analytics-proposed-v2).

## 2. Contoh pertanyaan bahasa alami

Contoh niat (ID/EN) yang harus dikenali di Phase A–C (detail SRS **FR-P01**):

- `Prediksi jumlah tiket W51-W52`
- `Prediksi jumlah tiket bulan Desember` / `Grafik prediksi tiket Jul-Nov`
- `Forecast tiket minggu depan untuk Famika Mandau dan Sentratel`
- `Proyeksi trend tiket 4 minggu ke depan`
- `Forecast MTTR compliance minggu depan`
- `Prediksi kepatuhan MTTR W50 tahun 2026`
- `Prediksi rata-rata durasi MTTR minggu depan` / `Forecast mean MTTR W51-W52`
- `Grafik prediksi rata-rata durasi mttr w51 w52`

Kata pemicu (non-eksklusif): `prediksi`, `forecast`, `proyeksi`, `perkiraan`, `ramalan`, `predict`.

## 3. Metrik yang dapat diprediksi

| Prioritas | Metrik | Agregasi | Bucket waktu | Phase |
|-----------|--------|----------|--------------|-------|
| P0 | **Jumlah tiket** | `count` | per `Week` (utama); opsional per `Month` | A |
| P1 | **MTTR compliance %** | Meet SLA ÷ total × 100 (sama definisi v1) | per `Week` / `Month` | B |
| P2 | **Rata-rata durasi MTTR** (mean `MTTR_Hours` atau `MTTR_SA_Hours` jika diminta) | `mean` pada subset > 0 | per `Week` / `Month` | **B (live)** |
| P3 | **Flag anomali** | Aktual **periode riwayat terakhir** di luar rentang prediksi forecast **one-step 95%** | per `Week` / `Month` | **C (live)** |

Semua filter deskriptif yang sudah ada (vendor multi, zona, region, **tahun eksplisit**) harus **parity** dengan FR-E15 / FR-E16 sebelum agregat historis dibentuk.

## 4. Metode v2.0 (Fase A–B: tiket mingguan/bulanan + kepatuhan % mingguan/bulanan)

Data insiden telekom **jarang, ber-noise, dan tidak selalu musiman panjang**. Model berat (ARIMA penuh, deep learning) berisiko overfit pada ~20–52 titik mingguan per tahun. Proposal **v2.0**:

### 4.1 Baseline utama: rolling mean + linear trend

1. Bangun deret mingguan \(y_t\) = jumlah tiket (atau % compliance) untuk minggu \(t\) dalam scope (tahun + vendor + geo).
2. Ambil **N minggu terakhir** yang punya data (default **N = 8**, konfigurabel).
3. **Level:** \(\bar{y} =\) mean \(y\) pada window N.
4. **Trend:** regresi linear sederhana \(y_t = a + b t\) pada window yang sama; ekstrapolasi 1–K minggu ke depan (K dari pertanyaan user, default K = 1).
5. **Point forecast** minggu \(t+h\): \(\hat{y}_{t+h} = \bar{y} + b \cdot h\) (atau evaluasi regresi di indeks future).

**Alasan:** transparan, murah CPU, mudah diuji regresi; cocok untuk pitch manajemen dan SRS “angka hanya dari modul”.

### 4.2 Fallback: seasonal naive (opsional)

Jika history ≥ **52 minggu dalam tahun yang sama** dan user meminta horizon ≤ 4 minggu: alternatif \(\hat{y}_{t+h} = y_{t+h-52}\) (nilai minggu setahun lalu). Dipilih hanya jika RMSE holdout pada 4 minggu terakhir **lebih baik** daripada baseline 4.1 (evaluasi internal, tidak perlu dijelaskan panjang ke user).

### 4.3 Confidence interval (CI)

Pada residual regresi / naive di window N:

- Tampilkan **interval prediksi 80%** dan **95%** di teks (mis. `Proyeksi W51: 42 tiket [80%: 35–49, 95%: 31–53]`).
- Di grafik: area semi-transparan **rentang 90%** (legend: `90% Confidence`); forecast line **putus-putus**; riwayat **solid** — sumbu riwayat dipotong ke **12** minggu/bulan terakhir (`FORECAST_CHART_DISPLAY_WINDOW_N_WEEK` / `_MONTH`, `_trim_chart_display_history`); **N = 8** untuk OLS di §4.1 tidak berubah.
- Setelah titik proyeksi di teks: blok **skor backtest** pada **N** periode terakhir riwayat (default N=4, window sama): RMSE, MAE, MSE, MAPE (%) one-step-ahead untuk metode yang dipilih; bukan jaminan ke depan. Diikuti blok pendek **Arti skor backtest** (Bahasa Indonesia): penjelasan MAPE/MAE/RMSE, kesimpulan kasar, dan 2–3 pegangan operasional (musim/liburan disclaimer).

Metode CI: residual standard error × faktor t (df = N−2) untuk interval regresi sederhana; untuk count, pertimbangkan **Poisson** atau **log-transform** pada iterasi berikutnya jika variance >> mean.

### 4.4 Interval kepercayaan (CI) vs skor backtest — jangan dicampur

| Konsep | Arti | Di UI |
|--------|------|--------|
| **Interval prediksi CI 80% / 90% / 95%** | **Lebar ketidakpastian** di sekitar titik proyeksi pada level probabilitas yang dipilih. Angka **80 / 90 / 95** = pilihan **kebijakan/tampilan** (rentang lebih lebar pada % lebih tinggi), **bukan** skor kualitas model seperti “akurasi 90%”. | Teks: **80%** dan **95%** per periode (`[80%: …–…, 95%: …–…]`). Grafik: rentang **90%** (area + legenda `90% Confidence`) dengan **label angka** pada batas bawah/atas (`↓` / `↑` di titik forecast). |
| **Skor backtest** (RMSE, MAE, MSE, MAPE) | **Kecocokan historis** pada **N** periode holdout terakhir (default N=4): one-step-ahead dengan metode yang sama seperti proyeksi. **Semakin kecil** = fit riwayat lebih rapat; **bukan** jaminan akurasi ke depan. | Blok teks setelah baris proyeksi, mis. `Skor backtest (4 periode terakhir): RMSE=…, MAE=…, …` + **Arti skor backtest** (narasi ID) |

**Hubungan (inti):** residual / error historis yang lebih kecil → pada **level CI yang sama**, rentang prediksi cenderung **lebih sempit**. Memilih **90%** di grafik vs **80%** atau **95%** di teks hanya mengubah **lebar rentang**; **MAPE atau RMSE tidak otomatis menjadi “90%”** dan tidak menentukan label % di grafik.

## 5. Disclaimer wajib (setiap jawaban prediktif)

Teks standar (boleh disingkat sedikit, makna harus sama), **selalu** di awal atau akhir balasan:

> **Peringatan proyeksi:** Angka di bawah adalah **perkiraan**, bukan fakta operasional. Perhitungan memakai **data historis yang sedang dimuat** di aplikasi; **akurasi tidak dijamin**. Keputusan kapasitas atau SLA tetap harus mengacu data aktual dan kebijakan internal.

SRS: **FR-P04**.

## 6. Persyaratan data

| Aturan | Detail |
|--------|--------|
| Minimum riwayat | ≥ **12 minggu** atau ≥ **6 bulan** dengan data dalam scope (config); jika tidak cukup → pesan jelas “riwayat tidak cukup untuk forecast” |
| Tahun | Sama **FR-E15**: tanpa tahun eksplisit → hanya `Year = tahun berjalan`; prediksi **tidak** mencampur tahun dalam satu deret |
| Tahun eksplisit | `tahun 2025` → deret hanya dari 2025; horizon forward relatif ke minggu terakhir **berdata** di tahun itu |
| Vendor multi | Parsing **sama FR-E16** (`dan` / `and` / koma; Famika Mandau, dll.) |
| Kolom wajib | `Week`, `Year` untuk forecast mingguan; `SLA_Status` untuk compliance forecast |
| PostgreSQL | **Opsional** v2; sumber bisa tetap Excel in-memory seperti v1 |

## 7. Integrasi sistem

- **year_scope:** `apply_default_year_filters` / `question_has_explicit_year` sebelum agregasi historis (**FR-P03**).
- **Week / Month:** parser rentang existing (`chart_period`, FR-E30/E31) untuk menentukan horizon dan label sumbu; forecast bucket mengikuti grain pertanyaan.
- **Router:** intent prediktif di **local path** dulu; LLM hanya memformat teks dari struktur `ForecastResult`, **tidak** mengisi angka (**FR-P06**, selaras FR-R04/FR-E09).
- **UI:** extend `ChartResponse` atau tipe baru dengan flag `includes_forecast`; matplotlib: hist solid + forecast dashed (**FR-P05**).

Modul: **`src/forecast.py`** (tiket + anomali), **`src/compliance_forecast.py`** (kepatuhan %), **`src/mttr_duration_forecast.py`** (mean jam), hook di `engine.py` / `charts.py`.

## 8. Rencana fase

| Phase | Deliverable | Kriteria selesai |
|-------|-------------|------------------|
| **A** | Forecast **jumlah tiket** per minggu **dan per bulan** (rentang/nama bulan via `chart_period`), teks + opsional grafik | **Selesai** — Appendix B P1–P3 + P3b; smoke `scripts/smoke_forecast.py` |
| **B** | Forecast **compliance %** + **mean durasi MTTR (jam)** | **Selesai** — `compliance_forecast.py` + `mttr_duration_forecast.py`; smoke compliance + `smoke_mttr_duration_forecast.py` |
| **C** | **Anomali** (periode riwayat terakhir di luar rentang prediksi 95% one-step) | **Selesai** — blok **Anomali terdeteksi** di jawaban teks prediktif tiket/compliance/durasi; opsional di ringkasan grafik |

## 9. Ketergantungan dan risiko

| Item | Catatan |
|------|---------|
| **PostgreSQL** | Tidak wajib Phase A; mirror DB memudahkan history panjang nanti |
| **OpenAI** | Opsional; prediksi harus jalan tanpa API key |
| **Data sparse** | Minggu 0 tiket → trend tidak stabil; turunkan confidence atau tolak forecast |
| **Perubahan definisi SLA** | Compliance historis bisa shift; dokumentasikan versi loader |
| **Event luar biasa** | Outlier (gempa, cut massal) dapat memicu blok **Anomali terdeteksi** (Phase C live: aktual ∉ rentang prediksi **95%** one-step pada periode riwayat terakhir); **tidak** mengidentifikasi penyebab — validasi manual |
| **Hallucination** | Mitigasi: satu modul numerik, LLM dilarang angka bebas (**FR-P06**) |

---

## For engineers (English)

**Scope:** **Forecasting layer** (Phase A–B live) on top of existing `run_query` weekly/monthly aggregates—not replacement. Ticket counts and compliance % share `forecast_from_array`. No ML training pipeline; **transparent baselines** (OLS trend on last N=8 periods; optional seasonal naive when history long enough, chosen by holdout RMSE).

**API (implemented):**

```text
build_weekly_count_series(frame, filters) -> (weeks[], counts[])
build_monthly_count_series(frame, filters) -> (months[], counts[])  # Jan–Dec order in scope
forecast_tickets(periods[], counts[], horizon_labels[], grain="week"|"month", ...) -> ForecastResult
forecast_compliance(periods[], pcts[], horizon_labels[], ...) -> ComplianceForecastResult  # Phase B, clamp 0–100
forecast_mttr_duration(...) / try_mttr_duration_forecast_answer  # mean MTTR hours (P2)
last_period_outside_ci95(...) / append_last_period_anomaly_block  # Phase C
forecast_from_array(...) — shared OLS / seasonal-naive core (ticket count, %, or hours series)
ForecastResult: points[], ci80[], ci90[], ci95[], method_used, grain, scope_label, backtest metrics
```

**Intent routing:** Keywords + horizon patterns in `engine.py`; if matched, call `forecast` then format; return `None` only when not predictive.

**Text formatting:** `format_forecast_text` — disclaimer, per-period `[80%: …, 95%: …]`, optional `Skor backtest (N periode…)` line (RMSE, MAE, MSE, MAPE), then `format_backtest_narrative_id` → blok **Arti skor backtest** (MAPE bands, MAE/RMSE notes, **Kesimpulan**, **Pegangan operasional**). Charts do **not** include backtest narrative (text-only).

**Charts:** `plot_ticket_forecast` in `charts.py` — dashed forecast line; historical bars solid; **90%** band (`ci90_lo`/`ci90_hi` from `ForecastResult`) with `↓`/`↑` numeric bound labels via `_annotate_forecast_ci_bounds`. By default the chart shows only the **last 12** historical weeks/months plus forecast period(s); tune via `FORECAST_CHART_DISPLAY_WINDOW_N_WEEK` / `FORECAST_CHART_DISPLAY_WINDOW_N_MONTH` in `forecast.py` (does not change OLS `window_n`). Text path uses full scope and 80%/95% CI only—see §4.4 (CI width ≠ model score; backtest RMSE/MAPE ≠ choosing 90% on chart).

**Compliance routing:** `wants_compliance_forecast` — predictive + compliance/kepatuhan/`mttr` **tanpa** kata durasi/rata-rata/mean jam.

**MTTR duration routing:** `wants_mttr_duration_forecast` — predictive + `mttr` + (`durasi`, `rata-rata`, `mean`, `jam`, …); **bukan** % kepatuhan.

**Anomaly (Phase C):** setelah proyeksi forward, evaluasi **periode historis terakhir**: one-step forecast dari riwayat tanpa periode itu; jika aktual ∉ rentang **95%**, tambahkan blok **Anomali terdeteksi** (Bahasa Indonesia).

**Testing:** `smoke_forecast.py`, `smoke_compliance_forecast.py`, `smoke_mttr_duration_forecast.py`, `tests/test_forecast_anomaly.py`.

**SRS:** [FR-P01–FR-P08](SRS.md#35-predictive-analytics-forecast-engine) — Phase A–C implemented. Acceptance: [Appendix B](SRS.md#appendix-b--contoh-perintah-prediktif-acceptance).

**References:** [PRD §5.4](PRD.md#54-predictive-analytics-proposed-v2), `src/year_scope.py`, FR-E16 multi-vendor, FR-E10 compliance definition, [Claude presentation prompt](prompt-slide-predictive-analytics-claude.md), [contoh screenshot deck](presentation-examples/README.md).