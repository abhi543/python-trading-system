"""
Central Feature Registry for Phase 3.
Every feature entering the research dataset carries explicit metadata:
name, group, definition, formula, source_columns, timeframe, lookback, version, status.
"""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any

from quant.features.config import FEATURE_VERSION


@dataclass(frozen=True)
class FeatureDefinition:
    name: str
    group: str
    description: str
    formula: str
    source_columns: str
    timeframe: str = '5m'
    lookback: int = 1
    version: str = FEATURE_VERSION
    status: str = 'ACTIVE'
    availability_rule: str = 'bar_close_utc <= feature_ts_utc'

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d['created_at'] = datetime.now(timezone.utc).isoformat()
        return d


class FeatureRegistry:
    def __init__(self):
        self._items: dict[str, FeatureDefinition] = {}

    def register(self, defn: FeatureDefinition) -> None:
        self._items[defn.name] = defn

    def register_many(self, defs: list[FeatureDefinition]) -> None:
        for d in defs:
            self.register(d)

    def get(self, name: str) -> FeatureDefinition | None:
        return self._items.get(name)

    def mark_status(self, name: str, status: str) -> None:
        d = self._items.get(name)
        if d:
            self._items[name] = FeatureDefinition(
                name=d.name, group=d.group, description=d.description,
                formula=d.formula, source_columns=d.source_columns,
                timeframe=d.timeframe, lookback=d.lookback,
                version=d.version, status=status, availability_rule=d.availability_rule,
            )

    def list_all(self, group: str | None = None) -> list[FeatureDefinition]:
        vals = list(self._items.values())
        return [v for v in vals if v.group == group] if group else vals

    def names(self) -> set[str]:
        return set(self._items.keys())

    def to_records(self) -> list[dict[str, Any]]:
        return [d.to_dict() for d in sorted(self._items.values(), key=lambda x: (x.group, x.name))]


