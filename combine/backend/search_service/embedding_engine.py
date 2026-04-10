import os
import numpy as np
import json
from sentence_transformers import SentenceTransformer
from typing import List, Optional
import concurrent.futures

class EmbeddingEngine:
    def __init__(self, model_name: str, cache_path: str, metadata_path: str):
        self.model_name = model_name
        self.cache_path = cache_path
        self.metadata_path = metadata_path
        self.model = SentenceTransformer(model_name)
        self.embeddings = None
        self.ids = []

    def load_cache(self) -> bool:
        if os.path.exists(self.cache_path) and os.path.exists(self.metadata_path):
            try:
                self.embeddings = np.load(self.cache_path)
                with open(self.metadata_path, 'r') as f:
                    self.ids = json.load(f)
                return True
            except Exception as e:
                print(f"Error loading cache: {e}")
        return False

    def save_cache(self):
        np.save(self.cache_path, self.embeddings)
        with open(self.metadata_path, 'w') as f:
            json.dump(self.ids, f)

    def generate_embeddings(self, texts: List[str], product_ids: List[Any], batch_size: int = 64):
        """
        Generate embeddings in batches.
        Supports threaded processing via SentenceTransformer implementation.
        """
        print(f"Generating embeddings for {len(texts)} items...")
        self.embeddings = self.model.encode(
            texts, 
            batch_size=batch_size, 
            show_progress_bar=True, 
            convert_to_numpy=True
        )
        self.ids = [str(pid) for pid in product_ids]
        self.save_cache()

    def update_embeddings(self, new_texts: List[str], new_ids: List[Any]):
        """
        Incremental update: only generate for new entries.
        """
        if not new_texts:
            return
            
        new_embeddings = self.model.encode(new_texts, convert_to_numpy=True)
        if self.embeddings is not None:
            self.embeddings = np.vstack([self.embeddings, new_embeddings])
            self.ids.extend([str(pid) for pid in new_ids])
        else:
            self.embeddings = new_embeddings
            self.ids = [str(pid) for pid in new_ids]
        
        self.save_cache()

    def get_query_embedding(self, query: str):
        return self.model.encode(query, convert_to_numpy=True)
