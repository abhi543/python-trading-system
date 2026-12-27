# Phase 15 Dashboard Changes
- Added **Regime** link in `app/templates/base.html` under **BOTS** pointing to `/regime`.
- Created `app/templates/regime.html`:
  - Nifty 50 market regime card with coexisting tags, trend strength, confidence, and evidence.
  - Existing-strategy compatibility card.
  - Regime & volatility filters over a 50-stock heatmap grid showing MTF alignment & Phase 14 `1H`/`3H` directions.
  - Recent market transitions & observed 1H return-by-regime panels.
