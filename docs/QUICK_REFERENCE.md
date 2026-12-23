# Lembar Referensi Cepat (Chat RAIAGRID)

Cetak atau simpan satu halaman ini di meja kerja.

**Daftar resmi lengkap:** [USER_GUIDE_NOC.md § Contoh perintah resmi](USER_GUIDE_NOC.md#contoh-perintah-resmi) (sumber kanonik; blok di bawah harus sama persis).

---

## Tahun

| Tanpa `tahun …` / `20xx` | **Hanya tahun berjalan** (mis. 2026) |
| Dengan `tahun 2025` / `2025` | Hanya tahun tersebut |
| Nomor `INC-…` / `TT…` | Cari di seluruh file |

Jawaban menampilkan **`Tahun yyyy`**.

**Minggu & bulan:** `W49` = minggu; `November` / `Nov` / `bulan 11` = bulan (kolom `Month`). Rentang: `W36–W49` atau `Jul - Nov`. Tabel lengkap fitur + grafik: [USER_GUIDE_NOC § Minggu dan bulan](USER_GUIDE_NOC.md#minggu-dan-bulan-kolom-week--month).

---

## Empat vendor resmi

**Famika · Mandau · Lintasarta · Sentratel**

Multi-vendor: `untuk Famika dan Sentratel` · `vendor …` · koma · `dan` / `and` · **Famika Mandau** = Famika + Mandau

---

## Contoh perintah resmi (copy-paste)

```
Berapa jumlah tiket?
Berapa jumlah tiket W49
Berapa jumlah tiket di W49 untuk Famika Mandau dan Sentratel?
Top 5 vendor terbanyak
Berapa MTTR compliance di W49?
Berapa MTTR compliance di W49 untuk Famika Mandau dan Sentratel?
Grafik trend tiket W36 sampai W49
Grafik trend tiket W36 sampai W49 untuk Famika Mandau dan Sentratel
Grafik MTTR compliance W36 sampai W49
Grafik MTTR compliance W36 sampai W49 untuk Famika Mandau dan Sentratel
MTTR compliance W49 tahun 2025
MTTR compliance W49 tahun 2025 untuk Famika Mandau dan Sentratel
Grafik trend link availability W36 sampai W49 Java
Grafik trend link availability W36 sampai W49 Non Java
Grafik trend link availability W36 - W49 Java vendor Famika Mandau Sentratel
Grafik trend link availability W36 - W49 Non Java vendor Famika Mandau Sentratel
Grafik MTTR SA W40 - W49 untuk vendor Famika Mandau dan Sentratel
Grafik MTTR NSA W40 - W49 untuk vendor Famika Mandau dan Sentratel
Grafik MTTR SA & NSA W40 - W49 untuk vendor Famika Mandau dan Sentratel
INC-20261203-00004272
Prediksi jumlah tiket W51-W52
Forecast tiket 2 minggu ke depan
Grafik prediksi tiket W51-W52
Prediksi jumlah tiket bulan Desember
Grafik prediksi tiket Jul-Nov
Forecast MTTR compliance minggu depan
Grafik prediksi mttr compliance w51 w52
Prediksi rata-rata durasi MTTR W51-W52
Grafik prediksi rata-rata durasi mttr w51 w52
Prediksi proporsi root cause minggu depan
Forecast share sub cause W51-W52 tahun 2026
Klasifikasi root cause dari chronology audit sample
Tren frasa kronologi minggu W49
Cluster chronology minggu W49 tahun 2026
```

**Prediktif:** baris tiket/MTTR di atas → teks (**CI 80%/95%** + skor backtest RMSE/MAPE + **Arti skor backtest** narasi ID) atau grafik (**rentang 90%** + label batas `↓`/`↑`; sumbu riwayat **maks. 12** minggu/bulan + proyeksi; regresi trend tetap **8** periode) + **peringatan proyeksi**; opsional **Anomali terdeteksi** bila periode terakhir di luar band one-step 95%. Kepatuhan % memakai definisi FR-E10. **RCA:** share forecast → **`N tiket (X%)`** per label + **`Total proyeksi`**; klasifikasi teks + **ringkasan kategori aturan** (perintah *tren frasa* / *cluster* — chat **bukan** daftar frasa TF-IDF) — disclaimer tambahan (bukan RCA resmi / bukan klasifikasi bencana). **Klasifikasi/audit:** scope lebar (tahun+minggu/bulan), hindari filter vendor default — [§9.7.1](PREDICTIVE_ANALYTICS.md#971-panduan-scope-operasional-klasifikasi-teks-vs-rca-lain). [USER_GUIDE_NOC § Fitur prediktif](USER_GUIDE_NOC.md#fitur-prediktif--tersedia-fase-ad) · [PREDICTIVE_ANALYTICS §4.4](PREDICTIVE_ANALYTICS.md#44-interval-kepercayaan-ci-vs-skor-backtest--jangan-dicampur) · [§9 RCA/NLP](PREDICTIVE_ANALYTICS.md#9-phase-d--nlp--rca-p4).

**Setara bulan:** [USER_GUIDE_NOC § Setara bulan](USER_GUIDE_NOC.md#contoh-perintah-resmi) (blok kedua di bawah daftar 20 perintah).

| # | Kelompok |
|---|----------|
| 1–4 | Jumlah tiket, W49, multi-vendor, Top 5 |
| 5–6 | MTTR compliance % (tahun berjalan) |
| 7–10 | Grafik trend tiket & compliance |
| 11–12 | Compliance **tahun 2025** (riwayat) |
| 13–16 | Grafik link availability Java / Non Java (+ vendor) |
| 17–19 | Grafik MTTR SA / NSA / keduanya (jam, multi-vendor) |
| 20 | Lookup nomor tiket (tanpa filter tahun) |

---

## Grafik (ringkas)

| Jenis | Minggu (contoh) | Bulan (contoh setara) |
|-------|-----------------|------------------------|
| Trend tiket | `Grafik trend tiket W36 sampai W49` | `Grafik trend tiket Jul - Nov` (sumbu bulan) |
| Kepatuhan MTTR | `Grafik MTTR compliance W36–W49` | `Grafik MTTR compliance Jul - Nov` (sumbu bulan) |
| Link availability | `… W36–W49 Java` | `… Jul - Nov Java` (sumbu minggu turunan + teks `minggu W…`) |
| MTTR SA / NSA | `Grafik MTTR SA W40–W49 …` | `Grafik MTTR SA & NSA Jul - Nov …` (sumbu minggu + `Bulan …, minggu W…`) |
| **Prediksi tiket (fase A)** | `Prediksi jumlah tiket W51-W52` (teks) | `Prediksi jumlah tiket bulan Desember` / `Grafik prediksi tiket Jul-Nov` (sumbu bulan) |
| **Prediksi kepatuhan % (fase B)** | `Forecast MTTR compliance minggu depan` | `Grafik prediksi mttr compliance w51 w52` (riwayat + proyeksi, garis 95%) |
| **Prediksi durasi MTTR (fase B)** | `Prediksi rata-rata durasi MTTR minggu depan` → label **MTTR NSA** (`MTTR_Hours`); `… MTTR SA …` → **MTTR SA**; `Prediksi MTTR NSA minggu depan` juga valid | `Grafik prediksi rata-rata durasi mttr w51 w52` (jam, ≤12 minggu riwayat) |
| **RCA share % (fase D)** | `Prediksi proporsi root cause minggu depan` (teks: **N tiket (X%)** + total) | `Forecast share sub cause W51-W52 tahun 2026` |
| **RCA komposisi (deskriptif)** | `Grafik trend root cause W36-W49` (stacked **jumlah tiket**) | `Grafik trend RCA Oct-Dec 2025 Jan-Feb 2026 …` (bulan lintas tahun) |
| **RCA teks / topik** | `Klasifikasi root cause dari chronology audit sample` | `Tren frasa kronologi minggu W49` (kategori + sub-kategori) · `Cluster chronology minggu W49 tahun 2026` (+ NMF) |

Tambahkan `tahun 2025` jika bukan tahun berjalan. Detail: [USER_GUIDE_NOC § Grafik di chat](USER_GUIDE_NOC.md#grafik-di-chat).

---

## Kepatuhan MTTR

**Meet SLA** ÷ total tiket dalam scope × 100%

---

## Rata-rata durasi MTTR SA / NSA

| Metrik | Kolom | Acuan |
|--------|-------|-------|
| **MTTR SA** | `MTTR_SA` | **4:00** |
| **MTTR NSA** | `MTTR_NSA` | **8:00** |

Rata-rata = mean hanya baris dengan nilai kolom **&gt; 0**; `dari N tiket` = **N** pembagian. **Teks = label batang** untuk minggu/bulan + filter yang sama. Ringkasan grafik multi-minggu = **rata-rata aritmetik batang**, bukan satu pertanyaan teks rentang. Contoh teks & grafik (perintah resmi #17–19 + `berapa MTTR … W43`): [USER_GUIDE_NOC § Contoh perintah dan jawaban (MTTR SA/NSA)](USER_GUIDE_NOC.md#contoh-perintah-dan-jawaban-mttr-sa-nsa) — mis. **D1** global W43 → `5:05 (dari 330 tiket)` vs **H2** vendor W43 → `5:10 (313 tiket)`; **bukan** filter `NSA_SA=NSA`.

**Kode slide demo (A–J):** [USER_GUIDE_NOC § Kode demo deck](USER_GUIDE_NOC.md#kode-demo-deck-pelatihan--screenshot) · deck `Chatbot_Demo_Perintah_Resmi.pptx`.

---

## Lookup tiket (tanpa filter tahun)

`INC-…` atau `TT…` → Title, nomor TT, vendor, bulan/tahun, zona/region/circle, root cause, aksi, status, jam MTTR.

---

**Link availability:** Java ≥99,7% · Non Java ≥99,5% · label batang `99,67%` · denominator MFD jika `IFT_MFD_Inventory.xlsx` ada ([USER_GUIDE_NOC § Link availability](USER_GUIDE_NOC.md#link-availability--acuan-label-dan-denominator)).

Panduan lengkap: [USER_GUIDE_NOC.md](USER_GUIDE_NOC.md) · Detail teknis (admin): [USER_GUIDE_DEVELOPER.md](USER_GUIDE_DEVELOPER.md) · SRS: [SRS.md](SRS.md)