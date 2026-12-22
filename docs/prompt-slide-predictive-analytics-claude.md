# Prompt untuk Claude — Slide Presentasi Predictive Analytics (IFT Chatbot)

Salin seluruh blok **「PROMPT」** di bawah ke Claude (atau Claude Projects) untuk membuat deck presentasi.

---

## PROMPT

Anda adalah konsultan presentasi untuk tim telekom / NOC. Buat **outline slide deck** (bukan naskah panjang per slide) untuk presentasi **Analitik Prediktif v2** pada produk **IFT Incident Ticket Chatbot** (RAIAGRID), dalam **Bahasa Indonesia** dengan istilah teknis Inggris di tempat yang wajar (forecast, confidence interval, backtest).

### Konteks audiens

- **Primer:** manajemen operasi, koordinator NOC, vendor manager (Famika, Mandau, Lintasarta, Sentratel).
- **Sekunder:** engineering / reporting analyst (1–2 slide teknis ringkas).
- **Durasi target:** 15–20 menit + 5 menit Q&A.
- **Tone:** profesional, jelas, tidak overselling ML; tekankan transparansi dan disclaimer.

### Fakta produk (wajib akurat — jangan mengarang angka contoh operasional)

**Apa yang sudah live (Phase A + B + C + D):**

1. **Phase A — Prediksi jumlah tiket** per minggu dan per bulan (filter vendor, tahun, geo sama seperti chat deskriptif).
2. **Phase B — Prediksi % kepatuhan MTTR** (Meet SLA ÷ total tiket dalam scope, definisi sama v1) **dan rata-rata durasi MTTR (jam)** pada tiket yang sudah punya durasi tercatat.
3. **Phase C — Flag anomali (live):** jika **periode riwayat terakhir** jatuh **di luar rentang prediksi one-step 95%**, jawaban teks menambahkan blok **Anomali terdeteksi** (tiket, compliance %, dan durasi MTTR); ringkasan grafik bisa menyebut flag yang sama — **bukan** alarm eksternal atau klasifikasi penyebab.
4. **Phase D — RCA / NLP (live):** proyeksi **proporsi %** label Root Cause / Sub Cause; **klasifikasi teks** TF-IDF + logistik pada kronologi/judul (indikatif, butuh `scikit-learn`); **topik / tren frasa** di chat = ringkasan **kategori aturan** (+ kelompok **NMF** bila user minta cluster/topik) — **bukan** daftar frasa TF-IDF ke audiens NOC; semua dengan disclaimer (bukan RCA resmi / bukan klasifikasi bencana).

**Perbedaan deskriptif vs prediktif:**

| | Deskriptif (v1) | Prediktif (v2) |
|---|----------------|----------------|
| Pertanyaan | "Berapa jumlah tiket W49?" | "Prediksi jumlah tiket W51–W52" |
| Sumber angka | Data aktual di Excel | Proyeksi dari pola historis |
| Jaminan | Selaras 100% dengan query | **Perkiraan** — disclaimer wajib |

**Contoh pertanyaan chat (untuk slide demo):**

- `Prediksi jumlah tiket W51-W52`
- `Grafik prediksi tiket W51 Famika Mandau dan Sentratel`
- `Forecast MTTR compliance minggu depan`
- `Grafik prediksi mttr compliance w51 w52`
- `Prediksi proporsi root cause minggu depan`
- `Klasifikasi root cause dari chronology audit sample`
- `Tren frasa kronologi minggu W49`

**Kata pemicu:** prediksi, forecast, proyeksi, perkiraan, ramalan, predict (+ horizon minggu/bulan).

**Metode (jelaskan sederhana, tanpa rumus panjang):**

- Baseline: **rata-rata window terakhir + trend linear** (default **8** periode untuk kalkulasi model).
- Opsi **seasonal naive** (minggu setahun lalu) hanya jika riwayat cukup panjang dan lebih baik di backtest singkat.
- Bukan deep learning / ARIMA berat — sengaja **transparan** dan murah komputasi.
- Angka **hanya** dari modul Python lokal; LLM (jika ada) **tidak boleh mengarang angka**.

**Confidence interval (interval prediksi) vs backtest (penting — slide khusus):**

