"""
Data loading from disk cache — reads from MBA_DIR/data/ where fast_mba saves files.
"""
import json
import logging
import os
from typing import Dict, List

logger = logging.getLogger(__name__)

# data/ lives in the same directory as this file (mba_service/data/)
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


# ── Disk cache helpers ────────────────────────────────────────────────────────

def _path(filename: str) -> str:
    return os.path.join(DATA_DIR, filename)


def load_rules_from_disk() -> List[Dict]:
    p = _path("rules.json")
    if not os.path.exists(p):
        return []
    with open(p) as f:
        data = json.load(f)
    return [
        {
            "antecedents": frozenset(str(x) for x in r["antecedent"]),
            "consequents": frozenset(str(x) for x in r["consequent"]),
            "confidence": float(r["confidence"]),
            "lift": float(r["lift"]),
            "support": float(r.get("support", 0)),
        }
        for r in data
    ]


def load_group_map_from_disk() -> Dict:
    p = _path("group_map.json")
    if not os.path.exists(p):
        return {}
    with open(p) as f:
        return json.load(f)


def load_key2name_from_disk() -> Dict:
    p = _path("key2name.json")
    if not os.path.exists(p):
        return {}
    with open(p) as f:
        return json.load(f)


def load_stats_from_disk() -> Dict:
    p = _path("stats.json")
    if not os.path.exists(p):
        return {}
    with open(p) as f:
        return json.load(f)


def cache_is_valid() -> bool:
    return all(
        os.path.exists(_path(f))
        for f in ("rules.json", "group_map.json", "key2name.json", "stats.json")
    )
