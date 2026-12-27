# Phase 14 Model Design

Each horizon (`30M`, `1H`, `2H`, `3H`) is trained and evaluated **independently** with zero forced sharing of winner across horizons.

## Baselines (evaluated on every horizon)
1. `baseline_no_change` — 0% return forecast, neutral-prior probabilities.
2. `baseline_historical_mean` — Train-split mean return & Laplace-smoothed class frequencies.
3. `baseline_simple_momentum` — Scaled sign of recent 5-bar return.

## ML Candidates
1. `ridge_logistic` — `SimpleImputer + StandardScaler + Ridge(alpha=100)` / `LogisticRegression(class_weight='balanced')`.
2. `hist_gbdt` — `HistGradientBoostingRegressor` / `HistGradientBoostingClassifier` (`max_depth=4`, `l2_regularization=2.0`).
3. `random_forest` — `RandomForestRegressor` / `RandomForestClassifier` (`n_estimators=60`, `max_depth=6`, `min_samples_leaf=20`).

Selection metric: lowest out-of-sample calibrated `log_loss` on the strictly purged chronological test split.
