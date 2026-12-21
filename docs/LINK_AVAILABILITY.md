# Link Availability — rumus Circle (month + IFT week)

Spec: [srs/02-data-layer.md](srs/02-data-layer.md) §7,
[srs/03-pages-main-dashboard.md](srs/03-pages-main-dashboard.md),
[srs/04-pages-bod-report.md](srs/04-pages-bod-report.md),
[srs/05-pages-netstats.md](srs/05-pages-netstats.md),
[srs/12-export-integrations.md](srs/12-export-integrations.md) §1.5.1.
Kalender minggu: [srs/13-filters-command-bar.md](srs/13-filters-command-bar.md) · `core/ift_calendar.py`.

## 1. Chart per Circle (kanonik)

Dipakai panel **Link Availability — JAYA / SMTR / JAVA / KSMP** (Dashboard,
NetStats, BOD) dan slide Board Deck per Circle.

```
Availability % = (1 − downtime / link-hours) × 100
link-hours     = jumlah link Circle di MFD × jam kalender periode
```

Hasil di-clamp 0–100, 2 desimal. Numerator = `Downtime_Hours` (anomali negatif
di-NaN-kan), dikelompokkan `Ticket_Circle`. Kolom itu tetap `category` di
`fact`. Label kosong dinormalisasi di salinan (`_circle_norm()` → `UNMAPPED`)
dan tidak menambah kategori baru. `groupby` kategori memakai `observed=True`.
Denominator inventory = MFD per Circle (termasuk link yang tidak pernah cut).

**Bukan** rumus kartu KPI Java/Non-Java (`build_link_avail_groups`: jumlah
segmen vendor × 24 jam / 168 jam tetap / hari kalender bulan, tanpa cap
in-progress).

### 1.1 Month

`build_link_availability_trend()` → `*_link_availability_trend`

- Jam bulan = hari kalender bulan × 24.
- Bulan berjalan (sama dengan tanggal terakhir di `fact`): cap ke hari yang
  sudah lewat (termasuk hari itu).
- Circle tanpa tiket di bulan itu (sumbu-X tetap ada karena Circle lain
  punya tiket) SHALL memakai downtime **0** dan tetap hitung availability
  (~100% jika inventory MFD ada) — bukan bar kosong / `availability: null`.
- Contoh Juli selesai: **31 × 24 = 744 jam**; menit 44.640; detik 2.678.400.

### 1.2 IFT week (1 Sep 2026)

`build_link_availability_trend_weekly()` → `*_link_availability_trend_weekly`

- Jam minggu = hari kalender **minggu IFT** × 24 dari
  `ift_calendar.get_ift_week_bounds(week, year)` (blok 7 hari dari 1 Jan;
  operasional Kamis–Rabu di 2026; **bukan** ISO Senin–Minggu).
- Minggu terakhir tahun boleh **stub** (< 7 hari) — jangan pakai 168 jam tetap.
- Minggu berjalan: cap ke hari sampai `latest_date` di data (sama seperti month).
- Label sumbu: `W32`; lintas tahun: `W32-2026`.
- Contoh **W32 2026**: Kamis 6 Agu – Rabu 12 Agu (7 hari) = **168 jam** /
  10.080 menit / 604.800 detik jika minggu sudah selesai.

Grain UI Day/Week/Month di iframe:

| Grain | Circle charts |
|-------|----------------|
| Week | series weekly (rumus §1.2) |
| Month | series monthly (rumus §1.1) |
| Day | **tetap monthly** (tidak ada rumus harian Circle) |

Toggle ini **tidak** rebuild backend. Time Range + Segment Filters memotong
`fact` sebelum kedua series dihitung.

Drill klik bar: `*_link_avail_contributors_by_month` / `*_by_week`.
Ticket maps `*_contributor_details` SHALL reuse those rankings (no second
groupby) — [MAIN_DASHBOARD_PERF.md](MAIN_DASHBOARD_PERF.md).

## 1.3 Region (BOD)

`build_link_availability_trend_region()` → `all_link_availability_trend_region`
`build_link_availability_trend_region_weekly()` → `all_link_availability_trend_region_weekly`

Same hours and downtime rules as §1.1 / §1.2, grouped on fact `Region`.
Denominator = row count of `IFT_MFD_Inventory.Region` (`mfd_region_link_meta`),
sliced Zone → Circle → Region when Segment Filters are applied. Each Region
belongs to one Circle:

| Zone | Circle | Regions |
|------|--------|---------|
| Java | JAYA | JBRO, WJRO |
| Java | JAVA | CJRO, EJBN |
| Non-Java | SMTR | NSRO, SSRO |
| Non-Java | KSMP | KRO, SPRO |

Target = parent Circle (`CIRCLE_AVAILABILITY_THRESHOLDS`). Day grain stays
monthly. Panels sit under per-Circle on BOD Report in that order. Board Deck
PPTX/PDF uses two 2×2 slides (Java, then Non-Java) in that same order.
Below those panels, **Total Link Availability** is three horizontal bar charts
(Java / Non-Java, Circle, Region) for the filtered window only: elapsed hours
from the first to the last date in the filtered fact × the sliced MFD link count.
Java / Non-Java is the link-count-weighted rollup of JAYA+JAVA and SMTR+KSMP.
Clicking a chart toggles high→low then low→high. Payload key
`all_link_availability_totals`. Board Deck PPTX/PDF has one matching slide in
the default (unsorted) order, and fills Java / Non-Java from Circle bars when
`zones` is empty.
`mfd_region_link_meta` SHALL survive the fact column
slice in `load_from_master()`.

