"""
Automated Daily Excel Report Exporter for Bot Alpha (Post-3:00 PM IST).
"""

import os
from datetime import datetime, timezone, timedelta
from typing import Tuple, Dict, Any, Optional
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment


IST_TZ = timezone(timedelta(hours=5, minutes=30))


def _get_reports_dir() -> str:
    is_serverless = any(k in os.environ for k in ("VERCEL", "VERCEL_ENV", "AWS_LAMBDA_FUNCTION_NAME"))
    base = "/tmp/reports" if is_serverless else os.path.join(os.getcwd(), "reports")
    os.makedirs(base, exist_ok=True)
    return base


def export_daily_excel_report(trade_date: Optional[str] = None, output_dir: Optional[str] = None) -> Tuple[str, Dict[str, Any]]:
    """
    Generates Alpha_Daily_Report_YYYY-MM-DD.xlsx with:
      1) Daily Summary & 5-Day Profit Streak Tracker
      2) Closed Trades (from TradeEpisode & TradeHistory)
      3) Self-Learning Weights (StrategyContextStats)
    Also persists AlphaDailySummary in DB.
    """
    from app import db
    from app.models.trading import TradeHistory, TradeEpisode, StrategyContextStats, AlphaDailySummary
    from app.services.alpha_learner import AlphaLearner

    now_ist = datetime.now(IST_TZ)
    date_str = trade_date or now_ist.strftime("%Y-%m-%d")

    start_ist = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=IST_TZ)
    end_ist = start_ist + timedelta(days=1)
    start_utc = start_ist.astimezone(timezone.utc).replace(tzinfo=None)
    end_utc = end_ist.astimezone(timezone.utc).replace(tzinfo=None)

    episodes = TradeEpisode.query.filter(
        TradeEpisode.is_closed == True,
        TradeEpisode.closed_at >= start_utc,
        TradeEpisode.closed_at < end_utc,
    ).order_by(TradeEpisode.closed_at.asc()).all()

    trades = TradeHistory.query.filter(
        TradeHistory.timestamp >= start_utc,
        TradeHistory.timestamp < end_utc,
        TradeHistory.side.in_(["SELL", "COVER"]),
    ).order_by(TradeHistory.timestamp.asc()).all()

    if episodes:
        trades_count = len(episodes)
        wins_count = sum(1 for e in episodes if float(e.net_pnl or 0.0) > 0)
        losses_count = trades_count - wins_count
        gross_pnl = round(sum(float(e.gross_pnl or 0.0) for e in episodes), 2)
        charges = round(sum(float(e.charges or 0.0) for e in episodes), 2)
        net_pnl = round(sum(float(e.net_pnl or 0.0) for e in episodes), 2)
    else:
        trades_count = len(trades)
        wins_count = sum(1 for t in trades if float(t.realized_pnl or 0.0) > 0)
        losses_count = trades_count - wins_count
        charges = round(sum(float(t.charges or 0.0) for t in trades), 2)
        net_pnl = round(sum(float(t.realized_pnl or 0.0) for t in trades), 2)
        gross_pnl = round(net_pnl + charges, 2)

    is_profitable = (trades_count > 0 and net_pnl > 0)

    # Save / update daily summary row
    rep_dir = output_dir or _get_reports_dir()
    os.makedirs(rep_dir, exist_ok=True)
    file_path = os.path.join(rep_dir, f"Alpha_Daily_Report_{date_str}.xlsx")

    daily_rec = AlphaDailySummary.query.filter_by(trade_date=date_str).first()
    if not daily_rec:
        daily_rec = AlphaDailySummary(trade_date=date_str)
        db.session.add(daily_rec)
    daily_rec.trades_count = trades_count
    daily_rec.wins_count = wins_count
    daily_rec.losses_count = losses_count
    daily_rec.gross_pnl = gross_pnl
    daily_rec.charges = charges
    daily_rec.net_pnl = net_pnl
    daily_rec.is_profitable = is_profitable
    daily_rec.report_path = file_path
    db.session.commit()

    snap = AlphaLearner.get_learning_snapshot()

    wb = openpyxl.Workbook()
    header_fill = PatternFill(start_color="171D2B", end_color="171D2B", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")

    # Sheet 1: Summary & 5-Day Goal
    ws1 = wb.active
    ws1.title = "Daily Summary"
    ws1.append(["ALGO-TRADE Pro — Bot Alpha Daily Paper Report", date_str])
    ws1["A1"].font = Font(bold=True, size=13)
    ws1.append([])
    summary_rows = [
        ("Trade Date (IST)", date_str),
        ("Total Closed Trades", trades_count),
        ("Winning Trades", wins_count),
        ("Losing Trades", losses_count),
        ("Win Rate (%)", round((wins_count / trades_count) * 100.0, 2) if trades_count else 0.0),
        ("Gross P&L (INR)", gross_pnl),
        ("Total Charges (INR)", charges),
        ("Net P&L (INR)", net_pnl),
        ("Profitable Day?", "YES" if is_profitable else "NO"),
        ("Consecutive Profitable Days", f"{snap['streak_days']} / {snap['goal_days']}"),
        ("Ready for Zerodha Live Switch?", "YES — 5-Day Goal Achieved" if snap["ready_for_zerodha"] else "NO — Continue Paper Training"),
    ]
    for k, v in summary_rows:
        ws1.append([k, v])
    ws1.column_dimensions["A"].width = 34
    ws1.column_dimensions["B"].width = 32

    # Sheet 2: Closed Trades
    ws2 = wb.create_sheet("Closed Trades")
    cols2 = ["Symbol", "Side", "Strategy", "Regime", "Window", "Entry (INR)", "Exit (INR)", "SL (INR)", "TP (INR)", "Hold (Min)", "R-Multiple", "Gross P&L", "Charges", "Net P&L", "Exit Reason"]
    ws2.append(cols2)
    for cell in ws2[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    if episodes:
        for e in episodes:
            ws2.append([
                e.symbol, e.side, e.strategy_name, e.nifty_regime, e.time_window,
                e.entry_price, e.exit_price, e.stop_loss, e.take_profit,
                e.hold_minutes, e.r_multiple, e.gross_pnl, e.charges, e.net_pnl, e.exit_reason
            ])
    else:
        for t in trades:
            ws2.append([
                t.symbol, t.side, "AUTO_ENSEMBLE", "-", "-",
                "-", t.price, "-", "-", 0, 0, round(float(t.realized_pnl or 0.0) + float(t.charges or 0.0), 2),
                t.charges, t.realized_pnl, "CLOSED"
            ])

    # Sheet 3: Self-Learning Weights
    ws3 = wb.create_sheet("Self-Learning Weights")
    cols3 = ["Strategy", "NIFTY Regime", "Time Window", "Trades", "Wins", "EWMA Win Rate %", "EWMA Expectancy (R)", "Learned Weight"]
    ws3.append(cols3)
    for cell in ws3[1]:
        cell.fill = header_fill
        cell.font = header_font
    for s in StrategyContextStats.query.order_by(StrategyContextStats.trades_count.desc()).all():
        ws3.append([
            s.strategy_name, s.nifty_regime, s.time_window, s.trades_count, s.wins_count,
            round(float(s.ewma_win_rate or 0.5) * 100.0, 2), s.ewma_expectancy, s.weight_multiplier
        ])

    wb.save(file_path)
    return file_path, {
        "trade_date": date_str,
        "trades_count": trades_count,
        "wins_count": wins_count,
        "losses_count": losses_count,
        "net_pnl": net_pnl,
        "streak_days": snap["streak_days"],
        "ready_for_zerodha": snap["ready_for_zerodha"],
        "file_path": file_path,
    }
