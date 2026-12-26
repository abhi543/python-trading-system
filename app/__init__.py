import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from config import Config

db = SQLAlchemy()

def create_app(config_class=Config):
    # Use explicit absolute paths for templates and static files to ensure reliability across all environments
    base_app_dir = os.path.dirname(os.path.abspath(__file__))
    template_dir = os.path.join(base_app_dir, 'templates')
    static_dir = os.path.join(base_app_dir, 'static')
    
    app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
    app.config.from_object(config_class)

    db.init_app(app)

    with app.app_context():
        try:
            from app.models import trading
            from app.models import data_engineering  # noqa: F401
            db.create_all()

            # Safe SQLite-only migration helper for legacy local databases.
            # PostgreSQL schema changes are owned strictly by Alembic migrations.
            if db.engine.dialect.name == 'sqlite':
                from sqlalchemy import text
                with db.engine.connect() as conn:
                    for col_def in [
                        "peak_price FLOAT DEFAULT 0.0",
                        "stop_loss FLOAT DEFAULT 0.0",
                        "take_profit FLOAT DEFAULT 0.0",
                        "trailing_active BOOLEAN DEFAULT 0",
                        "side VARCHAR(10) DEFAULT 'LONG'",
                        "strategy_name VARCHAR(48) DEFAULT 'AUTO_ENSEMBLE'",
                        "entry_episode_id INTEGER"
                    ]:
                        try:
                            conn.execute(text(f"ALTER TABLE positions ADD COLUMN {col_def}"))
                            conn.commit()
                        except Exception:
                            pass

                    for col_def in [
                        "charges FLOAT DEFAULT 0.0",
                        "brokerage FLOAT DEFAULT 0.0",
                        "stt FLOAT DEFAULT 0.0",
                        "exchange_charges FLOAT DEFAULT 0.0",
                        "sebi_charges FLOAT DEFAULT 0.0",
                        "gst FLOAT DEFAULT 0.0",
                        "stamp_duty FLOAT DEFAULT 0.0",
                        "net_total FLOAT DEFAULT 0.0"
                    ]:
                        try:
                            conn.execute(text(f"ALTER TABLE trade_history ADD COLUMN {col_def}"))
                            conn.commit()
                        except Exception:
                            pass

                    try:
                        conn.execute(text("ALTER TABLE ai_prediction_logs ADD COLUMN model_identifier VARCHAR(64) DEFAULT 'ridge_intraday_v1'"))
                        conn.commit()
                    except Exception:
                        pass

            trading.init_default_data(app.config.get('ALPHA_INITIAL_CASH', 20000.0), app.config.get('INITIAL_CASH', 50000.0))
        except Exception as e:
            app.logger.warning(f"Database init warning (non-fatal): {e}")

    from app.routes.views import views_bp
    from app.routes.api import api_bp

    app.register_blueprint(views_bp)
    app.register_blueprint(api_bp, url_prefix='/api')

    return app
