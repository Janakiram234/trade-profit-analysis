
# Data Quality Note: Week 2 Verification

**Project:** HarvestIQ Release 1.0

**Client:** Kolar Fresh Agro Aggregators Pvt. Ltd.

**Prepared by:** Varshika Jothi (Data Team)

**Date:** 25 December 2026

**Scope:** Quantity Standardisation and Farmer Privacy

**Status:** Technical verification completed; open issues
pending team review.

---

## 1. Objective

Standardise client transaction quantities to a single
measurement unit and protect farmer personal information
throughout analytical data processing.

Relevant requirements:

- BRD R3: Data validation
- BRD R4: Row-level reconciliation
- BRD R5: Quantity standardisation
- BRD R9: Warehouse data model
- BRD R11: Farmer privacy
- BRD Annexure A.4: Personal data protection

## 2. Source Data Profile

| Metric | Count |
| :--- | ---: |
| Monthly client CSV files | 12 |
| Reporting period | Dec 2025 - Nov 2026 |
| Raw transaction records | 6173 |
| Raw purchase records | 5089 |
| Raw sale records | 1084 |
| Source columns | 18 |

Original client CSV files remain unchanged and are
excluded from Git.

## 3. Quantity Standardisation

### 3.1 Standard Unit

All clean client transaction quantities use
kilograms (kg).

| Source unit | Conversion factor | Raw records | Accepted records |
| :--- | ---: | ---: | ---: |
| Kg | 1 | 1248 | 1187 |
| Crates | 15 | 4308 | 4108 |
| Qtl | 100 | 617 | 595 |
| Total | | 6173 | 5890 |

Standardisation is implemented in
`pipeline/quantity_standardisation.py` and applied
during client ingestion.

### 3.2 Standard Quantity Fields

| Field | Unit | Description |
| :--- | :--- | :--- |
| qty_kg | kg | Total transaction quantity |
| good_qty_kg | kg | Accepted quantity |
| rejected_qty_kg | kg | Rejected quantity |

Missing, non-numeric, non-finite, zero or negative
quantities and unsupported units are quarantined.

### 3.3 Conversion Verification

| Verification | Result |
| :--- | ---: |
| Accepted records verified | 5890 |
| Correct quantity conversions | 5890 |
| Incorrect or unmatched conversions | 0 |
| Ambiguous source units | 0 |
| Conversion accuracy | 100% |
| Balanced quantity records | 5890 |
| Unbalanced quantity records | 0 |

Quantity balance rule:

`qty_kg = good_qty_kg + rejected_qty_kg`

All three standard quantity fields passed the
applicable numeric and quantity validation checks.

Original mixed-unit quantity columns are excluded
from the clean analytical transaction dataset.

### 3.4 Verified Quantity Totals

| Metric | Quantity (kg) |
| :--- | ---: |
| Total transaction quantity | 15017011.00 |
| Total good quantity | 14455997.08 |
| Total rejected quantity | 561013.92 |

These totals combine purchase and sale transactions.
They must not be interpreted as unique physical
produce volume because the same produce may appear
in both purchase and sale records.

## 4. Farmer Identifier Standardisation

Existing farmer codes are preserved and standardised
by trimming whitespace, converting to uppercase,
and validating against `F[0-9]+`.

No new farmer identities are invented.

### 4.1 Raw Identifier Profile

| Metric | Count |
| :--- | ---: |
| Raw purchase records | 5089 |
| Valid existing farmer codes | 4868 |
| Missing farmer codes | 221 |
| Invalid non-empty farmer codes | 0 |
| Unique original farmer codes | 420 |

### 4.2 Accepted Identifier Verification

| Metric | Result |
| :--- | ---: |
| Accepted purchase records | 4818 |
| Valid accepted farmer codes | 4818 |
| Correct farmer assignments | 4818 |
| Incorrect or unmatched assignments | 0 |
| Unique accepted farmer codes | 420 |
| Invented or unknown farmer codes | 0 |
| Missing accepted farmer codes | 0 |
| Invalid accepted farmer codes | 0 |
| Farmer assignment accuracy | 100% |

All 420 original unique farmer codes remain represented
in the accepted ingestion dataset.

### 4.3 Missing Identifier Handling

All 221 raw purchase records with missing farmer
codes were quarantined during ingestion.

Missing or invalid farmer identifiers are not
reconstructed or guessed.

This is a provisional implementation policy,
pending team and client confirmation.

Refer to Decision D-13.

## 5. Personal Data Protection

Privacy controls are implemented through:

- Removal of identified personal columns.
- Validation of purchase farmer identifiers.
- Explicit selection of persisted reconciliation fields.
- Temporary raw reconciliation staging.
- Exclusion of free-text remarks from persisted outputs.
- Code-only warehouse farmer dimension.
- Git exclusion of raw and generated client data.

### 5.1 Structured Output Privacy Audit

| Output | Name matches | Phone matches | Village matches |
| :--- | ---: | ---: | ---: |
| transactions_clean.parquet | 0 | 0 | 0 |
| quarantined_rows.parquet | 0 | 0 | 0 |
| reconciliation_log.parquet | 0 | 0 | 0 |
| loaded_trades | 0 | 0 | 27 |
| set_aside | 0 | 0 | 0 |
| correction_log | 0 | 0 | 0 |

No forbidden personal columns were detected.

The audit compared output values against 111 unique
normalised farmer names, 420 phone numbers, and
10 village reference values.

### 5.2 Market Location Contextual Review

All 27 potential village matches occurred in the
MARKET column of the reconciliation loaded_trades table.

