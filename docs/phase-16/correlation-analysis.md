# Phase 16 Correlation Analysis
Measured 1H pairwise Pearson correlation across the 50 Nifty stocks:
- **`MARKET_REGIME` ↔ `TECHNICAL`: `r = 0.844`** (strongly correlated — proves naive voting double-counts!).
- `SECTOR` ↔ `VOLUME`: `r = 0.582`.
- `MARKET_REGIME` ↔ `VOLUME`: `r = 0.541`.
- `SECTOR` ↔ `TECHNICAL`: `r = 0.509`.
- `AI_FORECAST` & `MARKET_BREADTH`: `0.0` (constant across the cross-section on 1H at this snapshot).

Controlled via group weight caps in `quant/consensus/correlation.py` (`PRICE_MODEL <= 0.36`, `PRICE_CONTEXT <= 0.22`, `FLOW <= 0.15`, `CROSS_SECTION <= 0.27`).
