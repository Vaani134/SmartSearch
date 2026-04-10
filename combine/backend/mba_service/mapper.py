"""
ID mapping layer — solves the product_id vs group_id mismatch bug.
"""
from typing import Dict, List


def map_product_to_group(cart_ids: List[str], group_map: Dict[str, str]) -> List[str]:
    """Map product IDs to their group keys for MBA matching."""
    return [str(group_map.get(str(pid), pid)) for pid in cart_ids]


def enrich_recommendations(
    raw_recs: List[Dict],
    key2name: Dict[str, str],
) -> List[Dict]:
    """Attach display names to raw recommendation items."""
    result = []
    for rec in raw_recs:
        item_id = str(rec["item"])
        result.append({
            "id": item_id,
            "name": key2name.get(item_id, item_id),
            "score": rec["score"],
        })
    return result
