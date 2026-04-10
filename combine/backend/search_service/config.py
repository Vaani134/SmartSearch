import os  
  
# Paths  
BASE_DIR = os.path.dirname(os.path.abspath(__file__))  
PRODUCTS_TABLE = os.environ.get('PRODUCTS_TABLE', 'products')  
EMBEDDING_CACHE_PATH = os.path.join(BASE_DIR, 'embedding_cache.npy')  
METADATA_CACHE_PATH = os.path.join(BASE_DIR, 'metadata_cache.json')  
  
# Hybrid Search Settings  
FUZZY_WEIGHT = 0.65
SEMANTIC_WEIGHT = 0.35
TOP_FUZZY_CANDIDATES = 200  
TOP_N_RESULTS = 50  
  
# Bucketing Thresholds
# Lowered slightly so typo matches (~65-75) still surface as High/Medium
HIGH_THRESHOLD = 70
MEDIUM_THRESHOLD = 50
LOW_THRESHOLD = 35
  
# Embedding Settings  
MODEL_NAME = 'all-MiniLM-L6-v2'  
BATCH_SIZE = 64  
USE_GPU = False  # Set to True if torch + CUDA is available  
  
# Matching Thresholds  
MIN_FUZZY_SCORE = 40  
MIN_HYBRID_SCORE = 50  
  
# API Settings  
HOST = '0.0.0.0'  
PORT = 8001  
DEBUG = True 
