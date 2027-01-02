import logging
import json
from datetime import datetime, timedelta, timezone
import numpy as np


class AIPredictionLearner:
    """
    Logs AI Future Predictions, auto-verifies actual outcomes after the forecast
    horizon elapses, and feeds per-stock hit rate, bias, and driver weights back
    into AIFuturePredictor.
    """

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
    def log_prediction(pred: dict):
        if not pred or "error" in pred:
            return
        try:
            from app import db
            from app.models.trading import AIPredictionLog

            sym = pred["symbol"]
            horizon_min = int(pred.get("horizon_minutes", 30))
            now = datetime.now(timezone.utc)
            cutoff = now - timedelta(minutes=15)

            recent = (
                AIPredictionLog.query.filter(
                    AIPredictionLog.symbol == sym,
                    AIPredictionLog.horizon_minutes == horizon_min,
                    AIPredictionLog.created_at >= cutoff,
                )
                .first()
            )
            if recent:
                return

            rec = AIPredictionLog(
                symbol=sym,
                horizon_minutes=horizon_min,
                entry_price=float(pred["current_price"]),
                predicted_price=float(pred["predicted_price"]),
                predicted_return_pct=float(pred["predicted_return_pct"]),
                prob_up=float(pred.get("prob_up", 50.0)),
                signal=str(pred.get("signal", "HOLD")),
                top_drivers=json.dumps(pred.get("top_drivers", [])),
                created_at=now,
                verify_after=now + timedelta(minutes=horizon_min),
                verified=False,
            )
            db.session.add(rec)
            db.session.commit()
        except Exception as e:
            try:
                from app import db
                db.session.rollback()
            except Exception as rb_err:
                logging.getLogger(__name__).warning("Rollback failed after log_prediction error: %s", rb_err)
            logging.getLogger(__name__).warning("AIPredictionLearner.log_prediction failed: %s", e)

    @staticmethod
    def verify_due_predictions(limit: int = 100) -> int:
        verified_count = 0
        try:
            from sqlalchemy import text
            from app import db
            from app.models.data_engineering import HistoricalCandle
            from app.models.trading import AIPredictionLog
            from app.services.market_data import MarketDataService

            now = datetime.now(timezone.utc)
            due = (
                AIPredictionLog.query.filter(
                    AIPredictionLog.verified == False,  # noqa: E712
                    AIPredictionLog.verify_after <= now,
                )
                .order_by(AIPredictionLog.verify_after.asc())
                .limit(limit)
                .all()
            )
            if not due:
                return 0

            # Build exact timestamp-matched actual prices from saved 5m candles (PostgreSQL fast path, ORM fallback)
            candle_map: dict[int, float] = {}
            bind = db.session.get_bind()
            if bind is not None and bind.dialect.name == "postgresql":
                ids = [r.id for r in due]
                rows = db.session.execute(
                    text("""
                        SELECT p.id, c.close
                        FROM ai_prediction_logs p
                        JOIN LATERAL (
                            SELECT hc.close
                            FROM historical_candles hc
                            WHERE hc.symbol = p.symbol
                              AND hc.timeframe = '5m'
                              AND hc.timestamp_utc >= p.verify_after
                              AND hc.timestamp_utc <= p.verify_after + INTERVAL '15 minutes'
                            ORDER BY hc.timestamp_utc ASC
                            LIMIT 1
                        ) c ON true
                        WHERE p.id = ANY(:ids)
                    """),
                    {"ids": ids},
                ).fetchall()
                candle_map = {int(r[0]): float(r[1]) for r in rows if r[1] is not None}
            else:
                for rec in due:
                    va = rec.verify_after
                    if va is None:
                        continue
                    c_row = (
                        HistoricalCandle.query.filter(
                            HistoricalCandle.symbol == rec.symbol,
                            HistoricalCandle.timeframe == "5m",
                            HistoricalCandle.timestamp_utc >= va,
                            HistoricalCandle.timestamp_utc <= va + timedelta(minutes=15),
                        )
                        .order_by(HistoricalCandle.timestamp_utc.asc())
                        .first()
                    )
                    if c_row and c_row.close is not None:
                        candle_map[rec.id] = float(c_row.close)

            price_cache: dict[str, float | None] = {}
            for rec in due:
                if not rec.entry_price or rec.entry_price <= 0:
                    continue

                actual_price = candle_map.get(rec.id)
                if actual_price is None:
                    # Only fall back to live quote if freshly due (<= 20 min past verify_after) to avoid stale distortion
                    va = rec.verify_after
                    if va is not None:
                        va_utc = va if va.tzinfo is not None else va.replace(tzinfo=timezone.utc)
                        if (now - va_utc).total_seconds() > 1200:
                            continue
                    if rec.symbol not in price_cache:
                        q = MarketDataService.get_quote(rec.symbol)
                        price_cache[rec.symbol] = float(q["price"]) if q and "price" in q else None
                    actual_price = price_cache.get(rec.symbol)

                if not actual_price:
                    continue

                actual_ret_pct = ((actual_price - rec.entry_price) / rec.entry_price) * 100.0
                pred_ret = float(rec.predicted_return_pct or 0.0)
                if abs(pred_ret) < 0.05:
                    dir_ok = abs(actual_ret_pct) < 0.35
                else:
                    dir_ok = (pred_ret > 0 and actual_ret_pct > 0) or (pred_ret < 0 and actual_ret_pct < 0)

                rec.actual_price = round(actual_price, 2)
                rec.actual_return_pct = round(actual_ret_pct, 3)
                rec.direction_correct = bool(dir_ok)
                rec.error_pct = round(abs(pred_ret - actual_ret_pct), 3)
                rec.verified = True
                verified_count += 1

            if verified_count > 0:
                db.session.commit()
        except Exception as e:
            try:
                from app import db
                db.session.rollback()
            except Exception as rb_err:
                logging.getLogger(__name__).warning("Rollback failed after verify_due_predictions error: %s", rb_err)
            logging.getLogger(__name__).warning("AIPredictionLearner.verify_due_predictions failed: %s", e)
        return verified_count

    @classmethod
    def get_calibration(cls, symbol: str) -> dict:
        default_scales = np.ones(len(cls.FEATURE_NAMES), dtype=float)
        default_res = {
            "bias_pct": 0.0,
            "confidence_multiplier": 1.0,
            "block_trade": False,
            "sym_hit_rate": None,
            "sym_verified": 0,
            "feature_scales": default_scales,
        }
        try:
            from app.models.trading import AIPredictionLog

            rows = (
                AIPredictionLog.query.filter(AIPredictionLog.verified == True)  # noqa: E712
                .order_by(AIPredictionLog.created_at.desc())
                .limit(200)
                .all()
            )
            if not rows:
                return default_res

            # 1. Per-symbol hit rate & rolling bias
            sym_rows = [r for r in rows if r.symbol == symbol][:25]
            sym_verified = len(sym_rows)
            bias_pct = 0.0
            conf_mult = 1.0
            block_trade = False
            sym_hit_rate = None

            if sym_verified >= 3:
                sym_hits = sum(1 for r in sym_rows if r.direction_correct)
                sym_hit_rate = round((sym_hits / sym_verified) * 100.0, 1)
                bias_pct = float(np.mean([(r.predicted_return_pct - r.actual_return_pct) for r in sym_rows]))
                bias_pct = max(-0.8, min(0.8, bias_pct * 0.5))
                if sym_hit_rate < 42.0 and sym_verified >= 5:
                    conf_mult = 0.72
                    block_trade = True
                elif sym_hit_rate < 50.0:
                    conf_mult = 0.86
                elif sym_hit_rate >= 62.0:
                    conf_mult = 1.08

            # 2. Global feature driver reliability scaling
            driver_wins = {name: 0 for name in cls.FEATURE_NAMES}
            driver_totals = {name: 0 for name in cls.FEATURE_NAMES}
            for r in rows:
                try:
                    drivers = json.loads(r.top_drivers or "[]")
                except Exception:
                    drivers = []
                for d in drivers:
                    clean = d.replace(" (+)", "").replace(" (-)", "").strip()
                    if clean in driver_totals:
                        driver_totals[clean] += 1
                        if r.direction_correct:
                            driver_wins[clean] += 1

            scales = np.ones(len(cls.FEATURE_NAMES), dtype=float)
            for idx, name in enumerate(cls.FEATURE_NAMES):
                tot = driver_totals[name]
                if tot >= 5:
                    acc = driver_wins[name] / tot
                    scales[idx] = max(0.70, min(1.30, 0.70 + acc * 0.60))

            return {
                "bias_pct": round(bias_pct, 3),
                "confidence_multiplier": conf_mult,
                "block_trade": block_trade,
                "sym_hit_rate": sym_hit_rate,
                "sym_verified": sym_verified,
                "feature_scales": scales,
            }
        except Exception:
            return default_res

    @classmethod
    def get_learning_summary(cls) -> dict:
        try:
            from app.models.trading import AIPredictionLog

            total_logged = AIPredictionLog.query.count()
            verified_rows = (
                AIPredictionLog.query.filter(AIPredictionLog.verified == True)  # noqa: E712
                .order_by(AIPredictionLog.created_at.desc())
                .limit(200)
                .all()
            )
            total_verified = len(verified_rows)
            if total_verified == 0:
                return {
                    "total_logged": total_logged,
                    "total_verified": 0,
                    "hit_rate_pct": 0.0,
                    "avg_error_pct": 0.0,
                    "best_driver": None,
                    "worst_driver": None,
                }

            hits = sum(1 for r in verified_rows if r.direction_correct)
            hit_rate_pct = round((hits / total_verified) * 100.0, 1)
            avg_err = round(float(np.mean([float(r.error_pct or 0.0) for r in verified_rows])), 2)

            driver_wins = {}
            driver_totals = {}
            for r in verified_rows:
                try:
                    drivers = json.loads(r.top_drivers or "[]")
                except Exception:
                    drivers = []
                for d in drivers:
                    clean = d.replace(" (+)", "").replace(" (-)", "").strip()
                    driver_totals[clean] = driver_totals.get(clean, 0) + 1
                    if r.direction_correct:
                        driver_wins[clean] = driver_wins.get(clean, 0) + 1

            ranked = [
                (name, round((driver_wins.get(name, 0) / tot) * 100.0, 1), tot)
                for name, tot in driver_totals.items()
                if tot >= 3
            ]
            ranked.sort(key=lambda x: x[1], reverse=True)
            best_driver = f"{ranked[0][0]} ({ranked[0][1]}%)" if ranked else None
            worst_driver = f"{ranked[-1][0]} ({ranked[-1][1]}%)" if len(ranked) > 1 else None

            return {
                "total_logged": total_logged,
                "total_verified": total_verified,
                "hit_rate_pct": hit_rate_pct,
                "avg_error_pct": avg_err,
                "best_driver": best_driver,
                "worst_driver": worst_driver,
            }
        except Exception:
            return {
                "total_logged": 0,
                "total_verified": 0,
                "hit_rate_pct": 0.0,
                "avg_error_pct": 0.0,
                "best_driver": None,
                "worst_driver": None,
            }
