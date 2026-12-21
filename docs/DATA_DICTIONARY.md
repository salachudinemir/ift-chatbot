# Data Dictionary
# IFT Master Tracker (Excel)

This document describes columns relevant to the chatbot. The full workbook may contain additional fields (e.g. `IFT_TT_Number`, `TT_Status`, `SLA_Target`); only **whitelisted** columns participate in aggregations and filters unless used in **row lookup** brief fields.

Source references: `src/schema.py`, `src/load.py`, and sample file `Master_Tracker_Analysis.xlsx` (local only, not in Git).

## 1. Whitelist summary (`schema.py`)

### Lookup

| Column | Description |
|--------|-------------|
| `CUST_TT_Number` | Customer trouble ticket ID (e.g. `INC-…`) |
| `Vendor_TT_Number` | Vendor ticket ID (e.g. `TT…`) |
| `IFT_Segment_ID` | IFT segment identifier |

### Filters

| Column | Description | Example values |
|--------|-------------|----------------|
| `Vendor` | Maintenance vendor / partner | **`Famika`**, **`Mandau`**, **`Lintasarta`**, **`Sentratel`** (normalized on load; colloquial “Famika Mandau” in chat means both Famika and Mandau when no `dan` separates them) |
| `Month` | Month label | `Jan` … `Dec` |
| `Year` | Calendar year (nullable **Int64** after load; not text-cleaned) | `2025`, `2026` |
| `Week` | Reporting week (string, zero-padded) | `W01` … `W52` — **not unique across years** (e.g. W49 in 2025 and W49 in 2026) |
| `Zone` | Java vs non-Java zone | `Java`, `Non Java` (normalized on load) |
| `Circle` | Telecom circle | e.g. `JAVA`, `JAYA`, `KSMP`, `SMTR` |
| `Region` | Region code | e.g. `JBRO`, `NSRO`, `EJBN` |
| `Serpo` | Service point | |
| `NSA_SA` | NSA vs SA classification | |
| `Category` | Incident category | |
| `Root_Cause` | Primary root cause | |
| `Sub_Cause1` | Sub-cause level 1 | |
| `Action_Taken` | Resolution action | |
| `SLA_Status` | SLA result | `Meet SLA`, `Exceed SLA` (normalized on load) |

### Measures

| Column | Source (Excel) | Unit | Notes |
|--------|----------------|------|-------|
| `MTTR_Hours` | `MTTR_NSA` | Hours | Derived in `clean_frame`; weekly MTTR NSA chart/text mean per Week over rows with **MTTR_Hours > 0** in scope |
| `MTTR_SA_Hours` | `MTTR_SA` | Hours | Parsed duration from `MTTR_SA`; weekly MTTR SA chart/text mean per Week over rows with **MTTR_SA_Hours > 0** in scope |
| `NOC_Response_Minutes` | `NOC_Response_Time` | Minutes | Hours × 60 from same duration logic |
| `Exclude_MTTR` | `Exclude_MTTR` | Flag/number | Numeric coercion |

### Brief (row detail only)

| Column | Description |
|--------|-------------|
| `CUST_TT_Title` | Ticket title |
| `Segment_Name_MFD` | Segment name |
| `Cut_OTDR` | OTDR cut info |
| `Action_Taken` | Action taken (duplicate name allowed in brief set) |
| `Root_Cause` | Root cause narrative |
| `Chronology` | Event chronology |
| `Rectification_Status` | Rectification / closure status (row lookup output) |

### Virtual

| Column | Description |
|--------|-------------|
| `Ticket_Count` | Output of `count` aggregation, not a source column |

## 2. Key Excel columns (tracker file)

Columns present in `Master_Tracker_Analysis.xlsx` (63 columns) include:

| Column | Role in chatbot |
|--------|-----------------|
| `IFT_TT_Number` | In workbook; not in aggregate whitelist (may appear in raw export) |
| `Date` | Parsed to datetime on load |
| `Cut_Address`, `Cut_Lat`, `Cut_Long` | Not whitelisted for query v1 |
| `Severity_Alarm`, `Link_Status`, `TT_Status` | Operational; not whitelisted v1 |
| `MTTR_NSA` | **Source** for `MTTR_Hours` |
| `MTTR_SA` | **Source** for `MTTR_SA_Hours` (MTTR SA weekly chart mean, not `NSA_SA` filter) |
| `Downtime` | Duration of link downtime per ticket; used **only** by Link Availability weekly charts (`src/link_avail.py`), not in `run_query` aggregates |
| `IFT_Segment_ID` | Segment/link ID on fact rows; used only as **fallback** link inventory (distinct count) when `IFT_MFD_Inventory.xlsx` is absent |
| `SLA_Target`, `SLA_Category` | Reference; compliance uses `SLA_Status` |
| `Coordinator_Name`, `Team_Name`, … | Context fields; not whitelisted v1 |

