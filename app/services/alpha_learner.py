"""
Self-Learning Contextual Bandit & Trade Episode Logger for Bot Alpha.

Pure SQLAlchemy + math/numpy implementation:
- Records entry features + strategy attribution on every Alpha trade (`TradeEpisode`).
- Updates contextual strategy expectancy & weights (`StrategyContextStats`) via EWMA + Bayesian shrinkage.
- Re-weights `AUTO_ENSEMBLE` candidates dynamically while keeping all hard risk caps intact.
"""

import math
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional


IST_TZ = timezone(timedelta(hours=5, minutes=30))


class AlphaLearner:
    ALPHA_DECAY = 0.10        # ~19-trade half-life
    PRIOR_STRENGTH = 15.0     # Bayesian shrinkage prior weight
    MIN_BUCKET_SAMPLE = 5     # Require at least 5 trades before shifting away from 1.0x

    @staticmethod
    def get_time_window(now_ist: Optional[datetime] = None) -> str:
        dt = now_ist or datetime.now(IST_TZ)
        mins = dt.hour * 60 + dt.minute
        if mins < 10 * 60 + 30:
            return "OPEN_0915_1030"
        if mins < 14 * 60:
            return "MIDDAY_1030_1400"
        return "LATE_1400_1500"

    @classmethod
    def record_entry(
        cls,
        symbol: str,
        side: str,
        strategy_name: str,
        raw_score: float,
        learned_score: float,
        entry_price: float,
        stop_loss: float,
        take_profit: float,
        stock_data: Optional[Dict[str, Any]] = None,
        nifty_regime: str = "BULLISH",
    ) -> Optional[int]:
        try:
            from app import db
            from app.models.trading import TradeEpisode

            sd = stock_data or {}
            px = float(entry_price or 0.0)
            atr = float(sd.get("atr_14") or 0.0)
            vwap = float(sd.get("vwap") or px)
            ep = TradeEpisode(
                symbol=symbol,
                side=side,
                strategy_name=strategy_name or "AUTO_ENSEMBLE",
                raw_score=float(raw_score or 0.0),
                learned_score=float(learned_score or raw_score or 0.0),
                time_window=cls.get_time_window(),
                nifty_regime=(nifty_regime or "BULLISH").upper(),
                entry_price=px,
                stop_loss=float(stop_loss or 0.0),
                take_profit=float(take_profit or 0.0),
                atr_pct=round((atr / px) * 100.0, 3) if px > 0 else 0.0,
                vol_ratio=float(sd.get("volume_ratio") or 1.0),
                rsi_14=float(sd.get("rsi_14") or 50.0),
                vwap_dist_pct=round(((px - vwap) / vwap) * 100.0, 3) if vwap > 0 else 0.0,
                is_closed=False,
            )
            db.session.add(ep)
            db.session.commit()
            return ep.id
        except Exception:
            return None

    @classmethod
    def _upsert_stat(cls, strategy_name: str, regime: str, window: str, is_win: bool, r_mult: float, global_exp: float = 0.0):
        from app import db
        from app.models.trading import StrategyContextStats

        stat = StrategyContextStats.query.filter_by(
            strategy_name=strategy_name, nifty_regime=regime, time_window=window
        ).first()
        if not stat:
            stat = StrategyContextStats(
                strategy_name=strategy_name,
                nifty_regime=regime,
                time_window=window,
                trades_count=0,
                wins_count=0,
                ewma_win_rate=0.5,
                ewma_expectancy=0.0,
                weight_multiplier=1.0,
            )
            db.session.add(stat)

        stat.trades_count = int(stat.trades_count or 0) + 1
        if is_win:
            stat.wins_count = int(stat.wins_count or 0) + 1

        a = cls.ALPHA_DECAY
        stat.ewma_win_rate = round((1.0 - a) * float(stat.ewma_win_rate or 0.5) + a * (1.0 if is_win else 0.0), 4)
        stat.ewma_expectancy = round((1.0 - a) * float(stat.ewma_expectancy or 0.0) + a * r_mult, 4)

        n = stat.trades_count
        if n < cls.MIN_BUCKET_SAMPLE:
            stat.weight_multiplier = 1.0
        else:
            shrunk_e = (n * stat.ewma_expectancy + cls.PRIOR_STRENGTH * global_exp) / (n + cls.PRIOR_STRENGTH)
            mult = 1.0 + 0.35 * math.tanh(shrunk_e)
            stat.weight_multiplier = round(max(0.5, min(1.5, mult)), 4)

        return stat

    @classmethod
    def record_exit(
        cls,
        episode_id: Optional[int],
        symbol: str,
        exit_price: float,
        exit_reason: str,
        gross_pnl: float,
        charges: float,
        net_pnl: float,
    ) -> None:
        try:
            from app import db
            from app.models.trading import TradeEpisode

            ep = None
            if episode_id:
                ep = TradeEpisode.query.get(episode_id)
            if not ep:
                ep = TradeEpisode.query.filter_by(symbol=symbol, is_closed=False).order_by(TradeEpisode.id.desc()).first()
            if not ep:
                return

            now_utc = datetime.now(timezone.utc)
            ep.exit_price = float(exit_price or 0.0)
            ep.exit_reason = (exit_reason or "CLOSED")[:48]
            ep.gross_pnl = round(float(gross_pnl or 0.0), 2)
            ep.charges = round(float(charges or 0.0), 2)
            ep.net_pnl = round(float(net_pnl or 0.0), 2)

            opened = ep.opened_at.replace(tzinfo=timezone.utc) if ep.opened_at and ep.opened_at.tzinfo is None else (ep.opened_at or now_utc)
            ep.hold_minutes = round(max(0.0, (now_utc - opened).total_seconds() / 60.0), 1)

            # R-multiple relative to planned risk per share
            risk_per_sh = abs(float(ep.entry_price or 0.0) - float(ep.stop_loss or 0.0))
            if risk_per_sh > 0 and ep.entry_price > 0:
                sh_move = (ep.exit_price - ep.entry_price) if ep.side == "LONG" else (ep.entry_price - ep.exit_price)
                r_mult = max(-3.0, min(5.0, sh_move / risk_per_sh))
            else:
                r_mult = 1.0 if ep.net_pnl > 0 else -1.0

            ep.r_multiple = round(r_mult, 3)
            ep.is_closed = True
            ep.closed_at = now_utc

            is_win = ep.net_pnl > 0
            g_stat = cls._upsert_stat(ep.strategy_name, "ALL", "ALL", is_win, r_mult, 0.0)
            cls._upsert_stat(ep.strategy_name, ep.nifty_regime or "BULLISH", ep.time_window or "MIDDAY_1030_1400", is_win, r_mult, float(g_stat.ewma_expectancy or 0.0))
            db.session.commit()
        except Exception as e:
            import logging
            try:
                from app import db
                db.session.rollback()
            except Exception as rb_err:
                logging.getLogger(__name__).warning("Rollback failed in alpha_learner: %s", rb_err)
            logging.getLogger(__name__).warning("alpha_learner record_closed_episode failed: %s", e)

    @classmethod
    def score_candidates(cls, candidates: List[Dict[str, Any]], nifty_regime: str, time_window: Optional[str] = None) -> List[Dict[str, Any]]:
        """Re-weights ensemble candidates using learned contextual multipliers + small UCB exploration bonus."""
        if not candidates:
            return []
        tw = time_window or cls.get_time_window()
        reg = (nifty_regime or "BULLISH").upper()
        try:
            from app.models.trading import StrategyContextStats
            all_stats = StrategyContextStats.query.all()
            total_trades = sum(int(s.trades_count or 0) for s in all_stats if s.nifty_regime == "ALL")
            stat_map = {(s.strategy_name, s.nifty_regime, s.time_window): s for s in all_stats}
        except Exception:
            total_trades = 0
            stat_map = {}

        scored = []
        for c in candidates:
            name = c.get("name", "AUTO_ENSEMBLE")
            base = float(c.get("score", 88))
            st = stat_map.get((name, reg, tw)) or stat_map.get((name, "ALL", "ALL"))
            mult = float(st.weight_multiplier) if st else 1.0
            n = int(st.trades_count) if st else 0
            ucb = min(2.5, 1.2 * math.sqrt(math.log(total_trades + 2) / (n + 1))) if total_trades > 0 else 0.0
            learned = round(min(99.0, base * mult + ucb), 2)
            c_copy = dict(c)
            c_copy["raw_score"] = base
            c_copy["weight_multiplier"] = mult
            c_copy["score"] = learned
            scored.append(c_copy)

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored

    @classmethod
    def get_learning_snapshot(cls) -> Dict[str, Any]:
        """Returns learned strategy stats and the consecutive profitable trading days streak (5-day target)."""
        try:
            from app.models.trading import StrategyContextStats, AlphaDailySummary
            stats = StrategyContextStats.query.order_by(StrategyContextStats.trades_count.desc()).all()
            days = AlphaDailySummary.query.order_by(AlphaDailySummary.trade_date.desc()).limit(30).all()

            streak = 0
            for d in days:
                if d.is_profitable:
                    streak += 1
                else:
                    break

            return {
                "streak_days": streak,
                "goal_days": 5,
                "ready_for_zerodha": streak >= 5,
                "strategy_stats": [
                    {
                        "strategy": s.strategy_name,
                        "regime": s.nifty_regime,
                        "window": s.time_window,
                        "trades": s.trades_count,
                        "wins": s.wins_count,
                        "ewma_win_rate": round(float(s.ewma_win_rate or 0.5) * 100, 1),
                        "ewma_expectancy": s.ewma_expectancy,
                        "weight_multiplier": s.weight_multiplier,
                    }
                    for s in stats
                ],
                "daily_history": [
                    {
                        "date": d.trade_date,
                        "trades": d.trades_count,
                        "wins": d.wins_count,
                        "losses": d.losses_count,
                        "net_pnl": d.net_pnl,
                        "is_profitable": d.is_profitable,
                    }
                    for d in days[:10]
                ],
            }
        except Exception:
            return {"streak_days": 0, "goal_days": 5, "ready_for_zerodha": False, "strategy_stats": [], "daily_history": []}
