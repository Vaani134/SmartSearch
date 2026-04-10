"""
Simple in-memory recommendation cache keyed on sorted cart IDs.
"""
from typing import Dict, List, Optional

_cache: Dict[tuple, List[Dict]] = {}
MAX_CACHE_SIZE = 500


def get_cached(cart_ids: List[str]) -> Optional[List[Dict]]:
    return _cache.get(tuple(sorted(cart_ids)))


def set_cache(cart_ids: List[str], data: List[Dict]) -> None:
    if len(_cache) >= MAX_CACHE_SIZE:
        # evict oldest entry
        oldest = next(iter(_cache))
        del _cache[oldest]
    _cache[tuple(sorted(cart_ids))] = data


def clear_cache() -> None:
    _cache.clear()
