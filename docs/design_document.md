# Design Document: HarvestIQ Release 1.0
**Tomato Sourcing and Price Analytics for Kolar Fresh Agro Aggregators Pvt. Ltd.**

## Standard Quantity Unit

**Standard unit: Kilograms (kg)**

All client transaction quantities are standardized
to kilograms in accordance with BRD R5 and
Section 11, Business Rule 1.

| Source Unit | Conversion to kg |
| :--- | :--- |
| Kg | Quantity × 1 |
| Crates | Quantity × 15 |
| Qtl (Quintal) | Quantity × 100 |

The raw dataset contains 6,173 transactions:

- Crates: 4,308 records
- Kg: 1,248 records
- Qtl: 617 records

All transaction quantity fields in the clean
dataset use kilograms:

- `qty_kg`: Total transaction quantity
- `good_qty_kg`: Accepted quantity
- `rejected_qty_kg`: Rejected quantity

Original quantities and units remain unchanged
in the raw CSV files.

Missing, non-numeric, non-finite, zero or negative
quantities and unsupported units must be
quarantined with a predefined reason code.

References: BRD R3, R4, R5 and Section 11,
Business Rule 1.



## Farmer Identifier Standardisation and Privacy

**Standard farmer identifier: Existing farmer code
in the format F followed by one or more digits.**

In accordance with BRD R9, R11 and Annexure A.4,
farmers are represented only by their codes in
clean analytical data and the warehouse farmer
dimension.

### Identifier Standardisation

- Preserve existing valid farmer codes.
- Remove leading and trailing whitespace.
- Convert farmer codes to uppercase.
- Validate codes against the pattern F[0-9]+.
- Record FARMER_CODE_NORMALIZED when a code
  requires formatting correction.
- Quarantine missing farmer codes using
  MISSING_FARMER_CODE.
- Quarantine invalid farmer codes using
  INVALID_FARMER_CODE.
- Do not generate or guess farmer identities.

Missing-code quarantine is the current implementation
policy, pending team and client confirmation.

### Personal Data Protection

- Original client CSV files remain unchanged
  in the ignored raw data directory.
- Farmer names, mobile numbers, villages,
  addresses and other identified personal
  columns are removed from analytical data.
- Raw reconciliation staging is temporary
  and is not persisted as a database table.
- Reconciliation outputs retain only explicitly
  selected fields.
- Free-text remarks are excluded from persisted
  reconciliation and clean transaction outputs.
- Validation checks reject forbidden personal
  columns and invalid purchase farmer codes.
- The warehouse dim_farmers table contains
  party_code only.
- Legitimate market and collection point
  information is retained for business analysis.

### Implementation Components

| Component | Responsibility |
| :--- | :--- |
| pipeline/farmer_privacy.py | Identifier standardisation and privacy validation |
| pipeline/quantity_standardisation.py | Quantity conversion to kilograms |
| pipeline/ingest.py | Apply standardisation during ingestion |
| pipeline/validate.py | Enforce clean data privacy requirements |
| pipeline/reconcile_statuses.py | Privacy-safe reconciliation and correction tracking |
| pipeline/load_warehouse.py | Validate inputs before warehouse loading |
| sql/warehouse.sql | Code-only farmer dimension |

### Verification Results

| Metric | Result |
| :--- | ---: |
| Raw transaction records | 6173 |
| Raw purchase records | 5089 |
| Original unique farmer codes | 420 |
| Accepted purchase records | 4818 |
| Correct farmer assignments | 4818 |
| Unique accepted farmer codes | 420 |
| Missing farmer codes quarantined | 221 |
| Invented farmer codes | 0 |
| Invalid accepted farmer codes | 0 |

References: BRD R9, R11 and Annexure A.4.


| Field | Detail |
| :--- | :--- |
| **Document Ref** | LV/DEL/DD/2026-153 |
| **BRD Reference** | LV/DEL/BRD/2026-153 (v1.0, dated 14 Dec 2026) |
| **Version** | 1.0 (Submitted for Client Sign-off) |
| **Date** | 19 December 2026 |
| **Prepared By** | Data Science & Analytics Project Team |
| **Reviewed By** | Shalini Gowda (Head of Operations, Kolar Fresh Agro Aggregators Pvt. Ltd.) |

---

