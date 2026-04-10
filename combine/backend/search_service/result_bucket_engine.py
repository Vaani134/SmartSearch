import logging
from typing import List, Dict, Any
from .config import HIGH_THRESHOLD, MEDIUM_THRESHOLD, LOW_THRESHOLD

logger = logging.getLogger("BucketEngine")

def bucket_results(results_list: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """
    Groups results into buckets based on field scores.
    Logic:
    - High: Any field score >= HIGH_THRESHOLD (80)
    - Medium: Any field score >= MEDIUM_THRESHOLD (60)
    - Low: Any field score >= LOW_THRESHOLD (40)
    - Ignore results below 40.
    """
    buckets = {
        "high_priority": [],
        "medium_priority": [],
        "low_priority": []
    }

    for res in results_list:
        field_scores = res.get('field_scores', {})
        scores = [
            field_scores.get('name', 0),
            field_scores.get('brand', 0),
            field_scores.get('category', 0)
        ]
        
        max_field_score = max(scores) if scores else 0

        if max_field_score >= HIGH_THRESHOLD:
            buckets["high_priority"].append(res)
        elif max_field_score >= MEDIUM_THRESHOLD:
            buckets["medium_priority"].append(res)
        elif max_field_score >= LOW_THRESHOLD:
            buckets["low_priority"].append(res)
        # Else: Ignite results below 40

    return buckets
