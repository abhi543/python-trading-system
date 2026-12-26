# Frontend Audit — ALGO-TRADE Pro

## 1. Current Frontend Structure

The frontend is server-rendered with **Jinja2 templates** and **inline vanilla JavaScript** (no React/Vue/TypeScript, no build pipeline):

| File | Size | Purpose |
|---|---|---|
| `app/templates/base.html` | 30 KB | Sticky topbar, collapsible sidebar (`Terminal`, `Alpha`, `Settings`), `PAPER \| LIVE` segmented toggle, IST market clock, feed latency indicator, Ctrl+K symbol search modal, `HALT ALL` modal, Settings/Reset modal, mobile bottom nav |
| `app/templates/dashboard.html` | 60 KB | Manual NSE Terminal: Hero equity strip with SVG sparkline, TradingView Lightweight Charts card (SMA/EMA/VWAP overlays, `1D/5D/1M/6M/1Y`), Order Ticket, AI Future Forecast (`30m`/`60m`) card, sticky-header Active Positions & Execution Audit Log tables |
| `app/templates/bot.html` | 305 KB | Alpha AI desk: Hero card, 09:15–15:00 IST auto-schedule badge, 5-day streak dots, `AI Hit %` pill, Daily Excel Report button, Live AI Forecasts table (`#ai-forecasts-tbody`), Dry-Run AI Scan button, configuration drawer, Active/Closed/Session tables |
| `app/static/css/tokens.css` | 21 KB | Unified design tokens (dark/light themes), typography (`Inter` + `JetBrains Mono`), global shell & modal styles |
| `app/static/css/theme.css` | 43 KB | Component styles used primarily by `bot.html` |

## 2. Evaluation by Area

- **Dashboard Structure & Navigation**: Clean 2-page layout (`Terminal` and `Alpha`) with collapsible sidebar and responsive 3-tab mobile bottom nav.
- **Stock Selection & Market Overview**: Ctrl+K modal and chart dropdown search NSE 2000 stocks via `/api/nse/stocks`; lacks Nifty 50 / Bank Nifty / sector index overview strip and market breadth.
- **Prediction Display**: `dashboard.html` displays a clean single-stock `30m`/`60m` forecast card; `bot.html` displays a multi-stock table (`12` dry-run stocks). Neither displays **1h / 2h / 3h** multi-horizon quantile forecasts (`Q10 / Q50 / Q90`) yet.
- **Charts**: `lightweight-charts@4.1.3` renders candlesticks + volume + SMA/EMA/VWAP overlays cleanly. No forecast fan/cone overlay or SHAP/feature attribution chart yet.
- **Tables & Filters**: Sticky headers, tabular numerals, responsive layouts exist; lacks advanced multi-column sorting, sector filters, and probability threshold filters for all 50 Nifty stocks.
- **Loading & Error States**: Basic spinners (`btn-ai-dry-run`) and toast notifications exist; inconsistent error boundaries across legacy `bot.html` fetch calls.
- **API Integration & Real-Time Updates**: Direct `fetch()` polling against Flask endpoints; **no WebSocket or SSE streaming**. Polling runs from browser tabs.
- **Maintainability Debt**: `bot.html` is **305 KB** in a single template with mixed HTML, CSS, and inline JS (~5,300 lines), making iteration harder than modular JS/components.

## 3. Reusable Assets for the Future Institutional Platform

- **`tokens.css`** — Dark/light CSS variable design system, `tabular-nums` mono styling, card/border/semantic color hierarchy.
- **`base.html`** — App shell, sticky topbar, IST market status clock, Ctrl+K modal pattern, theme toggle, responsive mobile navigation.
- **Lightweight Charts wrapper (`dashboard.html`)** — Reusable foundation for candle + overlay + future `Q10/Q50/Q90` forecast band visualization.
- **AI Forecast table & probability bar pattern (`bot.html` & `dashboard.html`)** — Reusable UI pattern for multi-horizon probability displays.

## 4. Proposed Future Component Hierarchy (Do Not Build in Phase 1)

Mapped into the existing `base.html` shell (keeping **Terminal** and **Alpha** intact during migration, or gradually transitioning via feature tabs):

```text
app-shell (base.html + tokens.css)
├── 1. Market Intelligence        (/market-intelligence)
│      ├── IndexStrip (Nifty 50, Bank Nifty, India VIX, Sector heat)
│      ├── BreadthPanel (Advance/Decline, TRIN, regime badge)
│      └── RegimeBanner (Trending / Sideways / High-Vol)
├── 2. Nifty 50 Scanner           (/nifty50-scanner)
│      ├── FilterBar (Horizon 1h/2h/3h, Min Prob, Sector, Volatility)
│      └── LiveForecastMatrix (50-row sortable table, Q10/Q50/Q90, Signal)
├── 3. Prediction Laboratory      (/prediction-lab)
│      ├── HorizonSelector (1h, 2h, 3h)
│      ├── ScenarioComparator (Model vs Baseline vs Consensus)
│      └── FeatureDriverChart (Top positive/negative drivers)
├── 4. Individual Stock Research  (/stock/<symbol>)
│      ├── MultiTimeframeChart (Lightweight Charts + Q10/Q50/Q90 bands)
│      ├── MicrostructureCard (Bid/Ask spread, depth when available)
│      └── CorporateEventsFeed (Earnings, announcements, actions)
├── 5. Model Intelligence         (/models)
│      ├── ModelRegistryTable (LightGBM, XGBoost, LR, RF versions)
│      ├── FeatureImportancePanel (Global & per-sector weights)
│      └── DriftMonitor (PSI, residual distribution shift)
├── 6. Forecast Accountability    (/accountability)
│      ├── AccuracyKPIs (Hit rate by 1h/2h/3h, Brier score, MAE/RMSE)
│      ├── CalibrationCurve (Predicted prob vs actual frequency)
│      └── PredictionAuditTable (Immutable log vs realized outcome)
├── 7. Data Health Monitor        (/data-health)
│      ├── FeedStatusCards (Latency, last candle UTC/IST, staleness)
│      └── ValidationAlertLog (Missing/dup candles, OHLC anomalies)
└── 8. System Configuration       (/settings)
       ├── DataProviderConfig (Read-only status, no secrets displayed)
       ├── RiskAndAlertRules
       └── DangerZone (Existing Reset modal)
```

> **Note:** Modularizing JS into `app/static/js/` (or migrating the UI selectively to React/Vite later while keeping Vercel hosting) should happen **after** the FastAPI backend and persistent database are stable in Phases 2–4.
