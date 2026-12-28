# Design Document: HarvestIQ Release 1.0
**Tomato Sourcing and Price Analytics for Kolar Fresh Agro Aggregators Pvt. Ltd.**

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
   * **Python 3.11+ & pandas:** Drops PII (`PARTY_NAME`, `MOBILE`) immediately in memory, applies deterministic standardization rules, and logs row-level disposition (`LOADED`, `LOADED_WITH_CORRECTION`, `QUARANTINED`).
   * **Pandera + Great Expectations (`pipeline/validate.py`):** Enforces column schemas, domain sets, positive quantities/rates, valid rejection bounds, and zero-PII security checks on every run; fails fast if any check fails (R3).
   * **Clean Output (`data/clean/`):** Typed Parquet artifacts (`transactions_clean.parquet`, `quarantined_rows.parquet`, `reconciliation_log.parquet`, `agmarknet_clean.parquet`).
3. **Analytical Warehouse (`data/warehouse.duckdb` & `sql/warehouse.sql`):**
   * Documented SQL builds a normalized star schema over Parquet (R9).
4. **Canonical Metrics Layer (`metrics/definitions.py` & `metrics/calculate.py`):**
   * Single source of truth for all SQL KPI definitions (R10), shared by CLI verification and the dashboard.
5. **Presentation Layer (`dashboard/app.py`):**
   * Responsive Streamlit dashboard optimized for `< 3s` load time on laptops and mobile screens at the yard (§10).

---

## 3. Data Privacy & Reproducibility Controls
* **PII Redaction (R11, Annexure A.4):** `PARTY_NAME` and `MOBILE` are dropped immediately upon reading raw CSVs. Automated validation (`validate_transactions`) explicitly raises a `SECURITY VIOLATION` if either column ever enters clean tables. Only `PARTY_CODE` appears in Parquet, DuckDB, logs, reports, and the dashboard.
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
* **`dim_farmers`**: `party_code` (PK), `village` *(zero PII)*.
* **`dim_buyers`**: `party_code` (PK), `buyer_channel`, `default_market`.
* **`dim_collection_points`**: `collection_point` (PK).
* **`dim_markets`**: `market_name` (PK), `agmarknet_name`, `freight_rate_per_kg`.
* **`dim_calendar`**: `cal_date` (PK), `year`, `month`, `month_name`, `iso_week`, `day_of_week`, `is_kolar_glut_day` (`TRUE` for top 10% Kolar arrival days; `36` days identified).
* **`audit_reconciliation`**: `source_file`, `raw_rows`, `loaded_clean`, `loaded_with_correction`, `quarantined`.

---

## 7. BRD Measure Inputs, Definitions & Result Tables (R10, R12–R19)

The inputs below are checked against the clean Parquet schemas by
`pipeline.build_measure_results.validate_measure_inputs` before warehouse
loading. Transaction inputs are columns in `transactions_clean.parquet`;
market inputs are columns in `agmarknet_clean.parquet`. Each SQL file is the
single definition used both to materialize its DuckDB result table and to
serve the dashboard query. `measure_result_audit` records each table's output
row count and lists any empty columns. A build stops with a clear error if a
result table is empty or any output column has null/blank values.

| BRD ref. | Measure (one result per row) | Required clean transaction columns | Required clean market columns | Result table | SQL file |
| :--- | :--- | :--- | :--- | :--- | :--- |
| R12 | Average price paid per kg by transaction day and grade vs. Kolar APMC grade benchmark (Rule 3). | `txn_date`, `txn_type`, `grade`, `qty_kg`, `gross_amount` | `price_date`, `market_name`, `min_price_kg`, `modal_price_kg`, `max_price_kg` | `result_purchase_price_vs_market` | `sql/measures/r12_purchase_price_vs_market.sql` |
| R12, §4, R19 | Average price received per kg by day, grade, and destination vs. Kolar APMC; Direct-MT uses Kolar maximum (D-01). | `txn_date`, `txn_type`, `grade`, `destination_market`, `qty_kg`, `gross_amount` | `price_date`, `market_name`, `min_price_kg`, `modal_price_kg`, `max_price_kg` | `result_sale_price_vs_market` | `sql/measures/r12_sale_price_vs_market.sql` |
| R13 | Average sale price received per kg by buyer code and grade. | `txn_type`, `party_code`, `grade`, `qty_kg`, `gross_amount` | Not required | `result_sale_price_by_buyer_grade` | `sql/measures/r13_sale_price_by_buyer_grade.sql` |
| R14 | Average, median, minimum, and maximum elapsed days to payment by buyer (sale) and farmer code (purchase); only rows with a recorded payment date contribute to delay statistics. | `txn_type`, `party_code`, `days_to_pay` | Not required | `result_payment_delays` | `sql/measures/r14_payment_delays.sql` |
| R15 | Purchased volume in kg by collection point and calendar month. | `txn_type`, `txn_date`, `collection_point`, `qty_kg` | Not required | `result_sourcing_volume_by_month` | `sql/measures/r15_sourcing_volume.sql` |
| R16 | Rejected kg and rejection percent of purchased kg by collection point, month, and grade. | `txn_type`, `txn_date`, `collection_point`, `grade`, `qty_kg`, `rejected_qty_kg` | Not required | `result_rejection_by_collection_month_grade` | `sql/measures/r16_rejection_by_collection_month_grade.sql` |
| R17, R19 | Margin per kg sold by buyer, month, and grade; outputs both full-year and excluding-July reporting scopes (D-10). Purchase cost is net of rejected-quantity sauce recovery and destination freight. | `txn_type`, `txn_date`, `party_code`, `grade`, `qty_kg`, `gross_amount`, `good_qty_kg`, `rejected_qty_kg`, `destination_market`, `freight_cost` | Not required | `result_buyer_margin_by_month_grade` | `sql/measures/r17_margin_by_buyer_month_grade.sql` |
| R18 | Purchase price vs. Kolar grade benchmark on top-decile Kolar arrival days. | `txn_date`, `txn_type`, `grade`, `qty_kg`, `gross_amount` | `price_date`, `market_name`, `min_price_kg`, `modal_price_kg`, `max_price_kg`, `arrivals_tonnes` | `result_glut_day_analysis` | `sql/measures/r18_glut_day_analysis.sql` |

R12 and the BRD objective to compare both purchases and sales with the market
are reported in separate result tables. Benchmark comparisons use only dates
with an observed Kolar APMC record; absent public prices are not interpolated.
The R19 dashboard combines the R12 buying/selling comparisons, R14 payment
delays, and R17 buyer/month margins.

The R17 recovery price is the monthly realized Hosur sale price, or zero when
no Hosur recovery sale is recorded, consistent with the logged D-07 assumption.
R17 uses the grade recorded on each sale row; the confirmed mixed-grade truck
allocation still requires a collection-point association that is not present
on sale rows in the current clean schema, so no unsupported allocation is
fabricated.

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
| **RK-05** | **Accidental PII exposure** (`PARTY_NAME`, `MOBILE`) in logs, Git, or Streamlit. | High | Drop PII immediately on CSV read, exclude `data/raw/` via `.gitignore`, and enforce an automated `SECURITY VIOLATION` check in `pipeline/validate.py`. |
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

