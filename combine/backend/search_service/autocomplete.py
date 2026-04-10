"""
AutocompleteEngine - fast prefix + fuzzy suggestions as the user types.

Strategy:
  1. On init, build an index of unique terms from product names, brands,
     categories and full product name strings.
  2. On query (called on every keystroke):
     a. Prefix match  – instant, O(log n) via sorted list bisect
     b. Fuzzy match   – rapidfuzz WRatio on the term index (capped at 2 000 terms)
     c. Product-name match – return up to 5 full product names that contain the query
  3. Merge, deduplicate, rank and return top N suggestions.
"""

import bisect
import re
from rapidfuzz import process, fuzz
from typing import List, Dict, Any
import pandas as pd


def _clean(text: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace."""
    if not text or not isinstance(text, str):
        return ""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


class AutocompleteEngine:
    def __init__(self, df: pd.DataFrame):
        self._build_index(df)

    def _build_index(self, df: pd.DataFrame):
        """Build sorted term list and product-name list from the dataframe."""
        terms: set = set()

        for col in ("name", "brand", "category"):
            if col not in df.columns:
                continue
            for val in df[col].dropna().unique():
                cleaned = _clean(str(val))
                if cleaned and cleaned not in ("nan", "null", "none"):
                    terms.add(cleaned)
                    # also index individual words (≥ 3 chars)
                    for word in cleaned.split():
                        if len(word) >= 3:
                            terms.add(word)

        # sorted list for fast prefix bisect
        self._terms: List[str] = sorted(terms)

        # full product names for "complete the phrase" suggestions
        name_col = "name" if "name" in df.columns else "title"
        self._product_names: List[str] = [
            _clean(str(n))
            for n in df[name_col].dropna().tolist()
            if _clean(str(n)) not in ("nan", "null", "none", "")
        ]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def suggest(self, query: str, limit: int = 8) -> List[Dict[str, Any]]:
        """
        Return autocomplete suggestions for `query`.
        Each suggestion has:
          { "text": str, "type": "prefix" | "fuzzy" | "product" }
        """
        q = _clean(query)
        if not q or len(q) < 2:
            return []

        results: List[Dict[str, Any]] = []
        seen: set = set()

        def add(text: str, kind: str, score: float):
            if text and text not in seen:
                seen.add(text)
                results.append({"text": text, "type": kind, "score": score})

        # 1. Prefix matches from term index
        for term in self._prefix_matches(q, limit):
            add(term, "prefix", 100.0)

        # 2. Fuzzy matches from term index (handles typos)
        for term, score in self._fuzzy_matches(q, limit):
            add(term, "fuzzy", float(score))

        # 3. Full product-name matches (contains query words)
        for name in self._product_name_matches(q, limit):
            add(name, "product", 90.0)

        # Sort: prefix first, then by score desc
        order = {"prefix": 0, "product": 1, "fuzzy": 2}
        results.sort(key=lambda x: (order.get(x["type"], 3), -x["score"]))

        return results[:limit]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _prefix_matches(self, query: str, limit: int) -> List[str]:
        """Binary-search the sorted term list for prefix matches."""
        idx = bisect.bisect_left(self._terms, query)
        matches = []
        while idx < len(self._terms) and len(matches) < limit:
            term = self._terms[idx]
            if term.startswith(query):
                matches.append(term)
            elif term > query + "z":  # past the prefix range
                break
            idx += 1
        return matches

    def _fuzzy_matches(self, query: str, limit: int):
        """Fuzzy match against the term index using WRatio."""
        # Cap the search space for speed
        search_space = self._terms[:2000]
        hits = process.extract(
            query,
            search_space,
            scorer=fuzz.WRatio,
            limit=limit,
            score_cutoff=60,
        )
        return [(text, score) for text, score, _ in hits]

    def _product_name_matches(self, query: str, limit: int) -> List[str]:
        """Return product names that contain all query words."""
        words = query.split()
        matches = []
        for name in self._product_names:
            if all(w in name for w in words):
                matches.append(name)
                if len(matches) >= limit:
                    break
        return matches
