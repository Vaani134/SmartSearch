import os  
from datetime import timedelta  
  
class Config:  
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'  
  
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'mysql+pymysql://root:@localhost/product_search_db'  
    SQLALCHEMY_BINDS = {  
        'products_ro': os.environ.get('PRODUCTS_DATABASE_URL') or 'mysql+pymysql://root:@localhost/cloudbbtl_novx'  
    }  
    SQLALCHEMY_TRACK_MODIFICATIONS = False  
    SQLALCHEMY_ENGINE_OPTIONS = {  
        'pool_pre_ping': True,  
        'pool_recycle': 300,  
    }  
  
    AUTO_CREATE_TABLES = os.environ.get('AUTO_CREATE_TABLES', 'false').lower() in ('1', 'true', 'yes')  
    READ_ONLY = os.environ.get('READ_ONLY', 'false').lower() in ('1', 'true', 'yes')  
  
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')  
    LOG_FILE = os.environ.get('LOG_FILE', os.path.join(os.path.dirname(__file__), 'logs', 'app.log'))  
    LOG_MAX_BYTES = int(os.environ.get('LOG_MAX_BYTES', 5 * 1024 * 1024))  
    LOG_BACKUP_COUNT = int(os.environ.get('LOG_BACKUP_COUNT', 3))  
  
    SESSION_COOKIE_SECURE = os.environ.get('FLASK_ENV') == 'production'  
    SESSION_COOKIE_HTTPONLY = True  
    SESSION_COOKIE_SAMESITE = 'Lax'  
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)  
  
    REMEMBER_COOKIE_SECURE = os.environ.get('FLASK_ENV') == 'production'  
    REMEMBER_COOKIE_HTTPONLY = True  
    REMEMBER_COOKIE_DURATION = timedelta(days=30)  
  
    WTF_CSRF_ENABLED = True  
    WTF_CSRF_TIME_LIMIT = None  
  
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS', 'http://localhost:5173').split(',')  
  
    RATELIMIT_STORAGE_URI = os.environ.get('RATELIMIT_STORAGE_URI', 'memory://')  
  
    RP_ID = os.environ.get('RP_ID') or 'localhost'  
    RP_NAME = os.environ.get('RP_NAME') or 'Product Search System'  
    ORIGIN = os.environ.get('ORIGIN') or 'http://localhost:5173'  
  
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024 