def build_default_registry(version: str = FEATURE_VERSION) -> FeatureRegistry:
    """Register core feature definitions across all Phase 3 groups."""
    reg = FeatureRegistry()
    # Price & Returns
    for p in (1, 2, 3, 5, 10, 12, 20, 40):
        reg.register(FeatureDefinition(f'ret_{p}', 'price', f'{p}-bar simple return', f'(C_t / C_{{t-{p}}}) - 1', 'close', lookback=p, version=version))
        reg.register(FeatureDefinition(f'log_ret_{p}', 'price', f'{p}-bar log return', f'ln(C_t / C_{{t-{p}}})', 'close', lookback=p, version=version))
        reg.register(FeatureDefinition(f'pct_ret_{p}', 'price', f'{p}-bar percentage return', f'100 * ret_{p}', 'close', lookback=p, version=version))
    for w in (5, 10, 20, 50, 100, 200):
        reg.register(FeatureDefinition(f'sma_{w}', 'price', f'{w}-bar SMA', f'mean(C, {w})', 'close', lookback=w, version=version))
        reg.register(FeatureDefinition(f'dist_sma_{w}', 'price', f'Distance from SMA {w}', f'(C - SMA_{w}) / SMA_{w}', 'close', lookback=w, version=version))
    for w in (5, 9, 10, 20, 30, 50, 100, 200):
        reg.register(FeatureDefinition(f'ema_{w}', 'price', f'{w}-bar EMA', f'EMA(C, {w})', 'close', lookback=w, version=version))
        reg.register(FeatureDefinition(f'dist_ema_{w}', 'price', f'Distance from EMA {w}', f'(C - EMA_{w}) / EMA_{w}', 'close', lookback=w, version=version))
    reg.register_many([
        FeatureDefinition('cum_session_ret', 'price', 'Cumulative return since IST session open', '(C_t / O_session) - 1', 'open,close', lookback=1, version=version),
        FeatureDefinition('ret_prev_close', 'price', 'Return vs previous session close', '(C_t / C_prev_session) - 1', 'close', lookback=1, version=version),
        FeatureDefinition('dist_prev_day_high', 'price', 'Distance from previous day high', '(C - PDH) / PDH', 'high,close', lookback=1, version=version),
        FeatureDefinition('dist_prev_day_low', 'price', 'Distance from previous day low', '(C - PDL) / PDL', 'low,close', lookback=1, version=version),
        FeatureDefinition('dist_session_high', 'price', 'Distance from current session high', '(C - S_H) / S_H', 'high,close', lookback=1, version=version),
        FeatureDefinition('dist_session_low', 'price', 'Distance from current session low', '(C - S_L) / S_L', 'low,close', lookback=1, version=version),
        FeatureDefinition('candle_body_pct', 'price', 'Candle body / range', '|C - O| / (H - L)', 'open,high,low,close', lookback=1, version=version),
        FeatureDefinition('upper_wick_pct', 'price', 'Upper wick / range', '(H - max(O,C)) / (H - L)', 'open,high,low,close', lookback=1, version=version),
        FeatureDefinition('lower_wick_pct', 'price', 'Lower wick / range', '(min(O,C) - L) / (H - L)', 'open,high,low,close', lookback=1, version=version),
        FeatureDefinition('close_location', 'price', 'Close position within bar', '(C - L) / (H - L)', 'high,low,close', lookback=1, version=version),
        FeatureDefinition('reg_slope_20', 'price', '20-bar OLS close slope', 'OLS_slope(C, 20)', 'close', lookback=20, version=version),
        FeatureDefinition('reg_r2_20', 'price', '20-bar OLS R-squared', 'OLS_R2(C, 20)', 'close', lookback=20, version=version),
    ])
    # Technical
    for p in (7, 14, 21):
        reg.register(FeatureDefinition(f'rsi_{p}', 'technical', f'RSI {p}', f'Wilder RSI({p})', 'close', lookback=p, version=version))
        reg.register(FeatureDefinition(f'atr_{p}', 'technical', f'ATR {p}', f'Wilder ATR({p})', 'high,low,close', lookback=p, version=version))
        reg.register(FeatureDefinition(f'atr_pct_{p}', 'technical', f'ATR {p} % of close', f'ATR_{p} / C', 'high,low,close', lookback=p, version=version))
    reg.register_many([
        FeatureDefinition('macd', 'technical', 'MACD (12/26)', 'EMA12 - EMA26', 'close', lookback=26, version=version),
        FeatureDefinition('macd_signal', 'technical', 'MACD Signal (9)', 'EMA9(MACD)', 'close', lookback=35, version=version),
        FeatureDefinition('macd_hist', 'technical', 'MACD Histogram', 'MACD - Signal', 'close', lookback=35, version=version),
        FeatureDefinition('stoch_k', 'technical', 'Stochastic %K (14)', '(C-L14)/(H14-L14)*100', 'high,low,close', lookback=14, version=version),
        FeatureDefinition('stoch_d', 'technical', 'Stochastic %D (3)', 'SMA3(%K)', 'high,low,close', lookback=16, version=version),
        FeatureDefinition('adx_14', 'technical', 'ADX 14', 'Wilder ADX(14)', 'high,low,close', lookback=28, version=version),
        FeatureDefinition('plus_di_14', 'technical', '+DI 14', 'Wilder +DI(14)', 'high,low,close', lookback=14, version=version),
        FeatureDefinition('minus_di_14', 'technical', '-DI 14', 'Wilder -DI(14)', 'high,low,close', lookback=14, version=version),
        FeatureDefinition('bb_pct_b', 'technical', 'Bollinger %B (20,2)', '(C-BB_L)/(BB_U-BB_L)', 'close', lookback=20, version=version),
        FeatureDefinition('bb_bandwidth', 'technical', 'Bollinger Bandwidth', '(BB_U-BB_L)/BB_M', 'close', lookback=20, version=version),
        FeatureDefinition('cci_20', 'technical', 'CCI 20', '(TP-SMA20)/(0.015*MAD20)', 'high,low,close', lookback=20, version=version),
        FeatureDefinition('williams_r_14', 'technical', 'Williams %R 14', '(H14-C)/(H14-L14)*-100', 'high,low,close', lookback=14, version=version),
        FeatureDefinition('roc_10', 'technical', 'Rate of Change 10', '(C/C_t-10 - 1)*100', 'close', lookback=10, version=version),
        FeatureDefinition('mfi_14', 'technical', 'Money Flow Index 14', '100 - 100/(1+MFR14)', 'high,low,close,volume', lookback=14, version=version),
    ])
    # Volume
    reg.register_many([
        FeatureDefinition('rvol_20', 'volume', 'Relative volume vs 20-bar SMA', 'V / SMA20(V)', 'volume', lookback=20, version=version),
        FeatureDefinition('session_vwap', 'volume', 'IST session-reset VWAP', 'cumsum(TP*V)/cumsum(V)', 'high,low,close,volume', lookback=1, version=version),
        FeatureDefinition('vwap_dist', 'volume', 'Distance from session VWAP', '(C-VWAP)/VWAP', 'high,low,close,volume', lookback=1, version=version),
        FeatureDefinition('obv', 'volume', 'On-Balance Volume', 'cumsum(sign(dC)*V)', 'close,volume', lookback=1, version=version),
        FeatureDefinition('cmf_20', 'volume', 'Chaikin Money Flow 20', 'sum(MFV,20)/sum(V,20)', 'high,low,close,volume', lookback=20, version=version),
        FeatureDefinition('vp_poc', 'volume', 'Approx session Volume Profile POC', 'argmax(volume_by_price_bin)', 'high,low,close,volume', lookback=1, version=version),
        FeatureDefinition('vp_vah', 'volume', 'Approx session Value Area High (70%)', 'upper_70pct_bin', 'high,low,close,volume', lookback=1, version=version),
        FeatureDefinition('vp_val', 'volume', 'Approx session Value Area Low (70%)', 'lower_70pct_bin', 'high,low,close,volume', lookback=1, version=version),
    ])
    # Statistical & Regime
    for w in (5, 10, 20, 40, 60):
        reg.register(FeatureDefinition(f'ret_std_{w}', 'statistical', f'{w}-bar return std', f'std(ret_1, {w})', 'close', lookback=w, version=version))
        reg.register(FeatureDefinition(f'parkinson_vol_{w}', 'statistical', f'{w}-bar Parkinson vol', f'sqrt(mean(ln(H/L)^2)/(4ln2))', 'high,low', lookback=w, version=version))
        reg.register(FeatureDefinition(f'gk_vol_{w}', 'statistical', f'{w}-bar Garman-Klass vol', 'GK estimator', 'open,high,low,close', lookback=w, version=version))
        reg.register(FeatureDefinition(f'rs_vol_{w}', 'statistical', f'{w}-bar Rogers-Satchell vol', 'RS estimator', 'open,high,low,close', lookback=w, version=version))
    reg.register_many([
        FeatureDefinition('ret_skew_20', 'statistical', '20-bar return skewness', 'skew(ret_1, 20)', 'close', lookback=20, version=version),
        FeatureDefinition('ret_kurt_20', 'statistical', '20-bar return kurtosis', 'kurt(ret_1, 20)', 'close', lookback=20, version=version),
        FeatureDefinition('autocorr_1_20', 'statistical', '20-bar lag-1 return autocorr', 'corr(r_t, r_{t-1})', 'close', lookback=20, version=version),
        FeatureDefinition('vol_regime', 'statistical', 'Trailing volatility regime (0=Low..3=Extreme)', 'trailing percentile bins', 'high,low,close', lookback=120, version=version),
    ])
    # Market, Cross-sectional, Temporal, Normalization
    reg.register_many([
        FeatureDefinition('nifty_ret_1', 'market', 'Nifty 50 1-bar return', 'ret_1(^NSEI)', 'index_close', lookback=1, version=version),
        FeatureDefinition('nifty_beta_20', 'market', '20-bar stock beta vs Nifty 50', 'cov(r_s,r_m)/var(r_m)', 'close,index_close', lookback=20, version=version),
        FeatureDefinition('nifty_corr_20', 'market', '20-bar stock-Nifty correlation', 'corr(r_s,r_m)', 'close,index_close', lookback=20, version=version),
        FeatureDefinition('ad_ratio', 'market', 'Universe advance/decline ratio', 'advancing / max(declining,1)', 'universe_close', lookback=1, version=version),
        FeatureDefinition('pct_above_ema20', 'market', '% constituents above EMA 20', 'mean(C > EMA20)', 'universe_close', lookback=20, version=version),
        FeatureDefinition('xs_ret_rank', 'cross_sectional', 'Timestamp-aligned return percentile rank', 'rank_pct(ret_1)', 'universe_ret_1', lookback=1, version=version),
        FeatureDefinition('xs_rvol_rank', 'cross_sectional', 'Timestamp-aligned RVOL percentile rank', 'rank_pct(rvol_20)', 'universe_rvol_20', lookback=20, version=version),
        FeatureDefinition('session_minute', 'temporal', 'Minute since 09:15 IST open', '(ts_ist - 09:15)', 'timestamp_utc', lookback=1, version=version),
        FeatureDefinition('session_progress', 'temporal', 'Session progress [0..1]', 'session_minute / 375', 'timestamp_utc', lookback=1, version=version),
        FeatureDefinition('ret_1_atr_norm', 'normalization', '1-bar return normalized by ATR-14 %', 'ret_1 / atr_pct_14', 'close,atr_pct_14', lookback=14, version=version),
    ])
    return reg
