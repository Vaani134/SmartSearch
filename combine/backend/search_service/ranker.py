import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from typing import List, Dict, Any

class HybridRanker:
    def __init__(self, fuzzy_weight: float, semantic_weight: float):
        self.fuzzy_weight = fuzzy_weight
        self.semantic_weight = semantic_weight

    def rank_results(
        self, 
        candidates: List[Dict[str, Any]], 
        query_embedding: np.ndarray, 
        manager_embeddings: np.ndarray,
        manager_ids: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Merge fuzzy and semantic scores.
        Only compute semantic similarity for fuzzy candidates (pruning).
        """
        if not candidates:
            return []

        # 1. Prepare candidate indices for semantic match
        # We assume candidates have '_original_index' which maps to manager_embeddings
        candidate_indices = [c['_original_index'] for c in candidates]
        candidate_embeddings = manager_embeddings[candidate_indices]

        # 2. Compute semantic similarity (Cosine)
        # Reshape query for sklearn
        query_vec = query_embedding.reshape(1, -1)
        similarities = cosine_similarity(query_vec, candidate_embeddings)[0]

        # 3. Calculate Final Scores
        ranked_results = []
        for i, candidate in enumerate(candidates):
            fuzzy_score = candidate['fuzzy_score'] # 0-100
            semantic_score = similarities[i] * 100 # scale 0-1 to 0-100
            
            # Weighted average
            final_score = (self.fuzzy_weight * fuzzy_score) + (self.semantic_weight * semantic_score)
            
            # Enrich candidate
            candidate['semantic_score'] = round(float(semantic_score), 2)
            candidate['final_score'] = round(float(final_score), 2)
            ranked_results.append(candidate)

        # 4. Sort by final score descending
        return sorted(ranked_results, key=lambda x: x['final_score'], reverse=True)
