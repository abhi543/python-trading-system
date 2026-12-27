# Configuration Conflicts & Authoritative Decisions — Phase 13

| Parameter | Conflicting Values Found | Authoritative Default (`platform_config.py`) | Rationale |
|---|---|---|---|
| Starting Capital | `₹50,000` (old reset button), `₹20,000` (Alpha/wallet) | **`₹20,000.00`** | Matches `PaperTradingEngine.INITIAL_CASH` & `Config.ALPHA_INITIAL_CASH` |
| Margin / Trade | `₹5,000` (old ribbon), `₹3,000` (input default), `₹1,000` (bot.py) | **`₹1,000.00`** (`₹5,000` at 5x) | Safest conservative exposure per slot on ₹20,000 capital |
| Max Leverage | `5x` (`PaperTradingEngine`) vs `1x` (`RiskProfile`) | **`5.0x` (MIS paper)** with explicit `max_stock_exposure_pct = 25%` | Caps exposure cleanly even with leverage enabled |
| Max Open Positions | `6` (old UI input) vs `4` (`bot.py` & `RiskProfile`) | **`4`** | `4 × ₹5,000 = ₹20,000` max exposure (matches Blueprint) |
| Max Daily Loss | `1.0%` (`bot.py` survival mode) vs `3.0%` (`RiskProfile`) | **`3.0%` (`₹600`)** hard gate, **`1.0%` (`₹200`)** soft alert | Prevents single-tick noise halt while protecting capital |
| Breakeven Trigger | `+1.0%` (config) vs `+2.0%` (blueprint) | **`+1.5%`** (with dynamic round-trip cost buffer) | Clears Zerodha MIS + slippage buffer safely |
| Execution Mode | `LIVE` toggle (cosmetic) vs `PAPER` | **`PAPER_ONLY = True` (`LIVE = False`)** | Zerodha is not connected; live orders strictly blocked |