## 3. SLA_Status normalization

On load, common variants map to:

| Input (case-insensitive) | Stored value |
|--------------------------|--------------|
| meet sla, meet, met sla, within sla | `Meet SLA` |
| exceed sla, exceed, exceeded sla, not meet sla, not meet | `Exceed SLA` |
| Other | Original text preserved |

Sample distribution (local file): ~13.5k Meet SLA, ~1.6k Exceed SLA.

Implementation: `load.py` → `_normalize_sla_status` after text columns are cleaned; aliases are case-insensitive.

## 4. Year and Week (filtering)

| Topic | Rule |
|-------|------|
| **Year** | Parsed with `pd.to_numeric` → `Int64`. Excluded from `_clean_text` so `Year=2026` filters match the column. |
| **Week** | On load, values like `50`, `50.0`, `w49` are normalized to `W{nn}` (`load.py` → `_normalize_week`). NL filters use the same `W{nn}` form (`week 49`, `w49`, `W49`). |
| **Combined** | Compliance and counts should use **both** when the user asks for a week in a specific year, e.g. W49 + 2026 → 311 tickets (local sample), not 368 (W49 all years). |
| **Default year** | All local-engine answers (except ticket-ID lookup) use **current calendar year** (`date.today().year`) when the user omits a year; scope text shows `Tahun yyyy`. Explicit `20xx` / `tahun 20xx` / `year 20xx` overrides. |

## 4b. Zone normalization

On load, common variants map to:

| Input (case-insensitive) | Stored value |
|--------------------------|--------------|
| java, jawa | `Java` |
| non-java, non java, non jawa | `Non Java` |
| Other | Original text after `_clean_text` |

Implementation: `load.py` → `_normalize_zone` after text columns are cleaned.

## 4c. Vendor normalization

Canonical vendor labels (local sample workbook):

| Stored value |
|--------------|
| `Famika` |
| `Mandau` |
| `Lintasarta` |
| `Sentratel` |

On load, `Vendor` is matched case-insensitively to these four; a few spaced/typo aliases (e.g. `Lintas Arta` → `Lintasarta`) map to the canonical name. Other spellings are left unchanged for visibility in data QA.

Implementation: `load.py` → `CANONICAL_VENDORS`, `_normalize_vendor`.

## 5a. MTTR SA / NSA duration (text & charts)

| Metric | Source column | Internal mean column | Reference | Scope rule |
|--------|---------------|----------------------|-----------|------------|
| **MTTR SA** | `MTTR_SA` | `MTTR_SA_Hours` | **4:00** | Mean over tickets in scope (Week/Year/Vendor/…) **with `MTTR_SA_Hours` > 0**; reply/charts show that count |
| **MTTR NSA** | `MTTR_NSA` | `MTTR_Hours` | **8:00** | Same for **`MTTR_Hours` > 0**; **do not** add `NSA_SA=NSA` when the user says “MTTR NSA” |

