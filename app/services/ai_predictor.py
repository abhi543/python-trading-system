import time
import math
import numpy as np
import pandas as pd


class AIFuturePredictor:
    """
    Pure-NumPy Walk-Forward AI Future Price & Direction Predictor (Vercel-safe).
    Trains an L2-regularized Ridge Regression + calibrated probability model
    on recent 5m intraday OHLCV bars to forecast the next 30-60 minutes.
    """

    _CACHE = {}
    _CACHE_TTL = 45.0

    FEATURE_NAMES = [
        "1-Bar Momentum",
        "15m Momentum",
        "30m Momentum",
        "60m Momentum",
        "EMA-9 Distance",
        "EMA-21 Distance",
        "VWAP Distance",
        "RSI-14 Z-Score",
        "Bollinger %B",
        "ATR Volatility",
        "Volume Surge",
        "Candle Pressure",
    ]

    @staticmethod
    def _build_features(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        close = df["Close"].astype(float).values
        high = df["High"].astype(float).values
        low = df["Low"].astype(float).values
        vol = df["Volume"].astype(float).values

        s_close = pd.Series(close)
        s_high = pd.Series(high)
        s_low = pd.Series(low)
        s_vol = pd.Series(vol)

        # Stationary log returns
        log_c = np.log(np.maximum(close, 1e-6))
        r1 = pd.Series(log_c).diff(1).fillna(0.0).values
        r3 = pd.Series(log_c).diff(3).fillna(0.0).values
        r6 = pd.Series(log_c).diff(6).fillna(0.0).values
        r12 = pd.Series(log_c).diff(12).fillna(0.0).values

        # Moving averages & rolling VWAP distances
        ema9 = s_close.ewm(span=9, adjust=False).mean().values
        ema21 = s_close.ewm(span=21, adjust=False).mean().values
        dist_ema9 = (close - ema9) / np.maximum(ema9, 1e-6)
        dist_ema21 = (close - ema21) / np.maximum(ema21, 1e-6)

        tp = (high + low + close) / 3.0
        pv = pd.Series(tp * vol).rolling(24, min_periods=1).sum().values
        vs = s_vol.rolling(24, min_periods=1).sum().values
        vwap = np.where(vs > 0, pv / np.maximum(vs, 1e-6), close)
        dist_vwap = (close - vwap) / np.maximum(vwap, 1e-6)

        # RSI-14 centered to [-1, 1]
        delta = s_close.diff()
        gain = delta.clip(lower=0).rolling(14, min_periods=1).mean()
        loss = (-delta.clip(upper=0)).rolling(14, min_periods=1).mean()
        rs = gain / loss.replace(0, np.nan)
        rsi = (100.0 - (100.0 / (1.0 + rs))).fillna(50.0).values
        rsi_z = (rsi - 50.0) / 25.0

        # Bollinger %B (20-bar)
        sma20 = s_close.rolling(20, min_periods=1).mean().values
        std20 = s_close.rolling(20, min_periods=1).std().fillna(0.0).values
        bb_b = (close - sma20) / np.maximum(2.0 * std20, close * 0.002)

        # ATR-14 %
        prev_c = s_close.shift(1).fillna(s_close.iloc[0]).values
        tr = np.maximum(high - low, np.maximum(np.abs(high - prev_c), np.abs(low - prev_c)))
        atr14 = pd.Series(tr).rolling(14, min_periods=1).mean().values
        atr_pct = atr14 / np.maximum(close, 1e-6)

        # Volume surge z-score
        vol_ma = s_vol.rolling(20, min_periods=1).mean().values
        vol_ratio = np.log1p(vol / np.maximum(vol_ma, 1.0)) - math.log(2.0)

        # Candle pressure: close position inside bar range [-1, 1]
        bar_range = np.maximum(high - low, close * 0.0005)
        pressure = ((close - low) / bar_range) * 2.0 - 1.0

        X = np.column_stack([
            r1, r3, r6, r12,
            dist_ema9, dist_ema21, dist_vwap,
            rsi_z, bb_b, atr_pct,
            vol_ratio, pressure,
        ])
        X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
        return X, atr_pct

    @staticmethod
    def _fit_ridge(X_train: np.ndarray, y_train: np.ndarray, l2: float = 12.0):
        mean = X_train.mean(axis=0)
        std = X_train.std(axis=0)
        std = np.where(std < 1e-6, 1.0, std)
        Xn = np.clip((X_train - mean) / std, -4.0, 4.0)

        # Add bias column
        Xb = np.column_stack([np.ones(len(Xn)), Xn])
        reg = np.eye(Xb.shape[1]) * l2
        reg[0, 0] = 0.0  # Do not penalize intercept
        w = np.linalg.solve(Xb.T @ Xb + reg, Xb.T @ y_train)
        return w, mean, std

    @staticmethod
    def _predict_ridge(X: np.ndarray, w: np.ndarray, mean: np.ndarray, std: np.ndarray) -> np.ndarray:
        Xn = np.clip((X - mean) / std, -4.0, 4.0)
        Xb = np.column_stack([np.ones(len(Xn)), Xn])
        return Xb @ w

    @classmethod
    def predict_intraday(cls, symbol: str, horizon_bars: int = 6, df: pd.DataFrame = None) -> dict:
        """
        Predicts future price over `horizon_bars` x 5m bars (default 6 bars = 30 min).
        """
        sym = symbol.strip().upper()
        horizon_bars = max(3, min(12, int(horizon_bars or 6)))
        cache_key = (sym, horizon_bars)
        now = time.time()
        if df is None and cache_key in cls._CACHE:
            cached_ts, cached_val = cls._CACHE[cache_key]
            if now - cached_ts < cls._CACHE_TTL:
                return cached_val

        if df is None:
            from app.services.market_data import MarketDataService
            df = MarketDataService.get_historical_dataframe(sym, period="5d", interval="5m")
            if df is None or len(df) < 60:
                # Fallback to 15m over 1mo if 5m is sparse
                df = MarketDataService.get_historical_dataframe(sym, period="1mo", interval="15m")

        if df is None or len(df) < 50:
            return {"symbol": sym, "error": "Insufficient intraday bars for AI prediction"}

        closes = df["Close"].astype(float).values
        current_price = float(closes[-1])
        X, atr_pct = cls._build_features(df)

        # Online self-learning calibration from verified past predictions
        from app.services.ai_prediction_learner import AIPredictionLearner
        cal = AIPredictionLearner.get_calibration(sym)
        feature_scales = cal.get("feature_scales")
        if feature_scales is not None and len(feature_scales) == X.shape[1]:
            X = X * feature_scales

        # Future return target: log(Close[t + H] / Close[t])
        n = len(closes)
        y = np.zeros(n)
        for i in range(n - horizon_bars):
            y[i] = math.log(max(closes[i + horizon_bars], 1e-6) / max(closes[i], 1e-6))

        warmup = 25
        usable_end = n - horizon_bars
        if usable_end - warmup < 25:
            return {"symbol": sym, "error": "Insufficient labeled history for AI validation"}

        # Walk-forward OOS validation on the last `val_size` labeled bars
        val_size = min(24, max(10, (usable_end - warmup) // 4))
        split = usable_end - val_size
        w_val, m_val, s_val = cls._fit_ridge(X[warmup:split], y[warmup:split], l2=15.0)
        oos_preds = cls._predict_ridge(X[split:usable_end], w_val, m_val, s_val)
        oos_actual = y[split:usable_end]

        nonzero = np.abs(oos_actual) > 1e-5
        if np.any(nonzero):
            oos_hits = np.mean((oos_preds[nonzero] > 0) == (oos_actual[nonzero] > 0))
        else:
            oos_hits = 0.50
        oos_acc_pct = round(float(oos_hits) * 100.0, 1)
        resid_std = float(np.std(oos_actual - oos_preds))
        resid_std = max(resid_std, float(atr_pct[-1]) * math.sqrt(horizon_bars) * 0.5, 0.0025)

        # Final fit on all available labeled bars up to `usable_end`
        w_live, m_live, s_live = cls._fit_ridge(X[warmup:usable_end], y[warmup:usable_end], l2=15.0)
        x_latest = X[-1:]
        pred_log_ret = float(cls._predict_ridge(x_latest, w_live, m_live, s_live)[0])

        # Clamp extreme outliers to +/- 3.5% for intraday stability and apply learned bias correction
        pred_log_ret = max(-0.035, min(0.035, pred_log_ret))
        raw_ret_pct = (math.exp(pred_log_ret) - 1.0) * 100.0
        bias_pct = float(cal.get("bias_pct", 0.0) or 0.0)
        pred_ret_pct = round(max(-3.5, min(3.5, raw_ret_pct - bias_pct)), 2)
        pred_log_ret = math.log(max(1.0 + pred_ret_pct / 100.0, 0.90))
        predicted_price = round(current_price * math.exp(pred_log_ret), 2)

        low_band = round(current_price * math.exp(pred_log_ret - resid_std), 2)
        high_band = round(current_price * math.exp(pred_log_ret + resid_std), 2)

        # Calibrated direction probability via normal CDF / logistic approximation
        z_score = pred_log_ret / max(resid_std, 1e-4)
        prob_up = 1.0 / (1.0 + math.exp(-1.7 * z_score))
        prob_up_pct = round(prob_up * 100.0, 1)
        prob_down_pct = round((1.0 - prob_up) * 100.0, 1)

        # Top feature drivers for explainability
        xn_latest = np.clip((x_latest[0] - m_live) / s_live, -4.0, 4.0)
        contribs = w_live[1:] * xn_latest
        top_idx = np.argsort(np.abs(contribs))[::-1][:3]
        top_drivers = []
        for idx in top_idx:
            sign = "+" if contribs[idx] >= 0 else "-"
            top_drivers.append(f"{cls.FEATURE_NAMES[idx]} ({sign})")

        # Confidence score combines OOS hit rate + signal magnitude, scaled by live prediction accuracy
        edge_score = min(40.0, abs(z_score) * 28.0)
        oos_score = max(0.0, min(60.0, (oos_acc_pct - 40.0) * 1.6))
        conf_mult = float(cal.get("confidence_multiplier", 1.0) or 1.0)
        confidence_score = round(min(98.0, max(15.0, (edge_score + oos_score) * conf_mult)), 1)

        # Trade decision
        direction = "NEUTRAL"
        signal = "HOLD"
        if not cal.get("block_trade", False):
            if pred_ret_pct >= 0.45 and prob_up_pct >= 58.0 and oos_acc_pct >= 52.0:
                direction = "BULLISH"
                signal = "BUY"
            elif pred_ret_pct <= -0.45 and prob_down_pct >= 58.0 and oos_acc_pct >= 52.0:
                direction = "BEARISH"
                signal = "SHORT"
        if signal == "HOLD":
            if pred_ret_pct > 0.15:
                direction = "BULLISH"
            elif pred_ret_pct < -0.15:
                direction = "BEARISH"

        # Dynamic rounded SL & TP anchored to predicted move & residual volatility
        risk_pct = max(0.6, min(1.2, round(resid_std * 100.0 * 0.9, 2)))
        reward_pct = max(risk_pct * 2.0, min(3.0, abs(pred_ret_pct) * 1.35))
        if signal == "SHORT":
            stop_loss = float(round(current_price * (1.0 + risk_pct / 100.0)))
            take_profit = float(round(current_price * (1.0 - reward_pct / 100.0)))
        else:
            stop_loss = float(round(current_price * (1.0 - risk_pct / 100.0)))
            take_profit = float(round(current_price * (1.0 + reward_pct / 100.0)))

        horizon_minutes = horizon_bars * 5
        reason = (
            f"AI {horizon_minutes}m Forecast: {pred_ret_pct:+.2f}% (Target ₹{predicted_price:,.2f}) | "
            f"Prob Up {prob_up_pct:.0f}% | OOS Acc {oos_acc_pct:.0f}% | Drivers: {', '.join(top_drivers[:2])}"
        )

        result = {
            "symbol": sym,
            "current_price": round(current_price, 2),
            "predicted_price": predicted_price,
            "predicted_return_pct": pred_ret_pct,
            "low_band": low_band,
            "high_band": high_band,
            "horizon_bars": horizon_bars,
            "horizon_minutes": horizon_minutes,
            "prob_up": prob_up_pct,
            "prob_down": prob_down_pct,
            "direction": direction,
            "signal": signal,
            "oos_accuracy_pct": oos_acc_pct,
            "confidence_score": confidence_score,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "top_drivers": top_drivers,
            "reason": reason,
            "bars_trained": int(usable_end - warmup),
        }

        if df is not None and len(cls._CACHE) < 250:
            cls._CACHE[cache_key] = (now, result)
        AIPredictionLearner.log_prediction(result)
        return result
