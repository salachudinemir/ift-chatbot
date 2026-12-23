# Analitik Prediktif — Proposal Ruang Lingkup (v2.0)

| Field | Value |
|-------|-------|
| Produk | IFT Incident Ticket Chatbot |
| Versi dokumen | Spesifikasi v2.0 (Fase A–D live) |
| Status | **Phase A–D (pillars 1–3 live)** — tiket (`src/forecast.py`), kepatuhan % (`src/compliance_forecast.py`), **mean durasi MTTR** (`src/mttr_duration_forecast.py`), **flag anomali**, **proyeksi proporsi Root/Sub Cause** (`src/rca_share_forecast.py`), **klasifikasi teks RCA** (`src/rca_text_classify.py`), **tren frasa/topik** (`src/rca_topic_trends.py`) |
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

Contoh niat (ID/EN) yang harus dikenali di Phase A–D (detail SRS **FR-P01**, **FR-P09–P15**):

- `Prediksi jumlah tiket W51-W52`
- `Prediksi jumlah tiket bulan Desember` / `Grafik prediksi tiket Jul-Nov`
- `Forecast tiket minggu depan untuk Famika Mandau dan Sentratel`
- `Proyeksi trend tiket 4 minggu ke depan`
- `Forecast MTTR compliance minggu depan`
- `Prediksi kepatuhan MTTR W50 tahun 2026`
- `Prediksi rata-rata durasi MTTR minggu depan` / `Forecast mean MTTR W51-W52`
- `Grafik prediksi rata-rata durasi mttr w51 w52`
- `Prediksi proporsi root cause minggu depan` / `Forecast share sub cause W51-W52` (§9)
- `Klasifikasi root cause dari chronology audit sample` (§9.7)
- `Tren frasa kronologi minggu W49` / `Cluster chronology minggu W49 tahun 2026` (§9.8)

Kata pemicu (non-eksklusif): `prediksi`, `forecast`, `proyeksi`, `perkiraan`, `ramalan`, `predict`; RCA: `root cause`, `sub cause`, `rca`, `share`, `proporsi`, `komposisi`, `klasifikasi`, `chronology`, `cluster`, `topik`.