| Verification | Count |
| :--- | ---: |
| Flagged market records | 27 |
| Preserved original MARKET values | 27 |
| Altered or unmatched market values | 0 |
| Market equal to corresponding raw village | 0 |

The values originated from the existing business
location field. No evidence of copying farmer village
information into MARKET was detected.

These business location values were retained.

### 5.3 Repository Privacy Audit

| Verification | Result |
| :--- | ---: |
| Repository files scanned | 47 |
| Files skipped | 0 |
| Flagged files manually reviewed | 16 |
| Flagged lines reviewed | 56 |
| Confirmed personal information leaks | 0 |
| Tracked raw client files | 0 |
| Tracked generated databases | 0 |

Potential text matches were manually reviewed and
classified as non-personal technical terminology,
synthetic data, or legitimate business information.

The existing tracked CSV files, examples/trades.csv
and load_log.csv, were also checked. No personal
information was detected within the audit scope.

No additional saved execution log files were discovered
within the searched locations. The existing tracked
load_log.csv was included in the repository audit.

### 5.4 Physical Output Privacy Check

Four generated physical output files were searched
for matching farmer name and phone byte sequences.

| Verification | Result |
| :--- | ---: |
| Physical files scanned | 4 |
| Potential name byte matches | 0 |
| Potential phone byte matches | 0 |

This supplementary check does not guarantee detection
of compressed, differently encoded, or short personal
values.

## 6. Row-Level Reconciliation

### 6.1 Client Ingestion Results

| Disposition | Count |
| :--- | ---: |
| Raw records | 6173 |
| Loaded without correction | 0 |
| Loaded with correction | 5890 |
| Quarantined | 283 |
| Total accounted for | 6173 |

Reconciliation balance:

`6173 = 5890 + 283`

### 6.2 Quarantine Reasons

| Reason | Count |
| :--- | ---: |
| MISSING_FARMER_CODE | 221 |
| EXACT_DUPLICATE | 49 |
| CONFLICTING_DUPLICATE_TXN_NO | 13 |
| Total | 283 |

The existing ingestion implementation records
GRADE_MAPPED for every accepted transaction.
Consequently, all accepted records currently receive
the LOADED_WITH_CORRECTION status.

### 6.3 Separate Reconciliation Pipeline

| Disposition | Count |
| :--- | ---: |
| Initial raw records | 6173 |
| Loaded without correction | 0 |
| Loaded with correction | 2313 |
| Set aside | 3860 |
| Total accounted for | 6173 |
| Correction log entries | 7255 |

Reconciliation balance:

`6173 = 2313 + 3860`

The separate reconciliation pipeline applies different
acceptance rules from client ingestion.

The difference in accepted records is 3577.

Amount discrepancy validation is a major contributor
to set-aside records, but the complete difference
has not yet been resolved.

The two pipeline results must not be combined or
treated as equivalent.

Refer to Decision D-16.

## 7. Automated Testing

| Test component | Passed tests |
| :--- | ---: |
| Quantity standardisation | 24 |
| Quantity integration | 1 |
| Farmer privacy | 41 |
| Pipeline regression | 4 |
| Reconciliation | 2 |
| Total | 72 |

The automated tests include:

- Quantity conversion and invalid-input handling.
- Farmer code normalisation and validation.
- Personal column removal.
- Privacy validation failures.
- Synthetic ingestion and warehouse integration.
- Reconciliation privacy and correction tracking.

All 72 tests passed during implementation verification.

## 8. Open Issues and Limitations

| Issue | Status | Required action |
| :--- | :--- | :--- |
| Missing farmer code handling | Open assumption | Confirm final treatment with team and client |
| Ingestion and reconciliation acceptance discrepancy | Open issue | Align row disposition rules before final release |
| Unavailable local Agmarknet files | Verification blocker | Perform full real-data warehouse verification when files are available |
| Legacy generated databases | Migration requirement | Rebuild using fresh database paths |
| Correction status classification | Existing implementation issue | Review unconditional GRADE_MAPPED recording |
| Historical Git commits and logs | Outside current audit scope | Review separately if required |

Privacy verification covers the inspected current
repository files and newly generated verification
outputs.

Historical execution logs, historical Git commits,
legacy databases, and every possible representation
of personal information have not been fully audited.

The real-data warehouse load was not verified because
the required Agmarknet files were unavailable locally.
Synthetic warehouse integration tests passed.

## 9. Requirement Verification Summary

| Requirement | Verification result |
| :--- | :--- |
| One standard transaction quantity unit | Verified |
| Quantity conversion documented | Completed |
| Accepted transaction quantity accuracy | 100% |
| Farmer identifiers represented by existing codes | Verified |
| Accepted farmer assignment accuracy | 100% |
| Code-only farmer dimension | Implemented and synthetically tested |
| Structured output privacy checks | Passed within tested scope |
| Repository privacy search | Completed with contextual review |
| Physical output privacy search | No matching byte sequences detected |
| Full real-data warehouse verification | Pending |

## 10. Conclusion

Quantity standardisation and farmer privacy controls
have been implemented and verified against the
available client transaction dataset.

All 5890 accepted ingestion records passed quantity
conversion verification, and all 4818 accepted
purchase records retained their correct farmer codes.

No confirmed personal information leakage was found
within the inspected output and repository scope.

Outstanding business assumptions and reconciliation
issues are documented for team review before the
final HarvestIQ release.

## 11. References

- KolarFresh BRD v1.0
- Client questions and answers
- docs/design.md
- docs/design_document.md
- docs/decision_log.md (D-11 to D-16)
- Automated pipeline tests
- Local Week 2 verification results
