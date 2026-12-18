# Lembar Referensi Cepat (Chat RAIAGRID)

Cetak atau simpan satu halaman ini di meja kerja.

---

## Tahun

| Tanpa `tahun …` / `20xx` | **Hanya tahun berjalan** (mis. 2026) |
| Dengan `tahun 2025` / `2025` | Hanya tahun tersebut |
| Nomor `INC-…` / `TT…` | Cari di seluruh file |

Jawaban menampilkan **`Tahun yyyy`**.

---

## Empat vendor resmi

**Famika · Mandau · Lintasarta · Sentratel**

Multi-vendor: `untuk Famika dan Sentratel` · koma · `dan` / `and`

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
Grafik trend link availability W36 sampai W49 Java
Grafik trend link availability W36 sampai W49 Non Java
Grafik trend link availability W36 - W49 Java vendor Famika Mandau Sentratel
Grafik MTTR SA W40 - W49
Grafik MTTR NSA W40 sampai W49
Grafik MTTR SA & NSA W40 - W49 untuk Famika Mandau dan Sentratel
MTTR compliance W49 tahun 2025
MTTR compliance W49 tahun 2025 untuk Famika Mandau dan Sentratel
INC-20261203-00004272
```

¹ Tanpa tahun → tahun berjalan (**2026**). ² **Famika Mandau** = Famika + Mandau. ³ Baris terakhir = lookup tiket.

---

## Grafik

| Trend tiket | `Grafik trend tiket W36 sampai W49` |
| Kepatuhan MTTR | `Grafik MTTR compliance W36–W49` (+ garis acuan 95%) |
| Link availability | `Grafik trend link availability W36–W49 Java` (acuan ≥99,7%) / `… Non Java` (≥99,5%); + `vendor …` / `untuk vendor …` |
| MTTR SA / NSA (jam) | `Grafik MTTR SA W40–W49` (oranye, acuan 4:00) · `Grafik MTTR NSA …` (biru, acuan 8:00) · `Grafik MTTR SA & NSA …` (bertumpuk) |

Tambahkan `tahun 2025` jika bukan tahun berjalan.

---

## Kepatuhan MTTR

**Meet SLA** ÷ total tiket dalam scope × 100%

---

## Lookup tiket (tanpa filter tahun)

`INC-…` atau `TT…` → Title, nomor TT, vendor, bulan/tahun, zona/region/circle, root cause, aksi, status, jam MTTR.

---

Panduan lengkap: [PANDUAN_PENGGUNA.md](PANDUAN_PENGGUNA.md) · SRS: [SRS.md](SRS.md)