Panduan operator: [USER_GUIDE_NOC § Fitur prediktif](USER_GUIDE_NOC.md#fitur-prediktif--tersedia-fase-ad) · ringkas: [QUICK_REFERENCE.md](QUICK_REFERENCE.md).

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
- **Week / Month:** parser rentang existing (`chart_period`, FR-E30/E31) untuk menentukan horizon dan label sumbu; forecast bucket mengikuti grain pertanyaan. Label minggu mengikuti kolom **`Week`** di tracker (mis. `W01`…`W52`, kalender operasional **Kamis–Rabu** IFT); proyeksi berhenti di minggu terakhir tahun scope (tidak membuat W53+ untuk 2026).
- **Router:** intent prediktif di **local path** dulu; LLM hanya memformat teks dari struktur `ForecastResult`, **tidak** mengisi angka (**FR-P06**, selaras FR-R04/FR-E09).
- **UI:** extend `ChartResponse` atau tipe baru dengan flag `includes_forecast`; matplotlib: hist solid + forecast dashed (**FR-P05**).

Modul: **`src/forecast.py`** (tiket + anomali), **`src/compliance_forecast.py`** (kepatuhan %), **`src/mttr_duration_forecast.py`** (mean jam), **`src/rca_share_forecast.py`** (proporsi RCA), **`src/rca_text_classify.py`**, **`src/rca_topic_trends.py`**, hook di `engine.py` / `charts.py`.

## 8. Rencana fase

| Phase | Deliverable | Kriteria selesai |
|-------|-------------|------------------|
| **A** | Forecast **jumlah tiket** per minggu **dan per bulan** (rentang/nama bulan via `chart_period`), teks + opsional grafik | **Selesai** — Appendix B P1–P3 + P3b; smoke `scripts/smoke_forecast.py` |
| **B** | Forecast **compliance %** + **mean durasi MTTR (jam)** | **Selesai** — `compliance_forecast.py` + `mttr_duration_forecast.py`; smoke compliance + `smoke_mttr_duration_forecast.py` |
| **C** | **Anomali** (periode riwayat terakhir di luar rentang prediksi 95% one-step) | **Selesai** — blok **Anomali terdeteksi** di jawaban teks prediktif tiket/compliance/durasi; opsional di ringkasan grafik |
| **D** | **NLP / RCA** — tiga pilar produk | **Live** — share forecast + klasifikasi teks + tren frasa/topik |

## 9. Phase D — NLP / RCA (P4)

### 9.1 Tujuan

Memberi gambaran **komposisi penyebab** (bukan prediksi titik tunggal per insiden) dari label yang sudah tercatat di tracker, plus kerangka untuk klasifikasi teks dan topik di iterasi berikutnya — **tanpa** menggantikan analisis engineer atau otomatis menyimpulkan akar masalah lapangan.

### 9.2 Tiga pilar

| Pilar | Deliverable MVP | Status |
|-------|-----------------|--------|
| **1 — Share forecast** | Proyeksi **proporsi %** label **Root_Cause** atau **Sub_Cause1** (top-K + **Lainnya**) per minggu/bulan; teks juga menampilkan **jumlah tiket proyeksi** per label dan **Total proyeksi** per horizon | **Live** — `src/rca_share_forecast.py` |
| **2 — Text classify** | TF-IDF + regresi logistik multinomial pada gabungan **Chronology** + **CUST_TT_Title** → saran **Root_Cause** atau **Sub_Cause1** | **Live** — `src/rca_text_classify.py` |
| **3 — Topic / cluster** | Ringkasan **kategori aturan** (kronologi+judul) + opsional **NMF** pada kolom kronologi; TF-IDF **internal** (bukan daftar frasa ke chat) | **Live** — `src/rca_topic_trends.py` |

### 9.3 Kolom data

| Kolom | Peran |
|-------|--------|
| `Root_Cause` | Label akar penyebab level 1 — default bucket share forecast |
| `Sub_Cause1` | Sub-penyebab — dipilih bila niat user menyebut *sub cause* / *sub penyebab* |
| `Chronology` | Teks kronologi (pilar 2–3) |
| `CUST_TT_Title` | Judul tiket (pilar 2–3) |

Nilai kosong/null dikelompokkan ke bucket **Lainnya** pada pilar 1.

### 9.4 Contoh pertanyaan (pilar 1)

- `Prediksi proporsi root cause minggu depan`
- `Forecast share akar penyebab W51-W52 tahun 2026`
- `Proyeksi komposisi sub cause bulan Desember`
- `Prediksi share RCA 4 minggu ke depan untuk Famika Mandau`

Kata pemicu (bersama kata prediktif §2): `root cause`, `akar penyebab`, `sub cause`, `rca`, `share`, `proporsi`, `komposisi`.

### 9.5 Metode (pilar 1)

1. Scope: **FR-E15** (`year_scope`) + filter vendor/geo sama jalur prediktif lain (**FR-P03**).
2. Top-**K** label (default **K=5**) menurut **total count** dalam scope; sisa → **Lainnya**.
3. Deret mingguan/bulanan **jumlah** per label → `forecast_from_array` (baseline sama Phase A) → jumlah proyeksi per horizon → **normalisasi ke ~100%**.
4. Minimum riwayat: ≥ **12 minggu** / ≥ **6 bulan** dalam scope (sama §6).

**Format teks (`format_rca_share_forecast_text`):** per horizon, bullet `- {label}: {n} tiket ({pct}%)` (desimal % disesuaikan bila semua share kecil); baris `Total proyeksi: {sum} tiket` (= jumlah integer proyeksi per label pada horizon itu).

### 9.6 Disclaimer tambahan (wajib pilar 1)

Selain blok **Peringatan proyeksi** (§5), setiap jawaban share forecast memuat:

> Proyeksi ini memperkirakan **proporsi label** dari kolom Root Cause / Sub Cause yang sudah diisi di data historis — **bukan klasifikasi otomatis penyebab bencana**.

### 9.7 Pilar 2 — klasifikasi teks (live)

**Intent:** «Klasifikasi root cause dari chronology», «Prediksi sub cause dari judul tiket», «audit sample» — **bukan** mengganti kolom resmi di tracker.

**Routing:** `engine.answer` memanggil `try_rca_text_classify_answer` sebelum `try_rca_share_forecast_answer`; `scope_guard` / `router` mengenali intent ini agar «prediksi … dari kronologi» tidak ditolak sebagai misfire prediktif.

**Pelatihan:** baris dalam scope **FR-E15** (`year_scope`) + filter minggu/bulan/vendor/geo seperti jalur deskriptif. Teks = `Chronology` + `CUST_TT_Title` (bagian kosong diabaikan). Label = **Root_Cause** (default) atau **Sub_Cause1** bila niat user menyebut sub-cause (aturan sama `rca_label_column`).

**Ambang data (tolak sopan dengan hitungan per label jika tidak terpenuhi):**

| Parameter | Nilai |
|-----------|--------|
| Minimal baris berlabel + teks ≥ 8 karakter | **30** (setelah label langka diabaikan) |
| Minimal label berbeda | **2** (kelas yang memenuhi ambang per label) |
| Minimal contoh per label | **5** |

**Guard pelatihan:** `Root_Cause` dinormalisasi saat load (`normalize_root_cause_label` di `src/rca_label_normalize.py` — menggabungkan typo seperti `THEFT AND VANDALISM Vandalism` ke akar kanonik). Label dengan **&lt; 5** contoh **dilewati dari pelatihan** saja (disebutkan di jawaban); audit/holdout **tidak** gagal seluruhnya jika masih ≥ 30 baris dan ≥ 2 kelas tersisa. Baris label langka tidak dipakai untuk fit maupun holdout.

**Inferensi opsional:** cuplikan pengguna (kutipan `"…"` atau `teks: …`) → **top-3** label + confidence % + disclaimer.

**Audit:** jika pertanyaan memuat *audit*, holdout **20%** + hingga 3 contoh prediksi vs aktual (indikatif).

**Dependency:** `scikit-learn` (TF-IDF + `LogisticRegression`).

### 9.7.1 Panduan scope operasional (klasifikasi teks vs RCA lain)

**Klasifikasi teks RCA (TF-IDF / audit sample)** membutuhkan cukup baris berlabel per kelas — lihat ambang §9.7 di atas (minimal **30** baris setelah label langka diabaikan, **≥2** kelas, **≥5 contoh per label**). **Utamakan scope lebar:** filter **tahun** + **minggu/bulan** (perpanjang rentang bila perlu), dan **hindari filter vendor secara bawaan** agar tiap `Root_Cause` / `Sub_Cause1` punya cukup contoh untuk pelatihan dan holdout yang bermakna.

Mempersempit ke **satu vendor** tanpa periode panjang sering menurunkan jumlah contoh per label di bawah ambang; banyak kelas kemudian **dilewati** (guard label langka §9.7), pelatihan bisa ditolak sopan, atau audit holdout kurang representatif.

**Audit sengaja satu kontraktor** boleh memakai filter **vendor tunggal** bila itu tujuan operasional: gunakan periode lebih panjang (mis. satu **kuartal** atau lebih), terima bahwa label langka tetap **dilewati dari pelatihan** (bukan kegagalan total audit), normalisasi label lewat `normalize_root_cause_label` (`src/rca_label_normalize.py`) tetap berlaku, dan **akurasi holdout** bisa lebih rendah daripada scope lebar.

**Bedanya fitur RCA lain:** **proyeksi proporsi share** label (§9.5), **grafik komposisi RCA** deskriptif (FR-E34), **jumlah tiket** prediktif/deskriptif, dan **tren frasa / topik** (§9.8) memakai label resmi tracker atau ringkasan aturan pada data dalam scope — **bukan** melatih model teks dari kronologi. Di fitur itu, slice **vendor** serta **zona / circle / region** adalah pola **normal**, sama seperti pertanyaan deskriptif lainnya.

**Pra-pemrosesan teks (TF-IDF):** Sebelum vektorisasi, naratif melalui `clean_chronology` di `src/rca_text_preprocess.py` (lowercase; buang kode TT/INC, tanggal/jam, angka tunggal; hanya huruf; normalkan spasi). Stopword gabungan Inggris (`sklearn`), **`TALA_INDONESIAN_STOPWORDS`** di `src/stopwords_id_tala.py` (daftar NLTK `indonesian` yang di-vendor, tanpa dependensi NLTK saat runtime), domain tiket (`wib`, `status`, `tiket`, …), plus **`STOPWORDS_TELECOM_FO`**, dengan pengecualian token RCA (`tinggi`, `luar`, `lebih`, …) lewat `_RCA_KEEP_WORDS` (NMS, `link`/`node`, template form — **tanpa** token tunggal `down` pada klasifikasi agar frasa seperti *power down* bisa muncul lewat n-gram). Nama vendor **tidak** di-stopword klasifikasi default; set `RCA_TEXT_STRIP_VENDORS=1` bila perlu. Klasifikasi teks (§9.7): `make_tfidf_vectorizer` — `ngram_range=(1,2)`, `max_df=0.75`, sumber teks kronologi+judul. Tren frasa (§9.8): **`make_tfidf_vectorizer_for_topic_chronology`** hanya pada kolom **Chronology** (judul alarm **tidak** digabung ke TF-IDF) dengan stopword tambahan **`STOPWORDS_ALARM_VENDOR`** (`famika`, `dwdm`, `critical`, `down`, `traffic`, …) supaya frasa dominan merefleksikan narasi lapangan, bukan template alarm judul. Pemetaan aturan `map_detailed_rca` tetap memakai kronologi+judul. Keduanya memakai `min_df` adaptif `max(2, min(3, n_docs//5))` dan `token_pattern` token ≥3 huruf; tren frasa `ngram_range=(2,3)`, `max_df=0.70`.

### 9.8 Pilar 3 — tren frasa / topik (live)

**Intent:** «Tren frasa sub cause», «Cluster chronology minggu W49», «Topik RCA minggu ini» — deskriptif; **tanpa** angka forecast keras.

**Metode:** Setelah filter scope, pemetaan aturan via `map_detailed_rca` pada **kronologi+judul** (`DETAILED_RCA_RULES` — pasangan **Kategori Utama / Sub-Kategori**, urutan pertama menang; galian/third-party sebelum pola joint/splice). **Output chat:** ringkasan kategori dan sub-kategori (bullet `•`, bukan tabel pipe agar aman di Streamlit), `CATEGORY_DISCLAIMER`, lalu `TOPIC_DISCLAIMER`. **Tidak** menampilkan peringkat frasa TF-IDF ke pengguna (mode default `kategori aturan saja`). Bila niat *cluster* / *topik*, tambah **NMF** (≤4 topik) pada kronologi — frasa per topik dari model NMF (indikatif), bukan blok «frasa paling menonjol» TF-IDF korpus.

**Internal / uji:** `make_tfidf_vectorizer_for_topic_chronology` (bigram/trigram, hanya **Chronology**, stopword `STOPWORDS_ALARM_VENDOR` + **`TALA_INDONESIAN_STOPWORDS`**) membangun matriks untuk NMF dan helper `_corpus_top_terms` — dipakai di `tests/test_rca_topic_trends.py`, tidak di-render di `format_topic_trends`.

**Minimum:** ≥ **8** naratif ≥ 12 karakter dalam scope.

**Disclaimer wajib (chat):** indikatif; bukan angka pasti; bukan RCA resmi; jika metrik numerik (tiket/MTTR/compliance) periode terakhir juga anomali, validasi manual tetap diperlukan — **pola teks tidak menyatakan penyebab operasional** (tanpa istilah fase produk di copy pengguna).

**Embedding / model dense:** **ditunda** hingga korpus besar — kandidat ambang dokumentasi: ≥ **500** baris berlabel dan ≥ **20** contoh per kelas (lihat §9.7).

### 9.9 Contoh pertanyaan (pilar 2–3)

| Pilar | Contoh |
|-------|--------|
| 2 | `Klasifikasi root cause dari chronology audit sample` |
| 2 | `Prediksi sub cause dari judul tiket kronologi tahun 2026` |
| 2 | `Saran label root cause teks: "gangguan fiber cut di JL Sudirman"` |
| 3 | `Tren frasa kronologi minggu W49` |
| 3 | `Cluster chronology minggu W49 tahun 2026` |
| 3 | `Topik RCA minggu ini` |

## 10. Ketergantungan dan risiko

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

**Testing:** `smoke_forecast.py`, `smoke_compliance_forecast.py`, `smoke_mttr_duration_forecast.py`, `smoke_rca_share_forecast.py`, `smoke_rca_text_nlp.py`, `tests/test_forecast_anomaly.py`, `tests/test_rca_share_forecast.py`, `tests/test_rca_text_classify.py`, `tests/test_rca_topic_trends.py`.

**RCA share routing:** `wants_rca_share_forecast` — prediktif + marker RCA/share/proporsi/komposisi; **sebelum** ticket count bila bentrok; kolom `Sub_Cause1` bila sub-cause disebut.

**RCA text classify routing:** `wants_rca_text_classify` — before share forecast in `engine.answer`; **bukan** prediktif proporsi; ambang §9.7.

**RCA topic routing:** `wants_rca_topic_trends` — deskriptif; kategori aturan + opsional NMF §9.8 (TF-IDF internal).

**SRS:** [FR-P01–FR-P15](SRS.md#35-predictive-analytics-forecast-engine) — Phase A–D implemented. Acceptance: [Appendix B](SRS.md#appendix-b--contoh-perintah-prediktif-acceptance).

**References:** [PRD §5.4](PRD.md#54-predictive-analytics-proposed-v2), `src/year_scope.py`, FR-E16 multi-vendor, FR-E10 compliance definition, [Claude presentation prompt](prompt-slide-predictive-analytics-claude.md), [contoh screenshot deck](presentation-examples/README.md).