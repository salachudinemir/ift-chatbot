# Lembar Referensi Cepat (Chat RAIAGRID)

Cetak atau simpan satu halaman ini di meja kerja.

**Daftar resmi lengkap:** [PANDUAN_PENGGUNA.md § Contoh perintah resmi](PANDUAN_PENGGUNA.md#contoh-perintah-resmi) (sumber kanonik; blok di bawah harus sama persis).

---

## Tahun

| Tanpa `tahun …` / `20xx` | **Hanya tahun berjalan** (mis. 2026) |
| Dengan `tahun 2025` / `2025` | Hanya tahun tersebut |
| Nomor `INC-…` / `TT…` | Cari di seluruh file |

Jawaban menampilkan **`Tahun yyyy`**.

**Minggu & bulan:** `W49` = minggu; `November` / `Nov` / `bulan 11` = bulan (kolom `Month`). Rentang: `W36–W49` atau `Jul - Nov`. Tabel lengkap fitur + grafik: [PANDUAN § Minggu dan bulan](PANDUAN_PENGGUNA.md#minggu-dan-bulan-kolom-week--month).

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
```

**Prediktif (fase A):** ketiga baris di atas → teks atau grafik + **peringatan proyeksi** + CI 80%/95%. Detail: [PANDUAN § Fitur prediktif](PANDUAN_PENGGUNA.md#fitur-prediktif--tersedia-fase-a).

**Setara bulan:** [PANDUAN § Setara bulan](PANDUAN_PENGGUNA.md#contoh-perintah-resmi) (blok kedua di bawah daftar 20 perintah).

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
| **Prediksi tiket (fase A)** | `Prediksi jumlah tiket W51-W52` (teks) | `Grafik prediksi tiket W51-W52` (riwayat + proyeksi) |

Tambahkan `tahun 2025` jika bukan tahun berjalan. Detail: [PANDUAN § Grafik di chat](PANDUAN_PENGGUNA.md#grafik-di-chat).

---

## Kepatuhan MTTR

**Meet SLA** ÷ total tiket dalam scope × 100%

---

## Rata-rata durasi MTTR SA / NSA

| Metrik | Kolom | Acuan |
|--------|-------|-------|
| **MTTR SA** | `MTTR_SA` | **4:00** |
| **MTTR NSA** | `MTTR_NSA` | **8:00** |

Rata-rata = mean hanya baris dengan nilai kolom **&gt; 0**; `dari N tiket` = **N** pembagian. **Teks = label batang** untuk minggu/bulan + filter yang sama. Ringkasan grafik multi-minggu = **rata-rata aritmetik batang**, bukan satu pertanyaan teks rentang. Contoh teks & grafik (perintah resmi #17–19 + `berapa MTTR … W43`): [PANDUAN § Contoh perintah dan jawaban (MTTR SA/NSA)](PANDUAN_PENGGUNA.md#contoh-perintah-dan-jawaban-mttr-sa-nsa) — mis. **D1** global W43 → `5:05 (dari 330 tiket)` vs **H2** vendor W43 → `5:10 (313 tiket)`; **bukan** filter `NSA_SA=NSA`.

**Kode slide demo (A–J):** [PANDUAN § Kode demo deck](PANDUAN_PENGGUNA.md#kode-demo-deck-pelatihan--screenshot) · deck `Chatbot_Demo_Perintah_Resmi.pptx`.

---

## Lookup tiket (tanpa filter tahun)

`INC-…` atau `TT…` → Title, nomor TT, vendor, bulan/tahun, zona/region/circle, root cause, aksi, status, jam MTTR.

---

**Link availability:** Java ≥99,7% · Non Java ≥99,5% · label batang `99,67%` · denominator MFD jika `IFT_MFD_Inventory.xlsx` ada ([PANDUAN § Link availability](PANDUAN_PENGGUNA.md#link-availability--acuan-label-dan-denominator)).

Panduan lengkap: [PANDUAN_PENGGUNA.md](PANDUAN_PENGGUNA.md) · Detail teknis (admin): [USER_GUIDE.md](USER_GUIDE.md) · SRS: [SRS.md](SRS.md)