# Phase 16 Consensus Methodology
1. Drop `UNAVAILABLE` sources (require `>= 4` available).
2. Cap weights by correlated evidence group and renormalize.
3. Compute reliability-weighted signed score in `[-1, +1]`.
4. Reject if material conflict exists (`>= 2` bullish AND `>= 2` bearish).
5. Reject if expected gross move fails to clear estimated NSE round-trip cost + buffer.
6. Output `BUY_CANDIDATE` (`>= 0.30` & `>= 3` bullish), `SELL_CANDIDATE` (`<= -0.30` & `>= 3` bearish), `HOLD`, or `NO_TRADE`.
