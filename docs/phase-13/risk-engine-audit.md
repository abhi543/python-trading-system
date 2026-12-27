# Risk Engine Audit — Phase 13

- Authoritative Risk Engine lives in `quant/risk/` (`profile.py`, `position_sizing.py`, `portfolio_guard.py`, `approval_engine.py`, `position_risk.py`).
- Hard rule verified by automated tests: **high AI confidence can never override a risk rejection**, daily loss limit, consecutive loss limit, stale data, or insufficient capital.
- Phase 13 consolidates all conflicting risk/margin/position defaults into `app/services/platform_config.py`.
- If the Risk Engine is unavailable, `permission_gate.py` fails **closed** (blocks new orders).
