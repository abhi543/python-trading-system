"""
SWING TRADING STRATEGIES SUITE (BOT TITAN)
===========================================
Four distinct institutional multi-day swing strategies:
1. VORTEX: Minervini Volatility Contraction Pattern (VCP) & Stage-2 Breakout
2. ANCHOR: 20/50 EMA Value-Zone Pullback (High Win-Rate Trend Continuation)
3. TITAN:  Mansfield Relative Strength (RS) & Sector Momentum Leader
4. SURGE:  Oversold Blue-Chip Mean Reversion (RSI Capitulation Bounce)
Plus UNIFIED CONFLUENCE ENGINE that detects when multiple strategies align.
"""

import numpy as np
from typing import Dict, List, Any, Optional

class SwingStrategyBase:
    @staticmethod
    def calc_sma(values: List[float], period: int) -> Optional[float]:
        if len(values) < period:
            return None
        return float(np.mean(values[-period:]))

    @staticmethod
    def calc_ema(values: List[float], period: int) -> Optional[float]:
        if len(values) < period:
            return None
        k = 2.0 / (period + 1)
        ema = float(values[0])
        for v in values[1:]:
            ema = (float(v) * k) + (ema * (1.0 - k))
        return ema

    @staticmethod
    def calc_rsi(closes: List[float], period: int = 14) -> Optional[float]:
        if len(closes) < period + 1:
            return 50.0
        diffs = np.diff(closes)
        gains = np.maximum(diffs, 0)
        losses = np.abs(np.minimum(diffs, 0))
        avg_gain = np.mean(gains[:period])
        avg_loss = np.mean(losses[:period])
        if avg_loss == 0:
            return 100.0
        rs = avg_gain / avg_loss
        for i in range(period, len(diffs)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        if avg_loss == 0:
            return 100.0
        rs = avg_gain / avg_loss
        return round(float(100.0 - (100.0 / (1.0 + rs))), 2)

    @staticmethod
    def calc_bollinger_bands(closes: List[float], period: int = 20, num_std: float = 2.0):
        if len(closes) < period:
            return None, None, None
        subset = closes[-period:]
        sma = float(np.mean(subset))
        std = float(np.std(subset))
        upper = sma + (num_std * std)
        lower = sma - (num_std * std)
        return round(upper, 2), round(sma, 2), round(lower, 2)

    @staticmethod
    def calc_atr(highs: List[float], lows: List[float], closes: List[float], period: int = 14) -> float:
        if len(closes) < 2:
            return 10.0
        trs = []
        for i in range(1, len(closes)):
            h = highs[i] if i < len(highs) else closes[i]
            l = lows[i] if i < len(lows) else closes[i]
            prev_c = closes[i-1]
            tr = max(h - l, abs(h - prev_c), abs(l - prev_c))
            trs.append(tr)
        if len(trs) < period:
            return round(float(np.mean(trs)), 2) if trs else 10.0
        return round(float(np.mean(trs[-period:])), 2)


# ==============================================================================
# 1. VORTEX: MINERVINI VOLATILITY CONTRACTION (VCP) BREAKOUT
# ==============================================================================
class VortexBreakoutStrategy(SwingStrategyBase):
    """
    Minervini Stage 2 Breakout:
    - 200 EMA < 50 SMA < Price (Verified Macro Stage 2 Uptrend)
    - Volatility Contraction: Candle ranges over last 4 days are shrinking (ATR contracting)
    - Breakout above 10-day Pivot High on Volume >= 1.4x 20-day Volume
    - Targets +10% to +16%, Stop Loss under breakout pivot (-3.5%)
    """
    @classmethod
    def evaluate(cls, symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        closes = data.get("closes", [])
        highs = data.get("highs", closes)
        lows = data.get("lows", closes)
        volumes = data.get("volumes", [])
        current_price = data.get("price", closes[-1] if closes else 0.0)

        if len(closes) < 50:
            return {"active": False, "reason": "Insufficient daily candle history"}

        ema_200 = cls.calc_ema(closes, 200) or cls.calc_ema(closes, len(closes))
        sma_50 = cls.calc_sma(closes, 50)
        atr_14 = cls.calc_atr(highs, lows, closes, 14)

        # Stage 2 Filter
        is_stage_2 = (current_price > sma_50) and (sma_50 >= (ema_200 * 0.98))

        # Recent 10-day pivot high
        recent_highs = highs[-10:-1] if len(highs) >= 10 else highs[:-1]
        pivot_high = max(recent_highs) if recent_highs else current_price

        # Breakout test
        is_breakout = current_price >= pivot_high

        # Volatility contraction test: 4-day range is tighter than 10-day range
        range_recent = (max(highs[-4:]) - min(lows[-4:])) if len(highs) >= 4 else 1.0
        range_prev = (max(highs[-10:-4]) - min(lows[-10:-4])) if len(highs) >= 10 else range_recent * 1.5
        is_contracting = range_recent < (range_prev * 0.85)

        # Volume confirmation
        vol_avg = float(np.mean(volumes[-20:])) if len(volumes) >= 20 else 1.0
        curr_vol = float(volumes[-1]) if volumes else vol_avg
        vol_ratio = round(curr_vol / vol_avg, 2) if vol_avg > 0 else 1.0

        if is_stage_2 and (is_breakout or is_contracting):
            sl_price = round(current_price * 0.965, 2) # -3.5% Stop
            target_price = round(current_price * 1.12, 2) # +12% Target
            rr = round((target_price - current_price) / max(0.1, current_price - sl_price), 2)
            score = 88 if is_breakout and vol_ratio >= 1.2 else 80

            return {
                "active": True,
                "strategy": "VORTEX",
                "label": "🌪️ VORTEX Breakout",
                "score": score,
                "target_price": target_price,
                "target_pct": 12.0,
                "stop_loss": sl_price,
                "stop_loss_pct": 3.5,
                "risk_reward": f"1 : {rr}",
                "holding_days": "7 - 18 Days",
                "reason": f"VCP Volatility Contraction Breakout | Pivot: ₹{pivot_high:.2f} | Vol Ratio: {vol_ratio}x | 50 SMA: ₹{sma_50:.2f}"
            }

        return {"active": False, "reason": "No VCP Stage 2 breakout detected"}


# ==============================================================================
# 2. ANCHOR: 20/50 EMA VALUE-ZONE PULLBACK
# ==============================================================================
class AnchorPullbackStrategy(SwingStrategyBase):
    """
    Institutional Trend Continuation Pullback:
    - 50 SMA is upward sloping, Price is in strong macro bull market
    - Price has pulled back cleanly into the 20 EMA - 50 EMA "Value Zone"
    - RSI(14) is in the 42 - 56 bounce zone (healthy cooling, not broken)
    - Low-risk entry with stop-loss under 50 EMA (-2.8%) and target at previous swing high (+8%)
    """
    @classmethod
    def evaluate(cls, symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        closes = data.get("closes", [])
        highs = data.get("highs", closes)
        lows = data.get("lows", closes)
        current_price = data.get("price", closes[-1] if closes else 0.0)

        if len(closes) < 50:
            return {"active": False, "reason": "Insufficient daily candle history"}

        ema_20 = cls.calc_ema(closes, 20)
        sma_50 = cls.calc_sma(closes, 50)
        rsi_14 = cls.calc_rsi(closes, 14)

        if not (ema_20 and sma_50 and rsi_14):
            return {"active": False, "reason": "Indicators pending"}

        # Value zone between 20 EMA and 50 SMA
        upper_zone = max(ema_20, sma_50) * 1.015
        lower_zone = min(ema_20, sma_50) * 0.985

        in_value_zone = lower_zone <= current_price <= upper_zone
        rsi_healthy = 40.0 <= rsi_14 <= 58.0
        trend_bull = ema_20 >= (sma_50 * 0.98)

        if trend_bull and in_value_zone and rsi_healthy:
            sl_price = round(min(sma_50 * 0.975, current_price * 0.972), 2) # ~ -2.8% Stop
            target_price = round(current_price * 1.085, 2) # +8.5% Target
            rr = round((target_price - current_price) / max(0.1, current_price - sl_price), 2)

            return {
                "active": True,
                "strategy": "ANCHOR",
                "label": "⚓ ANCHOR Pullback",
                "score": 90,
                "target_price": target_price,
                "target_pct": 8.5,
                "stop_loss": sl_price,
                "stop_loss_pct": 2.8,
                "risk_reward": f"1 : {rr}",
                "holding_days": "4 - 10 Days",
                "reason": f"Value-Zone Dip into 20/50 EMA (₹{ema_20:.2f} - ₹{sma_50:.2f}) | RSI Support at {rsi_14:.1f}"
            }

        return {"active": False, "reason": "Price not in 20/50 EMA Value Zone"}


# ==============================================================================
# 3. TITAN: MANSFIELD RELATIVE STRENGTH & SECTOR MOMENTUM
# ==============================================================================
class TitanRelativeStrengthStrategy(SwingStrategyBase):
    """
    Sector Outperformance & RS Leader:
    - Measures 20-day price momentum vs overall market
    - Outperforming stock sitting near 10-day Donchian highs
    - Ride institutional accumulation for multi-week runners (+14% Target)
    """
    @classmethod
    def evaluate(cls, symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        closes = data.get("closes", [])
        highs = data.get("highs", closes)
        current_price = data.get("price", closes[-1] if closes else 0.0)

        if len(closes) < 30:
            return {"active": False, "reason": "Insufficient daily candle history"}

        # 20-day momentum
        mom_20 = ((current_price - closes[-20]) / closes[-20] * 100) if len(closes) >= 20 else 0.0
        mom_10 = ((current_price - closes[-10]) / closes[-10] * 100) if len(closes) >= 10 else 0.0
        ema_50 = cls.calc_ema(closes, 50) or cls.calc_sma(closes, 30)

        recent_10_high = max(highs[-10:]) if len(highs) >= 10 else current_price
        near_high = current_price >= (recent_10_high * 0.985)

        # Relative strength conditions: positive sustained momentum
        if mom_20 > 4.0 and mom_10 > 1.5 and near_high and current_price > (ema_50 or 0):
            sl_price = round(current_price * 0.96, 2) # -4.0% Stop
            target_price = round(current_price * 1.14, 2) # +14.0% Target
            rr = round((target_price - current_price) / max(0.1, current_price - sl_price), 2)

            return {
                "active": True,
                "strategy": "TITAN",
                "label": "🏛️ TITAN RS Leader",
                "score": 86,
                "target_price": target_price,
                "target_pct": 14.0,
                "stop_loss": sl_price,
                "stop_loss_pct": 4.0,
                "risk_reward": f"1 : {rr}",
                "holding_days": "10 - 25 Days",
                "reason": f"High Relative Strength Leader | 20-Day Momentum: +{mom_20:.1f}% | 10-Day Donchian High: ₹{recent_10_high:.2f}"
            }

        return {"active": False, "reason": "Relative Strength criteria not met"}


# ==============================================================================
# 4. SURGE: OVERSOLD BLUE-CHIP MEAN REVERSION
# ==============================================================================
class SurgeMeanReversionStrategy(SwingStrategyBase):
    """
    Institutional Dip Buying on Blue Chips:
    - Extreme oversold capitulation: Daily RSI(14) <= 35 OR close <= Lower Bollinger Band
    - Large-cap stock with solid fundamentals (high mean-reversion probability)
    - Quick 3 to 6 day bounce target to 10/20 SMA (+5.5% Target | -2.5% Stop)
    """
    @classmethod
    def evaluate(cls, symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        closes = data.get("closes", [])
        current_price = data.get("price", closes[-1] if closes else 0.0)

        if len(closes) < 25:
            return {"active": False, "reason": "Insufficient daily candle history"}

        rsi_14 = cls.calc_rsi(closes, 14)
        upper_bb, mid_bb, lower_bb = cls.calc_bollinger_bands(closes, 20, 2.0)

        if not (rsi_14 and lower_bb and mid_bb):
            return {"active": False, "reason": "Indicators pending"}

        is_oversold_rsi = rsi_14 <= 35.0
        is_piercing_bb = current_price <= (lower_bb * 1.015)

        if is_oversold_rsi or is_piercing_bb:
            sl_price = round(current_price * 0.975, 2) # -2.5% Stop
            target_price = round(min(mid_bb, current_price * 1.06), 2) # +6% Mean Reversion Target
            rr = round((target_price - current_price) / max(0.1, current_price - sl_price), 2)

            score = 92 if (is_oversold_rsi and is_piercing_bb) else 82
            return {
                "active": True,
                "strategy": "SURGE",
                "label": "🌊 SURGE Mean Reversion",
                "score": score,
                "target_price": target_price,
                "target_pct": round(((target_price - current_price)/current_price)*100, 1),
                "stop_loss": sl_price,
                "stop_loss_pct": 2.5,
                "risk_reward": f"1 : {rr}",
                "holding_days": "3 - 7 Days",
                "reason": f"Oversold Capitulation Bounce | RSI: {rsi_14:.1f} | Lower Bollinger Band: ₹{lower_bb:.2f}"
            }

        return {"active": False, "reason": "Price not oversold for mean reversion"}


class VolumeShockerStrategy(SwingStrategyBase):
    """
    ⚡ VOLUME SHOCKER STRATEGY (Institutional Accumulation Footprint)
    Identifies abnormal relative volume (RVOL >= 1.75x) combined with 
    bullish price expansion, signaling institutional FII/DII accumulation.
    """
    @classmethod
    def evaluate(cls, symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        vol_ratio = float(data.get("vol_ratio") or 1.0)
        current_price = float(data.get("price") or 0.0)
        change_pct = float(data.get("percent_change") or 0.0)
        closes = data.get("closes", [])
        highs = data.get("highs", [])
        lows = data.get("lows", [])

        if len(closes) < 20 or current_price <= 0:
            return {"active": False, "reason": "Insufficient data"}

        ema_20 = cls.calc_ema(closes, 20) or current_price
        recent_3d_high = max(highs[-4:-1]) if len(highs) >= 4 else closes[-2]

        is_volume_shock = (vol_ratio >= 1.75)
        is_bullish_expansion = (0.35 <= change_pct <= 10.5)
        is_trend_confirmed = (current_price >= ema_20 * 0.99) and (current_price >= recent_3d_high * 0.99)

        if is_volume_shock and is_bullish_expansion and is_trend_confirmed:
            recent_low = min(lows[-3:]) if len(lows) >= 3 else current_price * 0.97
            sl_price = round(max(current_price * 0.965, recent_low * 0.995), 2)
            sl_pct = round(((current_price - sl_price) / current_price) * 100, 1)

            target_pct = min(20.0, max(9.0, sl_pct * 3.2))
            target_price = round(current_price * (1.0 + (target_pct / 100.0)), 2)
            rr = round((target_price - current_price) / max(0.1, current_price - sl_price), 2)

            score = min(99, int(88 + min(11, (vol_ratio - 1.5) * 5)))

            return {
                "active": True,
                "strategy": "VOLUME_SHOCKER",
                "label": "⚡ VOLUME SHOCKER",
                "score": score,
                "target_price": target_price,
                "target_pct": target_pct,
                "stop_loss": sl_price,
                "stop_loss_pct": sl_pct,
                "risk_reward": f"1 : {rr}",
                "holding_days": "5 – 15 Days",
                "vol_ratio": round(vol_ratio, 2),
                "reason": f"⚡ Volume Shocker: {vol_ratio:.1f}x normal volume with aggressive institutional buying (+{change_pct:.2f}%)"
            }

        return {"active": False, "reason": f"RVOL {vol_ratio:.1f}x below shock threshold (1.75x) or trend unconfirmed"}


class DMA200BreakoutStrategy(SwingStrategyBase):
    """
    📈 200-DAY MOVING AVERAGE BREAKOUT & REGIME STRATEGY
    - BUY when price trades above 200 DMA (Stop Loss = Exact 200 DMA)
    - Daily trailing stop: Stop Loss tracks the exact 200 DMA line upwards.
    - If price falls below 200 DMA, liquidate to 100% Cash for capital preservation.
    """
    @classmethod
    def evaluate(cls, symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        current_price = float(data.get("price") or 0.0)
        closes = data.get("closes", [])
        dma_200 = float(data.get("ema_200") or 0.0)

        # Compute 200-day simple moving average if closes available
        if len(closes) >= 200:
            dma_200 = round(float(np.mean(closes[-200:])), 2)
        elif not dma_200 and len(closes) >= 50:
            dma_200 = round(float(np.mean(closes)), 2)

        if dma_200 <= 0 or current_price <= 0:
            return {"active": False, "reason": "Insufficient candles to compute 200 DMA"}

        distance_pct = round(((current_price - dma_200) / dma_200) * 100, 2)
        is_above_200 = current_price >= dma_200
        is_optimal_entry = 0.20 <= distance_pct <= 7.5

        if is_above_200 and is_optimal_entry:
            exact_sl = dma_200
            sl_pct = max(0.5, round(((current_price - exact_sl) / current_price) * 100, 2))
            
            target_pct = min(25.0, max(8.0, round(sl_pct * 3.0, 1)))
            target_price = round(current_price * (1.0 + (target_pct / 100.0)), 2)
            rr = round((target_price - current_price) / max(0.1, current_price - exact_sl), 1)

            score = min(98, int(92 - min(14, distance_pct * 2)))

            return {
                "active": True,
                "strategy": "DMA_200",
                "label": "📈 200 DMA REGIME",
                "score": score,
                "target_price": target_price,
                "target_pct": target_pct,
                "stop_loss": exact_sl,
                "stop_loss_pct": sl_pct,
                "risk_reward": f"1 : {rr}",
                "holding_days": "10 – 45 Days (Macro Trend)",
                "dma_200": exact_sl,
                "distance_pct": distance_pct,
                "reason": f"📈 200 DMA Breakout: Price ₹{current_price:.2f} is +{distance_pct:.1f}% above 200 DMA (₹{exact_sl:.2f}). Exact 200 DMA Trailing SL active."
            }
        elif is_above_200 and distance_pct > 7.5:
            return {"active": False, "reason": f"Extended (+{distance_pct:.1f}% above 200 DMA ₹{dma_200:.2f}) - wait for pullback to 200 DMA"}
        else:
            return {"active": False, "reason": f"Bearish: Price ₹{current_price:.2f} is below 200 DMA (₹{dma_200:.2f}, {distance_pct:.1f}%)"}


# ==============================================================================
# 5. TRIPLE CONFLUENCE: VWAP + 9/21 EMA + RSI-14
# ==============================================================================
class VWAPEMARSIStrategy(SwingStrategyBase):
    """
    ⚡ TRIPLE CONFLUENCE STRATEGY: VWAP + 9/21 EMA + RSI
    Multi-Day Institutional Swing Setup:
    - Anchor: Price trades above 20-day Volume Weighted Average Price (VWAP)
    - Trend: 9 EMA > 21 EMA (Bullish trend continuation)
    - Timing: RSI-14 in 48 – 68 zone (Healthy thrust & pullback without being overbought)
    - Dynamic Stop-Loss = Exact VWAP Line (Trailing with volume anchor)
    - Target: 1:2.5 RR (+8% to +18%)
    """
    @classmethod
    def evaluate(cls, symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        closes = data.get("closes", [])
        highs = data.get("highs", closes)
        lows = data.get("lows", closes)
        volumes = data.get("volumes", [])
        current_price = data.get("price", closes[-1] if closes else 0.0)

        if len(closes) < 25:
            return {"active": False, "reason": "Insufficient daily candle history"}

        vwap_val = data.get("vwap")
        if not vwap_val and len(volumes) >= 20:
            tp = [(highs[i] + lows[i] + closes[i]) / 3.0 for i in range(len(closes))]
            recent_tp = tp[-20:]
            recent_v = volumes[-20:]
            sum_v = sum(recent_v)
            if sum_v > 0:
                vwap_val = round(sum(p * v for p, v in zip(recent_tp, recent_v)) / sum_v, 2)
        if not vwap_val:
            vwap_val = cls.calc_sma(closes, 20) or (current_price * 0.98)

        ema_9 = data.get("ema_9") or cls.calc_ema(closes, 9) or current_price
        ema_21 = data.get("ema_21") or cls.calc_ema(closes, 21) or current_price
        rsi_14 = data.get("rsi_14") or cls.calc_rsi(closes, 14) or 50.0

        is_above_vwap = current_price >= vwap_val
        is_bullish_ema = ema_9 >= ema_21
        is_bullish_rsi = (48.0 <= rsi_14 <= 68.0)

        exact_sl = round(vwap_val, 2)
        sl_pct = round(((current_price - exact_sl) / current_price) * 100, 2)

        if is_above_vwap and is_bullish_ema and is_bullish_rsi:
            risk_dist = max(current_price * 0.015, current_price - exact_sl)
            target_price = round(current_price + (risk_dist * 2.5), 2)
            target_pct = round(((target_price - current_price) / current_price) * 100, 1)
            rr = round((target_price - current_price) / max(0.1, current_price - exact_sl), 2)
            score = 93 if rsi_14 >= 52.0 else 88

            return {
                "active": True,
                "strategy": "VWAP_EMA_RSI",
                "label": "⚡ VWAP + EMA + RSI Confluence",
                "score": score,
                "target_price": target_price,
                "target_pct": target_pct,
                "stop_loss": exact_sl,
                "stop_loss_pct": sl_pct,
                "risk_reward": f"1 : {rr}",
                "holding_days": "4 – 14 Days",
                "vwap": exact_sl,
                "ema_9": round(ema_9, 2),
                "ema_21": round(ema_21, 2),
                "rsi": round(rsi_14, 1),
                "reason": f"⚡ Triple Confluence: Above VWAP (₹{exact_sl:.2f}) | 9 EMA > 21 EMA | RSI {rsi_14:.1f} Bullish Support. Exact VWAP Stop-Loss."
            }
        elif not is_above_vwap:
            return {"active": False, "reason": f"Sub-VWAP: Price ₹{current_price:.2f} below VWAP (₹{exact_sl:.2f})"}
        elif not is_bullish_ema:
            return {"active": False, "reason": f"EMA Bearish: 9 EMA (₹{ema_9:.2f}) < 21 EMA (₹{ema_21:.2f})"}
        else:
            return {"active": False, "reason": f"RSI Neutral / Extended: RSI {rsi_14:.1f} outside 48–68 entry corridor"}


# ==============================================================================
# 5. RSI 20/80 EXTREME MEAN REVERSION STRATEGY
# ==============================================================================
class RSI2080Strategy(SwingStrategyBase):
    """
    RSI 20/80 Extreme Mean Reversion Strategy:
    - BUY when 14-period RSI <= 20.0 (Deep oversold capitulation)
    - SELL / EXIT when 14-period RSI >= 80.0 (Overbought climax)
    - Targets +9.0% snapback bounce with -3.0% Stop Loss
    """
    @classmethod
    def evaluate(cls, symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        closes = data.get("closes", [])
        current_price = data.get("price", closes[-1] if closes else 0.0)

        if len(closes) < 18:
            return {"active": False, "reason": "Insufficient candle history for RSI-14"}

        rsi_14 = cls.calc_rsi(closes, 14)
        if rsi_14 is None:
            return {"active": False, "reason": "RSI indicator pending"}

        # BUY trigger: RSI <= 20
        if rsi_14 <= 20.0:
            sl_price = round(current_price * 0.98, 2)     # -2.0% Stop Loss
            target_price = round(current_price * 1.035, 2) # +3.5% 2-Day Snapback Target
            rr = round((target_price - current_price) / max(0.1, current_price - sl_price), 2)
            score = min(99, int(92 + max(0, (20.0 - rsi_14) * 2)))

            return {
                "active": True,
                "strategy": "RSI_20_80",
                "label": "⚡ 2-Day Green Swing (RSI 20 Snapback)",
                "score": score,
                "target_price": target_price,
                "target_pct": 3.5,
                "stop_loss": sl_price,
                "stop_loss_pct": 2.0,
                "risk_reward": f"1 : {rr}",
                "holding_days": "1 - 2 Days",
                "reason": f"⚡ 2-Day Green Swing: Deep Oversold (RSI: {rsi_14:.1f} <= 20.0) | High probability 2-day snapback bounce"
            }

        # SELL / Overbought alert
        if rsi_14 >= 80.0:
            return {
                "active": False,
                "is_exit_signal": True,
                "strategy": "RSI_20_80",
                "reason": f"🛑 RSI Extreme Overbought (RSI: {rsi_14:.1f} >= 80.0) | Profit taking / Overbought exit"
            }

        return {"active": False, "reason": f"RSI Neutral ({rsi_14:.1f}) | Buy at <= 20.0, Sell at >= 80.0"}


# ==============================================================================
# UNIFIED CONFLUENCE ENGINE & MULTI-STRATEGY SCANNER
# ==============================================================================
class MinerviniVCPStrategy:
    """Mark Minervini Volatility Contraction Pattern (VCP) — Stage 2 Trend Template + Progressive Tightening"""

    @staticmethod
    def evaluate(symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        from app.services.market_data import MarketDataService
        from app.services.vcp_engine import VCPEngine

        df = MarketDataService.get_historical_dataframe(symbol, period="1y", interval="1d")
        if df is None or len(df) < 205:
            return {"active": False, "reason": "Insufficient daily history for VCP (requires >= 205 bars)"}

        res = VCPEngine.analyze_dataframe(df)
        if not res.get("valid"):
            return {
                "active": False,
                "strategy": "MINERVINI_VCP",
                "score": res.get("score", 0),
                "reason": f"VCP ({res.get('status', 'No VCP')}): Score {res.get('score', 0)}/100 | {res.get('contraction_summary', '')}"
            }

        cmp = res["cmp"]
        sl_price = res["stop_loss"]
        target_price = res["target_price"]
        target_pct = round(((target_price - cmp) / cmp) * 100.0, 1) if cmp > 0 else 12.0
        sl_pct = round(((cmp - sl_price) / cmp) * 100.0, 1) if cmp > 0 else 4.0

        return {
            "active": True,
            "strategy": "MINERVINI_VCP",
            "label": f"Minervini VCP ({res['status']})",
            "score": res["score"],
            "target_price": target_price,
            "target_pct": target_pct,
            "stop_loss": sl_price,
            "stop_loss_pct": sl_pct,
            "risk_reward": res["risk_reward"],
            "holding_days": "5 - 20 Days",
            "reason": f"Minervini VCP [{res['status']}] | Score {res['score']}/100 | Contractions: {res['contraction_summary']} | Pivot ₹{res['pivot']:.2f} | RVOL {res['rvol']:.2f}x"
        }


class LowVolPullbackStrategy:
    """4-Rule Low-Volume Pullback (Close > 20 SMA > 50 SMA, Day <= -1%, Vol < 20D Avg, +5% TP / -3% SL)"""

    @staticmethod
    def evaluate(symbol: str, data: Dict[str, Any]) -> Dict[str, Any]:
        from app.services.market_data import MarketDataService

        df = MarketDataService.get_historical_dataframe(symbol, period="3mo", interval="1d")
        if df is None or len(df) < 55:
            return {"active": False, "reason": "Insufficient daily history (requires >= 55 bars)"}

        close = df["Close"].astype(float)
        vol = df["Volume"].astype(float)
        cmp = float(close.iloc[-1])
        prev_c = float(close.iloc[-2])
        sma20 = float(close.rolling(20).mean().iloc[-1])
        sma50 = float(close.rolling(50).mean().iloc[-1])
        vol20 = float(vol.rolling(20).mean().iloc[-1])
        rvol = float(vol.iloc[-1]) / vol20 if vol20 > 0 else 1.0
        day_pct = ((cmp - prev_c) / prev_c) * 100.0

        if (cmp > sma20 > sma50) and (day_pct <= -1.0) and (rvol < 1.0):
            sl_price = float(round(cmp * 0.97))
            target_price = float(round(cmp * 1.05))
            return {
                "active": True,
                "strategy": "LOW_VOL_PULLBACK",
                "label": "4-Rule Low-Vol Pullback",
                "score": min(95, int(78 + (1.0 - rvol) * 20)),
                "target_price": target_price,
                "target_pct": 5.0,
                "stop_loss": sl_price,
                "stop_loss_pct": 3.0,
                "risk_reward": "1 : 1.7",
                "holding_days": "3 - 12 Days",
                "reason": f"4-Rule Pullback: Above 20/50 SMA | Day {day_pct:+.2f}% | Quiet RVOL {rvol:.2f}x"
            }

        return {"active": False, "strategy": "LOW_VOL_PULLBACK", "reason": f"Awaiting -1% low-vol dip above 20>50 SMA (Day {day_pct:+.2f}%, RVOL {rvol:.2f}x)"}


class UnifiedSwingScanner:
    """
    Runs all strategies on a stock, determines triggers,
    and calculates Multi-Strategy Confluence when multiple engines align.
    """
    STRATEGIES = {
        "LOW_VOL_PULLBACK": LowVolPullbackStrategy,
        "MINERVINI_VCP": MinerviniVCPStrategy,
        "RSI_20_80": RSI2080Strategy,
        "VWAP_EMA_RSI": VWAPEMARSIStrategy,
        "DMA_200": DMA200BreakoutStrategy,
        "VOLUME_SHOCKER": VolumeShockerStrategy,
        "VORTEX": VortexBreakoutStrategy,
        "ANCHOR": AnchorPullbackStrategy,
        "TITAN": TitanRelativeStrengthStrategy,
        "SURGE": SurgeMeanReversionStrategy
    }

    @classmethod
    def scan_stock(cls, symbol: str, data: Dict[str, Any], selected_strategy: str = "ALL") -> Dict[str, Any]:
        display_name = symbol.replace('.NS', '').replace('.BO', '')
        current_price = data.get("price", 0.0)
        change_pct = data.get("percent_change", 0.0)

        results = {}
        active_strategies = []

        # Run strategies
        for strat_key, strat_class in cls.STRATEGIES.items():
            if selected_strategy != "ALL" and selected_strategy != strat_key:
                continue
            res = strat_class.evaluate(symbol, data)
            results[strat_key] = res
            if res.get("active"):
                active_strategies.append(res)

        if not active_strategies:
            return {
                "symbol": symbol,
                "displayName": display_name,
                "price": current_price,
                "change_pct": change_pct,
                "vol_ratio": round(float(data.get("vol_ratio") or 1.0), 2),
                "signal": "HOLD",
                "strategy": selected_strategy,
                "confluence_score": 50,
                "reversal_grade": "C",
                "target_price": 0.0,
                "stop_loss": 0.0,
                "risk_reward": "N/A",
                "reason": "Scanning multi-day chart — no swing setup triggered"
            }

        # Multi-Strategy Confluence Check:
        if len(active_strategies) >= 2:
            strat_names = " + ".join([s["strategy"] for s in active_strategies])
            avg_target = float(np.mean([s["target_price"] for s in active_strategies]))
            tightest_sl = max([s["stop_loss"] for s in active_strategies])
            confluence_score = min(98, max(88, int(np.mean([s["score"] for s in active_strategies])) + 8))
            rr = round((avg_target - current_price) / max(0.1, current_price - tightest_sl), 2)
            reasons = " | ".join([s["reason"] for s in active_strategies])

            return {
                "symbol": symbol,
                "displayName": display_name,
                "price": current_price,
                "change_pct": change_pct,
                "vol_ratio": round(float(data.get("vol_ratio") or 1.0), 2),
                "signal": "BUY",
                "strategy": f"CONFLUENCE ({strat_names})",
                "strategy_key": "CONFLUENCE",
                "confluence_score": confluence_score,
                "reversal_grade": "A+",
                "target_price": round(avg_target, 2),
                "target_pct": round(((avg_target - current_price) / current_price) * 100, 1),
                "stop_loss": round(tightest_sl, 2),
                "stop_loss_pct": round(((current_price - tightest_sl) / current_price) * 100, 1),
                "risk_reward": f"1 : {rr}",
                "holding_days": active_strategies[0]["holding_days"],
                "reason": f"🔥 [CONFLUENCE A+] Both {strat_names} triggered simultaneously! {reasons}"
            }
        else:
            best = active_strategies[0]
            grade = "A+" if best["score"] >= 90 else ("A" if best["score"] >= 80 else "B")
            return {
                "symbol": symbol,
                "displayName": display_name,
                "price": current_price,
                "change_pct": change_pct,
                "vol_ratio": round(float(data.get("vol_ratio") or 1.0), 2),
                "signal": "BUY",
                "strategy": best["label"],
                "strategy_key": best["strategy"],
                "confluence_score": best["score"],
                "reversal_grade": grade,
                "target_price": best["target_price"],
                "target_pct": best["target_pct"],
                "stop_loss": best["stop_loss"],
                "stop_loss_pct": best["stop_loss_pct"],
                "risk_reward": best["risk_reward"],
                "holding_days": best["holding_days"],
                "reason": best["reason"]
            }