## 1. Purpose & Scope
This document specifies the technical architecture, data standardization rules, validation gates, warehouse schema, metric definitions, and dashboard design for **HarvestIQ Release 1.0**.
* **In Scope (BRD §5.1):** Automated ingestion and row-level reconciliation of all 12 monthly trade CSVs (`Dec 2025 – Nov 2026`, 6,173 raw rows), integration of public daily wholesale prices and arrivals for Tomato at Kolar and Chintamani APMCs, standardized unit/rate/rejection normalization, canonical DuckDB star-schema modeling, Streamlit dashboard (laptop & mobile), Data Quality Note, and Findings Report.
* **Out of Scope (BRD §5.2):** Plastic crate deposit registers, per-truck variable freight invoices (flat rates per Business Rule 5 apply), and predictive forecasting (deferred to Release 2.0).

---

## 2. System Architecture & Technology Stack
Aligned with LogicVeda Annexure A.1 and A.3, the entire pipeline rebuilds deterministically from raw files via **one command** (`uv run python -m pipeline.run`) without manual edits to raw inputs:

1. **Raw Layer (`data/raw/` — Excluded from Git via `.gitignore`):**
   * `data/raw/client/`: 12 immutable monthly CSVs (`KFA_trades_2025_12.csv` to `KFA_trades_2026_11.csv`).
   * `data/raw/agmarknet/`: Immutable Agmarknet exports stamped with download date (`2026-12-16`).
2. **Ingestion & Validation Layer (`pipeline/`):**
   * **Python 3.11+ & pandas:** Removes forbidden personal columns from ingestion data in memory, standardises transaction quantities to kilograms, validates farmer identifiers, and applies deterministic standardisation rules. Records row-level disposition using `LOADED`, `LOADED_WITH_CORRECTION`, and `QUARANTINED`.
   * **Pandera + Great Expectations (`pipeline/validate.py`):** Enforces column schemas, domain sets, positive quantities/rates, valid rejection bounds, and automated privacy checks on every run; fails fast if any check fails (R3).
   * **Clean Output (`data/clean/`):** Typed Parquet artifacts (`transactions_clean.parquet`, `quarantined_rows.parquet`, `reconciliation_log.parquet`, `agmarknet_clean.parquet`).
3. **Analytical Warehouse (`data/warehouse.duckdb` & `sql/warehouse.sql`):**
   * Documented SQL builds a normalized star schema over Parquet (R9).
4. **Canonical Metrics Layer (`metrics/definitions.py` & `metrics/calculate.py`):**
   * Single source of truth for all SQL KPI definitions (R10), shared by CLI verification and the dashboard.
5. **Presentation Layer (`dashboard/app.py`):**
   * Responsive Streamlit dashboard optimized for `< 3s` load time on laptops and mobile screens at the yard (§10).

---

## 3. Data Privacy & Reproducibility Controls
* **PII Redaction (R9, R11, Annexure A.4):** Farmer names, mobile numbers, villages, addresses, and other identified personal columns are removed from analytical data. Farmer identifiers are standardised and validated using existing codes. Automated privacy validation raises a `SECURITY VIOLATION` when forbidden personal columns or invalid purchase farmer identifiers are detected. Reconciliation uses temporary raw staging and persists only selected output fields. Farmers are represented by codes in clean data, warehouse tables, reports, and dashboards.
* **Determinism (Acceptance §12.5):** Running `uv run python -m pipeline.run` twice on a clean machine produces identical DuckDB tables and reconciliation counts.

---

## 4. Data Cleaning Rules & Verified 12-Month Reconciliation (BRD §8 & §11)
Profiling and test-loading all 6,173 rows across the 12 monthly files verified the exact standardization rules below:

