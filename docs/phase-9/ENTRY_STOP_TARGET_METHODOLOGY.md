# Entry, Stop & Target Methodology — Phase 9

[levels.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/multifactor/levels.py) derives analytical entry zones, `1.25 × ATR` invalidation stops, `Target 1` (bounded by `|Q50|`), `Target 2` (bounded by `Q90`/`|Q10|`), and net R:R after NSE intraday charges (`~0.1467%` round-trip). Clearly labeled **analytical only** — never executable broker orders.
