> **Bookmark redirect:** Dokumen ini sebelumnya bernama `PANDUAN_PENGGUNA.md`.

# Panduan Pengguna (NOC)
# Asisten Chat RAIAGRID (Tiket Gangguan Fiber)

Panduan ini untuk **semua pengguna**: operator NOC, vendor, analyst, dan manajemen. Tidak perlu tahu pemrograman.

**Peran dokumen ini:** **satu sumber kebenaran** untuk cara pakai chat, aturan angka, daftar perintah resmi (salin-tempel), dan contoh jawaban demo. [USER_GUIDE_DEVELOPER.md](USER_GUIDE_DEVELOPER.md) hanya instalasi/engine untuk admin; **tidak** menduplikasi daftar perintah panjang di sini. [QUICK_REFERENCE.md](QUICK_REFERENCE.md) mencerminkan blok perintah resmi untuk cetak satu halaman.

## Apa chatbot ini?

Chatbot ini menjawab pertanyaan tentang **tiket gangguan fiber** dari file tracker Excel yang Anda muat di aplikasi. Angka yang ditampilkan **dihitung langsung dari data Anda**—bukan tebakan atau jawaban bebas dari AI.

Anda bisa menanyakan (dalam Bahasa Indonesia atau Inggris sederhana):

- Berapa **jumlah tiket** (total atau per vendor, minggu, zona, dll.)
- **Ranking vendor** (mis. Top 5)
- **Kepatuhan MTTR** (persentase tiket yang **Meet SLA**)
- **Rata-rata durasi MTTR SA** (kolom `MTTR_SA`, acuan **4:00**) dan **MTTR NSA** (kolom `MTTR_NSA`, acuan **8:00**) — **terpisah**, tidak dicampur lewat filter `NSA_SA`
- **Detail satu tiket** jika Anda tahu nomornya (`INC-…` atau `TT…`)
- **Grafik trend** jumlah tiket atau kepatuhan MTTR per **minggu** (rentang `W36–W49`) atau per **bulan** (rentang `Jul–Nov`, kolom `Month` di Excel)

Jika pertanyaan terlalu rumit dan server dikonfigurasi dengan kunci OpenAI, aplikasi bisa meminta bantuan model—tetap **hanya dengan data dari file Anda**.

## Fitur prediktif — **tersedia (fase A–D)**

Proyeksi **jumlah tiket**, **% kepatuhan MTTR**, atau **rata-rata durasi MTTR (jam)** per **minggu** atau per **bulan** (bukan angka faktual) dari pola historis di file yang dimuat. **Fase D** menambah proyeksi **proporsi label Root Cause / Sub Cause**, **klasifikasi teks** dari kronologi/judul (indikatif), dan **ringkasan kategori RCA** dari kronologi/judul (intent *tren frasa* / *topik* — **bukan** daftar frasa statistik ke operator). Jika nilai **minggu/bulan terakhir** di riwayat jauh dari rentang prediksi forecast **one-step 95%**, balasan teks (dan ringkasan grafik prediktif) bisa menampilkan blok **Anomali terdeteksi** — bukan alarm eksternal. Filter **tahun**, **vendor**, dan **geo** sama seperti pertanyaan deskriptif. Jika pertanyaan memuat token **minggu** (`W51`, `minggu depan`), grain **mingguan**; jika memuat **nama/rentang bulan** (`Desember`, `Jul - Nov`) tanpa minggu, grain **bulanan**.

