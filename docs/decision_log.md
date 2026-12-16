# Decision Log: HarvestIQ Release 1.0
**Project:** Tomato Sourcing and Price Analytics — Kolar Fresh Agro Aggregators Pvt. Ltd.  
**BRD Reference:** LV/DEL/BRD/2026-153 (Annexure A.5 & Client Reply dated 16 Dec 2026)  

---

| ID | Date | Topic / Question | Decision / Assumption Adopted | Status | Source / Authority |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **D-01** | 16 Dec 2026 | Modern Trade (`Direct-MT`) market benchmark | Benchmark `Direct-MT` sales against **Kolar APMC maximum price** (`max_price_kg`). | **Confirmed** | Client reply (#1) |
| **D-02** | 16 Dec 2026 | Cultivar names (`Saaho`, `Arka Rakshak`, `1057`) | Map `Saaho`, `Arka Rakshak`, and `1057` to **`HYBRID`**; map `Nati`, `Desi`, `Local` to **`LOCAL`**. | **Confirmed** | Client reply (#2) |
| **D-03** | 16 Dec 2026 | Mixed-grade truck sales split | When a truck carries mixed grades, split sales proportionally by the **grade shares of that day's purchases at the same collection point** (fallback to overall daily purchase grade shares if collection point is unspecified). | **Confirmed** | Client reply (#3) |
| **D-04** | 16 Dec 2026 | Numeric `REJECT_PCT` values without `%` (`0`, `2`, `5`, `10`) | Treat plain numeric values in `0–10` as percentages (`0.00` to `0.10`), since no value in the 12 files exceeds 10. | **Assumed** | Client reply (#4) |
| **D-05** | 16 Dec 2026 | Crate-based rejection in `REMARKS` (`"rejected X crates"`) | Where `REJECT_PCT` is blank and `REMARKS` notes `"rejected X crates"`, compute `(X * 15 kg) / qty_kg` as decimal rejection percentage. | **Assumed** | Client reply (#5) |
| **D-06** | 16 Dec 2026 | Agmarknet variety benchmark selection | Benchmark against Kolar APMC daily `max_price_kg` (`GRADE_1` & `Direct-MT`), `modal_price_kg` (`GRADE_2`), and `min_price_kg` (`GRADE_3`) per Business Rule 3. | **Assumed** | Client reply (#6) |
| **D-07** | 16 Dec 2026 | Sauce-factory rejection recovery credit (Business Rule 4) | Compute per-kg recovery credit from actual `Hosur` processing sales (`SUM(gross_amount) / SUM(qty_kg)` on `destination_market = 'Hosur'`). | **Assumed** | Client reply (#7) |
| **D-08** | 16 Dec 2026 | Missing Agmarknet trading days (holidays/non-reporting) | Log exact missing dates (`6` days Kolar, `150` days Chintamani) without silent interpolation; leave benchmark joins null on non-reporting days. | **Assumed** | BRD R7 & Note §3.5 |
| **D-09** | 16 Dec 2026 | Unspecified collection points (`1,275` purchase rows) | Retain all `1,275` rows and tag `collection_point = 'UNSPECIFIED'` rather than imputing a yard. | **Assumed** | BRD R2 |
