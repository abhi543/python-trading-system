import os
import json
import math
import logging
from datetime import datetime
from flask import Blueprint, request, jsonify
from app import db
from app.models.trading import Account, WatchlistItem, TradeHistory, Position
from app.services.market_data import MarketDataService
from app.services.paper_trader import PaperTradingEngine

logger = logging.getLogger(__name__)


def _parse_finite_float(value, field_name, positive=False, non_negative=False):
    if value is None or isinstance(value, bool):
        raise ValueError(f"{field_name} must be a finite number")
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be a finite number")
    if not math.isfinite(num):
        raise ValueError(f"{field_name} must be a finite number")
    if positive and num <= 0:
        raise ValueError(f"{field_name} must be > 0")
    if non_negative and num < 0:
        raise ValueError(f"{field_name} must be >= 0")
    return num


def _parse_int(value, field_name, min_value=None, max_value=None):
    if value is None or isinstance(value, bool):
        raise ValueError(f"{field_name} must be an integer")
    try:
        if isinstance(value, float) and (not math.isfinite(value) or not value.is_integer()):
            raise ValueError(f"{field_name} must be an integer")
        num = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be an integer")
    if min_value is not None and num < min_value:
        raise ValueError(f"{field_name} must be >= {min_value}")
    if max_value is not None and num > max_value:
        raise ValueError(f"{field_name} must be <= {max_value}")
    return num

api_bp = Blueprint('api', __name__)

@api_bp.route('/quote/<symbol>', methods=['GET'])
def get_quote(symbol):
    data = MarketDataService.get_quote(symbol)
    if "error" in data:
        return jsonify(data), 404
    return jsonify(data)

@api_bp.route('/candles/<symbol>', methods=['GET'])
def get_candles(symbol):
    period = request.args.get('period', '1mo')
    interval = request.args.get('interval', '1d')
    candles = MarketDataService.get_historical_candles(symbol, period, interval)
    return jsonify({"symbol": symbol.upper(), "candles": candles})

@api_bp.route('/nse/stocks', methods=['GET'])
def get_nse_stocks():
    query = request.args.get('q', '').strip().upper()
    limit = int(request.args.get('limit', 100))
    from app.models.nse_universe import _NSE_STOCKS_DATA
    if not query:
        return jsonify({"success": True, "total": len(_NSE_STOCKS_DATA), "stocks": _NSE_STOCKS_DATA[:limit]})
    matches = [s for s in _NSE_STOCKS_DATA if query in s.get('ticker', '') or query in s.get('symbol', '') or query in s.get('name', '').upper()][:limit]
    return jsonify({"success": True, "total": len(matches), "query": query, "stocks": matches})

@api_bp.route('/nse/top-turnover', methods=['GET'])
def get_top_turnover():
    limit = int(request.args.get('limit', 200))
    from app.models.nse_universe import get_top_turnover_stocks, NSE_2000_MAP
    symbols = get_top_turnover_stocks(limit)
    stocks = [NSE_2000_MAP.get(s, {"symbol": s, "ticker": s.replace('.NS', ''), "name": f"{s.replace('.NS', '')} Equity"}) for s in symbols]
    return jsonify({
        "total": len(stocks),
        "limit": limit,
        "criteria": "High Daily Traded Turnover & Top Liquidity",
        "stocks": stocks
    })

