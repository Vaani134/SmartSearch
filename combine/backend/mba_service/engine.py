"""
Pure MBA engine logic — no Flask, no DB.
All functions operate on in-memory data only.
"""
import logging
from typing import Dict, List

logger = logging.getLogger(__name__)


def build_rule_index(rules: List[Dict]) -> Dict[str, List[Dict]]:
    """Index rules by antecedent items for O(1) lookup."""
    index: Dict[str, List[Dict]] = {}
    for rule in rules:
        for item in rule["antecedents"]:
            index.setdefault(item, []).append(rule)
    return index


def recommend(
    cart_keys: List[str],
    rules: List[Dict],
    group_map: Dict[str, str],
    ignore_same_group: bool = False,
    top_n: int = 10,
) -> List[Dict]:
    """
    Partial-match recommendation engine.
    score = (overlap / antecedent_size) * confidence * lift

    cart_keys: product IDs as strings (same format as rule antecedents/consequents).
    group_map: product_id -> group_id string (may be "nan" for ungrouped products).
    """
    # Normalize to stripped strings — rules use plain numeric strings
    cart_set = set(str(k).strip() for k in cart_keys if k is not None)
    if not cart_set:
        return []

    # Build cart group set — skip "nan" values (ungrouped products)
    cart_groups = set()
    if ignore_same_group:
        for item in cart_set:
            g = group_map.get(item)
            if g is not None and g != "nan" and g != "None":
                cart_groups.add(str(g))

    results: Dict[str, float] = {}
    matched_rules = 0

    for rule in rules:
        antecedent = rule["antecedents"]
        overlap = len(antecedent & cart_set)
        if overlap == 0:
            continue

        matched_rules += 1
        match_score = overlap / len(antecedent)

        for item in rule["consequents"]:
            item_str = str(item)
            if item_str in cart_set:
                continue

            if ignore_same_group and cart_groups:
                item_group = group_map.get(item_str)
                if item_group is not None and item_group != "nan" and item_group != "None":
                    if str(item_group) in cart_groups:
                        continue

            score = match_score * rule["confidence"] * rule["lift"]
            if item_str not in results or results[item_str] < score:
                results[item_str] = score

    logger.debug(f"[engine] cart={list(cart_set)} matched {matched_rules}/{len(rules)} rules → {len(results)} candidates")
    sorted_items = sorted(results.items(), key=lambda x: x[1], reverse=True)
    return [{"item": k, "score": round(v, 4)} for k, v in sorted_items[:top_n]]
