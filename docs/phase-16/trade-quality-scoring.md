# Phase 16 Trade Quality Scoring
0–100 **experimental** evidence-quality metric (`trade_quality_status = 'EXPERIMENTAL'` until `>= 30` trading days):
- `40%`: absolute consensus score strength
- `25%`: source availability (`available / 6`)
- `20%`: cost clearance (`clears_cost`)
- `15%`: conflict penalty (`1.0` clean, `0.5` minor, `0.0` major)

Not a probability of profit.
