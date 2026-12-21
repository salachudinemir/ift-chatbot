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

**Apa yang sudah live (Phase A + B):**

1. **Phase A — Prediksi jumlah tiket** per minggu dan per bulan (filter vendor, tahun, geo sama seperti chat deskriptif).
2. **Phase B — Prediksi % kepatuhan MTTR** (Meet SLA ÷ total tiket dalam scope, definisi sama v1).
3. **Phase C — Anomali:** masih rencana, belum diimplementasi.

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

**Kata pemicu:** prediksi, forecast, proyeksi, perkiraan, ramalan, predict (+ horizon minggu/bulan).

**Metode (jelaskan sederhana, tanpa rumus panjang):**

- Baseline: **rata-rata window terakhir + trend linear** (default **8** periode untuk kalkulasi model).
- Opsi **seasonal naive** (minggu setahun lalu) hanya jika riwayat cukup panjang dan lebih baik di backtest singkat.
- Bukan deep learning / ARIMA berat — sengaja **transparan** dan murah komputasi.
- Angka **hanya** dari modul Python lokal; LLM (jika ada) **tidak boleh mengarang angka**.

**Confidence interval (pita) vs backtest (penting — slide khusus):**

- **Pita CI 80% / 90% / 95%** = lebar **ketidakpastian** di sekitar titik forecast (probabilitas interval), **bukan** "akurasi model 90%".
- **Teks jawaban:** interval **80%** dan **95%** per periode; plus **Skor backtest** (RMSE, MAE, MSE, MAPE) pada 4 periode holdout terakhir + blok **Arti skor backtest** (Bahasa Indonesia).
- **Grafik:** riwayat **solid** (batang biru tiket / garis compliance); forecast **putus-putus**; area **90% Confidence** dengan label angka ↓/↑ pada batas pita; compliance forecast ada garis referensi **95%** (target SLA, bukan CI).
- **Zoom grafik:** default tampil **12 minggu/bulan terakhir** + periode forecast (konfigurasi `FORECAST_CHART_DISPLAY_WINDOW_N_*`); tidak mengubah perhitungan model.

**Disclaimer wajib (sertakan verbatim atau parafrase singkat di slide):**

> Peringatan proyeksi: Angka adalah perkiraan, bukan fakta operasional. Data historis yang sedang dimuat di aplikasi; akurasi tidak dijamin. Keputusan kapasitas/SLA tetap mengacu data aktual dan kebijakan internal.

**Persyaratan data:**

- Minimal ~12 minggu (atau 6 bulan) riwayat dalam scope; jika kurang → pesan "riwayat tidak cukup".
- Tanpa tahun eksplisit → hanya **tahun berjalan** (tidak mencampur 2025 + 2026).
- Multi-vendor: Famika, Mandau, Lintasarta, Sentratel (dan / koma).

**Roadmap ringkas:**

- ✅ Phase A: forecast tiket  
- ✅ Phase B: forecast compliance %  
- 🔜 Phase C: flag anomali  

**Risiko / batasan (slide jujur):**

- Event luar biasa (bencana, cut massal) tidak terdeteksi otomatis (sampai Phase C).
- Minggu 0 tiket → trend tidak stabil.
- Data sparse / perubahan definisi SLA mempengaruhi compliance historis.

### Output yang diminta dari Anda (Claude)

1. **Judul presentasi** + **subjudul** (1 baris value proposition untuk NOC).
2. **Daftar slide** (12–16 slide) dengan:
   - Nomor slide
   - Judul slide (Bahasa Indonesia)
   - 3–5 bullet isi per slide (ringkas, speakable)
   - Catatan speaker opsional (1 kalimat) hanya untuk slide kunci: disclaimer, CI vs backtest, demo chat
3. **Satu slide** "Demo skenario" — urutan layar: pertanyaan chat → disclaimer → ringkasan angka → grafik (jelaskan elemen visual tanpa angka fiktif).
4. **Satu slide** "FAQ manajemen" — 4 pertanyaan + jawaban singkat (Apakah ini AI? Apakah mengganti Excel? Seberapa akurat? Kapan pakai vs laporan historis?).
5. **Satu slide penutup** — next steps: pelatihan operator, Phase C, integrasi DB opsional.
6. **Saran visual** per slide (ikon, diagram sederhana: mis. alur User → Chatbot → forecast.py → jawaban+grafik).

### Larangan

- Jangan klaim "machine learning canggih" atau angka performa yang tidak ada di dokumen.
- Jangan gunakan angka forecast contoh yang terlihat seperti data produksi nyata (gunakan placeholder seperti "≈XXX tiket" atau "ilustrasi").
- Jangan campurkan **pita 90%** dengan **skor MAPE 90%**.

### Format respons

Gunakan markdown dengan heading `## Slide N: Judul`. Setelah outline selesai, tawarkan opsi: "Perlu versi **executive summary 5 slide**?" di satu paragraf penutup.

---

## Catatan pemakai (Salachudin)

- Sumber kebenaran teknis: repo `ift-chatbot` — `docs/PREDICTIVE_ANALYTICS.md`, `docs/PRD.md` §5.4, `docs/SRS.md` FR-P01–P07.
- Setelah Claude menghasilkan outline, bisa minta turunan: "Ubah jadi teks speaker notes lengkap" atau "Export poin untuk Gamma / Google Slides".