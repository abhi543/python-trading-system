import os
from flask import Blueprint, render_template, jsonify

views_bp = Blueprint('views', __name__)

@views_bp.route('/')
@views_bp.route('/api/index')
def dashboard():
    return render_template('dashboard.html')

@views_bp.route('/bot')
def bot_page():
    return render_template('bot.html')

@views_bp.route('/bot-after-hours')
@views_bp.route('/after-hours')
def bot_after_hours_page():
    return render_template('bot_after_hours.html')

@views_bp.route('/bot-swing')
@views_bp.route('/swing')
def bot_swing_page():
    return render_template('bot_swing.html')

@views_bp.route('/cnc-dip')
def cnc_dip_page():
    return render_template('cnc_dip.html')

@views_bp.route('/scanner')
@views_bp.route('/stock-scanner')
@views_bp.route('/screener')
def scanner_page():
    return render_template('scanner.html')

@views_bp.route('/lab')
@views_bp.route('/backtest')
@views_bp.route('/strategy-lab')
def lab_page():
    try:
        from app.models.nse_universe import _NSE_STOCKS_DATA
        import json
        stocks_json = json.dumps(_NSE_STOCKS_DATA)
    except Exception:
        stocks_json = "[]"
    return render_template('lab.html', nse_stocks_json=stocks_json)

@views_bp.route('/debug-env')
def debug_env():
    if any(k in os.environ for k in ('VERCEL', 'VERCEL_ENV', 'AWS_LAMBDA_FUNCTION_NAME')):
        return jsonify({"error": "Not available in production"}), 404
    from flask import request
    return jsonify({k: str(v) for k, v in request.environ.items() if 'VERCEL' in k or 'PATH' in k or 'REQUEST_URI' in k})

@views_bp.route('/health')
def health():
    return jsonify({
        "status": "healthy",
        "environment": "serverless" if any(k in os.environ for k in ('VERCEL', 'VERCEL_ENV', 'AWS_LAMBDA_FUNCTION_NAME')) else "local"
    })