**Cara hitung (ringkas):** metode bawaan **trend** = regresi linear pada **8 minggu terakhir** yang punya data dalam scope Anda. Jika riwayat **≥ 52 minggu** dan Anda meminta paling banyak **4 minggu** ke depan, sistem bisa memilih **seasonal naive** (nilai minggu setahun lalu) bila lebih cocok pada data uji internal—Anda cukup lihat label metode di jawaban. Butuh minimal **12 minggu** (forecast bulanan minimal **6 bulan**) riwayat; jika kurang, tidak ada angka proyeksi. Setiap balasan memuat **peringatan proyeksi** (bukan fakta operasional; akurasi tidak dijamin), titik per minggu/bulan, interval prediksi **80% / 95%** di teks, plus **skor backtest** pada riwayat terakhir (angka RMSE/MAE/MSE/MAPE) dan blok **Arti skor backtest** dalam bahasa operasional (apa arti MAPE/MAE/RMSE, kesimpulan kasar, pegangan kapasitas—bukan jaminan SLA); grafik memakai rentang **90%** dengan label angka pada batas prediksi. **Grafik prediktif** menampilkan paling banyak **12 minggu** atau **12 bulan** riwayat terakhir di sumbu X (agar terbaca), ditambah periode proyeksi—**bukan** seluruh riwayat scope; perhitungan proyeksi di teks tetap memakai riwayat penuh dan **8** periode terakhir untuk regresi trend (bukan 12). Beda CI vs backtest: **[PREDICTIVE_ANALYTICS §4.4](PREDICTIVE_ANALYTICS.md#44-interval-kepercayaan-ci-vs-skor-backtest--jangan-dicampur)**. Detail algoritma: **[PREDICTIVE_ANALYTICS.md §4](PREDICTIVE_ANALYTICS.md#4-metode-v20-diimplementasi-fase-a-untuk-tiket-mingguan)**.

Spesifikasi lengkap: **[PREDICTIVE_ANALYTICS.md](PREDICTIVE_ANALYTICS.md)**.

| Perintah (salin ke chat) | Keluaran | Disclaimer + CI / backtest |
|--------------------------|----------|------------------------------|
| `Prediksi jumlah tiket W51-W52` | Teks: proyeksi per minggu + metode | Ya — peringatan + `[80%: …, 95%: …]`; baris **Skor backtest** (RMSE/MAE/MSE/MAPE); narasi **Arti skor backtest** |
| `Forecast tiket 2 minggu ke depan` | Teks: dua minggu setelah minggu terakhir berdata di scope tahun | Sama (CI 80%/95% + skor + narasi; bukan di grafik) |
| `Grafik prediksi tiket W51-W52` | Grafik: **≤12 minggu** riwayat terakhir solid + garis proyeksi putus-putus + rentang **90%** dengan **label angka** pada batas bawah/atas (`↓` / `↑`) tiap periode forecast | Ya — di ringkasan grafik; teks chat untuk pertanyaan sama memakai CI **80% / 95%** + skor backtest (lihat [PREDICTIVE_ANALYTICS §4.4](PREDICTIVE_ANALYTICS.md#44-interval-kepercayaan-ci-vs-skor-backtest--jangan-dicampur)) |
| `Prediksi jumlah tiket bulan Desember` | Teks: proyeksi **Dec** (sumbu bulan) + metode trend / seasonal | Ya — CI 80%/95% per bulan + skor backtest + **Arti skor backtest** (unit **bulan** di narasi) |
| `Grafik prediksi tiket Jul-Nov` | Grafik bulanan: **≤12 bulan** riwayat terakhir + bulan future dalam rentang putus-putus + rentang **90%** + label `↓`/`↑` | Ya — di ringkasan grafik; gunakan perintah teks terpisah untuk skor backtest |
| `Forecast MTTR compliance minggu depan` | Teks: proyeksi **% kepatuhan** (Meet SLA ÷ total, 1 desimal) + metode + CI 80%/95% | Ya — skor backtest dalam **poin %**; narasi **Arti skor backtest** |
| `Grafik prediksi mttr compliance w51 w52` | Grafik garis: **≤12 minggu** riwayat % solid + forecast putus-putus + rentang **90%** + garis acuan **95%** | Ya — bukan grafik deskriptif 0/0 untuk minggu tanpa tiket |
| `Prediksi rata-rata durasi MTTR minggu depan` | Teks: proyeksi **mean MTTR NSA (jam)** per minggu (`MTTR_Hours`, hanya baris &gt; 0) + CI 80%/95%; label teks **MTTR NSA**, bukan "MTTR" saja | Ya — skor backtest dalam **jam** + **Arti skor backtest**; opsional **Anomali terdeteksi** |
| `Prediksi rata-rata durasi MTTR SA minggu depan` | Sama untuk **MTTR SA** (`MTTR_SA_Hours`) | Sama |
| `Grafik prediksi rata-rata durasi mttr w51 w52` | Grafik garis jam **MTTR NSA**: ≤12 minggu riwayat + forecast putus-putus + rentang **90%** | Ya — ringkasan grafik; anomaly jika terpicu |

### Fase D — RCA (share, klasifikasi teks, tren frasa)

| Perintah (salin ke chat) | Keluaran | Disclaimer |
|--------------------------|----------|------------|
| `Prediksi proporsi root cause minggu depan` | Teks: per label **`N tiket (X%)`** (top-5 + **Lainnya**) per minggu; baris **`Total proyeksi: N tiket`** per horizon | Peringatan proyeksi (FR-P04) **plus** proporsi label historis — **bukan** klasifikasi otomatis penyebab bencana |
| `Forecast share sub cause W51-W52 tahun 2026` | Teks: **`N tiket (X%)`** per label **Sub_Cause1** multi-minggu + **Total proyeksi** per minggu | Sama |
| `Klasifikasi root cause dari chronology audit sample` | Teks: holdout audit + contoh pred vs aktual | **Bukan** RCA resmi di tracker; butuh ≥30 baris berlabel + `scikit-learn` terpasang |
| `Prediksi sub cause dari judul tiket kronologi` | Teks: saran label atau penolakan sopan jika data kurang | Sama |
| `Tren frasa kronologi minggu W49` | Teks: **kategori RCA** dan **sub-kategori** (aturan kata kunci pada kronologi + judul); **tanpa** daftar frasa TF-IDF | Indikatif (aturan kata kunci); bukan RCA resmi; keputusan dari kolom Root/Sub Cause & lapangan; bila metrik numerik periode terakhir anomali → validasi manual — pola teks ≠ penyebab operasional |
| `Cluster chronology minggu W49 tahun 2026` | Teks: kategori RCA + sub-kategori + **kelompok topik NMF** (frasa indikatif per kelompok) | Sama |
| `Kategori RCA minggu W49` | Sama intent dengan tren frasa — fokus ringkasan kategori + sub-kategori | Sama |

**Catatan scope klasifikasi teks:** untuk perintah **klasifikasi** / **audit sample** (TF-IDF), utamakan filter **tahun + minggu/bulan** pada rentang cukup panjang — **tanpa** filter vendor bawaan — agar tiap label punya minimal **5** contoh (lihat ambang di **[PREDICTIVE_ANALYTICS §9.7](PREDICTIVE_ANALYTICS.md#97-pilar-2--klasifikasi-teks-live)**). Filter **vendor tunggal** hanya bila Anda sengaja mengaudit satu kontraktor: perpanjang periode (mis. satu kuartal), terima bahwa label langka bisa dilewati dan akurasi holdout bisa lebih rendah. **Share forecast**, **grafik tren RCA**, dan **jumlah tiket** boleh memakai vendor / zona / circle / region seperti pertanyaan biasa — fitur itu tidak melatih model dari teks kronologi. Panduan lengkap: **[§9.7.1](PREDICTIVE_ANALYTICS.md#971-panduan-scope-operasional-klasifikasi-teks-vs-rca-lain)**.

```
Prediksi proporsi root cause minggu depan
Forecast share sub cause W51-W52 tahun 2026
Klasifikasi root cause dari chronology audit sample
Tren frasa kronologi minggu W49
Cluster chronology minggu W49 tahun 2026
```

Detail metode & ambang data: **[PREDICTIVE_ANALYTICS.md §9](PREDICTIVE_ANALYTICS.md#9-phase-d--nlp--rca-p4)** · SRS **FR-P09–P15**.

```
Prediksi jumlah tiket W51-W52
Forecast tiket 2 minggu ke depan
Grafik prediksi tiket W51-W52
Prediksi jumlah tiket bulan Desember
Grafik prediksi tiket Jul-Nov
Forecast MTTR compliance minggu depan
Grafik prediksi mttr compliance w51 w52
```

## Cara membuka (3 langkah)

1. **Pastikan file tracker** (mis. `Master_Tracker_Analysis.xlsx`) ada di folder aplikasi atau siap diunggah. Untuk angka **link availability** selaras dashboard BOD, letakkan juga **`IFT_MFD_Inventory.xlsx`** di folder yang sama (opsional; tanpa file ini chat memakai perkiraan dari segmen di tracker).
2. **Jalankan aplikasi** (biasanya perintah `streamlit run app.py` dari tim TI)—buka alamat di browser (contoh: `http://localhost:8501`).
3. **Unggah Excel** di bilah samping jika belum ada data, lalu **ketik pertanyaan** di kotak chat.

Kolom yang dikenali sistem akan terlihat di samping setelah file dimuat.

## Aturan tahun (penting)

File tracker bisa berisi **lebih dari satu tahun** (mis. 2025 dan 2026). Minggu yang sama (mis. **W49**) bisa ada di tahun berbeda.

| Situasi | Yang dilakukan sistem |
|---------|------------------------|
| Anda **tidak** menulis tahun | Hanya data **tahun berjalan** (sesuai tanggal server, mis. **2026**). Tahun lain **tidak** dicampur. |
| Anda menulis tahun, mis. `tahun 2025` atau angka `2025` | Hanya data tahun itu. |
| Anda mencari **nomor tiket** (`INC-…` / `TT…`) | Mencari di seluruh file (tanpa filter tahun otomatis). |

Di jawaban dan grafik, Anda akan melihat keterangan **`Tahun yyyy`** agar scope jelas.

**Kapan harus menulis tahun lama?**  
Saat Anda ingin laporan **2025** atau tahun sebelumnya, selalu sertakan: `tahun 2025`, `W49 tahun 2025`, dan sejenisnya.

## Minggu dan bulan (kolom Week / Month)

Data tracker punya kolom **`Week`** (mis. `W49`) dan **`Month`** (singkatan Inggris tiga huruf: `Jan` … `Dec`). Label minggu mengikuti kolom **`Week`** di file (kalender operasional **Kamis–Rabu** IFT; satu tahun biasanya sampai **W52**, mis. 2026 tidak punya W53). Hampir semua pertanyaan yang memakai **minggu** punya padanan **bulan**:

| Anda maksud | Tulis minggu (contoh) | Tulis bulan (contoh setara) |
|-------------|------------------------|-----------------------------|
| Satu periode | `W49`, `week 49`, `minggu 49` | `November`, `Nov`, `bulan 11` |
| Rentang | `W36 sampai W49`, `W36-W49`, `w36 w49` | `Jul - Nov`, `Juli sampai November`, `bulan 7-11` |
| Riwayat tahun lama | `W49 tahun 2025` | `MTTR compliance November tahun 2025` |

**Cara sistem membaca nama bulan:** `Jan`/`Januari`/`January`, `Jul`/`Juli`/`July`, `Nov`/`November`, `Agu`/`Agustus`, `Mei`, `Okt`/`Oktober`, `Des`/`Desember`, dan angka `bulan 7` … `bulan 12`.

| Fitur | Filter teks (minggu **atau** bulan) | Grafik — sumbu waktu |
|-------|-------------------------------------|----------------------|
| Jumlah tiket, Top N | Ya | — |
| Kepatuhan MTTR % (teks) | Ya | — |
| Rata-rata MTTR SA / NSA (teks) | Ya (satu minggu **atau** satu bulan) | — |
| Grafik **trend tiket** | Ya | Rentang **minggu** → batang per minggu; rentang **bulan** → batang per bulan (`Jul` … `Nov`) |
| Grafik **kepatuhan MTTR %** | Ya | Sama: per minggu atau per bulan |
| Grafik **link availability** | Ya | Rentang **minggu** → batang per minggu; rentang **bulan** → batang per bulan (`Jul` … `Nov`); ringkasan bisa menyebut **`data minggu W26 - W48`** |
| Grafik **MTTR SA / NSA / keduanya** | Ya | Sama: per minggu atau per bulan; rentang bulan → judul **`MTTR SA & NSA Jul - Nov`**, sumbu X bulan |

Grafik berbasis minggu **selalu** menyebut rentang minggu di judul/ringkasan (`W40 - W49` atau `W26 - W48`). Jika Anda memulai dari bulan, rentang bulan juga disebut.

## Contoh perintah resmi

**Daftar kanonik** untuk uji, pelatihan, dan demo. Setiap fitur chat baru harus ditambahkan di sini dulu; [QUICK_REFERENCE.md](QUICK_REFERENCE.md) menyalin blok yang sama; [USER_GUIDE_DEVELOPER.md](USER_GUIDE_DEVELOPER.md) dan SRS mengacu ke bagian ini (bukan duplikat terpisah).

Salin-tempel ke kotak chat (20 perintah):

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
```

**Setara bulan** (copy-paste untuk latihan rentang `Month`):

```
Berapa jumlah tiket November
Berapa jumlah tiket Jul - Nov untuk Famika Mandau dan Sentratel
Berapa MTTR compliance November
Berapa MTTR compliance Jul - Nov untuk Famika Mandau dan Sentratel
Grafik trend tiket Jul - Nov
Grafik MTTR compliance Jul - Nov
Grafik trend link availability Jul - Nov Java
Grafik MTTR SA & NSA Jul - Nov untuk vendor Famika Mandau dan Sentratel
```

### Catatan singkat per kategori

| Kategori | Perintah (urut di atas) | Catatan |
|----------|-------------------------|--------|
| **Jumlah & ranking** | 1–4 | Tanpa tahun → **tahun berjalan** saja. |
| **Kepatuhan MTTR %** | 5–6 | Minggu + vendor opsional; Meet SLA ÷ total × 100%. |
| **Grafik tiket & compliance** | 7–10 | Rentang minggu `W36 sampai W49` / `W36-W49`; angka dari data, bukan AI. |
| **Riwayat tahun lama** | 11–12 | Wajib sebut `tahun 2025` / `2025` agar tidak tercampur 2026. |
| **Grafik link availability** | 13–16 | Wajib **Java** atau **Non Java**; `vendor …` = filter multi-vendor seperti jumlah tiket. Denominator = inventory MFD jika `IFT_MFD_Inventory.xlsx` ada (caption **~N link inventory MFD**); Sentratel di chat dipetakan ke vendor MFD **SENTRATEL**. |
| **Grafik MTTR SA / NSA (jam)** | 17–19 | Rata-rata jam per minggu dari kolom `MTTR_SA` / `MTTR_NSA` **hanya tiket dengan nilai &gt; 0** (bukan filter `NSA_SA`); oranye SA, biru NSA; acuan **4:00** / **8:00**. |
| **Lookup tiket** | 20 | `INC-…` / `TT…` — cari **seluruh file**, tanpa filter tahun otomatis. |
| **Setara bulan** (blok di atas) | — | Filter `Month`; semua grafik trend rentang bulan memakai sumbu **bulan**; ringkasan bisa menyertakan rentang minggu data (`data minggu W…`). |

| Aturan umum | Arti |
|-------------|------|
| Tanpa `tahun …` / `20xx` | Scope **tahun berjalan** (mis. **2026** pada server). Jawaban menampilkan **`Tahun yyyy`**. |
| **Famika Mandau** | Dua vendor: **Famika** + **Mandau** (bukan satu nama). |
| Multi-vendor lain | `untuk …`, `vendor …`, **dan** / koma; contoh resmi memakai **Famika Mandau dan Sentratel** (= Famika, Mandau, Sentratel). |

Penjelasan lebih rinci per topik: bagian di bawah.

## Kode demo deck (pelatihan & screenshot)

Slide demo resmi ada di deck **`Chatbot_Demo_Perintah_Resmi.pptx`** (tim produk). Kode **A–J** di bawah memetakan bagian deck ke **tujuan** dan perintah — label di screenshot Anda harus cocok dengan kode ini.

| Bagian | Kode | Tujuan singkat | Perintah contoh (lihat § Contoh perintah resmi) |
|--------|------|----------------|--------------------------------------------------|
| **A** | A1–A3 | Pembuka: masalah manual, solusi chat, unggah Excel | (narasi, tanpa perintah wajib) |
| **B** | B1 | Total tiket tahun berjalan | `Berapa jumlah tiket?` |
| | B2 | Jumlah satu minggu | `Berapa jumlah tiket W49` |
| | B3 | Multi-vendor + minggu | `Berapa jumlah tiket di W49 untuk Famika Mandau dan Sentratel?` |
| | B4 | Ranking vendor | `Top 5 vendor terbanyak` |
| **C** | C1–C2 | Kepatuhan MTTR % minggu (+ vendor) | `Berapa MTTR compliance di W49?` … |
| | C3 | Riwayat tahun eksplisit | `MTTR compliance W49 tahun 2025` |
| | C4 | Kepatuhan **rentang bulan** (agregat penuh Jul–Nov, bukan hanya bulan pertama) | `Berapa MTTR compliance Jul - Nov` |
| **D** | D1 | **Teks** MTTR NSA global satu minggu | `berapa MTTR NSA di W43` → contoh **5:05** (330 tiket) |
| | D2 | **Teks** MTTR SA satu minggu (sedikit tiket > 0) | `berapa MTTR SA di W43` |
| | D3 | **Teks** MTTR NSA **satu bulan** (Nov) — acuan untuk batang Nov di grafik bulan | `Berapa MTTR NSA di November` |
| | D4 | Dua metrik dalam satu pertanyaan | `Berapa MTTR SA dan NSA di W43` |
| **E** | E1–E4 | Grafik trend tiket & compliance % per **minggu** | `Grafik trend tiket W36 sampai W49` … |
| **F** | F1–F2 | Grafik trend tiket & compliance per **bulan** | `Grafik trend tiket Jul - Nov` … |
| | F3 | **Teks** jumlah tiket rentang bulan + vendor | `Berapa jumlah tiket Jul - Nov untuk Famika Mandau dan Sentratel` |
| **G** | G1–G4 | Link availability Java / Non Java (+ vendor, sumbu bulan) | `Grafik trend link availability …` |
| **H** | H1 | Grafik durasi MTTR **SA** per minggu (vendor) | `Grafik MTTR SA W40 - W49 untuk vendor …` |
| | H2 | Grafik durasi MTTR **NSA** per minggu — batang **W43** vendor ≠ **D1** global | lihat [scope berbeda](#contoh-scope-berbeda--angka-berbeda-bukan-bug) |
| | H3 | MTTR SA & NSA **berdampingan** per minggu (bukan ditumpuk) | `Grafik MTTR SA & NSA W40 - W49 untuk vendor …` |
| **I** | I1 | MTTR SA & NSA per **bulan** (Jul…Nov); batang Nov = jawaban **D3** untuk bulan sama | `Grafik MTTR SA & NSA Jul - Nov untuk vendor …` |
| **J** | J1–J2 | Lookup nomor tiket (tanpa filter tahun) | `INC-20261203-00004272` |

## MTTR durasi — aturan angka (teks & grafik)

### Dua metrik terpisah

| Metrik | Kolom Excel | Acuan dashboard | Siapa masuk rata-rata |
|--------|-------------|-----------------|------------------------|
| **MTTR SA** | `MTTR_SA` | **4:00** | Hanya tiket dengan nilai **MTTR_SA &gt; 0** |
| **MTTR NSA** | `MTTR_NSA` | **8:00** | Hanya tiket dengan nilai **MTTR_NSA &gt; 0** |

Filter `NSA_SA=SA` / `NSA_SA=NSA` **tidak** dipakai otomatis hanya karena Anda menulis “MTTR SA” atau “MTTR NSA”.

### Format tampilan

- **≥ 1 jam:** `jam:menit` (`5:05`, `4:00`).
- **&lt; 1 jam:** **menit saja** dalam teks (mis. `45 menit`); grafik memakai label `h:mm` yang setara.
- **`dari N tiket`:** **N** = jumlah baris yang ikut pembagian rata-rata (nilai &gt; 0), bukan total tiket minggu/bulan jika banyak yang 0 atau kosong.

### Teks kanonik = label batang (minggu/bulan yang sama)

Dengan **filter identik** (minggu atau bulan, tahun, vendor, zona, …), jawaban **teks** dan **label batang** pada grafik untuk periode itu memakai perhitungan yang sama (`mean_mttr_duration_hours` + format tampilan). Contoh: `Berapa MTTR NSA di W43?` dan batang **W43** pada `Grafik MTTR NSA W40 - W49` **tanpa** filter vendor → angka sama (mis. **5:05**).

### Grafik multi-minggu / multi-bulan — ringkasan ≠ satu minggu teks

Di **footer / ringkasan** grafik rentang (mis. W40–W49), angka **“Rata-rata aritmetik nilai per minggu/bulan pada grafik”** adalah **rata-rata sederhana dari nilai tiap batang** — **bukan** hasil satu pertanyaan teks untuk seluruh rentang sekaligus, dan **bukan** rata-rata semua tiket rentang dalam satu hitungan.  
Contoh: ringkasan grafik NSA vendor bisa **5:05** (mean batang mingguan) sementara teks **W43** vendor adalah **5:10** — keduanya benar; yang beda adalah **definisi** (mean batang vs satu minggu).

### Rentang bulan Jul–Nov (teks)

Pertanyaan teks seperti `Berapa MTTR NSA di Jul - Nov` atau `Berapa MTTR compliance Jul - Nov` mengagregasi **seluruh bulan Jul sampai Nov** dalam scope (satu jawaban untuk rentang), **bukan** hanya bulan pertama. Grafik dengan rentang bulan memakai sumbu **Month** (satu batang per bulan); label batang bulan **Nov** = jawaban teks `… di November` dengan filter yang sama.

### Grafik MTTR durasi — batang berdampingan (SA & NSA)

Pada `Grafik MTTR SA & NSA …`, batang **oranye (SA)** dan **biru (NSA)** berdiri **berdampingan** per minggu/bulan — **bukan ditumpuk**. Setiap batang dimulai dari nol sehingga garis acuan **4:00** / **8:00** tidak terlihat “terlampaui” oleh penjumlahan visual.

### Contoh scope berbeda → angka berbeda (bukan bug)

| Kode deck | Pertanyaan / lihat | Contoh angka (data demo 2026) | Mengapa beda |
|-----------|-------------------|-------------------------------|--------------|
| **D1** | `berapa MTTR NSA di W43` (global, tanpa vendor) | **5:05** (330 tiket) | Semua vendor, W43 |
| **H2** | `Grafik MTTR NSA W40 - W49` + vendor Famika, Mandau, Sentratel → batang **W43** | **5:10** (313 tiket) | Subset vendor; teks `… W43 untuk vendor Famika Mandau dan Sentratel` = **5:10** |
| **D3** vs **I1** | D3: `Berapa MTTR NSA di November` · I1: grafik `Jul - Nov` → batang **Nov** | Harus **sama** untuk Nov + filter vendor yang sama | Satu bulan = satu batang |

November / bulan lain: aturan sama — **label batang bulan X = jawaban teks untuk bulan X** dengan filter yang sama (beda dengan ringkasan aritmetik multi-bulan di footer grafik).

## Contoh pertanyaan

### Jumlah tiket & filter umum

| Anda ketik (contoh) | Apa yang dihitung |
|-------------------|-------------------|
| `Berapa jumlah tiket?` | Total tiket **tahun berjalan** |
| `Berapa jumlah tiket week 49?` / `W49` | Tiket minggu W49, **tahun berjalan** |
| `Berapa jumlah tiket November` / `Nov` / `bulan 11` | Tiket bulan **Nov**, **tahun berjalan** |
| `Berapa jumlah tiket Jul - Nov` | Tiket bulan **Jul** sampai **Nov** (inklusif), tahun berjalan |
| `Jumlah tiket zone Java` | Filter zona Java, tahun berjalan |
| `Top 5 vendor terbanyak` | 5 vendor dengan tiket terbanyak, tahun berjalan |
| `Berapa MTTR NSA di W43?` | Rata-rata **MTTR_NSA** hanya tiket W43 dengan nilai **&gt; 0** (tanpa filter `NSA_SA`); jawaban menyebut `dari N tiket` = pembagian rata-rata |
| `Berapa MTTR SA di W43?` | Rata-rata **MTTR_SA** hanya tiket dengan **MTTR_SA &gt; 0** (bisa jauh lebih sedikit dari total tiket minggu itu) |
| `Rata-rata MTTR NSA untuk Famika di W43` | MTTR NSA + filter vendor |
| `Berapa MTTR NSA di November?` | Rata-rata MTTR NSA seluruh tiket **bulan Nov** (nilai &gt; 0), tahun berjalan |
| `Berapa MTTR SA dan NSA di Jul - Nov` | Dua baris metrik untuk rentang bulan |

### Rata-rata durasi MTTR SA / NSA (jam)

Ringkasan aturan lengkap (teks kanonik, multi-periode, kode deck): [§ MTTR durasi — aturan angka](#mttr-durasi--aturan-angka-teks--grafik).

**MTTR SA** dan **MTTR NSA** adalah **dua metrik terpisah**. Sistem **tidak** menyaring `NSA_SA` hanya karena Anda menulis “MTTR NSA” atau “MTTR SA”.

| Metrik | Kolom Excel | Kolom internal | Acuan dashboard |
|--------|-------------|----------------|-----------------|
| **MTTR SA** | `MTTR_SA` | `MTTR_SA_Hours` | **4:00** |
| **MTTR NSA** | `MTTR_NSA` | `MTTR_Hours` | **8:00** |

Rata-rata dihitung dari tiket dalam scope (minggu, tahun, vendor, zona, …) yang punya **nilai durasi &gt; 0** pada kolom metrik tersebut—**bukan** semua tiket minggu itu, dan **bukan** filter `NSA_SA=SA` / `NSA_SA=NSA`. Angka **`dari N tiket`** di jawaban = **N** pembagian rata-rata (tiket dengan nilai &gt; 0).

| Anda ketik (contoh) | Jawaban yang diharapkan (bentuk) |
|-------------------|----------------------------------|
| `Berapa MTTR NSA di W43?` | Satu baris teks `jam:menit` + `dari N tiket` + `acuan 8:00`; lihat contoh riil di bawah |
| `Berapa MTTR SA di W43?` | Sama dengan acuan **4:00**; **N** bisa jauh lebih kecil dari total tiket minggu itu |
| `Berapa MTTR SA dan NSA di W43?` | Dua baris: MTTR SA dan MTTR NSA masing-masing |

Gunakan filter `NSA_SA` hanya jika Anda **sengaja** ingin membatasi **jumlah tiket** (mis. hitung tiket SA vs NSA), bukan untuk menghitung rata-rata durasi MTTR SA/NSA.

### Contoh perintah dan jawaban (MTTR SA/NSA)

Lima perintah berikut ada di [daftar resmi](#contoh-perintah-resmi) (baris 17–19 untuk grafik). Contoh jawaban di bawah dihitung engine dari file tracker contoh (`Master_Tracker_Analysis.xlsx`), scope **tahun berjalan 2026** — Anda **tidak** perlu menulis `tahun 2026` di chat.

**Aturan konsistensi:** jawaban **teks** (mis. `Berapa MTTR NSA di W43?`) adalah acuan. **Label batang** minggu/bulan yang sama pakai angka yang sama; ringkasan grafik multi-minggu menyatakan **rata-rata aritmetik nilai per minggu pada grafik**, bukan rata-rata satu kali seluruh tiket rentang.

#### 1. `berapa MTTR NSA di W43`

Rata-rata kolom **MTTR_NSA** untuk semua tiket **W43 tahun 2026** yang punya nilai **&gt; 0** (tanpa filter `NSA_SA`).

**Jawaban di chat (teks):**

```
Rata-rata MTTR NSA Week W43, Tahun 2026: 5:05 (dari 330 tiket; acuan 8:00).
```

#### 2. `berapa MTTR SA di W43`

Rata-rata kolom **MTTR_SA** hanya tiket dengan **MTTR_SA &gt; 0**. Di data contoh, hanya **satu** tiket yang memenuhi syarat itu di W43 meskipun minggu itu ada ratusan tiket secara total.

**Jawaban di chat (teks):**

```
Rata-rata MTTR SA Week W43, Tahun 2026: 3:46 (dari 1 tiket; acuan 4:00).
```

#### 3. `Grafik MTTR SA W40 - W49 untuk vendor Famika Mandau dan Sentratel`

**Vendor:** **Famika**, **Mandau**, dan **Sentratel** (frasa *Famika Mandau* = dua vendor pertama).

**Jenis grafik:** batang vertikal per minggu (**W40**–**W49**), warna **oranye** = MTTR SA; garis putus-putus acuan **Reference 4:00 (SA)**; label batang dan sumbu Y format **jam:menit** (`h:mm`), bukan desimal jam.

**Teks ringkasan (caption) di panel chat:**

```
**MTTR SA W40 - W49 trend** Tahun 2026, Vendor=Famika, Mandau, Sentratel. Vendor: Famika, Mandau, Sentratel. Rata-rata aritmetik nilai per minggu pada grafik (MTTR_SA): 1:20 (bukan rata-rata seluruh tiket rentang sekaligus; jumlah tiket dengan nilai > 0 per minggu dalam scope: 6; label batang tiap minggu = jawaban teks untuk minggu/bulan itu). (minggu W40 - W49)
```

Contoh nilai per minggu pada batang (Famika + Mandau + Sentratel, 2026): **W40** 2:19 (2 tiket), **W41** 2:29 (1), **W43** 3:46 (1), **W45** 1:48 (1), **W48** 2:57 (1); minggu tanpa tiket dengan MTTR_SA &gt; 0 tidak menampilkan batang bermakna.

#### 4. `Grafik MTTR NSA W40 - W49 untuk vendor Famika Mandau dan Sentratel`

**Jenis grafik:** batang vertikal per minggu, warna **biru** = MTTR NSA; garis acuan **Reference 8:00**; format **jam:menit**.

**Teks ringkasan (caption) di panel chat:**

```
**MTTR NSA W40 - W49 trend** Tahun 2026, Vendor=Famika, Mandau, Sentratel. Vendor: Famika, Mandau, Sentratel. Rata-rata aritmetik nilai per minggu pada grafik (MTTR_NSA): 5:05 (bukan rata-rata seluruh tiket rentang sekaligus; jumlah tiket dengan nilai > 0 per minggu dalam scope: 3119; label batang tiap minggu = jawaban teks untuk minggu/bulan itu). (minggu W40 - W49)
```

Contoh nilai per minggu pada batang (scope sama): **W40** 4:58 (286 tiket), **W41** 5:00 (302), **W42** 5:22 (315), **W43** 5:10 (313), **W49** 4:56 (304).

#### 5. `Grafik MTTR SA & NSA W40 - W49 untuk vendor Famika Mandau dan Sentratel`

**Jenis grafik:** batang **berdampingan** per minggu — **oranye** = rata-rata MTTR SA, **biru** = rata-rata MTTR NSA (dua batang per minggu, bukan ditumpuk); legenda dan label **jam:menit**; garis acuan **4:00** (SA) dan **8:00** (NSA) masing-masing untuk metriknya.

**Teks ringkasan (caption) di panel chat:**

```
**MTTR SA & NSA W40 - W49 trend** Tahun 2026, Vendor=Famika, Mandau, Sentratel. Vendor: Famika, Mandau, Sentratel. Rata-rata aritmetik nilai per minggu pada grafik (MTTR_SA): 1:20 (…); Rata-rata aritmetik nilai per minggu pada grafik (MTTR_NSA): 5:05 (…). (minggu W40 - W49)
```

Grafik ini **bukan** kepatuhan MTTR % — hanya rata-rata **durasi** dari kolom Excel, terpisah per metrik.

#### 6. `Grafik MTTR SA & NSA Jul - Nov untuk vendor Famika Mandau dan Sentratel`

Padanan **bulan** dari contoh minggu #5. Sumbu X = **bulan** (**Jul**, **Aug**, **Sep**, **Oct**, **Nov**) — **5 batang**, bukan satu batang per minggu. Ringkasan dapat menyebut rentang minggu data (`data minggu W26 - W48`).

**Jenis grafik:** batang **berdampingan** per **bulan** — oranye SA, biru NSA (dua batang per bulan; nilai = rata-rata tiket dengan kolom &gt; 0 dalam bulan itu).

**Teks ringkasan (caption) di panel chat (contoh data 2026):**

```
**MTTR SA & NSA Jul - Nov trend** Tahun 2026, Bulan Jul - Nov, Vendor=Famika, Mandau, Sentratel. Vendor: Famika, Mandau, Sentratel. Rata-rata aritmetik nilai per bulan pada grafik (MTTR_SA): 1:54; MTTR_NSA: 5:10 (label batang tiap bulan = jawaban teks untuk bulan itu). (per bulan Jul - Nov, data minggu W26 - W48)
```

Angka `W26 - W48` mengikuti **minggu yang ada di data** untuk bulan Jul–Nov (bukan sumbu grafik). Tulis `tahun 2025` jika scope bukan tahun berjalan.

### Kepatuhan MTTR (Meet SLA)

**Kepatuhan** = (tiket dengan status **Meet SLA**) ÷ (semua tiket dalam scope) × 100%.

| Anda ketik (contoh) | Scope |
|-------------------|--------|
| `Berapa MTTR compliance di W49?` | Minggu W49, **tahun berjalan** |
| `MTTR compliance W49 tahun 2025` | W49, **hanya 2025** |
| `Compliance W49 untuk Famika dan Sentratel` | W49, tahun berjalan, **kedua vendor** itu |
| `Berapa MTTR compliance November?` | Seluruh tiket **bulan Nov**, tahun berjalan |
| `MTTR compliance Jul - Nov tahun 2025` | Rentang bulan, **hanya 2025** |

**Grafik kepatuhan multi-minggu/bulan:** ringkasan di bawah grafik memuat **% agregat rentang** (Meet SLA ÷ total tiket, **sama angka** dengan jawaban teks `Berapa MTTR compliance …` untuk scope yang sama) beserta hitungan `n/m tiket`. Bila ada lebih dari satu titik garis, **rata-rata aritmetik % per minggu/bulan** pada grafik ditampilkan **terpisah**—bukan dipasangkan dengan hitungan agregat (sama seperti keterangan footer grafik durasi MTTR SA/NSA).

### Beberapa vendor sekaligus

Empat **nama vendor resmi** di data: **Famika**, **Mandau**, **Lintasarta**, **Sentratel**.

| Anda ketik (contoh) | Arti |
|-------------------|------|
| `Berapa total TT di W49 untuk Famika dan Sentratel` | W49, tahun berjalan, jumlah **Famika + Sentratel** (plus rincian per vendor) |
| `… untuk Famika, Mandau, Lintasarta, dan Sentratel` | Keempat vendor, dipisah koma / **dan** |
| Frasa **Famika Mandau** (tanpa "dan") | Sering diartikan **Famika** dan **Mandau** |

Tulis vendor setelah kata **`untuk`** atau **`vendor`**, pisahkan dengan **dan**, **and**, atau koma.

### Grafik di chat

| Anda ketik (contoh) | Hasil |
|-------------------|--------|
| `Grafik trend tiket W36 sampai W49` | Grafik batang: jumlah tiket per minggu, **tahun berjalan** |
| `ticket trend w36-w49` | Sama (Inggris) |
| `Grafik MTTR compliance W36 sampai W49` | Grafik garis: % kepatuhan per minggu + garis acuan **95%** |
| `compliance trend w36 w49` | Sama |
| `Grafik trend tiket W36-W49 tahun 2025` | Grafik hanya data **2025** |
| `Grafik trend link availability W36 sampai W49 Java` | Grafik batang: % ketersediaan link per minggu (**JAYA** + **JAVA**), **label angka di atas batang** format `99,67%` (2 desimal + `%`), garis acuan **≥99,7%**, tahun berjalan |
| `Grafik trend link availability W36 sampai W49 Non Java` | Sama untuk **SMTR** + **KSMP**, label batang dengan sufiks **%**, garis acuan **≥99,5%** |
| `Grafik trend link availability W36-W49 Java tahun 2025` | Link availability hanya **2025** |
| `Grafik trend link availability W36 - W49 Java vendor Famika Mandau Sentratel` | Availability per minggu, filter **beberapa vendor** (sama seperti jumlah tiket) |
| `Grafik trend link availability W36 - W49 Non Java vendor Famika Mandau Sentratel` | Non Java (**SMTR** + **KSMP**) dengan filter vendor |
| `Grafik MTTR SA W40 - W49 untuk vendor Famika Mandau dan Sentratel` | Batang oranye + acuan **4:00**; caption & contoh angka: [§ Contoh perintah dan jawaban (MTTR SA/NSA)](#contoh-perintah-dan-jawaban-mttr-sa-nsa) |
| `Grafik MTTR NSA W40 - W49 untuk vendor …` | Batang biru + acuan **8:00**; lihat bagian yang sama |
| `Grafik MTTR SA & NSA W40 - W49 untuk vendor …` | Batang berdampingan oranye/biru; lihat bagian yang sama |
| `Grafik trend tiket Jul - Nov` | Batang per **bulan** (Jul … Nov), tahun berjalan |
| `Grafik MTTR compliance Jul - Nov` | Garis kepatuhan per **bulan** + acuan 95% |
| `Grafik trend link availability Jul - Nov Java` | Batang per **bulan** (Jul … Nov), label batang **%** (2 desimal); ringkasan bisa menyebut `data minggu W…` |
| `Grafik MTTR SA & NSA Jul - Nov untuk vendor …` | Batang per **bulan**; judul `MTTR SA & NSA Jul - Nov`; [contoh lengkap](#6-grafik-mttr-sa--nsa-jul---nov-untuk-vendor-famika-mandau-dan-sentratel) |
| `Grafik trend RCA Oct-Dec 2025 Jan-Feb 2026 untuk Famika dan Mandau` | Batang bertumpuk **jumlah tiket** per label Root Cause per bulan (label `Oct '25` …), angka per segmen + **total di atas batang**; filter multi-vendor; bukan prediksi |
| `Grafik trend root cause W36-W49` | Komposisi RCA per **minggu** — stacked **count**, bukan % (tahun berjalan kecuali Anda sebut `tahun 20xx`) |

**Rentang minggu:** `W36-W49`, `W36 sampai W49`, atau sebut dua minggu (mis. `w36 w49`).

**Rentang bulan:** `Jul - Nov`, `Juli sampai November`, `bulan 7-11`, atau dua nama bulan dalam satu kalimat. Semua grafik trend memakai sumbu **bulan**; ringkasan bisa mencantumkan rentang minggu data (`data minggu Wn - Wm`).

Rumus dan pemetaan Circle/Zone: [LINK_AVAILABILITY.md](LINK_AVAILABILITY.md).

### Link availability — acuan, label, dan denominator

| Wilayah | Circle di data | Garis acuan di grafik | Label batang |
|------|----------------|----------------------|--------------|
| **Java** | **JAYA** + **JAVA** | **≥ 99,7%** | Angka **2 desimal + %** (mis. `99,67%`) |
| **Non Java** | **SMTR** + **KSMP** | **≥ 99,5%** | Sama |

**Denominator (jam link):**

- Jika **`IFT_MFD_Inventory.xlsx`** ada di folder aplikasi: jumlah link dari inventory MFD per band Java/Non-Java + filter (vendor chat → `Vendor_MS` di MFD; **Sentratel** dipetakan ke **SENTRATEL** di MFD). Ringkasan grafik dapat menyebut **~N link inventory MFD**.
- Tanpa file MFD: chat memakai **proxy** — jumlah `IFT_Segment_ID` unik pada baris tracker dalam scope. Angka % bisa sedikit lebih tinggi (mis. ~**99,85%** dengan MFD vs ~**99,6%** proxy pada data contoh yang sama) karena definisi denominator berbeda — **bukan bug**, selaras penjelasan di [LINK_AVAILABILITY.md §2.1](LINK_AVAILABILITY.md#21-chatbot-pre_deploychatbot-srclink_availpy).

### Zona dan region (singkat)

- **Zone Java** / **Region Jawa** dalam pertanyaan → filter **zona Java** (bukan campur seluruh Indonesia tanpa filter).
- Anda bisa menyebut **region**, **zone**, atau **circle** sesuai label di file Anda.

### Lookup nomor tiket

| Anda ketik | Hasil |
|----------|--------|
| `INC-20250101-1` | Ringkasan tiket per baris (maks. 3 baris jika duplikat) |
| `TT2025-1234` | Sama, dicari di kolom nomor tiket vendor |

Contoh keluaran (satu tiket):

```
Ditemukan 1 Ticket untuk INC-20261203-00004272:
📌 Title: [FAMIKA] LINK DOWN AT ...
🎫 CUST TT Number: INC-20261203-00004272
🔖 Vendor TT Number: TT2026-1658
🏢 Vendor: Famika
📅 Month / Year: Dec 2026
🗺️ Zone: Non Java
📍 Region: KRO
🎯 Circle: KSMP
🔍 Root Cause: ANIMAL ATTACK
🔎 Sub Cause: Bitten by Rats
🛠️ Action Taken: Splicing
✅ Rectification Status: Temporary
⏱️ MTTR: 4.87 Hours
```

Baris kosong di data tidak ditampilkan. Jika tidak ditemukan: `Tiket … tidak ada di data yang dimuat.`

## Tips singkat

- Sebut **minggu** jelas: `W49`, `week 49`, atau `minggu 49`; atau **bulan**: `November`, `Nov`, `Jul - Nov`, `bulan 7-11`.
- Untuk data **tahun lalu**, selalu tambahkan **tahun**.
- Untuk **grafik**, sertakan **rentang minggu** (`W36–W49`) **atau rentang bulan** (`Jul - Nov`). Grafik mingguan menampilkan rentang `W… - W…` di ringkasan.
- Gunakan **nama vendor resmi** atau ejaan yang dekat; sistem mencocokkan ke label di file.
- Setelah **ganti file Excel**, riwayat chat direset—unggah ulang lalu tanya lagi.

## Kesalahan umum

| Masalah | Solusi |
|---------|--------|
| "Belum ada data" | Unggah file `.xlsx` di samping atau letakkan file default di folder aplikasi |
| Angka terasa "gabungan tahun" | Pastikan Anda tidak lupa menulis `tahun 2025` jika yang dimaksud bukan tahun berjalan |
| Grafik tidak muncul | Pastikan ada kata **grafik** / **trend** dan rentang **minggu** (W36–W49) atau **bulan** (Jul–Nov) |
| Pertanyaan di luar pola | Ulangi dengan kata kunci: jumlah, vendor, W49, compliance, MTTR, nomor tiket; atau hubungi TI untuk OpenAI |
| SLA aneh | Pastikan kolom status SLA di Excel sudah standar (Meet / Exceed); loader menormalkan label umum |

## Butuh detail teknis?

Untuk instalasi, variabel lingkungan, dan penjelasan engine: [USER_GUIDE_DEVELOPER.md](USER_GUIDE_DEVELOPER.md) (lebih teknis).  
Lembar contoh cepat: [QUICK_REFERENCE.md](QUICK_REFERENCE.md).