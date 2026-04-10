import logging  
import os  
from logging.handlers import RotatingFileHandler  
from flask import Flask  
from flask_cors import CORS  
from werkzeug.exceptions import HTTPException  
from extensions import db, login_manager, bcrypt, limiter  
from config import Config  

# Enable fido2 JSON mapping once at import time so RegistrationResponse /
# AuthenticationResponse can parse the base64url strings that
# @simplewebauthn/browser sends.  Must be set before any fido2 usage.
import fido2.features
fido2.features.webauthn_json_mapping.enabled = True  
  
def configure_logging(app):  
    log_level = os.environ.get('LOG_LEVEL', 'INFO').upper()  
    log_file = os.environ.get('LOG_FILE') or os.path.join(os.path.dirname(__file__), 'logs', 'app.log')  
    log_max_bytes = int(os.environ.get('LOG_MAX_BYTES', 5 * 1024 * 1024))  
    log_backup_count = int(os.environ.get('LOG_BACKUP_COUNT', 3))  
  
    os.makedirs(os.path.dirname(log_file), exist_ok=True)  
  
    formatter = logging.Formatter('{asctime} {levelname} {name}: {message}', style='{')  
  
    root_logger = logging.getLogger()  
    root_logger.setLevel(log_level)  
    root_logger.handlers = []  
  
    console_handler = logging.StreamHandler()  
    console_handler.setFormatter(formatter)  
    root_logger.addHandler(console_handler)  
  
    file_handler = RotatingFileHandler(log_file, maxBytes=log_max_bytes, backupCount=log_backup_count)  
    file_handler.setFormatter(formatter)  
    root_logger.addHandler(file_handler)  
  
    app.logger.handlers = root_logger.handlers  
    app.logger.setLevel(log_level)  
  
def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)  
  
    configure_logging(app)  
  
    CORS(app, supports_credentials=True, origins=app.config['CORS_ORIGINS'])  
  
    db.init_app(app)  
    login_manager.init_app(app)  
    bcrypt.init_app(app)  
    limiter.init_app(app)  
  
    @login_manager.user_loader  
    def load_user(user_id):  
        from models.user import User  
        return User.query.get(int(user_id))  
  
    from routes.auth_routes import auth_bp  
    from routes.search_routes import search_bp  
    from routes.user_routes import user_bp  
    from routes.audit_routes import audit_bp  
    from routes.passkey_routes import passkey_bp  
    from routes.import_routes import import_bp
    from routes.mba_routes import mba_bp
  
    app.register_blueprint(auth_bp, url_prefix='/api/auth')  
    app.register_blueprint(search_bp, url_prefix='/api')  
    app.register_blueprint(user_bp, url_prefix='/api/users')  
    app.register_blueprint(audit_bp, url_prefix='/api/audit')  
    app.register_blueprint(passkey_bp, url_prefix='/api/passkeys')  
    app.register_blueprint(import_bp, url_prefix='/api')
    app.register_blueprint(mba_bp, url_prefix='/api')

    # Start MBA engine in background
    import threading
    from mba_service.pipeline import load_engine_background
    if os.environ.get('MBA_SKIP_STARTUP', 'false').lower() not in ('1', 'true', 'yes'):
        t = threading.Thread(target=load_engine_background, daemon=True)
        t.start()
        app.logger.info("MBA engine background loader started")
    else:
        app.logger.info("MBA engine startup skipped (MBA_SKIP_STARTUP=true)")  
  
    # Auto-migrate: add new audit_log columns if they don't exist yet
    with app.app_context():
        try:
            with db.engine.connect() as conn:
                from sqlalchemy import text
                for col, definition in [
                    ('user_email', 'VARCHAR(255)'),
                    ('details',    'TEXT'),
                    ('status',     "VARCHAR(20) NOT NULL DEFAULT 'success'"),
                ]:
                    try:
                        conn.execute(text(f'ALTER TABLE audit_logs ADD COLUMN {col} {definition}'))
                        conn.commit()
                        app.logger.info(f'audit_logs: added column {col}')
                    except Exception:
                        pass  # column already exists
        except Exception as e:
            app.logger.warning(f'audit_logs migration skipped: {e}')

    @app.errorhandler(Exception)
    def handle_exception(e):
        if isinstance(e, HTTPException):
            return e
        app.logger.exception('Unhandled exception')
        return {'error': 'Internal server error'}, 500

    return app  
  
if __name__ == '__main__':  
    app = create_app()  
    app.run(host='0.0.0.0', port=5000, debug=True) 
