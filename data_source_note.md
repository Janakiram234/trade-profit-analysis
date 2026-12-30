# Data Source Note

## Source
- Portal: Directorate of Marketing & Inspection (DMI), Ministry of Agriculture & Farmers Welfare, Government of India - Agmarknet (https://agmarknet.gov.in)
- Raw File: data/raw/agmarknet/agmarknet_kolar_tomato_2026-12-16.csv
- Report Header: Daily Price Arrival Report-01-12-2025 to 30-11-2026 for Karnataka
- SHA-256 Checksum (before cleaning): 4D3795E0E395EB5FB5BBA5F64765CCB78F2FFF99B5559D753DE2DFAB709796E4
- SHA-256 Checksum (after cleaning): 4D3795E0E395EB5FB5BBA5F64765CCB78F2FFF99B5559D753DE2DFAB709796E4
- Edits Made to Public File: None. Line 1 title banner and unit/date formatting are handled in DuckDB SQL.

## Download Date
- Download Date (from filename): 2026-12-16
- Coverage Window: 2025-12-01 to 2026-11-30 (365 calendar days; 359 days present)

## Markets and Commodity
- State/UT: Karnataka
- District: Kolar
- Market: Kolar APMC
- Commodity Group: Vegetables
- Commodity: Tomato (Variety: Tomato; Grade: Local)
- Reported Units: Price in Rs./Quintal; Arrival Quantity in Metric Tonnes

## Missing Days
- Kolar APMC (6 missing days): 2026-10-13, 2026-11-01, 2026-11-02, 2026-11-17, 2026-11-18, 2026-11-19

---

## Week 3 Update - Public Market Data Acquisition

**Prepared by:** Varshika Jothi (Data Team)

**Download date:** 30 December 2026

### Source and Download Method

- Provider: Directorate of Marketing & Inspection (DMI), Government of India
- Portal: https://agmarknet.gov.in
- Report: https://agmarknet.gov.in/daily-price-and-arrival-report
- Report type: Price and Arrivals (Both)
- State: Karnataka
- Commodity group: Vegetables
- Commodity: Tomato
- Variety filter: All Varieties
- Grade filter: All Grades
- Reporting period: 01 December 2025 to 30 November 2026
- Export format: CSV

Market-specific filters:

| Market | District |
| :--- | :--- |
| Kolar APMC | Kolar |
| Chintamani APMC | Chikkaballapur |

### Raw Source Files

Location: `data/raw/agmarknet/`

| File | Size (bytes) | Data records |
| :--- | ---: | ---: |
| agmarknet_kolar_tomato_2026-12-30.csv | 48622 | 365 |
| agmarknet_chintamani_tomato_2026-12-30.csv | 51913 | 357 |
| Total | 100535 | 722 |

### SHA-256 Integrity Verification

Kolar APMC:

`4BBA9F083A57E4DB0F84CD55085DDAA7F19CD8D74EA080D71B1BCCCB34120969`

Chintamani APMC:

`516596A44DE3F6FB47D4337F2A5EA91320FF32C6441A91E786401CC43BAF35B9`

Both checksums matched before and after ingestion and testing.

No modifications were made to the original downloaded CSV files.

### Source Structure and Transformation

- One report title banner is skipped during ingestion.
- Source data contains 14 columns.
- Prices are reported in Rs./Quintal.
- Prices are converted to Rs./kg by dividing by 100.
- Arrival quantities remain in Metric Tonnes.
- Original source variety values are preserved.
- Arrival Date is used as price_date because the CSV export does not contain a separate Price Date column.
- Source filenames are retained for traceability.
- Clean output: `data/clean/agmarknet_clean.parquet`.

### Market-Day Coverage

| Market | Expected days | Available days | Missing days | Coverage |
| :--- | ---: | ---: | ---: | ---: |
| Kolar APMC | 365 | 365 | 0 | 100.00% |
| Chintamani APMC | 365 | 357 | 8 | 97.81% |
| Total | 730 | 722 | 8 | 98.90% |

### Missing Dates

Kolar APMC: No missing dates.

Chintamani APMC:

- 2026-04-06
- 2026-04-24
- 2026-05-12
- 2026-07-07
- 2026-08-18
- 2026-08-29
- 2026-10-16
- 2026-10-29

Missing dates are documented without interpolation,
forward filling or artificial price generation.

### Source Variety Distribution

| Market | Variety | Grade | Records |
| :--- | :--- | :--- | ---: |
| Kolar APMC | Tomato | Local | 363 |
| Kolar APMC | Hybrid | Local | 2 |
| Chintamani APMC | Tomato | Local | 357 |
| Total | | | 722 |

The two Hybrid observations occurred on 15 and
16 April 2026 in Kolar APMC.

### Historical Source Comparison

The earlier source note documented six missing Kolar
dates. Decision D-08 also recorded 150 missing
Chintamani dates.

The exports downloaded on 30 December 2026 contain
zero missing Kolar dates and eight missing Chintamani
dates for the reporting period.

These findings apply specifically to the new source
snapshot. The reason for the difference has not been
independently established.

Earlier source evidence is retained for traceability.

### Source Limitations

- Arrival Date is used as a proxy for Price Date.
- The source variety Tomato is not automatically
  classified as the client's LOCAL variety.
- Missing dates do not establish that no trading occurred.
- Coverage is restricted to the 12-month client
  transaction reporting period.
- Any requirement for additional December 2026 data
  remains subject to team confirmation.
- Raw public CSV files are currently excluded from Git.
  Final public data distribution arrangements remain
  subject to team agreement.
