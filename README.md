# ALGO-TRADE Pro — NSE Algorithmic & Paper Trading Terminal

A modular Flask-based NSE trading terminal featuring isolated paper-trading desks, multi-strategy signal scanning, self-learning contextual bandit optimization, and a 1-year flash backtester.

## Trading Desks & Pages
- **Terminal (`/`)**: Manual NSE trading desk (`₹50,000` isolated wallet, 5x MIS), TradingView Lightweight Charts, live order ticket, and positions/trades table.
- **ALPHA Intraday (`/bot`)**: Autonomous 5x MIS intraday desk (`₹20,000` wallet) active during NSE market hours (`09:15–15:00 IST`) with `AUTO_ENSEMBLE` weighted by `AlphaLearner`, Survival Mode protections, 3:00 PM EOD auto-square-off, and automated post-3 PM Excel reporting (`AlphaDailySummary`).
- **NIGHTHAWK 24/7 (`/bot-after-hours`)**: Isolated 24/7 after-hours simulation desk for continuous strategy stress-testing.
- **TITAN Swing (`/bot-swing`)**: Multi-day CNC swing trading desk (`10` strategies + `CONFLUENCE`, `-3%` drawdown circuit breaker, 2-day green exit).
- **CNC Dip Desk (`/cnc-dip`)**: Low-volume pullback / MTF 3x dip scanner with Green Bounce Confirmation, 200 SMA, RSI, and NIFTY market-regime guards.
- **Market Scanner (`/scanner`)**: Multi-threaded NSE stock screener across `NIFTY_50`, `TOP_TURNOVER`, `NIFTY_200`, `VOLUME_SHOCKERS`, and `ALL_NSE`.
- **Strategy Lab (`/lab`)**: Bar-by-bar historical backtester (`BacktestEngine`) with brokerage/taxes/slippage, trailing SL, and custom CSV upload.

## Local Setup
```bash
pip install -r requirements.txt
python run.py
```
The app runs on `http://127.0.0.1:5000` using local `trading.db` (or `/tmp/trading.db` on Vercel serverless).