Phrases like “berapa MTTR NSA di W43?” map to mean `MTTR_Hours`, not `MTTR_Hours` with `NSA_SA` inferred from the word “NSA”. **Single code path for text and chart bar values:** `mean_mttr_duration_hours` → `format_mttr_duration_text` (text) / `mttr_mean_chart_label` (bars); see [USER_GUIDE_NOC § MTTR durasi](USER_GUIDE_NOC.md#mttr-durasi--aturan-angka-teks--grafik).

User-facing labels: **MTTR SA** / **MTTR NSA**; avoid `NSA_SA=…` in duration answers unless the user explicitly filters ticket class. Multi-period chart captions use **arithmetic mean of per-period bars**, not one text query over the whole range.

## 5. MTTR compliance calculation

| Field | Rule |
|-------|------|
| Numerator | Rows in scope with `SLA_Status == "Meet SLA"` |
| Denominator | All rows in scope (unless future exclude rules use `Exclude_MTTR`) |
| Metric | `100 * numerator / denominator` |

Scope filters typically use `Week`, `Vendor`, `Month`, `Year`, `Region`, etc.

## 5b. Link availability (weekly charts)

| Field | Rule |
|-------|------|
| Formula | `Availability % = (1 − downtime_hours / link_hours) × 100`, clamp 0–100, 2 decimal places |
| `downtime_hours` | Sum of `Downtime` (timedelta → hours; negative values ignored) for tickets in the week and Circle rollup |
| `link_hours` | **Preferred:** distinct `Unique_ID` (or inventory key) in `IFT_MFD_Inventory.xlsx` for Circle band + filters × **168** h/week (month axis: calendar hours per month in v1). **Fallback** when MFD missing: distinct `IFT_Segment_ID` on tracker fact rows in scope (proxy denominator—% often slightly higher, e.g. ~99.6% proxy vs ~99.85% with MFD on sample Java W36–W49) |
| Java rollup | Circles `JAYA`, `JAVA` |
| Non Java rollup | Circles `SMTR`, `KSMP` |
| References | Java ≥ **99.7%**; Non Java ≥ **99.5%** (chart dashed lines) |
| Bar labels | Two decimals + **`%`** suffix on matplotlib bars (FR-E26) |

Full dashboard spec (IFT week calendar, MFD inventory): [LINK_AVAILABILITY.md](LINK_AVAILABILITY.md). Chat vendor mapping: **Sentratel** → MFD `SUBMARINE`.

## 6. Ticket ID formats and lookup display (engine)

| Pattern | Column preferred |
|---------|------------------|
| `INC-\d{8}-\d+` | `CUST_TT_Number` |
| `TT\d{4}-\d+` | `Vendor_TT_Number` |

**Lookup behavior (SRS FR-E22):** no implicit `Year` filter; `select` limited to lookup + brief columns; max 3 rows. Chat labels map to columns: Title (`CUST_TT_Title`), CUST/Vendor TT numbers, Vendor, Month/Year, Zone, Region, Circle, Root Cause, Sub Cause (`Sub_Cause1`), Action Taken, Rectification Status, MTTR hours. See [USER_GUIDE_NOC.md](USER_GUIDE_NOC.md) for an example block.

## 7. `IFT_MFD_Inventory.xlsx` (MFD link inventory)

Optional workbook in the **same folder as** `Master_Tracker_Analysis.xlsx` / `app.py`. Loaded by `load_mfd_inventory()` when present; used as the Link Availability **denominator** (aligned with dashboard MFD rolls).

| Column | Role |
|--------|------|
| `Unique_ID` | Primary link key for distinct inventory count (`nunique`) |
| `FOA_System_Key` | Alternate system key |
| `Link_ID` | Often empty in sample export; not used when `Unique_ID` is populated |
| `Zone` | `JAVA`, `NON-JAVA`, … (normalized on load) |
| `Circle` | `JAYA`, `JAVA`, `SMTR`, `KSMP`, … |
| `Region` | e.g. `JBRO`, `EJBN` — honors Region filters from chat |
| `Vendor_MS` | MFD vendor: `FAMIKA`, `MANDAU`, `LINTASARTA`, `SUBMARINE` |

**Vendor mapping (chat → MFD):** tracker `Vendor` filters map to `Vendor_MS`. `Sentratel` → `SUBMARINE`. Famika / Mandau / Lintasarta match case-insensitively.

**Denominator is not hardcoded in Git.** At runtime, `link_inventory_count()` counts `nunique(Unique_ID)` on rows in `IFT_MFD_Inventory.xlsx` after Circle band (Java = `JAYA`+`JAVA`) and chart filters. Replace the workbook beside the app when inventory changes; restart the app (or call `reset_mfd_inventory_cache()` in tests) so counts refresh.

Example inventory snapshots (Java `JAYA`+`JAVA`, distinct `Unique_ID`):

| Inventory version | `SUBMARINE` (Sentratel) | Famika+Mandau+Submarine (3-vendor LA filter) | All Java circles |
|-------------------|-------------------------|----------------------------------------------|------------------|
| Before Sentratel segments in MFD | 0 | ~3297 | ~3455 |
| After Sentratel segments added (55) | **55** | ~**3352** (+55) | ~**3510** (+55) |

With MFD loaded, multi-vendor link availability uses the combined denominator (e.g. **3352** × **168** h/week per chart week when three vendors are selected and inventory matches the table above).

## 8. Data quality notes

- Text fields: stripped; empty → null.
- `Year`: integer nullable.
- Rows all-null dropped after clean.
- Chat cannot query columns outside whitelist — extend `schema.py` and `query.py` checks deliberately if new metrics are required.