## 2. Java / Non-Java (BOD)

Chart Java (JAYA+JAVA) / Non-Java (SMTR+KSMP) di BOD **bukan** gabungan
inventory Circle. Grain Week memakai `all_weekly.link_avail_java` (rumus KPI
vendor); Month memakai `all_monthly`. Board Deck mengikuti grain export.

## 2.1 Chatbot (`pre_deploy/chatbot`, `src/link_avail.py`)

Weekly / monthly Link Availability charts in the RAIAGRID chatbot use the same
**`(1 − downtime / link-hours) × 100`** shape with **168 h/week** per link when
the week axis is used (IFT calendar cap not applied in v1).

| Denominator | When |
|-------------|------|
| Distinct `Unique_ID` in `IFT_MFD_Inventory.xlsx` after Circle band (Java = JAYA+JAVA, Non-Java = SMTR+KSMP) and chart filters (Vendor → `Vendor_MS`, Region, Year if column exists) | File present next to app |
| Distinct `IFT_Segment_ID` on tracker fact rows in scope | MFD file missing |

Vendor filter: multi-vendor `in` from NL (`vendor Famika Mandau Sentratel`);
`Sentratel` maps to MFD `SUBMARINE`. Segment totals (e.g. **55** Sentratel/`SUBMARINE` rows) come from the live `IFT_MFD_Inventory.xlsx` — not constants in this repo. Caption / summary state **inventory MFD**
or **inventory proxy** accordingly.

Bar **data labels** on the matplotlib chart use **two decimals and a `%` suffix**
(e.g. `99.67%`), for both week and month axes and Java / Non-Java bands
(`src/charts.py`, FR-E26).

Repro: `python scripts/repro_link_avail_w43_w50.py` (Java W43–W50, with/without
vendor) — expect ~99.85–99.9% average with MFD denominator on sample data.

**Without MFD file:** the segment proxy denominator is smaller than full MFD
inventory, so reported % can sit near **~99.6%** on the same window where MFD
gives **~99.85%**—different denominator, not a calculation bug. User-facing
explanation: [USER_GUIDE_NOC § Link availability](USER_GUIDE_NOC.md#link-availability--acuan-label-dan-denominator).

## 3. Cache / kosong “No segment/Circle data”

Series weekly adalah key JSON baru. Cache Streamlit (TTL 2 jam, kunci mtime +
filter) dan snapshot `etl/.prewarm/` **tidak** ikut berubah hanya karena pull
kode.

`DASHBOARD_PAYLOAD_SCHEMA` sekarang **17** di `views/data_cache.py` (ikut kunci
prewarm). Nilai historis **2** di bawah adalah saat weekly Link Availability
pertama kali di-invalidate. Schema **17** menambah seri Region.
`payload_schema` di `core/prewarm_cache.make_key()` SHALL memaksa miss.
Snapshot tanpa `all_link_availability_trend_weekly` atau
`all_link_availability_trend_region_weekly` SHALL ditolak.

Office / VPS setelah `git pull --ff-only`:

1. **Stop Streamlit**, lalu `python -m etl.prewarm_dashboard` sampai `[prewarm] Selesai` (~6.4 menit office).
2. Start Streamlit + hard refresh (`Ctrl+Shift+R`).
3. Jangan Apply Time Range sampai halaman default tampil.
4. Atau biarkan cold spinner sekali — Streamlit menulis `etl/.prewarm/` (D9). ETL berikutnya juga menulis schema 2.

Tidak perlu `pip install` baru. Tidak mengubah Task Scheduler / VPS Push.

## 4. Export modal contributors

Modal downtime contributors (Main Dashboard + NetStats) SHALL menampilkan
tombol **Excel** (filled sky blue) / **PPTX** / **PDF** (outline) di header, sama
dengan modal tiket. File berisi kolom tabel yang sedang tampil (cap
highest-impact yang sama dengan UI).

## 5. Tes

`tests/test_link_availability_week.py` — bounds W32 2026, cap in-progress,
stub W53, rumus 10 link × 168 jam, Circle tanpa tiket di bulan/minggu
bersama tetap availability ~100% (bukan bar kosong).

## 6. Changelog — bar kosong Circle tanpa tiket (2 Sep 2026)

**Bug:** JAYA/SMTR (atau Circle lain) tanpa tiket di September tampil bar
kosong, sementara JAVA/KSMP yang punya tiket tetap ada angka. Docstring
`build_link_availability_trend()` sudah mensyaratkan downtime 0; kode
memakai `None` → Chart.js `availability: null`.

**Fix:** `core/data.py` monthly + weekly: periode tanpa group = downtime 0.
Parse downtime gagal tetap `None`. Cache Streamlit / prewarm **tidak**
perlu bump `payload_schema` — rumus key sama; Apply Time Range atau
restart Streamlit cukup.

Office / Home / VPS: `git pull --ff-only github main`, restart Streamlit
dashboard (bukan hanya Watch), hard refresh iframe.
