# Champion / Challenger Methodology — Phase 12

[lifecycle.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/strategy/lifecycle.py) defines 8 lifecycle states (`DEVELOPMENT`, `BACKTESTING`, `VALIDATION`, `PAPER_TRADING`, `CHAMPION`, `CHALLENGER`, `PAUSED`, `RETIRED`). Promotion requires `>= 50` OOS trades, higher expectancy, bounded drawdown regression (`<= 2 pp`), positive net profit after costs, and **explicit user approval** (`auto_promote = False`).
