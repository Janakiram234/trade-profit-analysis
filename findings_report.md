# Trade Profit Analysis — Findings Report

**Period:** December 2025 – November 2026 (12 months)  
**Scope:** 6,111 cleaned transactions (5,039 PURCHASE; 1,072 SALE) after setting aside 62 duplicate rows.

## 1. Executive Summary

- **Recorded sales value vs. purchase value:** `SALE` gross amount is `161,466,436.00` against `PURCHASE` gross amount of `90,389,177.00` (a raw difference of `71,077,259.00`, or `68,141,816.75` after `2,935,442.25` in freight).
- **Do not treat that raw gap as true profit yet:** Recorded `SALE` quantity (`9,456,015 kg`) is `3,645,119 kg` higher than recorded `PURCHASE` quantity (`5,810,896 kg`). Confirm whether opening stock, unlogged purchases, or crate/quintal conversion multipliers explain the gap.
- **Weighted unit prices:** Weighted `SALE` rate is `17.08/kg` vs. weighted `PURCHASE` rate of `15.56/kg` (a `1.52/kg` gross spread before freight and rejects).
- **Peak season:** Volume and prices peak between **May and September 2026**, topped by **July 2026** (`1,650,615 kg`, average rate `21.70/kg`, gross amount `49,120,991.00`).

## 2. Transaction & Variety Mix

| Segment | Rows | Quantity (kg) | Gross Amount | Freight Cost | Avg / Weighted Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| PURCHASE | 5,039 | 5,810,896.0 | 90,389,177.00 | 0.00 | 15.56 (weighted) |
| SALE | 1,072 | 9,456,015.0 | 161,466,436.00 | 2,935,442.25 | 17.08 (weighted) |
| HYBRID | 3,075 | 7,848,315.0 | 119,273,863.00 | — | 16.40 (mean) |
| LOCAL | 3,036 | 7,418,596.0 | 132,581,750.00 | — | 16.72 (mean) |

`LOCAL` sells `5.5%` less volume than `HYBRID` (`7.42M kg` vs. `7.85M kg`) but generates `13.31M` more in combined gross amount.

## 3. Destination Market Performance (SALE Rows)

| Destination Market | Rows | Quantity (kg) | Gross Amount | Freight Cost | Gross Rate / kg | Freight / kg | Net Rate / kg |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct-MT | 161 | 1,378,815.0 | 26,380,563.00 | 206,822.25 | 19.13 | 0.15 | 18.98 |
| Chintamani APMC | 144 | 1,386,000.0 | 25,532,439.00 | 207,900.00 | 18.42 | 0.15 | 18.27 |
| Kolar APMC | 444 | 3,856,800.0 | 67,583,259.00 | 578,520.00 | 17.52 | 0.15 | 17.37 |
| Hosur | 161 | 1,389,600.0 | 20,531,735.00 | 208,440.00 | 14.78 | 0.15 | 14.63 |
| Azadpur | 162 | 1,444,800.0 | 21,438,440.00 | 1,733,760.00 | 14.84 | 1.20 | 13.64 |

- **Direct-MT** earns the highest net realization (`18.98/kg`), followed by **Chintamani APMC** (`18.27/kg`) and **Kolar APMC** (`17.37/kg`, which carries `40.8%` of all sale volume).
- **Azadpur** accounts for `59.1%` of total freight spend (`1,733,760.00` of `2,935,442.25`) at `1.20/kg` (8x the `0.15/kg` rate on all other lanes) while earning only `14.84/kg` gross, leaving the lowest net realization at `13.64/kg`.

## 4. Monthly Trend Highlights

- **Low season (Dec 2025 – Mar 2026):** Monthly combined volume stays near `0.94M–1.05M kg` with mean rates between `11.12` and `16.20/kg`.
- **Peak season (May 2026 – Sep 2026):** Monthly volume stays at `1.37M–1.65M kg` and mean rates stay at `18.49–21.70/kg`.
- **Operations stability:** Average reject share is flat at `0.04` (4%) across every month, and average payment turnaround stays between `3.18` and `3.74` days.

## 5. Questions for 5 January Client Review

1. Why does recorded `SALE` volume exceed `PURCHASE` volume by `3,645,119 kg` (missing purchase sheets, opening inventory, or crate/quintal conversion factor)?
2. Confirm whether Azadpur freight (`1.20/kg`) is real long-haul billing; if so, review shifting volume toward Direct-MT, Chintamani APMC, and Kolar APMC.
3. Confirm resolution rules for the 13 `CONFLICTING_DUPLICATE_TXN_NO` rows held in quarantine.

## 6. Client Review & Acceptance Notes (5 January 2027)

- **Attendees:**
- **Feedback on SALE vs. PURCHASE volume gap:**
- **Feedback on Azadpur freight rate (1.20/kg):**
- **Resolution rule for 13 CONFLICTING_DUPLICATE_TXN_NO rows:**
- **Acceptance status / action items:**
