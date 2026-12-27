# Phase 19 Audit
- Reused: `app/services/platform_config.py`, Phase 15 regime snapshot, Phase 16 consensus snapshot, existing open paper trades (`BotTrade`).
- Added: `quant/portfolio_opt/` (`ranking.py`, `allocator.py`, `reservations.py`), 6 `/api/portfolio/v2/*` APIs, `/portfolio` UI.
- Limitation: Zerodha funds `NOT_CONNECTED`; runs strictly in `SHADOW` mode (`auto_allocate = False`).
