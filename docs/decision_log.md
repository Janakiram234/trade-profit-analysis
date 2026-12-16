# HarvestIQ Decision Log (Annexure A.5)

| Date | Decision | Rationale | Owner |
| :--- | :--- | :--- | :--- |
| 2026-12-16 | Sent initial clarification list to Shalini Gowda | Resolve Open Points 1–4 before data loading. | Project Team |
| 2026-12-16 | Standardize quantities to `kg` and prices to `Rs/kg` per BRD Rules 1 & 2 | Enables consistent comparison across crates (15 kg), quintals (100 kg), and Agmarknet prices. | Jyothi Aiswarya |
| 2026-12-16 | Quarantine 49 exact duplicates and 10 test rows (`QTY=1` test entries) | Satisfies R2 and R4 with 100% row-count reconciliation to 6,173 raw rows. | Jyothi Aiswarya |
| 2026-12-16 | Drop `PARTY_NAME` and `MOBILE` at ingestion; hash missing `PARTY_CODE` rows | Satisfies R11 and Annexure A.4 zero-PII rule outside raw files. | Jyothi Aiswarya |
