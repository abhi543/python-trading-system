# Database Changes (Phase 18)
- Zero destructive migrations; existing order/trade tables preserved untouched.
- OMS runs in `PAPER_SHADOW` mode with thread-safe in-memory state + idempotency map (ready to back with persistent DB table when Zerodha live adapter is connected).
