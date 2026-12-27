# Phase 16 Dashboard Changes
- Added **Consensus** link in `app/templates/base.html` under **BOTS** pointing to `/consensus`.
- Created `app/templates/consensus.html`: decision distribution cards, 6-source reliability priors, horizon & decision filters, and 50-stock table showing `BUY_CANDIDATE` / `SELL_CANDIDATE` / `HOLD` / `NO_TRADE`, consensus score, experimental Trade Quality Score, net move %, and source vote counts.
