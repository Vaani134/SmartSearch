import logging
import time
from .config import *
from .loader import load_product_data
from .normalizer import normalize_text
from .embedding_engine import EmbeddingEngine
from .fuzzy_engine import FuzzyEngine
from .ranker import HybridRanker
from .suggestions import SuggestionEngine
from .autocomplete import AutocompleteEngine
from .result_bucket_engine import bucket_results

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("SearchEngine")

class SearchEngineOrchestrator:
    def __init__(self):
        self._is_ready = False
        self.df = None
        self.embedding_engine = None
        self.fuzzy_engine = None
        self.ranker = None
        self.suggestion_engine = None

    def initialize(self):
        logger.info("Initializing Search Engine Orchestrator...")
        
        # 1. Load Data
        self.df = load_product_data(PRODUCTS_TABLE)
        logger.info(f"Loaded {len(self.df)} products from database.")

        # 2. Setup Engines
        self.embedding_engine = EmbeddingEngine(MODEL_NAME, EMBEDDING_CACHE_PATH, METADATA_CACHE_PATH)
        self.fuzzy_engine = FuzzyEngine(self.df)
        self.ranker = HybridRanker(FUZZY_WEIGHT, SEMANTIC_WEIGHT)
        self.suggestion_engine = SuggestionEngine(self.df)
        self.autocomplete_engine = AutocompleteEngine(self.df)

        # 3. Load or Generate Embeddings
        if not self.embedding_engine.load_cache():
            logger.info("Embedding cache not found. Generating embeddings for the first time...")
            texts = self.df['normalized_searchable'].tolist()
            ids = self.df['product_id'].tolist()
            self.embedding_engine.generate_embeddings(texts, ids, BATCH_SIZE)
        else:
            logger.info("Embeddings loaded from cache.")
            # Check for new data (in memory vs cache size could be improved, but for now simple sync)
            if len(self.embedding_engine.ids) < len(self.df):
                logger.info("New data detected. Updating embeddings...")
                known_ids = set(self.embedding_engine.ids)
                new_mask = ~self.df['product_id'].astype(str).isin(known_ids)
                new_df = self.df[new_mask]
                if not new_df.empty:
                    self.embedding_engine.update_embeddings(
                        new_df['normalized_searchable'].tolist(),
                        new_df['product_id'].tolist()
                    )

        self._is_ready = True
        logger.info("Search Engine is fully ready.")

    def search(self, query: str, limit: int = 10):
        # 1. Normalize Query
        normalized_query = normalize_text(query)
        if not normalized_query:
             return {"results": [], "suggestions": []}

        # 2. Generate Query Embedding
        query_embedding = self.embedding_engine.get_query_embedding(normalized_query)

        # 3. Fuzzy Candidate Selection (top 200)
        candidates = self.fuzzy_engine.get_candidates(normalized_query, TOP_FUZZY_CANDIDATES)

        # 4. Hybrid Ranking
        ranked_results = self.ranker.rank_results(
            candidates, 
            query_embedding, 
            self.embedding_engine.embeddings,
            self.embedding_engine.ids
        )

        # 5. Result Bucketing
        bucketed_results = bucket_results(ranked_results[:limit])

        # 6. Suggestions
        top_result = ranked_results[0] if ranked_results else None
        suggestions = {
            "did_you_mean": self.suggestion_engine.get_did_you_mean(query, top_result),
            "categories": self.suggestion_engine.get_category_suggestions(ranked_results[:10]),
            "keywords": self.suggestion_engine.extract_keyword_tags(ranked_results[:10])
        }

        return {
            "results": bucketed_results,
            "suggestions": suggestions
        }

    def autocomplete(self, query: str, limit: int = 8) -> list:
        return self.autocomplete_engine.suggest(query, limit=limit)

    def reindex(self):
        self._is_ready = False
        self.initialize()

    def is_ready(self):
        return self._is_ready

    def get_record_count(self):
        return len(self.df) if self.df is not None else 0
