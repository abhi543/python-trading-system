# Execution Engine Architecture (Phase 18)
`AI Forecast → Market Regime → Consensus → Strategy → Phase 17 Risk Approval (auth token) → OMS (quant/oms/) → Paper/Shadow Execution → Reconciliation → Analytics`.
No order can execute without a valid `risk_authorization_token` and `qty <= risk_approved_qty`.
