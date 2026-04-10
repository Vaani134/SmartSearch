from rapidfuzz import process, fuzz
import pandas as pd
from typing import List, Dict, Any


class FuzzyEngine:
    def __init__(self, df: pd.DataFrame):
        self.df = df
        # Build two search targets per product:
        # 1. normalized_searchable  - for token/semantic matching
        # 2. raw_searchable         - for character-level typo matching (keeps numbers etc.)
        self.normalized_strings = df['normalized_searchable'].tolist()
        self.raw_strings = df['raw_searchable'].tolist() if 'raw_searchable' in df.columns else self.normalized_strings

    def _score(self, query: str, normalized: str, raw: str) -> float:
        """
        Three-way blend:
        - token_set_ratio  : handles word order, partial matches  (weight 0.5)
        - WRatio           : character-level typo tolerance        (weight 0.3)
        - partial_ratio    : catches short query inside long name  (weight 0.2)
        Run against both normalized and raw strings, take the best.
        """
        ts_norm  = fuzz.token_set_ratio(query, normalized)
        wr_norm  = fuzz.WRatio(query, normalized)
        pr_norm  = fuzz.partial_ratio(query, normalized)

        ts_raw   = fuzz.token_set_ratio(query, raw)
        wr_raw   = fuzz.WRatio(query, raw)
        pr_raw   = fuzz.partial_ratio(query, raw)

        score_norm = 0.5 * ts_norm + 0.3 * wr_norm + 0.2 * pr_norm
        score_raw  = 0.5 * ts_raw  + 0.3 * wr_raw  + 0.2 * pr_raw

        return max(score_norm, score_raw)

    def get_candidates(self, query_text: str, top_k: int = 200) -> List[Dict[str, Any]]:
        from .normalizer import normalize_text

        # Use WRatio on normalized strings for the initial fast scan
        # (rapidfuzz process.extract needs a single scorer - use WRatio for best typo coverage)
        matches = process.extract(
            query_text,
            self.normalized_strings,
            scorer=fuzz.WRatio,
            limit=top_k * 2,   # fetch 2x then re-rank with full scorer
        )

        candidates = []
        seen = set()
        for _match_text, _score, index in matches:
            if index in seen:
                continue
            seen.add(index)

            normalized = self.normalized_strings[index]
            raw = self.raw_strings[index]
            score = self._score(query_text, normalized, raw)

            if score < 10:
                continue

            product = self.df.iloc[index].to_dict()
            product['field_scores'] = {
                'name':     self._score(query_text,
                                normalize_text(str(product.get('name', ''))),
                                str(product.get('name', '')).lower()),
                'brand':    self._score(query_text,
                                normalize_text(str(product.get('brand', ''))),
                                str(product.get('brand', '')).lower()),
                'category': self._score(query_text,
                                normalize_text(str(product.get('category', ''))),
                                str(product.get('category', '')).lower()),
            }
            product['fuzzy_score'] = score
            product['_original_index'] = index
            candidates.append(product)

        # Sort by combined score, return top_k
        candidates.sort(key=lambda x: x['fuzzy_score'], reverse=True)
        return candidates[:top_k]
