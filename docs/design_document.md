# HarvestIQ Release 1.0 — System & Data Design Document
**Client:** Kolar Fresh Agro Aggregators Pvt. Ltd., Kolar  
**Delivery Partner:** LogicVeda Technologies  
**Document Ref:** LV/DEL/BRD/2026-153 (Design Response)  
**Date:** 18 December 2026  

---

## 1. Purpose & Measurable Targets (BRD Section 10)
This document defines the architecture, data cleaning rules, relational schema, validation checks, and dashboard design for **HarvestIQ Release 1.0** (December 2025 – November 2026).

| Expectation (BRD Sec. 10) | Measurable Engineering Target | Verification Method |
| :--- | :--- | :--- |
| Dashboard load speed on laptop | **< 5.0 seconds** cold load; **< 1.5 seconds** filter interaction | Pre-aggregated Parquet/DuckDB views + `@st.cache_data` |
| Mobile usability at Kolar yard | Responsive layout tested at **375px** (mobile) and **1280px** (laptop) | Single-column KPI cards & scrollable charts on narrow screens |
| Daily price granularity | **100% of trading days** plotted at daily grain alongside monthly rollups | `dim_calendar` left-joined to daily trades & Agmarknet prices |
| One-command reproducibility | Single CLI/Docker command rebuilds all tables & logs from raw inputs | `uv run python -m harvestiq.pipeline` / `docker run` |
| Deterministic output (Acceptance #5) | Two consecutive runs on a clean machine produce **byte-identical row counts & metrics** | Automated `pytest` idempotency check |

---

## 2. System Architecture & Tech Stack (Annexure A.1)
* **Language & Packaging:** Python 3.11+ managed via `uv` (`pyproject.toml` + `uv.lock`).
* **Processing & Validation:** `pandas` for ingestion/standardization; `pandera` for strict schema & rule enforcement (pipeline halts with a clear error message if a mandatory check fails — **R3**).
* **Storage & Analytical Engine:** `DuckDB` querying columnar `Parquet` files (`data/processed/`), built from documented SQL (`sql/schema.sql`, `sql/metrics.sql` — **R9, R10**).
* **Presentation:** `Streamlit` (`app/dashboard.py`).
* **CI/CD & Containerization:** `GitHub Actions` running `pytest` on every Pull Request; `Dockerfile` for clean-machine execution (**Annexure A.1, A.5**).

---

## 3. Raw Data Profiling Findings & Cleaning Rules (R1–R5, Section 8)
Profiling `KFA_tomato_trades_Dec25_Nov26.zip` (12 monthly CSVs, **6,173 total rows**) identified the exact anomalies below. Raw files are read directly from the zip archive and **never edited by hand** (**R1, Annexure A.3**).

### 3.1 Row Accounting & Quarantine Policy (R2, R4)
Every row in the 6,173-row raw dataset is accounted for in `data/logs/reconciliation.json`:
1. **Exact Duplicates (49 rows):** Set aside to `quarantine_rows.csv` with reason `EXACT_DUPLICATE`.
2. **Test / Dummy Rows (10 rows):** Rows with `TEST`/`DUMMY`/`SAMPLE` markers (`KF10070`, `KF10129`, `KF10750`, `KF11874`, `KF12683`, `KF13576`, `KF14133`, `KF14306`, `KF13854`, `KF15797`) set aside with reason `TEST_ROW`.
3. **Unplaceable Rates (Rule 2):** Any row with `RATE <= 0` or non-numeric `RATE` is listed and set aside (0 rows observed in profiling).
4. **Clean Loaded Rows:** **6,114 valid trade rows** reconciled per month.

### 3.2 Column Standardization Rules
* **Dates (`TXN_DATE`, `PAY_DATE`):** Parse ISO (`YYYY-MM-DD`) first, followed by day-first formats (`DD-MMM-YY`, `DD/MM/YY`, `DD-MM-YYYY`). Null `PAY_DATE` (438 rows) is retained as `NULL` to indicate unpaid invoices (**Rule 6**).
* **Transaction Type (`TYPE`):** `PUR`, `Buy`, `Purchase` -> `PURCHASE`; `SALE`, `Sale`, `Dispatch` -> `SALE`.
* **Variety (`VARIETY`):** `Nati`, `NATI`, `Desi`, `Local` -> `LOCAL`; `Hybrid`, `HYBRID`, `Hy`, `Saaho`, `Arka Rakshak`, `1057` -> `HYBRID` *(subject to MK confirmation on Open Point #3)*.
* **Grade (`GRADE`):**
  * `1st`, `First`, `Export`, `A` -> `GRADE_1` (benchmarked against Kolar **Max** price — **Rule 3**).
  * `2nd`, `Second`, `Medium`, `B` -> `GRADE_2` (benchmarked against Kolar **Modal** price — **Rule 3**).
  * `3rd`, `Third`, `Gola`, `Sauce`, `C` -> `GRADE_3` (benchmarked against Kolar **Min** price — **Rule 3**).
* **Quantity Standardization (`QTY`, `UNIT` -> `qty_kg`, Rule 1 & R5):** `Kg` * 1.0, `Crates` * 15.0, `Qtl` * 100.0.
* **Rate Standardization (`RATE` -> `rate_per_kg`, Rule 2 & Acceptance #2):** `< 50` -> `/kg`; `50..1000` -> `/crate / 15.0`; `> 1000` -> `/qtl / 100.0`.
* **Rejection Standardization (`REJECT_PCT` -> `rejection_pct`, R16 & Rule 4):** Strip `%`/`pct` text; treat blank/null on purchases as `0.0%` (logged in Data Quality Note), subject to MK confirmation on Open Point #1.
* **Buyer & Market Normalization:** Consolidate buyer/market aliases (`Kolar`, `KOLAR`, `Kolar APMC` -> `Kolar APMC`).

---

## 4. PII Protection Policy (R11, Annexure A.4)
* `PARTY_NAME` and `MOBILE` are **dropped during ingestion** and never written to Parquet, DuckDB, logs, or Git.
* Existing `PARTY_CODE` values (`F1002`... for farmers; `K01`, `C01`, `H01`, `M01`, `D01`, `S01` for buyers) are preserved; missing `PARTY_CODE` rows (261 rows) receive a deterministic salted SHA-256 hash prefix (`ANON_XXXXXXXX`).

---

## 5. Public Market Data Design (R6–R8, Annexure A.2)
* **Source:** Daily wholesale tomato prices (`min`, `max`, `modal` in Rs/quintal) and arrivals for **Kolar** and **Chintamani** APMCs (1 Dec 2025 – 30 Nov 2026) from Agmarknet / CEDA Agri Market Data.
* **Provenance Log:** Recorded in `data/logs/public_data_manifest.json` (source URL, download timestamp, SHA-256 checksum, market mapping, and missing holiday/strike dates — never silently forward-filled).
* **Unit Conversion (R8):** `price_per_kg = price_per_quintal / 100.0`.

---

## 6. Clean Relational Schema & Metrics (R9, R10, R12–R18)
* **DuckDB Tables (`sql/schema.sql`):** `dim_calendar`, `dim_markets`, `dim_collection_points`, `dim_farmers` (code only), `dim_buyers`, `fact_apmc_prices`, `fact_transactions`.
* **Single-Source Metrics (`sql/metrics.sql`):**
  * **R12:** Avg purchase price/kg by day & grade vs. Kolar benchmark (`max`/`modal`/`min`).
  * **R13:** Avg sale price/kg by buyer & grade.
  * **R14:** Payment delay days (`PAY_DATE - TXN_DATE`) & open aging for unpaid rows.
  * **R15–R16:** Volume & weighted rejection % by collection point, month, and grade.
  * **R17:** Margin per kg sold = `Sale Price/kg - ((Purchase Cost/kg - Rejection Rate * Sauce Factory Price/kg) / (1 - Rejection Rate)) - Freight/kg` (Delhi Rs 1.20, Hyderabad/Chennai Rs 0.70, Local Rs 0.15).
  * **R18:** Glut days (`arrivals_qtl >= 90th percentile` at Kolar APMC) and purchase price vs. Kolar modal price on those dates.

---

## 7. Dashboard & Reports (R19–R21)
* **Streamlit Dashboard (`app/dashboard.py`):** Executive KPI overview (mobile-first), Weekly Margin Sheet view matching `KolarFresh_report_formats.pdf`, Sourcing & Glut-Day analysis, and Buyer Payment Delays.
* **Deliverables:** Findings Report (<= 6 pages, **R20**) and Data Quality Note (**R21**).
