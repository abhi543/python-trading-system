# Liquidity Methodology — Phase 11

Classifies orders into `HIGH_LIQUIDITY`, `ACCEPTABLE_LIQUIDITY`, `LOW_LIQUIDITY`, or `INSUFFICIENT_DATA` using bar-volume participation % and optional observed spread. Missing intraday volume returns `INSUFFICIENT_DATA` rather than assuming liquidity.