- **Interval prediksi CI 80% / 90% / 95%** = lebar **ketidakpastian** di sekitar titik forecast (probabilitas interval), **bukan** "akurasi model 90%".
- **Teks jawaban:** interval **80%** dan **95%** per periode; plus **Skor backtest** (RMSE, MAE, MSE, MAPE) pada 4 periode holdout terakhir + blok **Arti skor backtest** (Bahasa Indonesia).
- **Grafik:** riwayat **solid** (batang biru tiket / garis compliance); forecast **putus-putus**; area **90% Confidence** dengan label angka ↓/↑ pada batas prediksi; compliance forecast ada garis referensi **95%** (target SLA, bukan CI).
- **Zoom grafik:** default tampil **12 minggu/bulan terakhir** + periode forecast (konfigurasi `FORECAST_CHART_DISPLAY_WINDOW_N_*`); tidak mengubah perhitungan model.

**Disclaimer wajib (sertakan verbatim atau parafrase singkat di slide):**

> Peringatan proyeksi: Angka adalah perkiraan, bukan fakta operasional. Data historis yang sedang dimuat di aplikasi; akurasi tidak dijamin. Keputusan kapasitas/SLA tetap mengacu data aktual dan kebijakan internal.

**Persyaratan data:**

- Minimal ~12 minggu (atau 6 bulan) riwayat dalam scope; jika kurang → pesan "riwayat tidak cukup".
- Tanpa tahun eksplisit → hanya **tahun berjalan** (tidak mencampur 2025 + 2026).
- Multi-vendor: Famika, Mandau, Lintasarta, Sentratel (dan / koma).

**Roadmap ringkas:**

- ✅ Phase A: forecast tiket  
- ✅ Phase B: forecast compliance % + mean durasi MTTR (jam)  
- ✅ Phase C: flag anomali statistik (rentang prediksi 95% one-step)  
- ✅ Phase D: RCA share % + klasifikasi teks (TF-IDF) + ringkasan kategori/topik (aturan + NMF; TF-IDF frasa korpus hanya internal/uji; embedding dense ditunda)

**Risiko / batasan (slide «PERSYARATAN & BATASAN» — jujur untuk ops):**

- **Event luar biasa** (bencana, cut massal, dll.): Phase C **sudah live**, tetapi hanya menandai **anomali statistik** — periode riwayat terakhir di luar **rentang prediksi one-step 95%** — **bukan** deteksi atau klasifikasi otomatis penyebab eksternal; operator tetap validasi dengan data aktual dan konteks lapangan.
- **Minggu 0 tiket:** deret sparse, trend tidak stabil; modul dapat **menolak forecast** atau memberi keyakinan lemah (turunkan confidence), selaras kebijakan riwayat minimum.
- Perubahan definisi SLA / loader dapat menggeser compliance historis; tetap cek versi data sebelum keputusan kapasitas.

### Lampiran contoh screenshot

**Asumsikan presenter menyisipkan gambar dari folder `docs/presentation-examples/`** (file PNG lokal; lihat [README](presentation-examples/README.md)). Untuk setiap slide demo di bawah, **deskripsikan layout slide**: judul di atas, **bullet / poin kiri** (ringkas), **screenshot chatbot kanan** (atau bawah pada layar sempit).

Gunakan **empat lampiran** berikut (nama file disarankan). Jangan mengarang angka forecast di luar yang tercantum di ringkasan visual ini.

| File disarankan | Query chat contoh | Ringkasan visual (untuk catatan speaker) |
|-----------------|-------------------|-------------------------------------------|
| `ticket-forecast-text.png` | `prediksi tiket w51 w52 famika mandau dan sentratel` | Blok **disclaimer** proyeksi; ringkasan teks W51 ≈ **327** tiket, W52 ≈ **329** tiket dengan interval **80%** dan **95%**; blok **Skor backtest** (MAPE holdout ≈ **7,3%**) + penjelasan **Arti skor backtest**. |
| `ticket-forecast-chart.png` | `grafik prediksi tiket w51 w52 famika mandau dan sentratel` | Grafik batang mingguan **W39–W52** (tampilan **12 minggu** + forecast); riwayat **batang biru**; forecast **W51/W52 oranye**; **rentang 90% confidence**; label vendor / **Tahun 2026**. |
| `compliance-forecast-text.png` | `prediksi mttr compliance w51 w52 famika mandau dan sentratel` | Disclaimer; W51 ≈ **95,5%**, W52 ≈ **96,0%** dengan CI 80%/95%; skor backtest (MAPE ≈ **1,1%**); poin persen kepatuhan MTTR (bukan jumlah tiket). |
| `compliance-forecast-chart.png` | `grafik prediksi mttr compliance w51 w52 famika mandau dan sentratel` | Grafik garis **W39–W52**; riwayat **merah solid**; forecast **oranye putus-putus**; **rentang 90%**; garis referensi **95%** (target SLA). |

