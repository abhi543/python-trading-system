# Trading Logic Audit — Phase 13

- **Primary Alpha safety rule:** `alpha_brain_bridge.py` strictly respects `NO_TRADE` and `INSUFFICIENT_DATA` from the Phases 4–12 Neon Brain (`0` forced trades on 5-day history).
- Fixed in `25e0db0`: removed `force_bypass_day_limit=True` on live-market auto-execution (`bot.py:1995`), retaining bypass only for explicit `FORCE_BUY` manual tests.
- Fixed in `25e0db0`: `PaperTradingEngine` now subtracts **both entry and exit** charges on `SELL` and `COVER` exits.
- Phase 13 adds `permission_gate.py` so AI/Strategy modules can never submit orders without passing the independent Risk Engine check.
