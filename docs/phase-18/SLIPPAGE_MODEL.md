# Slippage Model (Phase 18)
Implemented in `quant/oms/order_types.py::compute_slippage`:
- Explicitly separates **adverse slippage** (`> 0` worse than reference price) from **favorable price improvement**.
- Reports absolute price, percentage, and rupee impact.
