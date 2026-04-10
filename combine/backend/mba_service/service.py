"""
MBAService — business logic layer between routes and engine.
"""
import logging
from typing import Dict, List

from .cache import get_cached, set_cache
from .engine import recommend
from .mapper import enrich_recommendations
from .model import MBAEngine

logger = logging.getLogger(__name__)

MAX_CART_SIZE = 20


class MBAService:
    def __init__(self, engine: MBAEngine):
        self.engine = engine

    def get_recommendations(
        self,
        cart_ids: List[str],
        ignore_same_group: bool = False,
    ) -> List[Dict]:
        if self.engine.status != "ready":
            logger.warning(f"[MBA] Engine not ready ({self.engine.status}) — returning empty")
            return []

        cart_ids = [str(x) for x in cart_ids if x is not None][:MAX_CART_SIZE]
        if not cart_ids:
            logger.debug("[MBA] Empty cart_ids after sanitize")
            return []

        cache_key = cart_ids
        if not ignore_same_group:
            cached = get_cached(cache_key)
            if cached is not None:
                logger.debug(f"[MBA] Cache hit for cart={cart_ids} → {len(cached)} results")
                return cached

        try:
            logger.info(f"[MBA] Recommend: cart={cart_ids} ignore_same_group={ignore_same_group} rules={len(self.engine.rules)}")
            raw = recommend(
                cart_ids,
                self.engine.rules,
                self.engine.group_map,
                ignore_same_group=ignore_same_group,
            )
            logger.info(f"[MBA] Engine matched {len(raw)} raw results for cart={cart_ids}")

            result = enrich_recommendations(raw, self.engine.key2name)
            logger.info(f"[MBA] Enriched → {[(r['name'], r['id'], r['score']) for r in result]}")

            if not ignore_same_group:
                set_cache(cache_key, result)

            return result

        except Exception as e:
            logger.error(f"[MBA] Recommendation error for cart={cart_ids}: {e}", exc_info=True)
            return []