**Penugasan slide deck (wajib sertakan di outline):**

1. **Slide demo tiket (teks)** — lampiran `ticket-forecast-text.png`
   - Catatan speaker (2–3 bullet): tunjukkan **disclaimer** di atas jawaban; bacakan urutan **W51 lalu W52** dengan **dua Interval prediksi CI** (80% vs 95%); jelaskan **MAPE backtest ~7,3%** sebagai skor pada riwayat holdout, bukan jaminan minggu depan; arahkan ke blok **Arti skor backtest** untuk operator.
2. **Slide demo tiket (grafik)** — lampiran `ticket-forecast-chart.png`
   - Catatan speaker: jelaskan **zoom 12 minggu** (biru = fakta historis); bedakan **batang forecast oranye** W51/W52 dari riwayat; tunjuk **area 90% confidence** dan label batas atas/bawah; sebut filter **Famika, Mandau, Sentratel** dan **tahun 2026** sesuai judul grafik.
3. **Slide demo compliance (teks)** — lampiran `compliance-forecast-text.png`
   - Catatan speaker: tekankan metrik **% kepatuhan MTTR**, bukan volume tiket; nilai **~95,5% / ~96,0%** dengan CI; **MAPE ~1,1%** pada backtest; tetap baca **disclaimer** sebelum keputusan kapasitas/SLA.
4. **Slide demo compliance (grafik)** — lampiran `compliance-forecast-chart.png`
   - Catatan speaker: **garis merah solid** = compliance historis; **oranye putus-putus** = proyeksi; **rentang 90%** mengelilingi forecast; **garis referensi 95%** = target kebijakan, bukan interval statistik.

Integrasikan keempat slide demo ini ke dalam daftar 12–16 slide (ganti atau perluas slide “Demo skenario” tunggal menjadi urutan teks → grafik per metrik).

### Output yang diminta dari Anda (Claude)

1. **Judul presentasi** + **subjudul** (1 baris value proposition untuk NOC).
2. **Daftar slide** (12–16 slide) dengan:
   - Nomor slide
   - Judul slide (Bahasa Indonesia)
   - 3–5 bullet isi per slide (ringkas, speakable)
   - Catatan speaker opsional (1 kalimat) hanya untuk slide kunci: disclaimer, CI vs backtest, demo chat
3. **Satu slide** "Demo skenario" — urutan layar: pertanyaan chat → disclaimer → ringkasan angka → grafik (jelaskan elemen visual tanpa angka fiktif).
4. **Satu slide** "FAQ manajemen" — 4 pertanyaan + jawaban singkat (Apakah ini AI? Apakah mengganti Excel? Seberapa akurat? Kapan pakai vs laporan historis?).
5. **Satu slide penutup** — next steps: pelatihan operator, playbook respons **Anomali terdeteksi**, integrasi DB opsional.
6. **Saran visual** per slide (ikon, diagram sederhana: mis. alur User → Chatbot → forecast.py → jawaban+grafik).

### Larangan

- Jangan klaim "machine learning canggih" atau angka performa yang tidak ada di dokumen.
- Jangan gunakan angka forecast contoh yang terlihat seperti data produksi nyata (gunakan placeholder seperti "≈XXX tiket" atau "ilustrasi").
- Jangan campurkan **rentang 90%** dengan **skor MAPE 90%**.

### Format respons

Gunakan markdown dengan heading `## Slide N: Judul`. Setelah outline selesai, tawarkan opsi: "Perlu versi **executive summary 5 slide**?" di satu paragraf penutup.

---

## Catatan pemakai (Salachudin)

- Sumber kebenaran teknis: repo `ift-chatbot` — `docs/PREDICTIVE_ANALYTICS.md`, `docs/PRD.md` §5.4, `docs/SRS.md` FR-P01–P15, `docs/USER_GUIDE_NOC.md` § Fitur prediktif (fase A–D).
- Setelah Claude menghasilkan outline, bisa minta turunan: "Ubah jadi teks speaker notes lengkap" atau "Export poin untuk Gamma / Google Slides".