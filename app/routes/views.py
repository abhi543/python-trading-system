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

@views_bp.route('/ai-lab')
def ai_lab_page():
    return render_template('ai_lab.html')

@views_bp.route('/market')
def market_page():
    return render_template('market.html')

@views_bp.route('/risk')
def risk_page():
    return render_template('risk.html')

@views_bp.route('/data-health')
def data_health_page():
    return render_template('data_health.html')

@views_bp.route('/adaptive')
def adaptive_page():
    return render_template('adaptive.html')

@views_bp.route('/signals')
def signals_page():
    return render_template('signals.html')

@views_bp.route('/execution')
def execution_page():
    return render_template('execution.html')

@views_bp.route('/strategy')
def strategy_page():
    return render_template('strategy.html')

@views_bp.route('/forecasts')
def forecasts_page():
    return render_template('forecasts.html')

@views_bp.route('/regime')
def regime_page():
    return render_template('regime.html')

@views_bp.route('/consensus')
def consensus_page():
    return render_template('consensus.html')

@views_bp.route('/risk-center')
def risk_center_page():
    return render_template('risk_center.html')

@views_bp.route('/execution-desk')
def execution_desk_page():
    return render_template('execution_desk.html')

@views_bp.route('/portfolio')
def portfolio_page():
    return render_template('portfolio.html')

@views_bp.route('/positions')
def positions_page():
    return render_template('positions.html')

@views_bp.route('/performance')
def performance_page():
    return render_template('performance.html')

@views_bp.route('/coordinator')
def coordinator_page():
    return render_template('coordinator.html')

@views_bp.route('/microstructure')
def microstructure_page():
    return render_template('microstructure.html')

@views_bp.route('/debug-env')
def debug_env():
    from flask import current_app, request
    in_prod = (
        any(k in os.environ for k in ('VERCEL', 'VERCEL_ENV', 'AWS_LAMBDA_FUNCTION_NAME'))
        or os.environ.get('FLASK_ENV', '').lower() == 'production'
    )
    dev_enabled = (
        current_app.debug
        or os.environ.get('FLASK_ENV', '').lower() == 'development'
        or os.environ.get('DEBUG', '') in ('1', 'true', 'True')
    )
    is_local = request.remote_addr in ('127.0.0.1', '::1')
    if in_prod or not dev_enabled or not is_local:
        return jsonify({"error": "Not available in production"}), 404
    return jsonify({k: str(v) for k, v in request.environ.items() if 'VERCEL' in k or 'PATH' in k or 'REQUEST_URI' in k})

@views_bp.route('/health')
def health():
    return jsonify({
        "status": "healthy",
        "environment": "serverless" if any(k in os.environ for k in ('VERCEL', 'VERCEL_ENV', 'AWS_LAMBDA_FUNCTION_NAME')) else "local"
    })


