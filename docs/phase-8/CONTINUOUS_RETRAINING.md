# Continuous Retraining — Phase 8

Reuses Phase 6 `retraining_requests` and `check_retraining_trigger()`: recommends retraining only on meaningful sustained degradation or sufficient new trading days — never on isolated losing guesses. Heavy training stays strictly outside web requests.
