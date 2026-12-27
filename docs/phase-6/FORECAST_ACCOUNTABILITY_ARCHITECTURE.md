# Forecast Accountability Architecture — Phase 6

Phase 6 makes every prediction permanently auditable without overwriting original forecasts or mixing research with live trading:

```text
model_predictions (immutable ledger)
   │
   ├── outcome_matcher.py      # Same-session IST matching -> prediction_outcomes + MFE/MAE
   ├── evaluator.py            # Accuracy, precision/recall/F1, MAE/RMSE, bias, reliability bins, NO-TRADE audit
   ├── drift_engine.py         # Feature (PSI + KS), prediction & concept drift
   ├── champion_challenger.py  # Retraining triggers + explicit-approval gate (auto_promote=False)
   ├── replay_engine.py        # Strictly causal replay labeled HISTORICAL_REPLAY
   └── paper_tracker.py        # Virtual P&L with NSE intraday costs (separate from forecast accuracy)
```
