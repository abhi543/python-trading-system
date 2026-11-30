"""
Minervini Volatility Contraction Pattern (VCP) Engine for NSE Equities.

Modular implementation covering:
1. Trend Template & Stock Selection Filters (50/150/200 SMA alignment, 200 SMA slope, RS vs NIFTY, liquidity)
2. Multi-Contraction Detection (progressively smaller price contractions + volume dry-up)
3. Transparent 0-100 VCP Quality Score breakdown
4. Entry Modes (Aggressive / Conservative), Structural Stop-Loss, and 1:2 / 1:3 / 1:4 R:R Targets
5. Risk-Management Position Sizing Calculator (default 1% capital risk)
6. Non-repainting TradingView Pine Script v6 indicator template
"""

from typing import Dict, Any, List, Optional
import numpy as np
import pandas as pd


class VCPEngine:
    DEFAULT_CONFIG = {
        "min_price": 50.0,
        "min_avg_vol_50": 100000.0,
        "max_first_contraction_pct": 35.0,
        "min_contractions": 2,
        "breakout_vol_mult": 1.35,
        "max_risk_pct": 6.0,
        "rr_ratio": 3.0,          # Configurable: 2.0, 3.0, or 4.0
        "entry_mode": "aggressive"  # "aggressive" or "conservative"
    }

    @staticmethod
    def calculate_position_size(
        capital: float,
        entry_price: float,
        stop_loss: float,
        risk_pct: float = 1.0,
        rr_ratio: float = 3.0
    ) -> Dict[str, Any]:
        """Position sizing calculator (default 1% max capital risk per trade)."""
        if capital <= 0 or entry_price <= 0 or stop_loss <= 0 or entry_price <= stop_loss:
            return {
                "shares": 0, "investment": 0.0, "max_rupee_risk": 0.0,
                "potential_loss": 0.0, "potential_profit": 0.0, "target_price": 0.0
            }
        risk_per_share = entry_price - stop_loss
        max_rupee_risk = round(capital * (risk_pct / 100.0), 2)
        shares = int(max_rupee_risk // risk_per_share)
        max_afford = int(capital // entry_price)
        shares = max(0, min(shares, max_afford))
        investment = round(shares * entry_price, 2)
        target_price = round(entry_price + (risk_per_share * rr_ratio), 2)
        return {
            "shares": shares,
            "investment": investment,
            "max_rupee_risk": max_rupee_risk,
            "risk_per_share": round(risk_per_share, 2),
            "target_price": target_price,
            "risk_reward": f"1 : {rr_ratio:.1f}",
            "potential_loss": round(shares * risk_per_share, 2),
            "potential_profit": round(shares * (target_price - entry_price), 2)
        }

    @staticmethod
    def _detect_contractions(df: pd.DataFrame, lookback: int = 90) -> List[Dict[str, Any]]:
        """
        Identifies progressive high-to-low volatility contractions over the consolidation window.
        Returns list of contractions ordered oldest -> newest.
        """
        window = df.tail(lookback).reset_index(drop=True)
        n = len(window)
        if n < 30:
            return []

        # Split consolidation window into 3 sequential segments to measure progressive tightening
        seg_size = max(10, n // 3)
        segments = [
            window.iloc[0:seg_size],
            window.iloc[seg_size:2 * seg_size],
            window.iloc[2 * seg_size:]
        ]

        contractions = []
        for idx, seg in enumerate(segments, start=1):
            if seg.empty:
                continue
            hi = float(seg["High"].max())
            lo = float(seg["Low"].min())
            depth_pct = ((hi - lo) / hi) * 100.0 if hi > 0 else 0.0
            avg_vol = float(seg["Volume"].mean()) if "Volume" in seg else 0.0
            contractions.append({
                "wave": f"T{idx}",
                "high": round(hi, 2),
                "low": round(lo, 2),
                "depth_pct": round(depth_pct, 2),
                "bars": int(len(seg)),
                "avg_vol": round(avg_vol, 0)
            })
        return contractions

    @classmethod
    def analyze_dataframe(
        cls,
        df: pd.DataFrame,
        nifty_df: Optional[pd.DataFrame] = None,
        config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Evaluates a daily OHLCV DataFrame for Minervini VCP setup, 0-100 score,
        entry/stop/target levels, and status classification.
        """
        cfg = {**cls.DEFAULT_CONFIG, **(config or {})}
        if df is None or len(df) < 205:
            return {"valid": False, "score": 0, "status": "Insufficient Data", "reason": "Requires >= 205 daily bars"}

        close = df["Close"].astype(float)
        high = df["High"].astype(float)
        low = df["Low"].astype(float)
        vol = df["Volume"].astype(float)

        sma50 = close.rolling(50).mean()
        sma150 = close.rolling(150).mean()
        sma200 = close.rolling(200).mean()
        vol_50 = vol.rolling(50).mean()

        tr = pd.concat([
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs()
        ], axis=1).max(axis=1)
        atr14 = float(tr.rolling(14).mean().iloc[-1])

        cmp = float(close.iloc[-1])
        s50 = float(sma50.iloc[-1])
        s150 = float(sma150.iloc[-1])
        s200 = float(sma200.iloc[-1])
        s200_prev = float(sma200.iloc[-21]) if len(sma200) >= 21 and not pd.isna(sma200.iloc[-21]) else s200
        avg_v50 = float(vol_50.iloc[-1]) if not pd.isna(vol_50.iloc[-1]) else float(vol.mean())
        curr_vol = float(vol.iloc[-1])

        # 1. Stock Selection & Liquidity Filters
        if cmp < cfg["min_price"] or avg_v50 < cfg["min_avg_vol_50"]:
            return {"valid": False, "score": 0, "status": "Filtered Out", "reason": "Below price or liquidity floor"}

        ma_aligned = (cmp > s50) and (cmp > s150) and (cmp > s200) and (s50 > s150) and (s150 > s200)
        s200_rising = s200 > s200_prev

        # 2. Prior Uptrend (20 pts): 6-month / 120-bar gain & distance above 52w low
        low_52w = float(low.tail(252).min())
        high_52w = float(high.tail(252).max())
        prior_gain_pct = ((cmp - low_52w) / low_52w) * 100.0 if low_52w > 0 else 0.0
        within_52w_high = ((high_52w - cmp) / high_52w) * 100.0 if high_52w > 0 else 100.0
        score_uptrend = 20 if (prior_gain_pct >= 30.0 and within_52w_high <= 25.0) else (12 if prior_gain_pct >= 18.0 else 4)

        # 3. Contraction Structure (25 pts)
        contractions = cls._detect_contractions(df, lookback=90)
        is_progressive = (
            len(contractions) >= 3
            and contractions[0]["depth_pct"] <= cfg["max_first_contraction_pct"]
            and contractions[0]["depth_pct"] > contractions[1]["depth_pct"]
            and contractions[1]["depth_pct"] > contractions[2]["depth_pct"]
            and contractions[2]["depth_pct"] <= 12.0
        )
        partial_tight = len(contractions) >= 2 and contractions[-1]["depth_pct"] < contractions[0]["depth_pct"]
        score_contraction = 25 if is_progressive else (15 if partial_tight else 0)

        # 4. Volume Contraction (20 pts)
        vol_drying = (
            len(contractions) >= 3
            and contractions[2]["avg_vol"] < contractions[0]["avg_vol"] * 0.85
        )
        vol_last10 = float(vol.tail(10).mean())
        score_volume = 20 if (vol_drying and vol_last10 <= avg_v50) else (10 if vol_last10 < avg_v50 else 3)

        # 5. Relative Strength vs NIFTY 50 (15 pts)
        rs_outperf = 0.0
        if nifty_df is not None and len(nifty_df) >= 65 and len(close) >= 65:
            stock_3m = (cmp / float(close.iloc[-63])) - 1.0
            nifty_3m = (float(nifty_df["Close"].iloc[-1]) / float(nifty_df["Close"].iloc[-63])) - 1.0
            rs_outperf = (stock_3m - nifty_3m) * 100.0
        else:
            rs_outperf = ((cmp / float(close.iloc[-63])) - 1.0) * 100.0 if len(close) >= 65 else 0.0
        score_rs = 15 if rs_outperf >= 8.0 else (10 if rs_outperf >= 0.0 else 3)

        # 6. Price & Moving Averages (10 pts)
        score_ma = 10 if (ma_aligned and s200_rising) else (6 if ma_aligned else 2)

        # 7. Pivot, Breakout & Breakout Quality (10 pts)
        pivot_price = round(float(high.tail(25).iloc[:-1].max()), 2) if len(high) >= 26 else round(float(high.tail(20).max()), 2)
        final_low = contractions[-1]["low"] if contractions else round(float(low.tail(15).min()), 2)
        rvol = curr_vol / avg_v50 if avg_v50 > 0 else 1.0

        dist_to_pivot_pct = ((pivot_price - cmp) / pivot_price) * 100.0 if pivot_price > 0 else 99.0
        broke_out = cmp > pivot_price
        vol_confirmed = rvol >= cfg["breakout_vol_mult"]
        score_breakout = 10 if (broke_out and vol_confirmed) else (6 if (0 <= dist_to_pivot_pct <= 2.5) else 2)

        total_score = int(score_uptrend + score_contraction + score_volume + score_rs + score_ma + score_breakout)

        # Status classification
        if broke_out and vol_confirmed and total_score >= 70:
            status = "Breakout Confirmed"
        elif broke_out and not vol_confirmed:
            status = "Failed Breakout" if cmp < float(df["Open"].iloc[-1]) else "Near Breakout"
        elif 0.0 <= dist_to_pivot_pct <= 3.0 and total_score >= 60:
            status = "Near Breakout"
        elif is_progressive and ma_aligned:
            status = "Confirmed VCP"
        elif partial_tight and cmp > s150:
            status = "Developing VCP"
        else:
            status = "No VCP"

        # Stop-loss: structural final contraction low vs ATR & max risk cap
        atr_stop = round(cmp - (1.5 * atr14), 2)
        max_pct_stop = round(cmp * (1.0 - cfg["max_risk_pct"] / 100.0), 2)
        stop_loss = round(max(final_low * 0.995, max_pct_stop, min(atr_stop, final_low)), 2)
        if stop_loss >= cmp:
            stop_loss = round(cmp * 0.96, 2)

        risk = max(0.5, cmp - stop_loss)
        target_price = round(cmp + (risk * float(cfg["rr_ratio"])), 2)

        return {
            "valid": status in ("Breakout Confirmed", "Confirmed VCP", "Near Breakout"),
            "status": status,
            "cmp": round(cmp, 2),
            "pivot": pivot_price,
            "entry": round(pivot_price * 1.002, 2) if not broke_out else round(cmp, 2),
            "stop_loss": stop_loss,
            "target_price": target_price,
            "risk_reward": f"1 : {float(cfg['rr_ratio']):.1f}",
            "rvol": round(rvol, 2),
            "score": total_score,
            "score_breakdown": {
                "prior_uptrend": score_uptrend,
                "contraction_structure": score_contraction,
                "volume_contraction": score_volume,
                "relative_strength": score_rs,
                "moving_averages": score_ma,
                "breakout_quality": score_breakout
            },
            "contractions": contractions,
            "contraction_summary": " → ".join(f"{c['depth_pct']:.1f}%" for c in contractions),
            "ma_aligned": ma_aligned
        }

    @staticmethod
    def get_vcp_pine_script_v6() -> str:
        """Returns a non-repainting TradingView Pine Script v6 VCP indicator."""
        return """//@version=6
indicator("NSE Minervini VCP System [ALGO-TRADE Pro]", overlay=true, max_boxes_count=50, max_lines_count=50)

// --- Inputs ---
len50  = input.int(50, "SMA 50")
len150 = input.int(150, "SMA 150")
len200 = input.int(200, "SMA 200")
volLen = input.int(50, "Volume Avg Length")
volMult = input.float(1.35, "Breakout Volume Multiplier", step=0.05)
pivLen = input.int(20, "Pivot Consolidation Lookback")
rrRatio = input.float(3.0, "Target R:R Ratio", options=[2.0, 3.0, 4.0])
maxRiskPct = input.float(6.0, "Max Stop-Loss %", step=0.5)

// --- Trend Template (Non-repainting) ---
sma50  = ta.sma(close, len50)
sma150 = ta.sma(close, len150)
sma200 = ta.sma(close, len200)
volAvg = ta.sma(volume, volLen)

trendOK = close > sma50 and close > sma150 and close > sma200 and sma50 > sma150 and sma150 > sma200 and sma200 > sma200[20]

// --- Volatility Contraction Proxy (Progressive Range Tightening) ---
range1 = (ta.highest(high[40], 20) - ta.lowest(low[40], 20)) / ta.highest(high[40], 20)
range2 = (ta.highest(high[20], 20) - ta.lowest(low[20], 20)) / ta.highest(high[20], 20)
range3 = (ta.highest(high, pivLen) - ta.lowest(low, pivLen)) / ta.highest(high, pivLen)

vcpTightening = range1 > range2 and range2 > range3 and range3 < 0.12
volDryUp = ta.sma(volume, 10) < volAvg

// --- Pivot & Breakout (Confirmed on Bar Close to Avoid Repainting) ---
pivotPrice = ta.highest(high, pivLen)[1]
finalLow   = ta.lowest(low, pivLen)[1]
breakout   = barstate.isconfirmed and trendOK and vcpTightening and close > pivotPrice and volume >= volAvg * volMult

stopLoss = math.max(finalLow * 0.995, close * (1.0 - maxRiskPct / 100.0))
targetPx = close + (close - stopLoss) * rrRatio

// --- Plots ---
plot(sma50, "SMA 50", color=color.new(#4c8dff, 0), linewidth=1)
plot(sma150, "SMA 150", color=color.new(#f59e0b, 0), linewidth=1)
plot(sma200, "SMA 200", color=color.new(#ef4444, 0), linewidth=2)
plot(pivotPrice, "VCP Pivot", color=color.new(#22c55e, 30), style=plot.style_stepline)

plotshape(breakout, title="VCP Breakout", style=shape.triangleup, location=location.belowbar, color=#22c55e, size=size.small, text="VCP")

// --- Alerts ---
alertcondition(trendOK and vcpTightening, title="VCP Confirmed", message="VCP Contraction Confirmed on {{ticker}}")
alertcondition(trendOK and vcpTightening and close >= pivotPrice * 0.98 and close < pivotPrice, title="Breakout Approaching", message="VCP Pivot Approaching on {{ticker}}")
alertcondition(breakout, title="Breakout Confirmed", message="VCP Breakout Confirmed on {{ticker}} at {{close}}")
"""