| Column | Raw Observed Values | Standardization Rule |
| :--- | :--- | :--- |
| **`TXN_NO` / Rows** | 6,173 raw rows (`49` exact duplicates, `13` conflicting duplicate `TXN_NO`s) | Exact duplicates, test rows (`TEST` in `TXN_NO`/`REMARKS`), and conflicting duplicate `TXN_NO`s are quarantined into `quarantined_rows.parquet` with reason codes (R4). |
| **`TXN_DATE` & `PAY_DATE`** | Mixed date formats (`YYYY-MM-DD`, `DD-MM-YYYY`, `DD-Mon-YY`) | Parsed via explicit format cascade to ISO `DATE`. Unparseable dates quarantine the row. Null `PAY_DATE` (438 total; 83 on sales) retained as open/unpaid invoices (Rule 6). |
| **`TYPE`** | `PUR` (1,704), `Buy` (1,702), `Purchase` (1,683); `SALE` (393), `Sale` (359), `Dispatch` (332) | Normalized to `PURCHASE` and `SALE`. |
| **`VARIETY`** | `Nati`, `Desi`, `Local`, `NATI`; `1057`, `Arka Rakshak`, `HYBRID`, `Hy`, `Saaho`, `Hybrid` | `Nati`, `Desi`, `Local`, `NATI` -> **`LOCAL`**. `1057`, `Arka Rakshak`, `Saaho`, `Hy`, `Hybrid`, `HYBRID` -> **`HYBRID`** *(confirmed by client)*. |
| **`GRADE`** | `1st`, `First`, `A`, `Export`; `2nd`, `Second`, `B`, `Medium`; `3rd`, `C`, `Gola`, `Sauce` | Mapped to **`GRADE_1`** (`1st`, `First`, `A`, `Export`), **`GRADE_2`** (`2nd`, `Second`, `B`, `Medium`), and **`GRADE_3`** (`3rd`, `C`, `Gola`, `Sauce`). |
| **`QTY` & `UNIT`** | `Crates` (4,308), `Kg` (1,248), `Qtl` (617) | Converted to **`qty_kg`** (R5): `Kg` x 1; `Crates` x 15 (Rule 1); `Qtl` x 100. |
| **`RATE` & Agmarknet Prices** | Client `RATE` (`2.71` to `3,320.00`); Agmarknet wholesale quotes (`Rs./Quintal`) | **Client Purchase & Sale Rates (Rule 2):** `< 50` -> `rate / 1` (per kg); `50 to 1,000` -> `rate / 15` (per crate); `> 1,000` -> `rate / 100` (per quintal). No rate is treated as per kg unless `< 50`. **Agmarknet Prices (R8):** Always divided by `100` (`Rs./Quintal / 100`) to `Rs./kg`. |
| **`MARKET`** | `Srinivaspur point`, `Kolar yard`, `Mulbagal point`, `Kolar`, `KOLAR`, `Kolar APMC`, `Chintamani`, `Hosur`, `Azadpur`, `Direct-MT`, plus `1,275` `NaN`s (all purchases) | Canonicalized (`Kolar`, `KOLAR`, `Kolar APMC` -> `Kolar APMC`). Null `MARKET` rows on purchases tagged `UNSPECIFIED` collection point. |
| **`REJECT_PCT` & `REMARKS`** | `0`, `2`, `5`, `5%`, `8 pct`, `10`, plus `1,553` `NaN`s (`801` rows note `"rejected 2 crates"` in `REMARKS`) | Stripped `%`/`pct` to decimal `reject_pct`. Where `REJECT_PCT` is blank and `REMARKS` specifies `"rejected X crates"`, converted `(X * 15 kg) / qty_kg` to decimal percentage and logged `REJECT_PARSED_FROM_REMARKS_CRATES`. |

### Verified Monthly Reconciliation Table (BRD R2 & Acceptance §12.1)

| Source File | Raw Rows | Loaded Clean | Loaded w/ Standardization | Quarantined (Duplicates) |
| :--- | :---: | :---: | :---: | :---: |
| `KFA_trades_2025_12.csv` | 402 | 0 | 398 | 4 |
| `KFA_trades_2026_01.csv` | 393 | 0 | 387 | 6 |
| `KFA_trades_2026_02.csv` | 392 | 0 | 386 | 6 |
| `KFA_trades_2026_03.csv` | 377 | 0 | 371 | 6 |
| `KFA_trades_2026_04.csv` | 414 | 0 | 409 | 5 |
| `KFA_trades_2026_05.csv` | 530 | 0 | 526 | 4 |
| `KFA_trades_2026_06.csv` | 616 | 0 | 612 | 4 |
| `KFA_trades_2026_07.csv` | 674 | 0 | 665 | 9 |
| `KFA_trades_2026_08.csv` | 621 | 0 | 615 | 6 |
| `KFA_trades_2026_09.csv` | 671 | 0 | 666 | 5 |
| `KFA_trades_2026_10.csv` | 575 | 0 | 572 | 3 |
| `KFA_trades_2026_11.csv` | 508 | 0 | 504 | 4 |
| **Total (12 Months)** | **6,173** | **0** | **6,111** | **62** |

> **Week 2 verification update (25 December 2026):**
> The table above represents the previous ingestion
> baseline before the farmer identifier privacy changes.
> Updated verification results are provided below.

| Metric | Updated ingestion result |
| :--- | ---: |
| Raw records | 6173 |
| Loaded without correction | 0 |
| Loaded with correction | 5890 |
| Total accepted records | 5890 |
| Quarantined records | 283 |
| Missing farmer code quarantines | 221 |
| Exact duplicate quarantines | 49 |
| Conflicting transaction identifier quarantines | 13 |

All 6173 raw records are accounted for.