@api_bp.route('/bot/ai-signals', methods=['GET', 'POST', 'DELETE'])
def manage_ai_signals():
    from app.services.bot import bot_instance
    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        signals = data.get('signals', {})
        meta = data.get('metadata', {})
        try:
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
            ai_json_path = os.path.join(base_dir, 'data', 'latest_ai_signals.json')
            with open(ai_json_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.debug("Could not write local AI signals JSON (%s): %s", ai_json_path, e)
        try:
            import tempfile
            tmp_path = os.path.join(tempfile.gettempdir(), 'latest_ai_signals.json')
            with open(tmp_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.warning("Could not write fallback AI signals JSON to /tmp: %s", e)
        res_alpha = bot_instance.update_ai_signals(signals, metadata=meta)
        return jsonify({
            "success": True,
            "count": len(signals),
            "summary": res_alpha,
            "bots": {"ALPHA": res_alpha}
        })
    elif request.method == 'DELETE':
        bot_instance.update_ai_signals({}, metadata={})
        return jsonify({"success": True, "message": "Cleared AI signals on ALPHA"})
    else:
        alpha_sum = bot_instance.get_ai_signals_summary()
        result = dict(alpha_sum)
        result["bots"] = {"ALPHA": dict(alpha_sum)}
        return jsonify(result)

def sync_positions_from_client(client_positions, explicit_clear=False):
    if client_positions is None or not isinstance(client_positions, list):
        return
    try:
        from app.models.trading import Position, TradeHistory
        from app import db
        from app.services.paper_trader import PaperTradingEngine
        from app.services.bot import is_nse_market_open, is_intraday_squareoff_time, is_alpha_trading_hours

        # Intraday EOD Guard: After Alpha cutoff (>= 15:00 IST / 3:00 PM), all intraday positions must be flat.
        # Prevent stale client caches from ever resurrecting intraday positions overnight!
        if is_intraday_squareoff_time() or not is_alpha_trading_hours():
            if Position.query.count() > 0:
                Position.query.delete()
                db.session.commit()
                PaperTradingEngine.reconcile_account_balance()
            return

        if len(client_positions) == 0:
            if explicit_clear:
                Position.query.delete()
                db.session.commit()
                PaperTradingEngine.reconcile_account_balance()
            return

        existing = {p.symbol: p for p in Position.query.all()}
        client_symbols = set()
        for cp in client_positions:
            sym = cp.get('symbol')
            if not sym:
                continue

            # Anti-resurrection guard: if this symbol was already exited (latest trade is SELL/COVER)
            # and there is no open DB position left, never allow stale client state to recreate it.
            # If an open DB position still exists (e.g., partial exit), preserve it as-is.
            latest_trade = TradeHistory.query.filter_by(symbol=sym).order_by(TradeHistory.timestamp.desc(), TradeHistory.id.desc()).first()
            if latest_trade and latest_trade.side in ("SELL", "COVER"):
                if sym in existing and (existing[sym].quantity or 0) > 0:
                    client_symbols.add(sym)
                elif sym in existing:
                    db.session.delete(existing[sym])
                continue

            client_symbols.add(sym)
            p = existing.get(sym)
            if not p:
                p = Position(
                    symbol=sym,
                    side=cp.get('side', 'LONG'),
                    quantity=float(cp.get('quantity', 0)),
                    average_price=float(cp.get('average_price', 0)),
                    peak_price=float(cp.get('peak_price', 0) or cp.get('average_price', 0)),
                    stop_loss=float(cp.get('stop_loss', 0)),
                    take_profit=float(cp.get('take_profit', 0)),
                    trailing_active=bool(cp.get('trailing_active', False))
                )
                db.session.add(p)
            else:
                p.side = cp.get('side', p.side)
                p.quantity = float(cp.get('quantity', p.quantity))
                p.average_price = float(cp.get('average_price', p.average_price))
        
        # Prune only if client provided a non-empty list of symbols
        if len(client_symbols) > 0:
            for sym, p in existing.items():
                if sym not in client_symbols:
                    db.session.delete(p)

        db.session.commit()
        PaperTradingEngine.reconcile_account_balance()
    except Exception:
        db.session.rollback()
        logger.exception("sync_positions_from_client failed")

@api_bp.route('/terminal/portfolio', methods=['GET', 'POST'])
def get_terminal_portfolio():
    from app.services.paper_trader import TerminalPaperTradingEngine
    return jsonify(TerminalPaperTradingEngine.get_portfolio_summary())

@api_bp.route('/terminal/order', methods=['POST'])
def place_terminal_order():
    from app.services.paper_trader import TerminalPaperTradingEngine
    body = request.get_json(silent=True) or {}
    symbol = body.get('symbol')
    side = body.get('side')
    quantity = float(body.get('quantity', 0))
    sl = float(body.get('stop_loss', 0) or 0)
    tp = float(body.get('take_profit', 0) or 0)
    res = TerminalPaperTradingEngine.execute_order(symbol, side, quantity, stop_loss=sl, take_profit=tp)
    if not res.get("success"):
        return jsonify(res), 400
    return jsonify(res)

@api_bp.route('/terminal/exit-all', methods=['POST'])
def exit_all_terminal_positions():
    from app.services.paper_trader import TerminalPaperTradingEngine
    from app.models.trading import TerminalPosition
    positions = TerminalPosition.query.filter(TerminalPosition.quantity > 0).all()
    closed = 0
    for p in positions:
        exit_side = "COVER" if (getattr(p, "side", "LONG") == "SHORT") else "SELL"
        r = TerminalPaperTradingEngine.execute_order(p.symbol, exit_side, p.quantity)
        if r.get("success"):
            closed += 1
    return jsonify({"success": True, "closed": closed})

@api_bp.route('/terminal/trades', methods=['GET'])
def get_terminal_trades():
    from app.models.trading import TerminalTradeHistory
    trades = TerminalTradeHistory.query.order_by(TerminalTradeHistory.timestamp.desc()).limit(100).all()
    return jsonify([{
        "id": t.id, "symbol": t.symbol, "side": t.side, "quantity": t.quantity,
        "price": t.price, "total": t.total, "realized_pnl": t.realized_pnl,
        "charges": t.charges, "net_total": t.net_total,
        "timestamp": t.timestamp.strftime("%Y-%m-%d %H:%M:%S")
    } for t in trades])

@api_bp.route('/terminal/reset', methods=['POST'])
def reset_terminal_account():
    from app.models.trading import TerminalAccount, TerminalPosition, TerminalTradeHistory
    from app import db
    TerminalPosition.query.delete()
    TerminalTradeHistory.query.delete()
    acc = TerminalAccount.query.first()
    if acc:
        acc.cash_balance = 50000.0
    else:
        db.session.add(TerminalAccount(cash_balance=50000.0))
    db.session.commit()
    return jsonify({"success": True, "message": "Terminal wallet reset to ₹50,000.00"})

@api_bp.route('/order', methods=['POST'])
def place_order():
    body = request.get_json(silent=True) or {}
    symbol = body.get('symbol', '')
    side = body.get('side') or body.get('order_type') or ''
    try:
        quantity = _parse_finite_float(body.get('quantity'), 'quantity', positive=True)
        avg_price = _parse_finite_float(body.get('average_price', 0) or 0, 'average_price', non_negative=True)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

    try:
        result = PaperTradingEngine.execute_order(symbol, side, quantity)
    except Exception as e:
        db.session.rollback()
        logger.exception("place_order failed for %s %s", side, symbol)
        return jsonify({"success": False, "error": str(e)}), 500
    if not result.get("success"):
        return jsonify(result), 400

    # Build complete closed trade details if this was a position liquidation/cover
    closed_trade = None
    if side in ("SELL", "COVER") and result.get("success"):
        from datetime import datetime
        entry_p = float(result.get("entry_price") or avg_price or result.get("price", 0.0))
        exit_p = float(result.get("price", 0.0))
        pnl = float(result.get("realized_pnl", 0.0))
        cost_basis = round(quantity * (entry_p if entry_p > 0 else 1.0), 2)
        roi_pct = round((pnl / cost_basis) * 100, 2) if cost_basis > 0 else 0.0
        chg_dict = result.get("charges") if isinstance(result.get("charges"), dict) else {}
        chg_val = float(chg_dict.get("total_charges", 0.0) if isinstance(chg_dict, dict) else 0.0)
        net_proceeds = round((quantity * exit_p) + chg_val, 2) if side == "COVER" else round((quantity * exit_p) - chg_val, 2)
        closed_trade = {
            "id": result.get("trade_id") or int(datetime.now().timestamp() * 1000),
            "symbol": symbol,
            "displayName": symbol.replace('.NS', ''),
            "side": side,
            "quantity": quantity,
            "entry_price": entry_p,
            "exit_price": exit_p,
            "price": exit_p,
            "total_value": round(quantity * exit_p, 2),
            "charges": chg_val,
            "brokerage": round(float(chg_dict.get("brokerage", 0.0)), 2),
            "stt": round(float(chg_dict.get("stt", 0.0)), 2),
            "exchange_charges": round(float(chg_dict.get("exchange_charges", 0.0)), 2),
            "sebi_charges": round(float(chg_dict.get("sebi_charges", 0.0)), 2),
            "gst": round(float(chg_dict.get("gst", 0.0)), 2),
            "stamp_duty": round(float(chg_dict.get("stamp_duty", 0.0)), 2),
            "net_proceeds": net_proceeds,
            "realized_pnl": pnl,
            "roi_pct": roi_pct,
            "is_win": pnl >= 0,
            "action": side,
            "signal": "MANUAL_EXIT",
            "reason": f"Manual {side} exit by operator",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        result["closed_trade"] = closed_trade

    # Record manual exit or entry into bot session report if active
    try:
        from app.services.bot import bot_instance
        from datetime import datetime
        if closed_trade:
            bot_instance.record_session_trade(closed_trade)
        else:
            bot_instance.record_session_trade({
                "symbol": symbol,
                "displayName": symbol.replace('.NS', ''),
                "side": side,
                "quantity": quantity,
                "entry_price": result.get("entry_price", result.get("price", 0.0)),
                "exit_price": result.get("price", 0.0) if side == "SELL" else None,
                "price": result.get("price", 0.0),
                "total_value": round(quantity * (result.get("price") or 0.0), 2),
                "charges": result.get("charges", {}).get("total_charges", 0.0) if isinstance(result.get("charges"), dict) else 0.0,
                "realized_pnl": result.get("realized_pnl", 0.0),
                "roi_pct": 0.0,
                "action": side,
                "signal": "MANUAL_ORDER",
                "reason": f"Manual {side} order executed by operator",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
    except Exception:
        pass

    return jsonify(result)

@api_bp.route('/trades', methods=['GET'])
def get_trades():
    trades = TradeHistory.query.order_by(TradeHistory.timestamp.desc()).limit(100).all()
    res = []
    for t in trades:
        pnl = t.realized_pnl or 0.0
        cost_basis = (t.total + pnl) if t.side == "COVER" else (t.total - pnl)
        roi_pct = round((pnl / cost_basis) * 100, 2) if (cost_basis > 0 and t.side in ("SELL", "COVER")) else 0.0
        entry_p = round(cost_basis / t.quantity, 2) if (t.quantity > 0 and cost_basis > 0) else t.price
        charges = round(getattr(t, 'charges', 0.0) or 0.0, 2)
        res.append({
            "id": t.id,
            "symbol": t.symbol,
            "displayName": t.symbol.replace('.NS', ''),
            "side": t.side,
            "quantity": t.quantity,
            "price": t.price,
            "entry_price": entry_p,
            "total": t.total,
            "charges": charges,
            "brokerage": round(getattr(t, 'brokerage', 0.0) or 0.0, 2),
            "stt": round(getattr(t, 'stt', 0.0) or 0.0, 2),
            "exchange_charges": round(getattr(t, 'exchange_charges', 0.0) or 0.0, 2),
            "sebi_charges": round(getattr(t, 'sebi_charges', 0.0) or 0.0, 2),
            "gst": round(getattr(t, 'gst', 0.0) or 0.0, 2),
            "stamp_duty": round(getattr(t, 'stamp_duty', 0.0) or 0.0, 2),
            "net_total": round(getattr(t, 'net_total', 0.0) or (t.total + charges if t.side == 'BUY' else t.total - charges), 2),
            "realized_pnl": t.realized_pnl or 0.0,
            "roi_pct": roi_pct,
            "timestamp": t.timestamp.strftime("%Y-%m-%d %H:%M:%S")
        })
    return jsonify(res)

def _build_closed_trades_summary(trades):
    trades = (trades or [])[:100]
    closed = []
    total_pnl = 0.0
    total_charges = 0.0
    wins = 0
    losses = 0

    for t in trades:
        pnl = t.realized_pnl or 0.0
        charges = round(getattr(t, 'charges', 0.0) or 0.0, 2)
        total_pnl += pnl
        total_charges += charges
        if pnl > 0:
            wins += 1
        elif pnl < 0:
            losses += 1

        cost_basis = (t.total + pnl) if t.side == 'COVER' else (t.total - pnl)
        roi_pct = round((pnl / cost_basis) * 100, 2) if cost_basis > 0 else 0.0
        entry_p = round(cost_basis / t.quantity, 2) if (t.quantity > 0 and cost_basis > 0) else t.price

        closed.append({
            "id": t.id,
            "symbol": t.symbol,
            "displayName": t.symbol.replace('.NS', ''),
            "side": t.side,
            "quantity": t.quantity,
            "entry_price": entry_p,
            "exit_price": t.price,
            "total_value": t.total,
            "charges": charges,
            "brokerage": round(getattr(t, 'brokerage', 0.0) or 0.0, 2),
            "stt": round(getattr(t, 'stt', 0.0) or 0.0, 2),
            "exchange_charges": round(getattr(t, 'exchange_charges', 0.0) or 0.0, 2),
            "sebi_charges": round(getattr(t, 'sebi_charges', 0.0) or 0.0, 2),
            "gst": round(getattr(t, 'gst', 0.0) or 0.0, 2),
            "stamp_duty": round(getattr(t, 'stamp_duty', 0.0) or 0.0, 2),
            "net_proceeds": round(getattr(t, 'net_total', 0.0) or (t.total - charges), 2),
            "realized_pnl": round(pnl, 2),
            "roi_pct": roi_pct,
            "is_win": pnl >= 0,
            "timestamp": t.timestamp.strftime("%Y-%m-%d %H:%M:%S")
        })

    win_rate = round((wins / len(closed)) * 100, 1) if closed else 0.0

    return {
        "trades": closed,
        "summary": {
            "total_closed": len(closed),
            "wins": wins,
            "losses": losses,
            "win_rate": win_rate,
            "net_realized_pnl": round(total_pnl, 2),
            "total_charges": round(total_charges, 2),
            "avg_trade_pnl": round(total_pnl / len(closed), 2) if closed else 0.0
        }
    }

@api_bp.route('/trades/daily-calendar', methods=['GET', 'POST'])
def get_daily_trades_calendar():
    """
    Returns closed trades aggregated by IST date (YYYY-MM-DD),
    providing daily P&L, trade counts, win rate, and individual trade breakdowns
    for the trading calendar.
    Accepts bot_type: 'alpha', 'nighthawk', 'swing', or 'all'.
    Also accepts optional client_trades payload to merge persistent client-side trades.
    """
    from datetime import datetime, timedelta, timezone
    from app.models.trading import TradeHistory

    bot_type = request.args.get('bot_type')
    body = request.get_json(silent=True) or {}
    if not bot_type:
        bot_type = body.get('bot_type', 'all')
    bot_type = str(bot_type).strip().lower()

    client_trades = body.get('client_trades', []) if isinstance(body, dict) else []

    all_raw_trades = []

    # 1. ALPHA trades
    if bot_type in ['alpha', 'day', 'all']:
        try:
            alpha_trades = TradeHistory.query.filter(TradeHistory.side.in_(["SELL", "COVER"])).all()
            for t in alpha_trades:
                all_raw_trades.append({
                    "id": f"alpha_{t.id}",
                    "desk": "ALPHA",
                    "symbol": t.symbol,
                    "displayName": t.symbol.replace('.NS', ''),
                    "side": t.side,
                    "quantity": t.quantity,
                    "price": t.price,
                    "total": t.total,
                    "realized_pnl": float(t.realized_pnl or 0.0),
                    "charges": float(getattr(t, 'charges', 0.0) or 0.0),
                    "timestamp": t.timestamp
                })
        except Exception:
            pass

    # 4. Merge client-provided local storage trades
    seen_keys = set()
    unified_trades = []

    def make_key(item):
        t_id = item.get('id')
        if t_id:
            return f"id_{t_id}"
        ts_str = str(item.get('timestamp') or '')[:19]
        return f"{item.get('symbol')}_{item.get('side')}_{item.get('quantity')}_{item.get('price')}_{ts_str}"

    for t in all_raw_trades:
        k = make_key(t)
        if k not in seen_keys:
            seen_keys.add(k)
            unified_trades.append(t)

    for ct in client_trades:
        k = make_key(ct)
        if k not in seen_keys:
            seen_keys.add(k)
            ts = ct.get('timestamp')
            if isinstance(ts, str):
                try:
                    ts = datetime.fromisoformat(ts.replace('Z', '+00:00'))
                except Exception:
                    try:
                        ts = datetime.strptime(ts[:19], "%Y-%m-%d %H:%M:%S")
                    except Exception:
                        ts = datetime.now(timezone.utc)
            unified_trades.append({
                "id": ct.get('id', f"client_{k}"),
                "desk": ct.get('desk', 'ALPHA'),
                "symbol": ct.get('symbol', 'UNKNOWN'),
                "displayName": ct.get('displayName') or ct.get('symbol', 'UNKNOWN').replace('.NS', ''),
                "side": ct.get('side', 'SELL'),
                "quantity": float(ct.get('quantity') or 0.0),
                "price": float(ct.get('exit_price') or ct.get('price') or 0.0),
                "entry_price": float(ct.get('entry_price') or 0.0),
                "total": float(ct.get('total') or ct.get('total_value') or 0.0),
                "realized_pnl": float(ct.get('realized_pnl') or 0.0),
                "charges": float(ct.get('charges') or 0.0),
                "timestamp": ts
            })

    # 5. Group by IST Date (UTC + 5:30)
    days_map = {}
    total_calendar_pnl = 0.0
    total_calendar_charges = 0.0
    total_calendar_trades = len(unified_trades)

    for item in unified_trades:
        ts = item.get('timestamp')
        if not ts or not hasattr(ts, 'year'):
            ts = datetime.now(timezone.utc)

        ist_ts = ts + timedelta(hours=5, minutes=30)
        date_str = ist_ts.strftime('%Y-%m-%d')
        time_str = ist_ts.strftime('%H:%M:%S')

        pnl = round(float(item.get('realized_pnl') or 0.0), 2)
        charges = round(float(item.get('charges') or 0.0), 2)
        qty = float(item.get('quantity') or 0.0)
        price = float(item.get('price') or 0.0)
        entry_price = float(item.get('entry_price') or 0.0)
        if entry_price == 0.0 and qty > 0:
            tot = float(item.get('total') or 0.0)
            entry_price = round((tot - pnl) / qty, 2) if item.get('side') != 'COVER' else round((tot + pnl) / qty, 2)

        cost_basis = round(qty * entry_price, 2) if (qty > 0 and entry_price > 0) else round(qty * price, 2)
        roi_pct = round((pnl / cost_basis) * 100, 2) if cost_basis > 0 else 0.0

        trade_dict = {
            "id": item.get('id'),
            "desk": item.get('desk', 'ALPHA'),
            "symbol": item.get('symbol'),
            "displayName": item.get('displayName'),
            "side": item.get('side'),
            "quantity": qty,
            "entry_price": entry_price,
            "exit_price": price,
            "charges": charges,
            "realized_pnl": pnl,
            "roi_pct": roi_pct,
            "time_str": time_str,
            "timestamp": ist_ts.strftime('%Y-%m-%d %H:%M:%S')
        }

        if date_str not in days_map:
            days_map[date_str] = {
                "date": date_str,
                "net_pnl": 0.0,
                "charges": 0.0,
                "trades_count": 0,
                "wins": 0,
                "losses": 0,
                "breakevens": 0,
                "trades": []
            }

        day_obj = days_map[date_str]
        day_obj["net_pnl"] = round(day_obj["net_pnl"] + pnl, 2)
        day_obj["charges"] = round(day_obj["charges"] + charges, 2)
        day_obj["trades_count"] += 1
        if pnl > 0:
            day_obj["wins"] += 1
        elif pnl < 0:
            day_obj["losses"] += 1
        else:
            day_obj["breakevens"] += 1
        day_obj["trades"].append(trade_dict)

        total_calendar_pnl += pnl
        total_calendar_charges += charges

    winning_days = 0
    losing_days = 0
    breakeven_days = 0
    best_day = None
    worst_day = None

    for d, ddata in days_map.items():
        ddata["trades"].sort(key=lambda x: x.get("time_str", ""), reverse=True)
        cnt = ddata["trades_count"]
        ddata["win_rate"] = round((ddata["wins"] / cnt) * 100, 1) if cnt > 0 else 0.0

        p = ddata["net_pnl"]
        if p > 0:
            winning_days += 1
        elif p < 0:
            losing_days += 1
        else:
            breakeven_days += 1

        if best_day is None or p > best_day["net_pnl"]:
            best_day = {"date": d, "net_pnl": p, "trades": cnt}
        if worst_day is None or p < worst_day["net_pnl"]:
            worst_day = {"date": d, "net_pnl": p, "trades": cnt}

    total_days = len(days_map)
    day_win_rate = round((winning_days / total_days) * 100, 1) if total_days > 0 else 0.0

    return jsonify({
        "success": True,
        "days": days_map,
        "summary": {
            "total_net_pnl": round(total_calendar_pnl, 2),
            "total_charges": round(total_calendar_charges, 2),
            "total_trades": total_calendar_trades,
            "total_days_traded": total_days,
            "winning_days": winning_days,
            "losing_days": losing_days,
            "breakeven_days": breakeven_days,
            "day_win_rate": day_win_rate,
            "avg_day_pnl": round(total_calendar_pnl / total_days, 2) if total_days > 0 else 0.0,
            "best_day": best_day or {"date": None, "net_pnl": 0.0},
            "worst_day": worst_day or {"date": None, "net_pnl": 0.0}
        }
    })

@api_bp.route('/complete-reset', methods=['POST'])
def complete_system_reset():
    """
    COMPLETE RESET:
    1. Closes and deletes ALL open positions across ALPHA, NIGHTHAWK, and TITAN.
    2. Resets all accounts to clean baseline capital (ALPHA: ₹20,000, NIGHTHAWK: ₹1 Crore, TITAN: ₹1 Lakh).
    3. Clears unrealized PnL to strictly 0.0.
    4. Resets scanner results, trade sessions, and logs across all bots.
    5. Restores default watchlists.
    """
    from app.models.trading import Position, Account, WatchlistItem, NIFTY_50_DEFAULT
    from app.services.bot import bot_instance

    body = request.get_json(silent=True) or {}
    desk = str(body.get('desk') or 'all').lower()

    # 1. Reset ALPHA (Intraday Desk)
    if desk in ('all', 'alpha'):
        Position.query.delete()
        WatchlistItem.query.delete()
        for s in NIFTY_50_DEFAULT:
            db.session.add(WatchlistItem(symbol=s))
        account = Account.query.first()
        if account:
            account.cash_balance = 20000.0
        else:
            db.session.add(Account(cash_balance=20000.0))

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.exception("complete_system_reset DB commit failed")
        return jsonify({
            "success": False,
            "error": f"Database commit failed during reset: {e}"
        }), 500

    if desk in ('all', 'alpha'):
        bot_instance.logs = []
        bot_instance.last_scan_summary = {
            "total_scanned": 0, "buys_found": 0, "sells_found": 0,
            "trades_executed": 0, "scanner_results": []
        }
        bot_instance.start_new_session()

    return jsonify({
        "success": True,
        "message": "Complete reset successful! All open positions closed and unrealized profit wiped to ₹0.00.",
        "unrealized_pnl": 0.0,
        "positions": [],
        "desk": desk,
        "alpha": {
            "cash_balance": 20000.0,
            "total_equity": 20000.0,
            "unrealized_pnl": 0.0,
            "positions_count": 0
        },
        "nighthawk": {
            "cash_balance": 1000000.0,
            "total_equity": 1000000.0,
            "unrealized_pnl": 0.0,
            "positions_count": 0
        },
        "titan": {
            "cash_balance": 100000.0,
            "total_equity": 100000.0,
            "unrealized_pnl": 0.0,
            "positions_count": 0
        }
    })

@api_bp.route('/reset-account', methods=['POST'])
def reset_account():
    Position.query.delete()
    WatchlistItem.query.delete()
    from app.models.trading import NIFTY_50_DEFAULT
    for s in NIFTY_50_DEFAULT:
        db.session.add(WatchlistItem(symbol=s))
    account = Account.query.first()
    if account:
        account.cash_balance = 20000.0
    else:
        account = Account(cash_balance=20000.0)
        db.session.add(account)
    db.session.commit()

    from app.services.bot import bot_instance
    bot_instance.logs = []
    bot_instance.last_scan_summary = {
        "total_scanned": 0,
        "buys_found": 0,
        "sells_found": 0,
        "trades_executed": 0,
        "scanner_results": []
    }
    bot_instance.start_new_session()
    return jsonify({
        "success": True, 
        "message": "Account reset to ₹20,000 cash capital and NIFTY 50 watchlist restored",
        "cash_balance": 20000.0,
        "total_equity": 20000.0
    })

@api_bp.route('/positions/exit-all', methods=['POST'])
def exit_all_positions():
    """
    Manually exits/liquidates all open positions at current market quotes,
    calculates realized P&L, records trade history and session exits,
    and returns freed margin to cash balance.
    """
    body = request.get_json(silent=True) or {}
    client_positions = body.get('client_positions')
    if client_positions and isinstance(client_positions, list):
        sync_positions_from_client(client_positions)

    from app.services.bot import bot_instance
    from datetime import datetime

    positions = Position.query.filter(Position.quantity > 0).all()
    if not positions:
        return jsonify({"success": True, "message": "No open positions to exit.", "exited_count": 0, "results": [], "closed_trades": []})

    results = []
    closed_trades = []
    for pos in positions:
        sym = pos.symbol
        qty = pos.quantity
        side = getattr(pos, 'side', 'LONG') or 'LONG'
        exit_side = "COVER" if side == "SHORT" else "SELL"
        
        res = PaperTradingEngine.execute_order(sym, exit_side, qty)
        if res.get("success"):
            pnl = float(res.get("realized_pnl", 0.0))
            chg_dict = res.get("charges") if isinstance(res.get("charges"), dict) else {}
            chg = float(chg_dict.get("total_charges", 0.0) if isinstance(chg_dict, dict) else 0.0)
            entry_p = float(res.get("entry_price") or pos.average_price or res.get("price", 0.0))
            exit_p = float(res.get("price", 0.0))
            cost_basis = round(qty * (entry_p if entry_p > 0 else 1.0), 2)
            roi_pct = round((pnl / cost_basis) * 100, 2) if cost_basis > 0 else 0.0
            
            trade_record = {
                "id": res.get("trade_id") or (int(datetime.now().timestamp() * 1000) + len(closed_trades)),
                "symbol": sym,
                "displayName": sym.replace('.NS', ''),
                "side": exit_side,
                "quantity": qty,
                "entry_price": entry_p,
                "exit_price": exit_p,
                "price": exit_p,
                "total_value": round(qty * exit_p, 2),
                "charges": chg,
                "brokerage": round(float(chg_dict.get("brokerage", 0.0)), 2),
                "stt": round(float(chg_dict.get("stt", 0.0)), 2),
                "exchange_charges": round(float(chg_dict.get("exchange_charges", 0.0)), 2),
                "sebi_charges": round(float(chg_dict.get("sebi_charges", 0.0)), 2),
                "gst": round(float(chg_dict.get("gst", 0.0)), 2),
                "stamp_duty": round(float(chg_dict.get("stamp_duty", 0.0)), 2),
                "net_proceeds": round((qty * exit_p) - chg, 2),
                "realized_pnl": pnl,
                "roi_pct": roi_pct,
                "is_win": pnl >= 0,
                "action": exit_side,
                "signal": "MANUAL_SQUARE_OFF",
                "reason": f"Manual Square-Off by Operator ({exit_side})",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            closed_trades.append(trade_record)
            bot_instance.record_session_trade(trade_record)
            bot_instance.add_log(f"🛑 [MANUAL SQUARE OFF] Exited {qty} shares of {sym.replace('.NS', '')} @ ₹{exit_p:.2f} | P&L: ₹{pnl:+,.2f}", "SUCCESS" if pnl >= 0 else "WARNING")
            results.append({"symbol": sym, "success": True, "pnl": pnl})
        else:
            results.append({"symbol": sym, "success": False, "message": res.get("message")})

    return jsonify({
        "success": True,
        "message": f"Successfully squared off {len([r for r in results if r['success']])} open positions.",
        "exited_count": len([r for r in results if r['success']]),
        "results": results,
        "closed_trades": closed_trades
    })

@api_bp.route('/bot/reset-and-restart', methods=['POST'])
def reset_and_restart_bot():
    """
    Squares off any open positions, resets intraday limits, restores cash to ₹20,000,
    starts a fresh session report, and restarts the bot cleanly.
    """
    open_positions = Position.query.filter(Position.quantity > 0).all()
    for pos in open_positions:
        exit_side = "COVER" if getattr(pos, 'side', 'LONG') == "SHORT" else "SELL"
        PaperTradingEngine.execute_order(pos.symbol, exit_side, pos.quantity)
    
    Position.query.delete()
    WatchlistItem.query.delete()
    from app.models.trading import NIFTY_50_DEFAULT
    for s in NIFTY_50_DEFAULT:
        db.session.add(WatchlistItem(symbol=s))
    account = Account.query.first()
    if account:
        account.cash_balance = 20000.0
    else:
        account = Account(cash_balance=20000.0)
        db.session.add(account)
    db.session.commit()

    from app.services.bot import bot_instance
    bot_instance.logs = []
    bot_instance.last_scan_summary = {
        "total_scanned": 0,
        "buys_found": 0,
        "sells_found": 0,
        "trades_executed": 0,
        "scanner_results": []
    }
    bot_instance.start()
    return jsonify({
        "success": True,
        "message": "Bot successfully reset back to ₹20,000 and restarted fresh!",
        "cash_balance": 20000.0,
        "total_equity": 20000.0,
        "is_running": bot_instance.is_running
    })

@api_bp.route('/bot/overview', methods=['GET', 'POST'])
def get_bot_overview():
    """
    Consolidated single-flight endpoint for ALPHA:
    Combines status, portfolio metrics, active holdings, and closed trades summary in 1 request.
    Reduces Vercel serverless function invocations by 66%.
    """
    from app.services.bot import bot_instance
    from app.services.paper_trader import PaperTradingEngine
    from app.models.trading import TradeHistory

    if request.method == 'POST':
        body = request.get_json(silent=True) or {}
        client_positions = body.get('client_positions')
        explicit_clear = bool(body.get('explicit_clear', False))
        sync_positions_from_client(client_positions, explicit_clear=explicit_clear)
        client_running = body.get('is_running')
        if client_running is not None:
            bot_instance.is_running = bool(client_running)

    status_data = bot_instance.get_status()
    portfolio_data = PaperTradingEngine.get_portfolio_summary()
    from app.services.paper_trader import prune_old_trades
    prune_old_trades(TradeHistory, 100)
    trades = TradeHistory.query.filter(TradeHistory.side.in_(["SELL", "COVER"])).order_by(TradeHistory.timestamp.desc()).limit(100).all()
    closed_data = _build_closed_trades_summary(trades)

    return jsonify({
        "status": status_data,
        "portfolio": portfolio_data,
        "closed_trades": closed_data
    })

@api_bp.route('/bot/session-report', methods=['GET', 'POST', 'DELETE'])
def bot_session_report():
    from app.services.bot import bot_instance
    if request.method == 'GET':
        status = bot_instance.get_status()
        return jsonify({
            "success": True,
            "session": status.get("session", {}),
            "is_running": bot_instance.is_running
        })
    elif request.method == 'POST':
        body = request.get_json(silent=True) or {}
        if "trade" in body:
            bot_instance.record_session_trade(body["trade"])
        return jsonify({
            "success": True,
            "session": bot_instance.get_status().get("session", {})
        })
    elif request.method == 'DELETE':
        bot_instance.start_new_session()
        return jsonify({
            "success": True,
            "message": "Session trades report reset for new run",
            "session": bot_instance.get_status().get("session", {})
        })

@api_bp.route('/bot/start', methods=['POST'])
def start_bot():
    from app.services.bot import bot_instance
    config = request.get_json() or {}
    res = bot_instance.start(config)
    return jsonify(res)

@api_bp.route('/bot/stop', methods=['POST'])
def stop_bot():
    from app.services.bot import bot_instance
    res = bot_instance.stop()
    return jsonify(res)

@api_bp.route('/bot/stop-all', methods=['POST'])
def stop_all_bots():
    """Emergency master kill switch to halt ALPHA bot immediately."""
    from app.services.bot import bot_instance
    try:
        alpha_res = bot_instance.stop()
        ok = bool(alpha_res.get("success", True)) if isinstance(alpha_res, dict) else True
    except Exception as e:
        logger.exception("stop_all_bots failed while stopping ALPHA bot")
        alpha_res = {"success": False, "error": str(e)}
        ok = False

    if not ok:
        return jsonify({
            "success": False,
            "message": "Failed to stop ALPHA bot.",
            "alpha": alpha_res
        }), 500

    return jsonify({
        "success": True,
        "message": "ALPHA bot has been STOPPED immediately.",
        "alpha": alpha_res
    })

@api_bp.route('/bot/config', methods=['POST'])
def update_bot_config():
    from app.services.bot import bot_instance
    config = request.get_json(silent=True) or {}
    bot_instance.update_config(config)
    return jsonify({
        "status": "config_updated",
        "bot_state": bot_instance.get_status()
    })

@api_bp.route('/bot/tick', methods=['POST'])
def tick_bot():
    from app.services.bot import bot_instance
    body = request.get_json(silent=True) or {}
    cfg = body.get("config") or body
    if cfg and isinstance(cfg, dict):
        bot_instance.update_config(cfg)

    # Honor client's active status so serverless instances know the bot is active
    client_running = body.get('is_running')
    if client_running is None and isinstance(cfg, dict):
        client_running = cfg.get('is_running')
    if client_running is not None:
        bot_instance.is_running = bool(client_running)

    # Sync positions with client state if provided to prevent container drift
    client_positions = body.get('client_positions')
    sync_positions_from_client(client_positions)

    client_traded_symbols = body.get('client_traded_symbols')

    event = body.get('event')
    symbol = body.get('symbol')
    res = bot_instance.evaluate_signals(
        simulation_event=event, 
        target_symbol=symbol, 
        client_traded_symbols=client_traded_symbols
    )
    return jsonify({
        "status": "evaluated",
        "result": res,
        "bot_state": bot_instance.get_status()
    })

@api_bp.route('/bot/cron', methods=['GET', 'POST'])
def bot_cron():
    """
    Automated Background Cron trigger called by Vercel Cron (09:15 & 15:05 IST weekdays)
    or an external scheduler / Railway cron. Triggers prediction verification, NIFTY Bot scan,
    and post-3:00 PM EOD square-off + daily report export.
    """
    from datetime import datetime
    from app.services.bot import bot_instance

    cron_secret = os.environ.get('CRON_SECRET')
    is_prod = any(k in os.environ for k in ('VERCEL', 'VERCEL_ENV', 'AWS_LAMBDA_FUNCTION_NAME'))
    if is_prod and not cron_secret:
        return jsonify({"error": "CRON_SECRET not configured"}), 500
    if cron_secret and request.headers.get('Authorization') != f"Bearer {cron_secret}":
        return jsonify({"error": "Unauthorized"}), 401

    from app.services.ai_prediction_learner import AIPredictionLearner
    verified_now = AIPredictionLearner.verify_due_predictions()
    nifty_res = bot_instance.evaluate_signals()

    from datetime import timezone, timedelta
    now_ist = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    excel_info = None
    eod_error = None
    if now_ist.weekday() < 5 and (now_ist.hour * 60 + now_ist.minute) >= 15 * 60:
        try:
            bot_instance.auto_square_off_all_positions("3:00 PM EOD Auto Square-Off")
            from app.services.alpha_report import export_daily_excel_report
            _, excel_info = export_daily_excel_report(now_ist.strftime("%Y-%m-%d"))
        except Exception as e:
            logger.exception("EOD square-off or daily Excel export failed during cron")
            eod_error = str(e)

    return jsonify({
        "status": "cron_executed",
        "timestamp": now_ist.strftime("%Y-%m-%d %H:%M:%S"),
        "nifty_scanned": nifty_res.get("total_scanned", 0) if isinstance(nifty_res, dict) else 0,
        "nifty_bot_running": bot_instance.is_running,
        "daily_excel": excel_info,
        "eod_error": eod_error
    })


@api_bp.route('/bot/daily-report/excel', methods=['GET'])
def download_alpha_daily_excel():
    """Generates and returns Alpha's daily Excel report (.xlsx) with 5-day profit streak & learning stats."""
    from flask import send_file
    from app.services.alpha_report import export_daily_excel_report
    trade_date = request.args.get("date")
    if trade_date is not None:
        trade_date = trade_date.strip()
        try:
            datetime.strptime(trade_date, "%Y-%m-%d")
        except ValueError:
            return jsonify({"success": False, "error": "Invalid date format; expected YYYY-MM-DD"}), 400
    file_path, _ = export_daily_excel_report(trade_date or None)
    return send_file(
        file_path,
        as_attachment=True,
        download_name=os.path.basename(file_path),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


@api_bp.route('/bot/learning-stats', methods=['GET'])
def get_alpha_learning_stats():
    """Returns Alpha's self-learning strategy weights, prediction accuracy, and 5-day profit streak."""
    from app.services.alpha_learner import AlphaLearner
    from app.services.ai_prediction_learner import AIPredictionLearner
    return jsonify({
        "success": True,
        **AlphaLearner.get_learning_snapshot(),
        "prediction_learning": AIPredictionLearner.get_learning_summary(),
    })

@api_bp.route('/positions/update-sl-tp', methods=['POST'])
def update_alpha_position_sl_tp():
    from app.models.trading import Position
    from app import db
    data = request.get_json(silent=True) or {}
    symbol = str(data.get("symbol") or "").strip().upper()
    if not symbol:
        return jsonify({"success": False, "message": "Symbol required"}), 400
    pos = Position.query.filter_by(symbol=symbol).first()
    if not pos:
        return jsonify({"success": False, "message": f"Position {symbol} not found"}), 404
    try:
        if data.get("stop_loss") is not None:
            pos.stop_loss = round(_parse_finite_float(data["stop_loss"], "stop_loss", non_negative=True), 2)
        if data.get("take_profit") is not None:
            pos.take_profit = round(_parse_finite_float(data["take_profit"], "take_profit", non_negative=True), 2)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    db.session.commit()
    return jsonify({
        "success": True,
        "symbol": symbol,
        "stop_loss": pos.stop_loss,
        "take_profit": pos.take_profit
    })

@api_bp.route('/ai/predict/<symbol>', methods=['GET'])
def ai_predict_symbol(symbol):
    """Returns live AI 30-60 min future price & direction forecast for an NSE symbol."""
    try:
        horizon_min = int(request.args.get('horizon', 30))
        horizon_bars = max(3, min(12, horizon_min // 5))
        from app.services.ai_predictor import AIFuturePredictor
        res = AIFuturePredictor.predict_intraday(symbol, horizon_bars=horizon_bars)
        status = 400 if "error" in res else 200
        return jsonify(res), status
    except Exception as e:
        return jsonify({"symbol": symbol.upper(), "error": str(e)}), 500


@api_bp.route('/bot/ai-scan-dry-run', methods=['POST'])
def bot_ai_scan_dry_run():
    """Runs AI Future Prediction (30m) across top liquid NSE stocks without placing trades."""
    from concurrent.futures import ThreadPoolExecutor
    from app.models.trading import NIFTY_50_DEFAULT
    from app.services.ai_predictor import AIFuturePredictor
    from app.services.ai_prediction_learner import AIPredictionLearner
    from app.services.bot import bot_instance

    verified_now = AIPredictionLearner.verify_due_predictions()

    body = request.get_json(silent=True) or {}
    try:
        horizon_min = _parse_int(body.get('horizon', 30), 'horizon', min_value=1, max_value=240)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    horizon_bars = max(3, min(12, horizon_min // 5))
    raw_symbols = body.get('symbols')
    if raw_symbols is None:
        symbols = NIFTY_50_DEFAULT[:12]
    else:
        if not isinstance(raw_symbols, list) or not all(isinstance(s, str) and s.strip() for s in raw_symbols):
            return jsonify({"success": False, "error": "symbols must be a list of non-empty strings"}), 400
        symbols = [s.strip().upper() for s in raw_symbols[:50]]

    def _run_one(sym):
        try:
            res = AIFuturePredictor.predict_intraday(sym, horizon_bars=horizon_bars)
            return res if "error" not in res else None
        except Exception:
            return None

    forecasts = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for res in pool.map(_run_one, symbols):
            if res:
                AIPredictionLearner.log_prediction(res)
                bot_instance.last_ai_forecasts[res["symbol"]] = res
                forecasts.append(res)

    forecasts.sort(key=lambda x: abs(x.get("predicted_return_pct", 0.0)), reverse=True)
    return jsonify({
        "success": True,
        "dry_run": True,
        "verified_now": verified_now,
        "scanned": len(forecasts),
        "forecasts": forecasts,
        "learning": AIPredictionLearner.get_learning_summary(),
    })


@api_bp.route('/ai-lab/overview', methods=['GET'])
def get_ai_lab_overview():
    """
    Lightweight read-only endpoint for /ai-lab.
    Reads published Phase 4 Nifty 50 predictions and honesty metrics directly from Neon PostgreSQL
    with zero heavy ML dependencies on Vercel serverless.
    """
    from sqlalchemy import func
    from app.models.ml_models import (
        ModelEvaluationResultRow,
        ModelPredictionRow,
        ModelRegistryRow,
    )

    try:
        models = ModelRegistryRow.query.order_by(ModelRegistryRow.horizon.asc()).all()
        evals = ModelEvaluationResultRow.query.order_by(ModelEvaluationResultRow.horizon.asc()).all()

        # Latest timestamp per horizon
        latest_ts_row = db.session.query(func.max(ModelPredictionRow.timestamp_utc)).scalar()
        preds_q = ModelPredictionRow.query
        if latest_ts_row is not None:
            # Pull latest batch per symbol/horizon (latest timestamp stored for each symbol)
            preds_q = preds_q.order_by(ModelPredictionRow.timestamp_utc.desc(), ModelPredictionRow.symbol.asc())
        all_preds = preds_q.limit(600).all()

        # Group by symbol keeping newest prediction per horizon
        stocks_map = {}
        counts = {"UP_CANDIDATE": 0, "DOWN_CANDIDATE": 0, "NO_TRADE": 0, "OTHER": 0}
        trading_days = 0
        for m in models:
            p = m.params_json or {}
            trading_days = max(trading_days, int(p.get("trading_days") or 0))

        for p in all_preds:
            sym = p.symbol
            if sym not in stocks_map:
                stocks_map[sym] = {
                    "symbol": sym,
                    "display_name": sym.replace(".NS", ""),
                    "sector": p.sector,
                    "reference_price": float(p.reference_price),
                    "timestamp_utc": p.timestamp_utc.isoformat() if p.timestamp_utc else None,
                    "horizons": {},
                }
            if p.horizon in stocks_map[sym]["horizons"]:
                continue
            stocks_map[sym]["horizons"][p.horizon] = {
                "horizon": p.horizon,
                "prob_down": round(float(p.prob_down), 4),
                "prob_neutral": round(float(p.prob_neutral), 4),
                "prob_up": round(float(p.prob_up), 4),
                "predicted_direction": p.predicted_direction,
                "q10_return": round(float(p.q10_return), 6),
                "q50_return": round(float(p.q50_return), 6),
                "q90_return": round(float(p.q90_return), 6),
                "q10_price": float(p.q10_price),
                "q50_price": float(p.q50_price),
                "q90_price": float(p.q90_price),
                "decision_status": p.decision_status,
                "no_trade_reason": p.no_trade_reason,
                "model_id": p.model_id,
                "data_quality_status": p.data_quality_status,
            }
            if p.horizon == "1h":
                key = p.decision_status if p.decision_status in counts else "OTHER"
                counts[key] += 1

        stocks_list = sorted(stocks_map.values(), key=lambda x: x["display_name"])

        model_cards = []
        for m in models:
            model_cards.append({
                "model_id": m.model_id,
                "model_name": m.model_name,
                "algorithm": m.algorithm,
                "horizon": m.horizon,
                "dataset_version": m.dataset_version,
                "status": m.status,
                "approval_status": m.approval_status,
                "params": m.params_json or {},
                "val_metrics": m.val_metrics_json or {},
                "test_metrics": m.test_metrics_json or {},
                "calibration": m.calibration_json or {},
            })

        eval_cards = []
        for e in evals:
            eval_cards.append({
                "model_id": e.model_id,
                "horizon": e.horizon,
                "split_name": e.split_name,
                "metrics": e.metrics_json or {},
            })

        return jsonify({
            "success": True,
            "practice_mode": True,
            "trading_days": trading_days,
            "last_prediction_utc": latest_ts_row.isoformat() if latest_ts_row else None,
            "total_stocks": len(stocks_list),
            "counts_1h": counts,
            "stocks": stocks_list,
            "models": model_cards,
            "evaluations": eval_cards,
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "error": "AI Lab data temporarily unavailable",
            "detail": str(e)[:200],
            "stocks": [],
            "models": [],
            "evaluations": [],
        }), 500


@api_bp.route('/ai-lab/intelligence', methods=['GET'])
def get_ai_lab_intelligence():
    """Lightweight Neon-backed Phase 5 intelligence snapshot for /ai-lab."""
    from app.models.intelligence_models import (
        EnsembleEvaluationResultRow,
        EnsembleRegistryRow,
        EnsembleWeightRow,
        MarketRegimeHistoryRow,
        ModelHealthHistoryRow,
        OpportunityRankingRow,
    )
    try:
        reg = MarketRegimeHistoryRow.query.order_by(MarketRegimeHistoryRow.timestamp_utc.desc()).first()
        health = ModelHealthHistoryRow.query.order_by(ModelHealthHistoryRow.checked_at.desc()).limit(3).all()
        ens_evals = EnsembleEvaluationResultRow.query.order_by(EnsembleEvaluationResultRow.horizon.asc()).all()
        opps = OpportunityRankingRow.query.filter_by(horizon='1h').order_by(
            OpportunityRankingRow.timestamp_utc.desc(), OpportunityRankingRow.rank.asc()
        ).limit(50).all()
        weights_out = {}
        for e in EnsembleRegistryRow.query.all():
            ws = EnsembleWeightRow.query.filter_by(ensemble_id=e.ensemble_id).all()
            weights_out[e.horizon] = {w.model_name: round(float(w.weight), 4) for w in ws}

        return jsonify({
            "success": True,
            "regime": {
                "regime": reg.regime if reg else "TRANSITION",
                "confidence": round(float(reg.confidence), 3) if reg else 0.0,
                "reason": reg.reason if reg else "Waiting for data",
            },
            "health": [{"horizon": h.horizon, "status": h.status, "max_psi": round(float(h.max_psi), 4)} for h in health],
            "weights": weights_out,
            "comparisons": [{"horizon": e.horizon, "strategy": e.strategy_name, "metrics": e.metrics_json} for e in ens_evals],
            "rankings_1h": [
                {
                    "rank": o.rank,
                    "symbol": o.symbol,
                    "display_name": o.symbol.replace('.NS', ''),
                    "sector": o.sector,
                    "direction": o.predicted_direction,
                    "prob_up": round(float(o.prob_up), 4),
                    "prob_down": round(float(o.prob_down), 4),
                    "q50_return": round(float(o.q50_return), 6),
                    "net_return_est_pct": round(float(o.net_return_est_pct), 6),
                    "estimated_cost_pct": round(float(o.estimated_cost_pct), 6),
                    "quality_score": round(float(o.quality_score), 1),
                    "agreement_score": round(float(o.agreement_score), 3),
                    "disagreement_level": o.disagreement_level,
                    "decision_status": o.decision_status,
                    "reason_codes": o.reason_codes_json or [],
                }
                for o in opps
            ],
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)[:200], "rankings_1h": [], "comparisons": []}), 500


@api_bp.route('/ai-lab/accountability', methods=['GET'])
def get_ai_lab_accountability():
    """Lightweight read-only Phase 6 accountability summary for /ai-lab."""
    from sqlalchemy import func
    from app.models.ml_models import ModelPredictionRow, PredictionOutcomeRow
    from app.models.accountability_models import RetrainingRequestRow, ModelDriftEventRow
    try:
        total = db.session.query(func.count(ModelPredictionRow.id)).scalar() or 0
        completed = db.session.query(func.count(PredictionOutcomeRow.prediction_id)).scalar() or 0
        correct = db.session.query(func.count(PredictionOutcomeRow.prediction_id)).filter_by(direction_correct=True).scalar() or 0
        in_band = db.session.query(func.count(PredictionOutcomeRow.prediction_id)).filter_by(in_q10_q90_band=True).scalar() or 0
        drift_cnt = db.session.query(func.count(ModelDriftEventRow.id)).scalar() or 0
        retrain_cnt = db.session.query(func.count(RetrainingRequestRow.id)).scalar() or 0
        return jsonify({
            "success": True,
            "total_predictions": int(total),
            "completed_outcomes": int(completed),
            "pending_outcomes": int(max(0, total - completed)),
            "direction_accuracy": round(correct / completed, 4) if completed else None,
            "q10_q90_coverage": round(in_band / completed, 4) if completed else None,
            "drift_events": int(drift_cnt),
            "retraining_requests": int(retrain_cnt),
            "status": "SUFFICIENT" if completed >= 30 else "INSUFFICIENT_DATA",
            "auto_promote": False,
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)[:200]}), 500


# ==============================================================================
# PHASE 7: UNIFIED PLATFORM APIS (LIGHTWEIGHT NEON READS + RISK MATH)
# ==============================================================================

@api_bp.route('/platform/market', methods=['GET'])
def get_platform_market():
    """Real Neon-backed market overview: indices, regime, breadth & sector stats."""
    from app.models.data_engineering import MarketIndex, StockMaster, SectorMaster
    from app.models.intelligence_models import MarketRegimeHistoryRow, OpportunityRankingRow
    try:
        reg = MarketRegimeHistoryRow.query.order_by(MarketRegimeHistoryRow.timestamp_utc.desc()).first()
        # Latest candle per index symbol (prefer 5m, fallback 1d)
        idx_syms = [r[0] for r in db.session.query(MarketIndex.symbol).distinct().all()]
        indices = []
        for sym in sorted(idx_syms):
            latest = (
                MarketIndex.query.filter_by(symbol=sym)
                .order_by(MarketIndex.timestamp_utc.desc())
                .limit(2).all()
            )
            if not latest:
                continue
            cur = float(latest[0].close)
            prev = float(latest[1].close) if len(latest) > 1 else cur
            chg_pct = ((cur - prev) / prev * 100.0) if prev > 0 else 0.0
            indices.append({
                "symbol": sym,
                "price": round(cur, 2),
                "change_pct": round(chg_pct, 2),
                "timeframe": latest[0].timeframe,
                "timestamp_utc": latest[0].timestamp_utc.isoformat() if latest[0].timestamp_utc else None,
            })

        # Sector & breadth summary from latest Phase 5 opportunity rankings (1h)
        opps = OpportunityRankingRow.query.filter_by(horizon='1h').order_by(
            OpportunityRankingRow.timestamp_utc.desc()
        ).limit(50).all()
        sectors = {}
        bull_dir = bear_dir = flat_dir = 0
        for o in opps:
            sec = o.sector or "Other"
            sectors.setdefault(sec, {"sector": sec, "count": 0, "avg_q50": 0.0, "avg_quality": 0.0})
            sectors[sec]["count"] += 1
            sectors[sec]["avg_q50"] += float(o.q50_return)
            sectors[sec]["avg_quality"] += float(o.quality_score)
            if o.predicted_direction == "UP":
                bull_dir += 1
            elif o.predicted_direction == "DOWN":
                bear_dir += 1
            else:
                flat_dir += 1
        sector_list = []
        for s in sectors.values():
            c = max(s["count"], 1)
            sector_list.append({
                "sector": s["sector"],
                "stocks": s["count"],
                "avg_q50_pct": round((s["avg_q50"] / c) * 100.0, 3),
                "avg_quality": round(s["avg_quality"] / c, 1),
            })
        sector_list.sort(key=lambda x: x["avg_q50_pct"], reverse=True)

        return jsonify({
            "success": True,
            "regime": {
                "regime": reg.regime if reg else "TRANSITION",
                "confidence": round(float(reg.confidence), 3) if reg else 0.0,
                "reason": reg.reason if reg else "Insufficient data",
                "timestamp_utc": reg.timestamp_utc.isoformat() if reg and reg.timestamp_utc else None,
            },
            "indices": indices,
            "sectors": sector_list,
            "breadth_1h_forecast": {"up": bull_dir, "down": bear_dir, "flat": flat_dir, "total": len(opps)},
            "fundamentals_status": "NOT_CONNECTED",
            "universe_count": StockMaster.query.count(),
            "sector_master_count": SectorMaster.query.count(),
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)[:200], "indices": [], "sectors": []}), 500


@api_bp.route('/platform/risk-calc', methods=['POST'])
def post_platform_risk_calc():
    """Transparent position-risk calculator using realistic NSE intraday cost assumptions."""
    from quant.risk.position_risk import calculate_position_risk
    body = request.get_json(silent=True) or {}
    try:
        res = calculate_position_risk(
            entry_price=float(body.get("entry_price", 0)),
            quantity=int(body.get("quantity", 0)),
            stop_loss=float(body.get("stop_loss", 0)),
            target_price=float(body.get("target_price", 0)),
            capital=float(body.get("capital", 0)),
        )
        return jsonify({"success": True, **res})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


@api_bp.route('/platform/data-health', methods=['GET'])
def get_platform_data_health():
    """Real Neon-backed operational health across candles, indices, models, outcomes & alerts."""
    from sqlalchemy import func
    from app.models.data_engineering import HistoricalCandle, MarketIndex, StockMaster
    from app.models.ml_models import ModelPredictionRow, PredictionOutcomeRow, ModelRegistryRow
    from app.models.intelligence_models import ModelHealthHistoryRow
    from app.models.accountability_models import ModelDriftEventRow, RetrainingRequestRow
    try:
        candle_cnt = db.session.query(func.count(HistoricalCandle.id)).scalar() or 0
        idx_cnt = db.session.query(func.count(MarketIndex.id)).scalar() or 0
        latest_candle = db.session.query(func.max(HistoricalCandle.timestamp_utc)).scalar()
        sym_cnt = db.session.query(func.count(func.distinct(HistoricalCandle.symbol))).scalar() or 0
        pred_cnt = db.session.query(func.count(ModelPredictionRow.id)).scalar() or 0
        out_cnt = db.session.query(func.count(PredictionOutcomeRow.prediction_id)).scalar() or 0
        model_cnt = db.session.query(func.count(ModelRegistryRow.model_id)).scalar() or 0
        drift_cnt = db.session.query(func.count(ModelDriftEventRow.id)).scalar() or 0
        retrain_cnt = db.session.query(func.count(RetrainingRequestRow.id)).scalar() or 0
        hl = ModelHealthHistoryRow.query.order_by(ModelHealthHistoryRow.checked_at.desc()).limit(3).all()

        return jsonify({
            "success": True,
            "database": "CONNECTED",
            "provider": "Yahoo Finance (Delayed)",
            "worker_mode": "Local Windows Worker (start_market_worker.bat)",
            "historical_candles": int(candle_cnt),
            "market_indices_rows": int(idx_cnt),
            "symbols_with_data": int(sym_cnt),
            "universe_target": int(StockMaster.query.count()),
            "latest_candle_utc": latest_candle.isoformat() if latest_candle else None,
            "models_registered": int(model_cnt),
            "predictions_stored": int(pred_cnt),
            "outcomes_verified": int(out_cnt),
            "outcomes_pending": int(max(0, pred_cnt - out_cnt)),
            "drift_events": int(drift_cnt),
            "retraining_requests": int(retrain_cnt),
            "model_health": [{"horizon": h.horizon, "status": h.status, "max_psi": round(float(h.max_psi), 4)} for h in hl],
            "integrations": {
                "fundamentals_api": "NOT_CONNECTED",
                "email_sms_alerts": "NOT_CONNECTED",
                "live_broker_orders": "DISABLED (Research Only)",
            },
        })
    except Exception as e:
        return jsonify({"success": False, "database": "ERROR", "error": str(e)[:200]}), 500


@api_bp.route('/platform/adaptive', methods=['GET'])
def get_platform_adaptive():
    """Lightweight read-only Phase 8 Adaptive Intelligence summary from Neon PostgreSQL."""
    from sqlalchemy import func
    from app.models.ml_models import ModelRegistryRow, ModelPredictionRow, PredictionOutcomeRow
    from app.models.intelligence_models import MarketRegimeHistoryRow, ModelHealthHistoryRow, OpportunityRankingRow
    from app.models.accountability_models import ModelDriftEventRow, RetrainingRequestRow
    from quant.adaptive.quality_gate import evaluate_quality_gate
    try:
        reg = MarketRegimeHistoryRow.query.order_by(MarketRegimeHistoryRow.timestamp_utc.desc()).first()
        models = ModelRegistryRow.query.order_by(ModelRegistryRow.horizon.asc()).all()
        trading_days = max([int((m.params_json or {}).get('trading_days') or 0) for m in models] or [0])
        hl = ModelHealthHistoryRow.query.order_by(ModelHealthHistoryRow.checked_at.desc()).limit(3).all()
        drift_cnt = db.session.query(func.count(ModelDriftEventRow.id)).scalar() or 0
        retrain_cnt = db.session.query(func.count(RetrainingRequestRow.id)).scalar() or 0
        outcomes_cnt = db.session.query(func.count(PredictionOutcomeRow.prediction_id)).scalar() or 0
        preds_cnt = db.session.query(func.count(ModelPredictionRow.id)).scalar() or 0

        opps = OpportunityRankingRow.query.filter_by(horizon='1h').order_by(
            OpportunityRankingRow.timestamp_utc.desc(), OpportunityRankingRow.rank.asc()
        ).limit(50).all()

        gate_counts = {'HIGH_QUALITY': 0, 'MODERATE_QUALITY': 0, 'LOW_QUALITY': 0, 'NO_TRADE': 0, 'INSUFFICIENT_DATA': 0}
        health_status = hl[0].status if hl else 'INSUFFICIENT_DATA'
        sample_gates = []
        for o in opps:
            g = evaluate_quality_gate(
                calibrated_conf=max(float(o.prob_up), float(o.prob_down)),
                agreement_score=float(o.agreement_score),
                quality_score=float(o.quality_score),
                net_return_est_pct=float(o.net_return_est_pct),
                trading_days_history=trading_days,
                health_status=health_status,
            )
            gate_counts[g['gate_status']] = gate_counts.get(g['gate_status'], 0) + 1
            if len(sample_gates) < 15:
                sample_gates.append({
                    'symbol': o.symbol.replace('.NS', ''),
                    'gate_status': g['gate_status'],
                    'reason': g['reasons'][0] if g['reasons'] else '',
                    'quality_score': round(float(o.quality_score), 1),
                    'agreement_pct': round(float(o.agreement_score) * 100.0, 0),
                })

        return jsonify({
            'success': True,
            'trading_days': trading_days,
            'regime': {'regime': reg.regime if reg else 'UNCERTAIN', 'confidence': round(float(reg.confidence), 3) if reg else 0.0, 'reason': reg.reason if reg else 'Waiting'},
            'model_health_status': health_status,
            'recommended_threshold': 0.55,
            'threshold_status': 'INSUFFICIENT_DATA_RETAINED_DEFAULT' if trading_days < 20 else 'REVIEW_READY',
            'drift_alerts': int(drift_cnt),
            'retraining_requests': int(retrain_cnt),
            'predictions_total': int(preds_cnt),
            'outcomes_verified': int(outcomes_cnt),
            'auto_promote': False,
            'gate_counts_1h': gate_counts,
            'sample_gates': sample_gates,
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)[:200]}), 500


@api_bp.route('/platform/signals', methods=['GET'])
def get_platform_signals():
    """Lightweight read-only Phase 9 Multi-Factor Signal view from Neon PostgreSQL."""
    from app.models.ml_models import ModelRegistryRow
    from app.models.intelligence_models import MarketRegimeHistoryRow, ModelHealthHistoryRow, OpportunityRankingRow
    from quant.multifactor.levels import compute_analytical_levels
    from quant.multifactor.signal_engine import generate_unified_signal
    try:
        horizon = request.args.get('horizon', '1h')
        if horizon not in ('1h', '2h', '3h'):
            horizon = '1h'

        reg = MarketRegimeHistoryRow.query.order_by(MarketRegimeHistoryRow.timestamp_utc.desc()).first()
        models = ModelRegistryRow.query.all()
        trading_days = max([int((m.params_json or {}).get('trading_days') or 0) for m in models] or [0])
        hl = ModelHealthHistoryRow.query.filter_by(horizon=horizon).order_by(ModelHealthHistoryRow.checked_at.desc()).first()
        health_status = hl.status if hl else 'INSUFFICIENT_DATA'

        opps = OpportunityRankingRow.query.filter_by(horizon=horizon).order_by(
            OpportunityRankingRow.timestamp_utc.desc(), OpportunityRankingRow.rank.asc()
        ).limit(50).all()

        items = []
        for o in opps:
            # Build transparent baseline multi-factor evidence from stored Neon fields
            sig = generate_unified_signal(
                factor_scores={
                    'trend': round((float(o.q50_return) / 0.005), 3),
                    'relative_strength': round((float(o.agreement_score) - 0.5) * 2.0, 3),
                },
                prob_up=float(o.prob_up),
                prob_down=float(o.prob_down),
                prob_neutral=float(o.prob_neutral),
                net_return_est_pct=float(o.net_return_est_pct),
                trading_days_history=trading_days,
                health_status=health_status,
            )
            lvl = compute_analytical_levels(
                price=float(o.reference_price),
                direction=o.predicted_direction,
                q10_return=float(o.q10_return),
                q50_return=float(o.q50_return),
                q90_return=float(o.q90_return),
            )
            items.append({
                'symbol': o.symbol.replace('.NS', ''),
                'sector': o.sector,
                'price': float(o.reference_price),
                'signal': sig['signal'],
                'bullish_score': sig['bullish_score'],
                'bearish_score': sig['bearish_score'],
                'net_score': sig['net_score'],
                'factor_agreement': round(sig['factor_agreement'] * 100.0, 0),
                'supporting': sig['supporting_factors'],
                'contradicting': sig['contradicting_factors'],
                'entry_zone': lvl['entry_zone'],
                'stop': lvl['invalidation_stop'],
                'target_1': lvl['target_1'],
                'target_2': lvl['target_2'],
                'net_rr': lvl['net_reward_to_risk'],
                'entry_state': lvl['entry_state'],
            })

        return jsonify({
            'success': True,
            'horizon': horizon,
            'trading_days': trading_days,
            'regime': reg.regime if reg else 'UNCERTAIN',
            'health_status': health_status,
            'weight_mode': 'EQUAL_DEFAULT (Unoptimized)',
            'count': len(items),
            'signals': items,
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)[:200], 'signals': []}), 500


@api_bp.route('/platform/risk-plan', methods=['POST'])
def post_platform_risk_plan():
    """Phase 10 Intelligent Position Sizing + 10-Check Trade Approval Engine (INR, hypothetical only)."""
    from quant.risk.approval_engine import evaluate_trade_approval
    from quant.risk.profile import RiskProfile
    body = request.get_json(silent=True) or {}
    try:
        prof = RiskProfile.from_dict(body.get('profile'))
        res = evaluate_trade_approval(
            symbol=str(body.get('symbol', 'UNKNOWN')).upper(),
            sector=str(body.get('sector', 'Other')),
            entry_price=float(body.get('entry_price', 0)),
            stop_loss=float(body.get('stop_loss', 0)),
            target_price=float(body.get('target_price', 0)),
            profile=prof,
            ai_quality_status=str(body.get('ai_quality_status', 'INSUFFICIENT_DATA')),
            multi_factor_confirmed=bool(body.get('multi_factor_confirmed', False)),
            regime=str(body.get('regime', 'UNCERTAIN')),
            daily_net_pnl=float(body.get('daily_net_pnl', 0)),
            trades_today=int(body.get('trades_today', 0)),
            consecutive_losses=int(body.get('consecutive_losses', 0)),
        )
        return jsonify({'success': True, **res})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@api_bp.route('/platform/execution-plan', methods=['POST'])
def post_platform_execution_plan():
    """Phase 11 Execution Intelligence Plan (SIMULATED decision support only, never live broker orders)."""
    from quant.execution.execution_plan import build_execution_plan
    body = request.get_json(silent=True) or {}
    try:
        res = build_execution_plan(
            symbol=str(body.get('symbol', 'TCS.NS')),
            direction=str(body.get('direction', 'LONG')),
            current_price=float(body.get('current_price', 1000)),
            proposed_entry=float(body.get('proposed_entry', 1000)),
            stop_loss=float(body.get('stop_loss', 990)),
            approved_quantity=int(body.get('approved_quantity', 5)),
            bar_volume=float(body['bar_volume']) if body.get('bar_volume') not in (None, '') else None,
            volatility_pct=float(body.get('volatility_pct', 0.004)),
            volume_confirmed=bool(body.get('volume_confirmed', True)),
            strategy=str(body.get('strategy', 'LIMIT')),
        )
        return jsonify({'success': True, **res})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@api_bp.route('/platform/strategy', methods=['GET'])
def get_platform_strategy():
    """Lightweight Neon-backed Phase 12 Strategy Intelligence overview (honest OOS metrics)."""
    from app.models.intelligence_models import EnsembleEvaluationResultRow, MarketRegimeHistoryRow
    from app.models.ml_models import ModelRegistryRow
    from app.models.accountability_models import PaperTradeRecordRow
    from quant.strategy.adaptive_selector import recommend_strategy_for_regime
    from quant.strategy.metrics import evaluate_strategy_metrics
    try:
        reg = MarketRegimeHistoryRow.query.order_by(MarketRegimeHistoryRow.timestamp_utc.desc()).first()
        regime_name = reg.regime if reg else 'UNCERTAIN'
        models = ModelRegistryRow.query.all()
        trading_days = max([int((m.params_json or {}).get('trading_days') or 0) for m in models] or [0])

        paper_rows = PaperTradeRecordRow.query.all()
        paper_metrics = evaluate_strategy_metrics([float(r.net_pnl) for r in paper_rows])

        ens_evals = EnsembleEvaluationResultRow.query.order_by(EnsembleEvaluationResultRow.horizon.asc()).all()
        leaderboard = []
        for e in ens_evals:
            m = e.metrics_json or {}
            dm = m.get('direction') or {}
            ex = m.get('expectancy') or {}
            qm = m.get('quantiles') or {}
            leaderboard.append({
                'name': f"{e.horizon} · {e.strategy_name}",
                'horizon': e.horizon,
                'strategy': e.strategy_name,
                'status': 'VALIDATION',
                'accuracy': dm.get('accuracy'),
                'log_loss': dm.get('log_loss'),
                'coverage': qm.get('q10_q90_coverage'),
                'signals': ex.get('eligible_signals', 0),
                'net_expectancy_pct': ex.get('net_expectancy_pct', 0.0),
                'total_trades': ex.get('eligible_signals', 0),
                'net_profit': ex.get('net_expectancy_pct', 0.0),
            })

        rec = recommend_strategy_for_regime(regime_name, leaderboard, min_trades=30)
        return jsonify({
            'success': True,
            'regime': regime_name,
            'trading_days': trading_days,
            'recommendation': rec,
            'paper_metrics': paper_metrics,
            'leaderboard': leaderboard,
            'auto_promote': False,
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)[:200], 'leaderboard': []}), 500


@api_bp.route('/bot/brain-status', methods=['GET'])
def get_bot_brain_status():
    """Returns live Neon Brain connection status & Risk/Timing-filtered paper trade candidates for Alpha."""
    from app.services.alpha_brain_bridge import fetch_live_brain_status
    horizon = request.args.get('horizon', '1h')
    if horizon not in ('1h', '2h', '3h'):
        horizon = '1h'
    brain = fetch_live_brain_status(horizon=horizon)
    return jsonify({'success': bool(brain.get('connected')), **brain})


@api_bp.route('/bot/brain-trade-cycle', methods=['POST'])
def run_bot_brain_trade_cycle():
    """
    Executes Alpha's paper-trading cycle STRICTLY from Brain-approved candidates.
    Enforces trading hours, live DB risk state, and persists SL/TP/strategy onto Position.
    Respects Brain NO_TRADE and Phase 10 Risk rejections (zero forced trades, zero live orders).
    """
    from app.models.trading import Position
    from app.services.alpha_brain_bridge import fetch_live_brain_status
    from app.services.bot import bot_instance, is_alpha_trading_hours
    from app.services.paper_trader import PaperTradingEngine

    body = request.get_json(silent=True) or {}
    horizon = str(body.get('horizon', '1h'))
    if horizon not in ('1h', '2h', '3h'):
        horizon = '1h'

    brain = fetch_live_brain_status(horizon=horizon)
    if not brain.get('connected'):
        return jsonify({'success': False, 'paper_only': True, 'brain': brain, 'executed_paper_trades': []}), 503

    dry_run = bool(body.get('dry_run', False))
    if not is_alpha_trading_hours() and not dry_run:
        bot_instance.add_log("🧠 [BRAIN HOLD] Outside Alpha trading hours (09:15–15:00 IST). No paper order placed.", "INFO")
        return jsonify({'success': True, 'paper_only': True, 'market_closed_hold': True, 'brain': brain, 'executed_paper_trades': []})

    executed = []
    if brain.get('approved_candidates'):
        for c in brain['approved_candidates'][:2]:
            side = 'BUY' if c['direction'] == 'LONG' else 'SELL'
            if dry_run:
                executed.append({
                    'symbol': c['symbol'], 'side': side, 'quantity': c['quantity'],
                    'price': c['price'], 'stop_loss': c['stop_loss'], 'take_profit': c['target_1'],
                    'dry_run': True,
                })
                continue
            res = PaperTradingEngine.execute_order(c['symbol'], side, int(c['quantity']))
            if res.get('success'):
                pos = Position.query.filter_by(symbol=c['symbol']).first()
                if pos and pos.quantity > 0:
                    pos.stop_loss = float(c['stop_loss'])
                    pos.take_profit = float(c['target_1'])
                    pos.peak_price = float(res.get('price') or c['price'])
                    if hasattr(pos, 'strategy_name'):
                        pos.strategy_name = 'BRAIN_V1'
                    db.session.commit()
                executed.append({
                    'symbol': c['symbol'], 'side': side, 'quantity': c['quantity'],
                    'price': res.get('price'), 'stop_loss': c['stop_loss'], 'take_profit': c['target_1'],
                })
                bot_instance.add_log(f"🧠 [BRAIN PAPER {side}] {c['quantity']} {c['symbol']} @ ₹{res.get('price')} (SL ₹{c['stop_loss']}, T1 ₹{c['target_1']})", "SUCCESS")
    else:
        bot_instance.add_log(f"🧠 [BRAIN HOLD] {brain.get('summary', 'No approved trades')}", "INFO")

    return jsonify({
        'success': True,
        'paper_only': True,
        'dry_run': dry_run,
        'brain': brain,
        'executed_paper_trades': executed,
    })


# ==============================================================================
# PHASE 13: CONSOLIDATED CONFIG, UNIFIED STATE & HONEST HEALTH MATRIX
# ==============================================================================

@api_bp.route('/platform/config', methods=['GET'])
def get_platform_config():
    """Authoritative single-source-of-truth trading configuration (Phase 13)."""
    from app.services.platform_config import platform_config
    return jsonify({'success': True, 'config': platform_config.as_dict(), 'history_count': len(platform_config.get_history())})


@api_bp.route('/platform/state', methods=['GET'])
def get_platform_state():
    """Unified 8-state trading model + honest module health matrix (Phase 13)."""
    from sqlalchemy import func
    from app.models.data_engineering import HistoricalCandle
    from app.models.ml_models import ModelRegistryRow
    from app.services.bot import bot_instance
    from app.services.trading_state import build_health_matrix, compute_system_state
    try:
        candle_cnt = int(db.session.query(func.count(HistoricalCandle.id)).scalar() or 0)
        models = ModelRegistryRow.query.all()
        brain_days = max([int((m.params_json or {}).get('trading_days') or 0) for m in models] or [0])
        db_ok = True
    except Exception:
        candle_cnt = 0
        models = []
        brain_days = 0
        db_ok = False

    state = compute_system_state(
        db_connected=db_ok,
        bot_running=bool(getattr(bot_instance, 'is_running', False)),
        daily_risk_restricted=bool(getattr(bot_instance, 'daily_circuit_tripped', False)),
        live_broker_connected=False,
    )
    matrix = build_health_matrix(
        db_connected=db_ok,
        candles_count=candle_cnt,
        models_count=len(models),
        brain_connected=(db_ok and len(models) > 0),
        brain_days=brain_days,
        risk_restricted=bool(getattr(bot_instance, 'daily_circuit_tripped', False)),
    )
    return jsonify({'success': db_ok, 'state': state, **matrix})


@api_bp.route('/platform/health-matrix', methods=['GET'])
def get_platform_health_matrix():
    return get_platform_state()


# ==============================================================================
# PHASE 14: MULTI-HORIZON AI PRICE FORECASTING ENGINE (30M / 1H / 2H / 3H)
# ==============================================================================

@api_bp.route('/forecasts', methods=['GET'])
def api_phase14_forecasts():
    """Paginated & filterable 50-stock × 4-horizon forecast table."""
    from app.services.phase14_forecast_service import get_forecasts_table
    limit = request.args.get('limit', default=50, type=int)
    offset = request.args.get('offset', default=0, type=int)
    res = get_forecasts_table(
        symbol=request.args.get('symbol'),
        horizon=request.args.get('horizon'),
        direction=request.args.get('direction'),
        data_quality=request.args.get('data_quality'),
        limit=limit,
        offset=offset,
    )
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/forecast/<symbol>', methods=['GET'])
def api_phase14_forecast_symbol(symbol):
    """All 4 horizon forecasts for one NSE Nifty 50 stock."""
    from app.services.phase14_forecast_service import get_symbol_forecast
    res = get_symbol_forecast(symbol)
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/forecast/<symbol>/<horizon>', methods=['GET'])
def api_phase14_forecast_symbol_horizon(symbol, horizon):
    """Single stock + single horizon (30M, 1H, 2H, 3H) forecast payload."""
    from app.services.phase14_forecast_service import get_symbol_forecast
    res = get_symbol_forecast(symbol, horizon=horizon)
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/forecast-performance', methods=['GET'])
def api_phase14_forecast_performance():
    """Out-of-sample benchmark, calibration, and interval coverage by horizon."""
    from app.services.phase14_forecast_service import get_performance_report
    res = get_performance_report()
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/forecast-history/<symbol>', methods=['GET'])
def api_phase14_forecast_history(symbol):
    """Persistent logged forecast history from DB (never fabricated)."""
    from app.services.phase14_forecast_service import get_symbol_history
    limit = request.args.get('limit', default=100, type=int)
    res = get_symbol_history(symbol, limit=limit)
    return jsonify(res), (200 if res.get('success') else 500)


@api_bp.route('/forecast-model-health', methods=['GET'])
def api_phase14_forecast_model_health():
    """Honest Phase 14 model health & degradation alerts per horizon."""
    from app.services.phase14_forecast_service import get_model_health_report
    res = get_model_health_report()
    return jsonify(res), (200 if res.get('success') else 404)


# ==============================================================================
# PHASE 15: ADAPTIVE MARKET REGIME INTELLIGENCE ENGINE
# ==============================================================================

@api_bp.route('/regime/current', methods=['GET'])
def api_phase15_regime_current():
    from app.services.phase15_regime_service import get_current_regime
    res = get_current_regime()
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/regime/market-overview', methods=['GET'])
def api_phase15_regime_overview():
    from app.services.phase15_regime_service import get_market_overview
    res = get_market_overview(
        regime_filter=request.args.get('regime'),
        vol_filter=request.args.get('volatility'),
    )
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/regime/strategy-compatibility', methods=['GET'])
def api_phase15_regime_compat():
    from app.services.phase15_regime_service import get_strategy_compatibility
    res = get_strategy_compatibility()
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/regime/model-health', methods=['GET'])
def api_phase15_regime_health():
    from app.services.phase15_regime_service import get_regime_model_health
    res = get_regime_model_health()
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/regime/history/<symbol>', methods=['GET'])
def api_phase15_regime_history(symbol):
    from app.services.phase15_regime_service import get_symbol_regime_history
    res = get_symbol_regime_history(symbol)
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/regime/<symbol>', methods=['GET'])
def api_phase15_regime_symbol(symbol):
    from app.services.phase15_regime_service import get_symbol_regime
    res = get_symbol_regime(symbol)
    return jsonify(res), (200 if res.get('success') else 404)


# ==============================================================================
# PHASE 16: MULTI-MODEL CONSENSUS INTELLIGENCE & UNIFIED DECISION ENGINE
# ==============================================================================

@api_bp.route('/consensus/market', methods=['GET'])
def api_phase16_consensus_market():
    from app.services.phase16_consensus_service import get_market_consensus
    res = get_market_consensus()
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/consensus/universe', methods=['GET'])
def api_phase16_consensus_universe():
    from app.services.phase16_consensus_service import get_universe_consensus
    res = get_universe_consensus(
        horizon=request.args.get('horizon', default='1H'),
        decision=request.args.get('decision'),
        min_quality=request.args.get('min_quality', type=float),
        limit=request.args.get('limit', default=60, type=int),
        offset=request.args.get('offset', default=0, type=int),
    )
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/consensus/source-reliability', methods=['GET'])
def api_phase16_consensus_reliability():
    from app.services.phase16_consensus_service import get_consensus_source_reliability
    res = get_consensus_source_reliability()
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/consensus/performance', methods=['GET'])
def api_phase16_consensus_performance():
    from app.services.phase16_consensus_service import get_consensus_performance
    res = get_consensus_performance()
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/consensus/model-health', methods=['GET'])
def api_phase16_consensus_health():
    from app.services.phase16_consensus_service import get_consensus_model_health
    res = get_consensus_model_health()
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/consensus/history/<symbol>', methods=['GET'])
def api_phase16_consensus_history(symbol):
    from app.services.phase16_consensus_service import get_consensus_history
    res = get_consensus_history(symbol)
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/consensus/<symbol>', methods=['GET'])
def api_phase16_consensus_symbol(symbol):
    from app.services.phase16_consensus_service import get_symbol_consensus
    res = get_symbol_consensus(symbol)
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/consensus/<symbol>/<horizon>', methods=['GET'])
def api_phase16_consensus_symbol_horizon(symbol, horizon):
    from app.services.phase16_consensus_service import get_symbol_consensus
    res = get_symbol_consensus(symbol, horizon=horizon)
    return jsonify(res), (200 if res.get('success') else 404)


# ==============================================================================
# PHASE 17: ADVANCED RISK INTELLIGENCE ENGINE (SHADOW MODE)
# ==============================================================================

def _load_real_paper_positions():
    """Read real open paper positions from DB (never fabricate positions)."""
    try:
        from app.models.trading import Position
        rows = Position.query.filter(Position.quantity > 0).all()
        return [{
            'symbol': r.symbol,
            'side': getattr(r, 'side', 'LONG') or 'LONG',
            'qty': int(round(float(getattr(r, 'quantity', 0) or 0))),
            'entry_price': float(getattr(r, 'average_price', 0) or 0),
            'current_price': float(getattr(r, 'average_price', 0) or 0),
            'stop_loss': float(getattr(r, 'stop_loss', 0) or 0),
            'sector': 'UNCLASSIFIED',
            'strategy': str(getattr(r, 'strategy_name', 'ALPHA') or 'ALPHA'),
            'horizon': '1H',
        } for r in rows]
    except Exception:
        logger.exception("Failed to load real paper positions")
        return []


@api_bp.route('/risk/v2/portfolio', methods=['GET'])
def api_phase17_risk_portfolio():
    from quant.risk_intelligence import compute_portfolio_risk_snapshot
    pos = _load_real_paper_positions()
    snap = compute_portfolio_risk_snapshot(positions=pos, account_mode='PAPER')
    return jsonify({
        'success': True,
        'phase': 17,
        'enforcement_mode': 'SHADOW',
        'zerodha_broker_status': 'NOT_CONNECTED',
        'paper_live_isolated': True,
        'snapshot': snap,
    })


@api_bp.route('/risk/v2/stress-test', methods=['GET'])
def api_phase17_risk_stress_test():
    from quant.risk_intelligence import compute_portfolio_risk_snapshot, run_portfolio_stress_tests
    pos = _load_real_paper_positions()
    snap = compute_portfolio_risk_snapshot(positions=pos, account_mode='PAPER')
    return jsonify({'success': True, 'phase': 17, **run_portfolio_stress_tests(snap)})


@api_bp.route('/risk/v2/evaluate', methods=['POST'])
def api_phase17_risk_evaluate():
    from quant.risk_intelligence import advanced_risk_engine
    body = request.get_json(silent=True) or {}
    required = ('symbol', 'side', 'entry_price', 'stop_loss', 'target_price', 'requested_qty')
    missing = [k for k in required if k not in body]
    if missing:
        return jsonify({'success': False, 'error': f'Missing required fields: {missing}'}), 400
    pos = _load_real_paper_positions()
    res = advanced_risk_engine.evaluate_proposal(
        proposal_id=body.get('proposal_id'),
        symbol=str(body['symbol']).upper(),
        side=str(body['side']).upper(),
        entry_price=float(body['entry_price']),
        stop_loss=float(body['stop_loss']),
        target_price=float(body['target_price']),
        requested_qty=int(body['requested_qty']),
        positions=pos,
        regime_label=str(body.get('regime_label', 'UNCERTAIN')),
        volatility_state=str(body.get('volatility_state', 'NORMAL_VOLATILITY')),
        consecutive_losses=int(body.get('consecutive_losses', 0)),
        data_stale=bool(body.get('data_stale', False)),
        broker_inconsistent=bool(body.get('broker_inconsistent', False)),
        consensus_conflicts=bool(body.get('consensus_conflicts', False)),
    )
    return jsonify({'success': True, 'phase': 17, 'decision': res})


@api_bp.route('/risk/v2/audit-log', methods=['GET'])
def api_phase17_risk_audit_log():
    from quant.risk_intelligence import advanced_risk_engine
    limit = request.args.get('limit', default=50, type=int)
    logs = advanced_risk_engine.get_audit_log(limit=limit)
    return jsonify({'success': True, 'phase': 17, 'enforcement_mode': advanced_risk_engine.get_mode(), 'count': len(logs), 'records': logs})


@api_bp.route('/risk/v2/health', methods=['GET'])
def api_phase17_risk_health():
    from app.services.platform_config import platform_config
    from quant.risk_intelligence import advanced_risk_engine
    cfg = platform_config.get()
    return jsonify({
        'success': True,
        'phase': 17,
        'enforcement_mode': advanced_risk_engine.get_mode(),
        'config_version': cfg.config_version,
        'live_trading_enabled': cfg.live_trading_enabled,
        'can_increase_hard_limits': False,
        'zerodha_reconciliation': 'NOT_CONNECTED',
        'paper_live_isolated': True,
    })


# ==============================================================================
# PHASE 18: INTELLIGENT TRADE EXECUTION ENGINE & CENTRALIZED OMS (PAPER_SHADOW)
# ==============================================================================

@api_bp.route('/execution/v2/health', methods=['GET'])
def api_phase18_exec_health():
    from quant.oms import oms_engine
    return jsonify({'success': True, 'phase': 18, **oms_engine.get_health()})


@api_bp.route('/execution/v2/orders', methods=['GET'])
def api_phase18_exec_orders():
    from quant.oms import oms_engine
    limit = request.args.get('limit', default=50, type=int)
    orders = oms_engine.list_orders(limit=limit)
    return jsonify({'success': True, 'phase': 18, 'count': len(orders), 'orders': orders})


@api_bp.route('/execution/v2/submit', methods=['POST'])
def api_phase18_exec_submit():
    from quant.oms import oms_engine, select_order_type
    body = request.get_json(silent=True) or {}
    required = ('idempotency_key', 'symbol', 'side', 'qty', 'reference_price')
    missing = [k for k in required if k not in body]
    if missing:
        return jsonify({'success': False, 'error': f'Missing required fields: {missing}'}), 400
    try:
        qty = _parse_int(body['qty'], 'qty', min_value=1)
        reference_price = _parse_finite_float(body['reference_price'], 'reference_price', positive=True)
        relative_volume = _parse_finite_float(body.get('relative_volume', 1.0), 'relative_volume', non_negative=True)
        risk_approved_qty = _parse_int(body.get('risk_approved_qty', 0), 'risk_approved_qty', min_value=0)
        spread_pct = _parse_finite_float(body['spread_pct'], 'spread_pct', non_negative=True) if body.get('spread_pct') is not None else None
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    ot = select_order_type(
        spread_pct=spread_pct,
        volatility_state=str(body.get('volatility_state', 'NORMAL_VOLATILITY')),
        relative_volume=relative_volume,
        urgency=str(body.get('urgency', 'NORMAL')),
        qty=qty,
    )
    order = oms_engine.create_and_submit(
        idempotency_key=str(body['idempotency_key']),
        symbol=str(body['symbol']),
        side=str(body['side']),
        qty=qty,
        reference_price=reference_price,
        order_type=ot['order_type'],
        risk_authorization_token=body.get('risk_authorization_token'),
        risk_approved_qty=risk_approved_qty,
        data_stale=bool(body.get('data_stale', False)),
        simulate_timeout=bool(body.get('simulate_timeout', False)),
        account_mode=str(body.get('account_mode', 'PAPER')),
    )
    return jsonify({'success': True, 'phase': 18, 'order_selection': ot, 'order': order})


@api_bp.route('/execution/v2/reconcile', methods=['GET'])
def api_phase18_exec_reconcile():
    from quant.oms import oms_engine, reconcile_internal_vs_broker
    res = reconcile_internal_vs_broker(oms_engine.list_orders(limit=100), broker_orders=None)
    return jsonify({'success': True, 'phase': 18, **res})


@api_bp.route('/execution/v2/halt', methods=['POST'])
def api_phase18_exec_halt():
    from quant.oms import oms_engine
    body = request.get_json(silent=True) or {}
    halted = bool(body.get('halted', True))
    return jsonify({'success': True, 'phase': 18, **oms_engine.halt_new_entries(halted)})


# ==============================================================================
# PHASE 19: ADVANCED PORTFOLIO OPTIMIZATION & CAPITAL ALLOCATION (SHADOW MODE)
# ==============================================================================

def _p19_context(horizon: str = '2H', method: str = 'conservative_preservation'):
    from app.services.phase15_regime_service import load_phase15_snapshot
    from app.services.phase16_consensus_service import load_phase16_snapshot
    from quant.portfolio_opt.allocator import allocate_portfolio_capital
    from quant.portfolio_opt.ranking import detect_horizon_conflicts, rank_consensus_opportunities
    from quant.portfolio_opt.reservations import reservation_ledger

    p15 = load_phase15_snapshot() or {}
    p16 = load_phase16_snapshot() or {}
    uni = p16.get('universe') or {}
    regime_label = (p15.get('market_current') or {}).get('regime_label', 'UNCERTAIN')
    conflicts = detect_horizon_conflicts(uni)
    conflict_syms = {c['symbol'] for c in conflicts}
    ranked = rank_consensus_opportunities(uni, horizon=horizon, conflict_symbols=conflict_syms)
    open_pos = _load_real_paper_positions()
    alloc = allocate_portfolio_capital(
        ranked,
        open_positions_count=len(open_pos),
        reserved_capital_inr=reservation_ledger.total_reserved_inr(),
        regime_label=regime_label,
        method=method,
    )
    return {
        'horizon': horizon.upper(),
        'regime_label': regime_label,
        'horizon_conflicts': conflicts,
        'ranked_opportunities': ranked,
        'allocation': alloc,
        'open_positions_count': len(open_pos),
    }


@api_bp.route('/portfolio/v2/overview', methods=['GET'])
def api_phase19_overview():
    h = request.args.get('horizon', default='2H')
    m = request.args.get('method', default='conservative_preservation')
    ctx = _p19_context(horizon=h, method=m)
    return jsonify({
        'success': True,
        'phase': 19,
        'allocation_mode': 'SHADOW',
        'auto_allocate': False,
        'live_trading_enabled': False,
        **ctx,
    })


@api_bp.route('/portfolio/v2/rankings', methods=['GET'])
def api_phase19_rankings():
    h = request.args.get('horizon', default='2H')
    ctx = _p19_context(horizon=h)
    return jsonify({
        'success': True,
        'phase': 19,
        'horizon': ctx['horizon'],
        'count': len(ctx['ranked_opportunities']),
        'horizon_conflicts': ctx['horizon_conflicts'],
        'rankings': ctx['ranked_opportunities'],
    })


@api_bp.route('/portfolio/v2/allocate', methods=['GET'])
def api_phase19_allocate():
    h = request.args.get('horizon', default='2H')
    m = request.args.get('method', default='conservative_preservation')
    ctx = _p19_context(horizon=h, method=m)
    return jsonify({'success': True, 'phase': 19, 'horizon': ctx['horizon'], **ctx['allocation']})


@api_bp.route('/portfolio/v2/reservations', methods=['GET'])
def api_phase19_reservations():
    from quant.portfolio_opt.reservations import reservation_ledger
    items = reservation_ledger.list_all()
    return jsonify({
        'success': True,
        'phase': 19,
        'total_reserved_inr': reservation_ledger.total_reserved_inr(),
        'count': len(items),
        'reservations': items,
    })


@api_bp.route('/portfolio/v2/reserve', methods=['POST'])
def api_phase19_reserve():
    from app.services.platform_config import platform_config
    from quant.portfolio_opt.reservations import reservation_ledger
    body = request.get_json(silent=True) or {}
    for k in ('proposal_id', 'symbol', 'amount_inr'):
        if k not in body:
            return jsonify({'success': False, 'error': f'Missing {k}'}), 400
    try:
        amount_inr = _parse_finite_float(body['amount_inr'], 'amount_inr', positive=True)
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    res = reservation_ledger.reserve(
        proposal_id=str(body['proposal_id']),
        symbol=str(body['symbol']),
        amount_inr=amount_inr,
        available_capital_inr=float(platform_config.get().starting_capital_inr),
    )
    return jsonify({'success': res.get('status') != 'REJECTED', 'phase': 19, 'reservation': res}), (200 if res.get('status') != 'REJECTED' else 400)


@api_bp.route('/portfolio/v2/health', methods=['GET'])
def api_phase19_health():
    from app.services.platform_config import platform_config
    cfg = platform_config.get()
    return jsonify({
        'success': True,
        'phase': 19,
        'allocation_mode': 'SHADOW',
        'auto_allocate': False,
        'can_exceed_phase17_limits': False,
        'live_trading_enabled': cfg.live_trading_enabled,
        'config_version': cfg.config_version,
        'zerodha_funds_status': 'NOT_CONNECTED',
    })


# ==============================================================================
# PHASE 20: INTELLIGENT POSITION MANAGEMENT & DYNAMIC EXIT ENGINE (PAPER_SHADOW)
# ==============================================================================

@api_bp.route('/positions/v2/active', methods=['GET'])
def api_phase20_active_positions():
    pos = _load_real_paper_positions()
    return jsonify({
        'success': True,
        'phase': 20,
        'execution_mode': 'PAPER_SHADOW',
        'count': len(pos),
        'positions': pos,
    })


@api_bp.route('/positions/v2/evaluate', methods=['POST'])
def api_phase20_evaluate():
    from quant.position_mgmt import position_mgmt_engine
    body = request.get_json(silent=True) or {}
    required = ('position_id', 'symbol', 'side', 'entry_price', 'current_price', 'remaining_qty', 'initial_stop_loss', 'current_stop_loss', 'target_price')
    missing = [k for k in required if k not in body]
    if missing:
        return jsonify({'success': False, 'error': f'Missing required fields: {missing}'}), 400
    try:
        entry_price = _parse_finite_float(body['entry_price'], 'entry_price', positive=True)
        current_price = _parse_finite_float(body['current_price'], 'current_price', positive=True)
        remaining_qty = _parse_int(body['remaining_qty'], 'remaining_qty', min_value=0)
        initial_stop_loss = _parse_finite_float(body['initial_stop_loss'], 'initial_stop_loss', positive=True)
        current_stop_loss = _parse_finite_float(body['current_stop_loss'], 'current_stop_loss', positive=True)
        target_price = _parse_finite_float(body['target_price'], 'target_price', positive=True)
        highest_price = _parse_finite_float(body['highest_price'], 'highest_price', positive=True) if body.get('highest_price') is not None else None
        lowest_price = _parse_finite_float(body['lowest_price'], 'lowest_price', positive=True) if body.get('lowest_price') is not None else None
        holding_minutes = _parse_int(body.get('holding_minutes', 0), 'holding_minutes', min_value=0)
        data_age_minutes = _parse_finite_float(body.get('data_age_minutes', 0.0), 'data_age_minutes', non_negative=True)
        ai_confidence_drop = _parse_finite_float(body.get('ai_confidence_drop', 0.0), 'ai_confidence_drop')
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    res = position_mgmt_engine.evaluate_position(
        position_id=str(body['position_id']),
        symbol=str(body['symbol']),
        side=str(body['side']),
        entry_price=entry_price,
        current_price=current_price,
        remaining_qty=remaining_qty,
        initial_stop_loss=initial_stop_loss,
        current_stop_loss=current_stop_loss,
        target_price=target_price,
        highest_price=highest_price,
        lowest_price=lowest_price,
        holding_minutes=holding_minutes,
        data_age_minutes=data_age_minutes,
        thesis_reversed=bool(body.get('thesis_reversed', False)),
        ai_confidence_drop=ai_confidence_drop,
        regime_label=str(body.get('regime_label', 'NORMAL')),
        add_qty_approved=bool(body.get('add_qty_approved', False)),
        risk_veto=bool(body.get('risk_veto', False)),
        near_market_close=bool(body.get('near_market_close', False)),
    )
    return jsonify({'success': True, 'phase': 20, 'decision': res})


@api_bp.route('/positions/v2/history', methods=['GET'])
def api_phase20_history():
    from quant.position_mgmt import position_mgmt_engine
    limit = request.args.get('limit', default=50, type=int)
    logs = position_mgmt_engine.get_audit_log(limit=limit)
    return jsonify({'success': True, 'phase': 20, 'count': len(logs), 'history': logs})


@api_bp.route('/positions/v2/kill-switch', methods=['POST'])
def api_phase20_kill_switch():
    from quant.position_mgmt import position_mgmt_engine
    body = request.get_json(silent=True) or {}
    return jsonify({'success': True, 'phase': 20, **position_mgmt_engine.set_kill_switch(bool(body.get('active', True)))})


@api_bp.route('/positions/v2/health', methods=['GET'])
def api_phase20_health():
    from quant.position_mgmt import position_mgmt_engine
    return jsonify({
        'success': True,
        'phase': 20,
        'execution_mode': 'PAPER_SHADOW',
        'live_trading_enabled': False,
        'config': position_mgmt_engine.cfg.to_dict(),
    })


# ==============================================================================
# PHASE 21: TRADING PERFORMANCE INTELLIGENCE & CONTROLLED SELF-LEARNING
# ==============================================================================

def _load_real_closed_trades():
    """Read real closed paper trades from DB (never fabricate trades or P&L)."""
    try:
        from app.models.trading import TradeHistory
        rows = TradeHistory.query.filter(TradeHistory.side.in_(['SELL', 'COVER'])).order_by(TradeHistory.timestamp.desc()).all()
        result = []
        for r in rows:
            charges = float(getattr(r, 'charges', 0.0) or 0.0)
            net_pnl = float(getattr(r, 'realized_pnl', 0.0) or 0.0)
            gross_pnl = round(net_pnl + charges, 2)
            result.append({
                'symbol': r.symbol,
                'status': 'CLOSED',
                'strategy_name': 'ALPHA',
                'gross_pnl': gross_pnl,
                'charges': round(charges, 2),
                'net_pnl': round(net_pnl, 2),
            })
        return result
    except Exception:
        logger.exception("Failed to load real closed trades")
        return []


@api_bp.route('/performance/v2/overview', methods=['GET'])
def api_phase21_overview():
    from quant.performance_intel import compute_performance_metrics, detect_performance_degradation
    trades = _load_real_closed_trades()
    metrics = compute_performance_metrics(trades)
    deg = detect_performance_degradation(metrics)
    return jsonify({
        'success': True,
        'phase': 21,
        'account_mode': 'PAPER',
        'auto_modify_live': False,
        'auto_promote_candidates': False,
        'metrics': metrics,
        'degradation': deg,
    })


@api_bp.route('/performance/v2/strategies', methods=['GET'])
def api_phase21_strategies():
    from quant.performance_intel import classify_strategies
    trades = _load_real_closed_trades()
    return jsonify({
        'success': True,
        'phase': 21,
        'account_mode': 'PAPER',
        'strategies': classify_strategies(trades),
    })


@api_bp.route('/performance/v2/models', methods=['GET'])
def api_phase21_models():
    from app.services.phase14_forecast_service import get_performance_report
    from app.services.phase15_regime_service import load_phase15_snapshot
    p14 = get_performance_report()
    p15 = load_phase15_snapshot() or {}
    return jsonify({
        'success': True,
        'phase': 21,
        'auto_promote': False,
        'phase14_horizons': p14.get('horizons') if p14.get('success') else None,
        'phase15_observed_1h_by_regime': p15.get('observed_1h_by_regime'),
    })


@api_bp.route('/performance/v2/candidates', methods=['GET', 'POST'])
def api_phase21_candidates():
    from quant.performance_intel import shadow_registry
    if request.method == 'POST':
        body = request.get_json(silent=True) or {}
        if 'name' not in body:
            return jsonify({'success': False, 'error': 'Missing candidate name'}), 400
        rec = shadow_registry.register(
            name=str(body['name']),
            params=body.get('params') or {},
            rationale=str(body.get('rationale', 'Shadow experiment')),
            oos_metrics=body.get('oos_metrics'),
        )
        return jsonify({'success': True, 'phase': 21, 'candidate': rec})
    items = shadow_registry.list_all()
    return jsonify({'success': True, 'phase': 21, 'auto_promote': False, 'count': len(items), 'candidates': items})


@api_bp.route('/performance/v2/health', methods=['GET'])
def api_phase21_health():
    return jsonify({
        'success': True,
        'phase': 21,
        'mode': 'CONTROLLED_LEARNING_SHADOW',
        'auto_modify_live': False,
        'auto_promote_candidates': False,
        'paper_live_isolated': True,
    })


# ==============================================================================
# PHASE 22: ADAPTIVE MARKET INTELLIGENCE & MULTI-STRATEGY COORDINATION
# ==============================================================================

@api_bp.route('/coordination/v2/overview', methods=['GET'])
def api_phase22_overview():
    from app.services.phase15_regime_service import load_phase15_snapshot
    from quant.performance_intel import classify_strategies
    from quant.strategy_coord import evaluate_no_trade_conditions, score_and_rank_strategies

    p15 = load_phase15_snapshot() or {}
    mc = p15.get('market_current') or {}
    regime_label = str(mc.get('regime_label', 'UNCERTAIN'))
    vol_state = str(mc.get('volatility_state', 'NORMAL_VOLATILITY'))
    days = int(p15.get('trading_days') or 5)

    perf = classify_strategies(_load_real_closed_trades())
    ranked = score_and_rank_strategies(regime_label=regime_label, volatility_state=vol_state, perf_by_strategy=perf, trading_days=days)
    no_trade = evaluate_no_trade_conditions(regime_label=regime_label, volatility_state=vol_state, trading_days=days)

    return jsonify({
        'success': True,
        'phase': 22,
        'mode': 'SHADOW_COORDINATION',
        'auto_modify_live': False,
        'risk_engine_final_authority': True,
        'live_trading_enabled': False,
        'market_regime': mc,
        'no_trade': no_trade,
        'ranked_strategies': ranked,
        'recent_transitions': (p15.get('market_transitions') or [])[-6:],
    })


@api_bp.route('/coordination/v2/registry', methods=['GET'])
def api_phase22_registry():
    from quant.strategy_coord import list_strategies
    items = list_strategies()
    return jsonify({'success': True, 'phase': 22, 'count': len(items), 'strategies': items})


@api_bp.route('/coordination/v2/coordinate', methods=['POST'])
def api_phase22_coordinate():
    from quant.strategy_coord import coordinate_signals
    body = request.get_json(silent=True) or {}
    decisions = coordinate_signals(body.get('signals') or [])
    return jsonify({'success': True, 'phase': 22, 'risk_engine_final_authority': True, 'decisions': decisions})


@api_bp.route('/coordination/v2/health', methods=['GET'])
def api_phase22_health():
    return jsonify({
        'success': True,
        'phase': 22,
        'mode': 'SHADOW_COORDINATION',
        'auto_modify_live': False,
        'risk_engine_final_authority': True,
        'live_trading_enabled': False,
    })


# ==============================================================================
# PHASE 23: MARKET MICROSTRUCTURE & LIQUIDITY INTELLIGENCE (HONEST PROXIES)
# ==============================================================================

@api_bp.route('/microstructure/v2/capabilities', methods=['GET'])
def api_phase23_capabilities():
    from quant.microstructure import assess_provider_capabilities
    return jsonify({'success': True, 'phase': 23, 'capabilities': assess_provider_capabilities('YAHOO_FINANCE')})


@api_bp.route('/microstructure/v2/overview', methods=['GET'])
def api_phase23_overview():
    from app.services.phase23_micro_service import get_microstructure_overview
    res = get_microstructure_overview(liq_filter=request.args.get('liquidity'))
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/microstructure/v2/<symbol>', methods=['GET'])
def api_phase23_symbol(symbol):
    from app.services.phase23_micro_service import get_symbol_microstructure
    res = get_symbol_microstructure(symbol)
    return jsonify(res), (200 if res.get('success') else 404)


@api_bp.route('/microstructure/v2/health', methods=['GET'])
def api_phase23_health():
    return jsonify({
        'success': True,
        'phase': 23,
        'provider': 'YAHOO_FINANCE',
        'level_1_quotes': 'UNAVAILABLE',
        'level_2_order_book': 'UNAVAILABLE',
        'trade_level_ticks': 'UNAVAILABLE',
        'pressure_source': 'PROXY_OHLCV',
        'risk_engine_override': False,
    })








