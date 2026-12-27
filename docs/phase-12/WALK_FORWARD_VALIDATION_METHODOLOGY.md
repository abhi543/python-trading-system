# Walk-Forward Validation Methodology — Phase 12

Reuses `quant/models/validation.py` (`purged_chronological_splits`) with strict purge gaps (`12 / 24 / 36` bars for `1h / 2h / 3h`) separating train, validation, and unseen out-of-sample test periods across all 50 Nifty stocks simultaneously.
