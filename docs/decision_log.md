# Decision Log: HarvestIQ Release 1.0
**Project:** Tomato Sourcing and Price Analytics — Kolar Fresh Agro Aggregators Pvt. Ltd.  
**BRD Reference:** LV/DEL/BRD/2026-153 (Annexure A.5 & Client Replies dated 16–17 Dec 2026)  

---

| ID | Date | Owner | Topic / Question | Decision / Assumption Adopted | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **D-01** | 16 Dec 2026 | Shalini Gowda (Confirmed) / Jyothi Aiswarya | Modern Trade (`Direct-MT`) market benchmark | Benchmark `Direct-MT` sales against **Kolar APMC maximum price** (`max_price_kg`). | **Confirmed** |
| **D-02** | 16 Dec 2026 | Manjunath K & Shalini Gowda / Jyothi Aiswarya | Cultivar names (`Saaho`, `Arka Rakshak`, `1057`) | Map `Saaho`, `Arka Rakshak`, and `1057` to **`HYBRID`**; map `Nati`, `Desi`, `Local` to **`LOCAL`**. | **Confirmed** |
| **D-03** | 16 Dec 2026 | Prakash Rao & Shalini Gowda / Jyothi Aiswarya | Mixed-grade truck sales split | Split multi-grade truck sales proportionally by the **grade shares of that day's purchases at the same collection point**. | **Confirmed** |
| **D-04** | 17 Dec 2026 | Manjunath K & Shalini Gowda / Jyothi Aiswarya | `REJECT_PCT` threshold (`<= 15` vs `> 15`) | Rejection values `<= 15` are read as **percent** (`value / 100`); values `> 15` (and `"rejected X crates"` in `REMARKS`) are read as **crates** at `15 kg/crate`. | **Confirmed** |
| **D-05** | 17 Dec 2026 | Jyothi Aiswarya (Data Team) | Rate unit rules by rate type | Convert rates explicitly by source: Kolar/collection-point purchases and `Direct-MT` sales (`< 50` per kg `/1`; `50–1,000` per crate `/15`; `> 1,000` per quintal `/100`); Agmarknet wholesale quotes (`Rs./Quintal / 100`). | **Confirmed** |
| **D-06** | 17 Dec 2026 | Prakash Rao (Finance) / Jyothi Aiswarya | Destination freight rates (`Rs 0.15`, `0.70`, `1.20/kg`) | Use flat destination freight rates stated in **BRD §11 Business Rule 5** (`Rs 0.15/kg` Kolar/Chintamani/Hosur/Direct-MT; `Rs 0.70/kg` Hyderabad/Chennai; `Rs 1.20/kg` Delhi/Azadpur). | **From BRD Rule 5** |
| **D-07** | 17 Dec 2026 | Prakash Rao (Finance) / Jyothi Aiswarya | Sauce-factory rejection recovery credit (`Rs 14.78/kg`) | Open assumption: compute recovery credit per kg from actual `Hosur` processing sales (`SUM(gross_amount) / SUM(qty_kg) = Rs 14.78/kg`), kept open until Finance confirms a fixed Rs/kg credit if preferred. | **Open Assumption** |
| **D-08** | 17 Dec 2026 | Jyothi Aiswarya (Data Team) | Missing Agmarknet trading days & unspecified yards | Log exact missing Agmarknet days (`6` Kolar, `150` Chintamani) without silent interpolation; tag null purchase yards `UNSPECIFIED`. | **Open Assumption** |
