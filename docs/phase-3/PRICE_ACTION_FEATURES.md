# Price Action Features (`quant/features/price/__init__.py`)

- **Returns (`1, 2, 3, 5, 10, 12, 20, 40`):** Simple `(C_t/C_{t-p})-1`, log `ln(C_t/C_{t-p})`, percentage `100*ret`, IST `cum_session_ret`, and `ret_prev_close`.
- **Moving Averages:** SMAs (`5,10,20,50,100,200`), EMAs (`5,9,10,20,30,50,100,200`), normalized distances `(C-MA)/MA`, 3-bar slopes, and EMA spreads/cross states (`9/20`, `20/50`, `50/200`).
- **Structure:** Candle body/upper-wick/lower-wick ratios, close location `(C-L)/(H-L)`, range expansion/contraction, rolling 20/50 high-low proxy distances (explicitly **not** guaranteed S/R), IST session high/low & previous-day H/L/C distances.
- **Trend:** 10-bar HH/LL/HC/LC frequencies, persistence, directional consistency, consecutive pos/neg streaks, 20-bar OLS slope/R², and trend acceleration.
- **Availability:** All values use bars strictly `<= t`.