All accepted records currently receive a correction
status because the existing ingestion implementation
records GRADE_MAPPED for every accepted transaction.

The separate reconciliation pipeline produced
2313 accepted records and 3860 set-aside records.
Its acceptance rules differ from the ingestion
pipeline and require team-level reconciliation.

These two results must not be treated as equivalent
or combined into a single acceptance count.

---

## 5. Public Market Data Integration (BRD §7.2 & Note LV/DEL/NOTE/2026-151)
* **Source & Provenance (R7):** Official Agmarknet *Daily Price and Arrival Report* (`agmarknet.gov.in`) for Commodity **Tomato**, State **Karnataka**, Markets **Kolar APMC** (`agmarknet_kolar_tomato_2026-12-16.csv`) and **Chintamani APMC** (`agmarknet_chintamani_tomato_2026-12-16.xlsx`), downloaded **16 December 2026** for `01-12-2025` to `30-11-2026`.
* **Unit Conversion (R8):** All wholesale prices (`Rs./Quintal`) divided by `100` to `Rs./kg`.
* **Observed Coverage & Gaps (365-day calendar window):**
  * **Kolar APMC:** `359` reporting days (`2025-12-01` to `2026-11-30`), `6` non-reporting days.
  * **Chintamani APMC:** `215` reporting days (`2025-12-13` to `2026-11-30`), `150` non-reporting days.
  * Missing days are never interpolated silently; exact gap dates are documented in the Data Quality Note.

---

## 6. DuckDB Warehouse Schema (`sql/warehouse.sql` — R9)
* **`fact_transactions`**: `txn_no` (PK), `source_file`, `txn_date`, `txn_type`, `party_code`, `collection_point`, `destination_market`, `variety`, `grade`, `qty_kg`, `rate_per_kg`, `gross_amount`, `reject_pct`, `good_qty_kg`, `rejected_qty_kg`, `freight_rate_kg`, `freight_cost`, `pay_date`, `days_to_pay`, `truck_no`, `row_status`, `correction_reasons`.
* **`fact_market_prices`**: `price_date`, `market_name`, `variety` (composite PK), `min_price_kg`, `max_price_kg`, `modal_price_kg`, `arrivals_tonnes`, `source_file`.
* **`dim_farmers`**: `party_code` (PK). Contains existing farmer codes only, in accordance with BRD R9 and R11.
* **`dim_buyers`**: `party_code` (PK), `buyer_channel`, `default_market`.
* **`dim_collection_points`**: `collection_point` (PK).
* **`dim_markets`**: `market_name` (PK), `agmarknet_name`, `freight_rate_per_kg`.
* **`dim_calendar`**: `cal_date` (PK), `year`, `month`, `month_name`, `iso_week`, `day_of_week`, `is_kolar_glut_day` (`TRUE` for top 10% Kolar arrival days; `36` days identified).
* **`audit_reconciliation`**: `source_file`, `raw_rows`, `loaded_clean`, `loaded_with_correction`, `quarantined`.

---

