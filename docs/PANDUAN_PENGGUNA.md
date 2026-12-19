# Panduan Pengguna
# Asisten Chat RAIAGRID (Tiket Gangguan Fiber)

Panduan ini untuk **semua pengguna**: operator NOC, vendor, analyst, dan manajemen. Tidak perlu tahu pemrograman.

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

Data tracker punya kolom **`Week`** (mis. `W49`) dan **`Month`** (singkatan Inggris tiga huruf: `Jan` … `Dec`). Hampir semua pertanyaan yang memakai **minggu** punya padanan **bulan**:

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

**Daftar kanonik** untuk uji, pelatihan, dan demo. Setiap fitur chat baru harus ditambahkan di sini dulu; [QUICK_REFERENCE.md](QUICK_REFERENCE.md) menyalin blok yang sama; [USER_GUIDE.md](USER_GUIDE.md) dan SRS mengacu ke bagian ini (bukan duplikat terpisah).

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
| **Grafik link availability** | 13–16 | Wajib **Java** atau **Non Java**; `vendor …` = filter multi-vendor seperti jumlah tiket. Denominator = inventory MFD jika `IFT_MFD_Inventory.xlsx` ada (caption **~N link inventory MFD**); Sentratel di chat dipetakan ke vendor MFD Submarine. |
| **Grafik MTTR SA / NSA (jam)** | 17–19 | Rata-rata jam per minggu dari kolom `MTTR_SA` / `MTTR_NSA` **hanya tiket dengan nilai &gt; 0** (bukan filter `NSA_SA`); oranye SA, biru NSA; acuan **4:00** / **8:00**. |
| **Lookup tiket** | 20 | `INC-…` / `TT…` — cari **seluruh file**, tanpa filter tahun otomatis. |
| **Setara bulan** (blok di atas) | — | Filter `Month`; semua grafik trend rentang bulan memakai sumbu **bulan**; ringkasan bisa menyertakan rentang minggu data (`data minggu W…`). |

| Aturan umum | Arti |
|-------------|------|
| Tanpa `tahun …` / `20xx` | Scope **tahun berjalan** (mis. **2026** pada server). Jawaban menampilkan **`Tahun yyyy`**. |
| **Famika Mandau** | Dua vendor: **Famika** + **Mandau** (bukan satu nama). |
| Multi-vendor lain | `untuk …`, `vendor …`, **dan** / koma; contoh resmi memakai **Famika Mandau dan Sentratel** (= Famika, Mandau, Sentratel). |

Penjelasan lebih rinci per topik: bagian di bawah.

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

**Rentang minggu:** `W36-W49`, `W36 sampai W49`, atau sebut dua minggu (mis. `w36 w49`).

**Rentang bulan:** `Jul - Nov`, `Juli sampai November`, `bulan 7-11`, atau dua nama bulan dalam satu kalimat. Semua grafik trend memakai sumbu **bulan**; ringkasan bisa mencantumkan rentang minggu data (`data minggu Wn - Wm`).

Rumus dan pemetaan Circle/Zone: [LINK_AVAILABILITY.md](LINK_AVAILABILITY.md).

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

Untuk instalasi, variabel lingkungan, dan penjelasan engine: [USER_GUIDE.md](USER_GUIDE.md) (lebih teknis).  
Lembar contoh cepat: [QUICK_REFERENCE.md](QUICK_REFERENCE.md).