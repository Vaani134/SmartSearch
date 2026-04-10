import os  
from flask_sqlalchemy import SQLAlchemy  
from flask_login import LoginManager  
from flask_bcrypt import Bcrypt  
from flask_limiter import Limiter  
from flask_limiter.util import get_remote_address  
from flask import jsonify  
  
db = SQLAlchemy()  
login_manager = LoginManager()  
bcrypt = Bcrypt()  
limiter = Limiter(  
    key_func=get_remote_address,  
    default_limits=['10000 per day', '1000 per hour'],
    storage_uri=os.environ.get('RATELIMIT_STORAGE_URI', 'memory://')  
)  
  
login_manager.session_protection = 'strong'  
  
# For API, return JSON instead of redirecting  
@login_manager.unauthorized_handler  
def unauthorized():  
    return jsonify({'error': 'Unauthorized', 'authenticated': False}), 401


# ── Temporary auth bypass for testing ────────────────────────────────────────
# Set BYPASS_AUTH=true in backend/.env to disable login_required on all routes.
# Remove or set to false to re-enable authentication.
if os.environ.get('BYPASS_AUTH', 'false').lower() in ('1', 'true', 'yes'):
    import flask_login
    from models.user import User

    def _bypass_login_required(func):
        """Replace login_required with a no-op that auto-logs in as admin."""
        import functools
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # Auto-login as the first admin user found
            from flask import current_app
            with current_app.app_context():
                admin = User.query.filter_by(role='admin').first()
                if admin:
                    flask_login.login_user(admin)
            return func(*args, **kwargs)
        return wrapper

    flask_login.login_required = _bypass_login_required
    print("⚠️  BYPASS_AUTH=true — authentication disabled for testing")