## 7. Canonical Metric Definitions (`metrics/definitions.py` — R10 & R12–R18)
1. **Daily Purchase Price vs. Kolar Benchmark (R12 & Rule 3):** Weighted average purchase `rate_per_kg` by date and grade vs. Kolar APMC `max_price_kg` (`GRADE_1`), `modal_price_kg` (`GRADE_2`), and `min_price_kg` (`GRADE_3`).
2. **Modern Trade (`Direct-MT`) Benchmark (Client Answer #1):** Compare `Direct-MT` sale prices directly against **Kolar APMC maximum price** (`max_price_kg`).
3. **Mixed-Grade Truck Split (Client Answer #3):** Split multi-grade truck sales proportionally by the **grade shares of that day's purchases at the same collection point**.
4. **Average Sale Price by Buyer & Grade (R13):** `SUM(gross_amount) / SUM(qty_kg)` by `party_code` and `grade`.
5. **Payment Delay Days (R14 & Rule 6):** `days_to_pay` for paid transactions; count and aging of `pay_date IS NULL` invoices.
6. **Sourcing Volume & Rejection Rate % (R15 & R16):** `SUM(qty_kg)` and `SUM(rejected_qty_kg) / SUM(qty_kg) * 100` by collection point, month, and grade.
7. **Net Margin per Kg Sold (R17, Rules 4 & 5):** `Avg Sale Price/kg - ((Avg Purchase Cost/kg - (Reject % * Sauce Recovery/kg)) / (1 - Reject %)) - Freight/kg`.
8. **Glut Days Analysis (R18):** Purchase rates vs. Kolar modal price on the `36` days where Kolar arrivals >= 90th percentile.

---

## 8. Dashboard & Measurable Non-Functional Targets (BRD §7.6 & §10)
* **4-Tab Responsive Streamlit App (`dashboard/app.py`):** (1) Buying vs. Kolar APMC Benchmark (with grade selector & glut-day filter), (2) Buyer Margins & Payment Delays, (3) Sourcing Volume & Rejection %, and (4) 12-Month Raw File Reconciliation.
* **Measurable Targets:**
  * Page render **< 3.0 seconds** on laptop (`@st.cache_data` over pre-built DuckDB tables).
  * Responsive layout verified at **375x812 px** (CEO mobile view at yard) and **1440x900 px** (investor laptop).
  * Automated test suite (`pytest`) covering unit conversions, PII blocking, reconciliation invariants, and canonical metrics.

---

## 9. Client Clarifications & Decision Log (BRD §15 & Annexure A.5)
Written responses received from Shalini Gowda on **16 December 2026** are incorporated into the requirements and schema:

| # | Requirement / Open Point | Resolution / Adopted Assumption | Status | Reference |
| :--- | :--- | :--- | :--- | :--- |
| **1** | Modern Trade (`Direct-MT`) market benchmark | Compare `Direct-MT` sales directly against **Kolar APMC maximum price** (`max_price_kg`). | **Confirmed** | Decision Log `D-01` |
| **2** | Cultivar mapping (`Saaho`, `Arka Rakshak`, `1057`) | Confirmed all three cultivars map to **`HYBRID`**; `Nati`, `Desi`, `Local` map to **`LOCAL`**. | **Confirmed** | Decision Log `D-02` |
| **3** | Mixed-grade truck sales split | Split multi-grade truck sales proportionally by the **grade shares of that day's purchases at the same collection point**. | **Confirmed** | Decision Log `D-03` |
| **4** | Remaining open items (rejection formatting, recovery credit, non-reporting days, unspecified yards) | Documented as explicit engineering assumptions in `docs/decision_log.md` (`D-04` through `D-09`) pending final UAT review. | **Logged** | `docs/decision_log.md` |

---

## 10. Risks & Mitigations

| Risk ID | Risk Description | Impact | Mitigation |
| :--- | :--- | :---: | :--- |
| **RK-01** | **Non-reporting days in Agmarknet data** (`6` days missing in Kolar APMC; `150` days missing in Chintamani APMC, including `1–12 Dec 2025`). | Medium | Never interpolate silently (BRD R7). Log exact missing dates in Data Quality Note and leave benchmark joins null on non-reporting days. |
| **RK-02** | **Ambiguous rejection entries** (`1,553` blank `REJECT_PCT` rows; `801` crate-based notes in `REMARKS`). | High | Parse `"rejected X crates"` at `15 kg/crate` (`D-05`), treat `0–10` numbers as percentages (`D-04`), and verify with Yard Supervisor during UAT. |
| **RK-03** | **Unspecified collection points (`1,275` purchase rows) & missing buyer codes (`38` sale rows)** in manual spreadsheets. | Medium | Retain all rows tagged `UNSPECIFIED` rather than dropping or guessing, and surface data-hygiene counts to Operations/Finance. |
| **RK-04** | **Mixed-grade truck sales allocation** when multiple grades ship on one truck. | Medium | Allocate proportionally using same-day purchase grade shares at the collection point (`D-03`) and reconcile weekly totals by hand with Finance (Acceptance §12.3). |
| **RK-05** | **Accidental PII exposure** in logs, Git, analytical outputs, or Streamlit. | High | Remove forbidden personal columns, validate farmer codes, use temporary raw reconciliation staging, exclude raw and generated data through `.gitignore`, enforce automated privacy checks, and perform contextual personal data leakage audits. |
| **RK-06** | **Dashboard latency on mobile devices at the yard** (`< 5s` target, BRD §10). | Low | Pre-aggregate in DuckDB over Parquet and cache queries with `@st.cache_data` (verified `< 3s` render). |

---

## 11. Delivery Schedule (BRD §13)
* **16 Dec:** BRD confirmed & initial client questions raised and answered.
* **19 Dec:** Design Document submitted for written sign-off.
* **22 Dec:** First working slice on test server (12 files reconciled + public prices joined).
* **26 Dec:** Full 12-month clean DuckDB tables, Data Quality Note, and Findings Report.
* **31 Dec:** All measures and Streamlit dashboard live on test address.
* **5–11 Jan:** UAT & Client Walkthrough (5 unannounced investor scenarios).
* **12 Jan:** Final Release 1.0 submission & demo video.

