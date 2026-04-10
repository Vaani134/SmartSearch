import time
from typing import Dict, List, Set, Tuple
import os

import numpy as np
import pandas as pd
import sqlalchemy
from mlxtend.frequent_patterns import association_rules, fpgrowth
from scipy import sparse

import logging
import sys
import json

# ── Logging setup ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.DEBUG,  # force debug for now
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)  # 👈 IMPORTANT
    ]
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

# ── Constants ─────────────────────────────────────────────────────────────────
# product_key = COALESCE(product_group_id, product_id)
# Used for ALL computations. Names are only used for UI display.
REQUIRED_COLUMNS = {"transaction_id", "product_id", "product_name"}
IMAGE_BASE_URL   = "https://novxcloud.com"
POPULARITY_MAP: Dict[str, int] = {}


def load_data_from_mysql(config_path: str = "config.json") -> pd.DataFrame:
    """Load transaction data from MySQL.
    product_key = COALESCE(product_group_id, product_id) — used for all MBA logic.
    product_name is kept for UI display only.
    """
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    db  = cfg.get("db", {})
    url = (
        f"mysql+pymysql://{db['user']}:{db['password']}"
        f"@{db['host']}:{db['port']}/{db['database']}"
    )
    engine = sqlalchemy.create_engine(url, pool_pre_ping=True)

    # product_key  = COALESCE(product_group_id, product_id)  ← MBA computation key
    # product_name = COALESCE(pg.name, p.name)               ← UI display only

    # Read date range from config — fall back to full history if not set
    ext = cfg.get("extraction", {})
    date_from = ext.get("date_from", "").strip()
    date_to   = ext.get("date_to", "").strip()

    date_filter = ""
    if date_from:
        date_filter += f"\n          AND t.transaction_date >= '{date_from}'"
    if date_to:
        date_filter += f"\n          AND t.transaction_date < '{date_to}'"

    sql = f"""
        SELECT
            t.id                                    AS transaction_id,
            p.id                                    AS product_key,
            p.id                                    AS product_id,
            p.product_group_id                      AS product_group_id,
            COALESCE(pg.name, p.name)               AS product_name,
            p.main_image                            AS image
        FROM transactions t
        JOIN transaction_sell_lines tsl ON tsl.transaction_id = t.id
        JOIN products p ON p.id = tsl.product_id
        LEFT JOIN product_group pg ON pg.id = p.product_group_id
        WHERE t.status = 'final'{date_filter}
        GROUP BY t.id,
                 p.id,
                 p.product_group_id,
                 COALESCE(pg.name, p.name)
        ORDER BY t.id, p.id
    """

    logger.info("⏳ Step 1/4: Running SQL query to fetch transaction data (2024)...")
    try:
        df = pd.read_sql(sql, engine)
        logger.info(f"✅ Step 1/4 Completed: Fetched {len(df)} raw records.")
    except Exception as e:
        logger.error(f"SQL error: {e}")
        return pd.DataFrame(columns=[
            "transaction_id", "product_key", "product_id",
            "product_group_id", "product_name", "image",
        ])

    logger.info(f"📊 Data Cleanup Done: {len(df)} valid records after ID normalization.")
    if df.empty:
        logger.warning("load_data_from_mysql: query returned 0 rows")
        return df

    df["transaction_id"]  = df["transaction_id"].astype(str)
    # product_key must be a strict string, no .0 float artifacts
    df["product_key"] = pd.to_numeric(df["product_key"], errors='coerce').dropna().astype(int).astype(str)
    df["product_id"]  = pd.to_numeric(df["product_id"],  errors='coerce').dropna().astype(int).astype(str)
    df["product_name"]    = df["product_name"].astype(str)

    logger.info(f"📊 Data Cleanup Done: {len(df)} valid records after ID normalization.")
    logger.info(f"Sample product_key values: {df['product_key'].head(5).tolist()}")
    return df


def build_image_url(path: str) -> str:
    if not path or path in ("None", "nan", "", "null"):
        return ""
    path = path.strip()
    if path.startswith("http://") or path.startswith("https://"):
        return path
    if not path.startswith("/"):
        path = "/" + path
    return IMAGE_BASE_URL + path


def build_product_image_map(df: pd.DataFrame) -> Dict[str, str]:
    """Return {product_name -> image_url}, first non-empty image per product."""
    if df.empty or "image" not in df.columns:
        return {}
    sub = df[df["image"].str.strip().ne("") & df["image"].notna()]
    return sub.groupby("product_name")["image"].first().to_dict()


def build_key_to_name_map(df: pd.DataFrame) -> Dict[str, str]:
    """Return {product_key -> product_name} for UI display."""
    if df.empty:
        return {}
    return (
        df[["product_key", "product_name"]]
        .drop_duplicates("product_key")
        .set_index("product_key")["product_name"]
        .to_dict()
    )


def normalize_keys(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize product_key strings for consistent matching."""
    if df.empty:
        return df
    df = df.copy()
    df["product_key"] = (
        df["product_key"]
        .astype(str)
        .str.strip()
        .str.lower()
    )
    return df


def preprocess_data(
    df: pd.DataFrame,
    min_product_freq: int = 50,
    min_basket_size: int = 2,
    max_basket_size: int | None = None,
) -> pd.DataFrame:
    """Clean and filter transactions using product_key for all logic."""
    logger.info("Starting preprocessing...")

    if df.empty:
        logger.warning("preprocess_data: input DataFrame is empty")
        return df

    missing = {"transaction_id", "product_key"} - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    keep_cols = ["transaction_id", "product_key", "product_id", "product_name", "product_group_id"]
    keep_cols = [c for c in keep_cols if c in df.columns]
    if "image" in df.columns:
        keep_cols.append("image")
    df = df[keep_cols].copy()
    df = df.dropna(subset=["transaction_id", "product_key"])
    df = normalize_keys(df)

    # Check for specific target item before filtering
    target_k = "65013"
    pre_presence = target_k in df["product_key"].values
    logger.info(f"Before filtering       : {df['product_key'].nunique()} unique product_keys (Target '{target_k}' present: {pre_presence})")

    # Deduplicate within transaction
    df = df.drop_duplicates(["transaction_id", "product_key"])

    # Frequency filter on product_key
    product_counts = df["product_key"].value_counts()
    keep_products  = product_counts[product_counts >= min_product_freq].index
    removed        = len(product_counts) - len(keep_products)

    logger.info(f"Min product freq       : {min_product_freq}")
    logger.info(f"Product keys removed   : {removed}")

    df = df[df["product_key"].isin(keep_products)]
    
    post_presence = target_k in df["product_key"].values
    logger.info(f"After freq filter      : {df['product_key'].nunique()} unique product_keys (Target '{target_k}' present: {post_presence})")

    if df.empty:
        logger.warning("preprocess_data: empty after frequency filter")
        return df

    # Basket size filter
    basket_sizes = df.groupby("transaction_id")["product_key"].nunique()
    keep_txns    = basket_sizes[basket_sizes >= min_basket_size].index
    df           = df[df["transaction_id"].isin(keep_txns)]

    if df.empty:
        logger.warning("preprocess_data: empty after min_basket_size filter")
        return df

    if max_basket_size is not None and max_basket_size > 0:
        basket_sizes = df.groupby("transaction_id")["product_key"].nunique()
        keep_txns    = basket_sizes[basket_sizes <= max_basket_size].index
        df           = df[df["transaction_id"].isin(keep_txns)]

    basket_sizes = df.groupby("transaction_id")["product_key"].nunique()
    logger.info(f"Avg basket size        : {basket_sizes.mean():.2f}")
    logger.info(f"Median basket size     : {basket_sizes.median():.2f}")
    logger.info(f"Transactions after     : {df['transaction_id'].nunique()}")
    logger.info(f"Product keys after     : {df['product_key'].nunique()}")

    return df


def load_mba_config(config_path: str = "config.json") -> Dict:
    """Load MBA thresholds from config.json."""
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        return cfg.get("mba", {})
    except Exception as e:
        logger.warning(f"Could not load config.json mba section: {e}. Using defaults.")
        return {}


def auto_tune_thresholds(df: pd.DataFrame, config_path: str = "config.json") -> Dict[str, float | int]:
    mba_cfg     = load_mba_config(config_path)
    txn_count   = df["transaction_id"].nunique() if not df.empty else 0
    min_support = float(mba_cfg.get("min_support", 0.005))
    min_conf    = float(mba_cfg.get("min_confidence", 0.2))
    min_lift    = float(mba_cfg.get("min_lift", 1.2))
    max_len_cfg = int(mba_cfg.get("max_itemset_len", 3))

    logger.info(f"📋 Config loaded — min_support={min_support}, min_confidence={min_conf}, min_lift={min_lift}, max_len={max_len_cfg}")

    if txn_count == 0:
        return {
            "min_support":         min_support,
            "min_confidence_init": min_conf,
            "min_lift":            min_lift,
            "confidence_quantile": 0.6,
            "max_len":             max_len_cfg,
            "max_antecedent_len":  3,
        }
    max_len = 2 if txn_count > 50000 else max_len_cfg
    return {
        "min_support":         min_support,
        "min_confidence_init": min_conf,
        "min_lift":            min_lift,
        "confidence_quantile": 0.6,
        "max_len":             max_len,
        "max_antecedent_len":  3,
    }


def build_sparse_ohe(df: pd.DataFrame) -> pd.DataFrame:
    """Build sparse one-hot encoded matrix keyed on product_key."""
    if df.empty:
        return pd.DataFrame()
    basket   = df.drop_duplicates(["transaction_id", "product_key"])
    row_codes, row_index = pd.factorize(basket["transaction_id"], sort=True)
    col_codes, col_index = pd.factorize(basket["product_key"],    sort=True)
    data = np.ones(len(basket), dtype=bool)
    mat  = sparse.csr_matrix(
        (data, (row_codes, col_codes)),
        shape=(len(row_index), len(col_index)),
    )
    ohe = pd.DataFrame.sparse.from_spmatrix(mat, index=row_index, columns=col_index)
    return ohe.astype("Sparse[bool]")


def run_fpgrowth(
    df: pd.DataFrame,
    min_support: float = 0.01,
    max_len: int = 3,
    use_prefilter: bool = True,
    prefilter_factor: float = 0.3,
    return_meta: bool = False,
) -> pd.DataFrame:
    """Run FP-Growth on product_key column (single pass, no dual mining)."""
    logger.info("⏳ Step 3/4: Starting Frequent Itemset Mining (FP-Growth)...")

    empty = pd.DataFrame(columns=["support", "itemsets"])

    if df.empty:
        logger.warning("run_fpgrowth: input is empty")
        return (empty, {"prefilter_items_removed_count": 0, "prefilter_factor_used": prefilter_factor}) if return_meta else empty

    txn_count = df["transaction_id"].nunique()
    if txn_count == 0:
        logger.warning("run_fpgrowth: 0 transactions")
        return (empty, {"prefilter_items_removed_count": 0, "prefilter_factor_used": prefilter_factor}) if return_meta else empty

    support_count = int(np.ceil(min_support * txn_count))
    logger.info(f"Transactions           : {txn_count}")
    logger.info(f"Min support            : {min_support}")
    logger.info(f"Support count threshold: {support_count}")

    prefilter_removed     = 0
    prefilter_factor_used = prefilter_factor

    if use_prefilter:
        unique_keys = df["product_key"].nunique()
        # Only auto-compute prefilter_factor if caller passed the default (0.3)
        # so explicit values from the UI slider are respected
        if prefilter_factor == 0.3 and unique_keys:
            prefilter_factor_used = min(0.3, max(0.1, 1000 / unique_keys))
        else:
            prefilter_factor_used = prefilter_factor
        pf_support_count      = int(np.ceil(min_support * txn_count * prefilter_factor_used))

        item_txn_counts = (
            df.drop_duplicates(["transaction_id", "product_key"])
            .groupby("product_key")["transaction_id"]
            .nunique()
        )
        keep_items        = item_txn_counts[item_txn_counts >= pf_support_count].index
        prefilter_removed = int(len(item_txn_counts) - len(keep_items))

        logger.info(f"Prefilter factor       : {prefilter_factor_used:.3f}")
        logger.info(f"Items before prefilter : {len(item_txn_counts)}")
        logger.info(f"Items after prefilter  : {len(keep_items)}")
        logger.info(f"Items removed          : {prefilter_removed}")

    if use_prefilter:
        # ... prefilter logs already exist ...
        df = df[df["product_key"].isin(keep_items)]

    logger.info("⏳ Phase 3.1: Building Sparse One-Hot Encoded (OHE) Matrix...")
    ohe = build_sparse_ohe(df)
    if ohe.empty:
        logger.warning("run_fpgrowth: OHE matrix is empty")
        return (
            empty,
            {"prefilter_items_removed_count": prefilter_removed, "prefilter_factor_used": prefilter_factor_used},
        ) if return_meta else empty

    # Single FP-Growth pass — no dual mining
    logger.info(f"⏳ Phase 3.2: Running FP-Growth Algorithm (min_support={min_support})...")
    freq_itemsets = fpgrowth(ohe, min_support=min_support, use_colnames=True, max_len=max_len)
    logger.info(f"✅ Phase 3.2 Completed: Discovered {len(freq_itemsets)} frequent itemsets.")

    logger.info(f"Frequent itemsets found: {len(freq_itemsets)}")

    return (
        freq_itemsets,
        {"prefilter_items_removed_count": prefilter_removed, "prefilter_factor_used": prefilter_factor_used},
    ) if return_meta else freq_itemsets


def generate_rules(
    freq_itemsets: pd.DataFrame,
    min_confidence_init: float = 0.2,
    min_lift: float = 1.2,
    confidence_quantile: float = 0.4,
    max_antecedent_len: int | None = 3,
    top_n: int = 300,
    return_meta: bool = False,
) -> pd.DataFrame:
    """Generate association rules from frequent itemsets (product_key based)."""
    logger.info("⏳ Step 4/4: Starting Association Rule Analytics...")

    empty = pd.DataFrame(columns=["antecedents", "consequents", "support", "confidence", "lift"])
    if freq_itemsets.empty:
        logger.warning("generate_rules: no frequent itemsets")
        return (empty, {"rules_before_filtering": 0, "rules_after_filtering": 0, "confidence_quantile_used": confidence_quantile}) if return_meta else empty

    rules = association_rules(freq_itemsets, metric="confidence", min_threshold=min_confidence_init)
    
    # ── Normalize rule keys to strings (frozenset is hashable) ──────────────────
    rules["antecedents"] = rules["antecedents"].apply(lambda x: frozenset(map(str, x)))
    rules["consequents"] = rules["consequents"].apply(lambda x: frozenset(map(str, x)))

    # Debug: show coverage
    all_ant = set()
    for s in rules["antecedents"]: all_ant.update(s)
    logger.info(f"Generated {len(rules)} rules covering {len(all_ant)} unique item antecedents")
    logger.info(f"Sample rule antecedents: {list(all_ant)[:10]}")
    logger.info(f"Initial rules          : {len(rules)}")
    logger.info(f"Min confidence         : {min_confidence_init}")
    logger.info(f"Min lift               : {min_lift}")

    rules        = rules[rules["lift"] >= min_lift].copy()
    rules_before = int(len(rules))
    logger.info(f"Rules after lift filter: {rules_before}")

    if max_antecedent_len is not None:
        rules = rules[rules["antecedents"].apply(lambda s: len(s) <= max_antecedent_len)]

    # No auto quantile trimming — trust the caller's min_confidence and min_lift
    logger.info(f"Final rules            : {len(rules)}")

    # ── Final rule preparation (Production consistency) ──────────────────────────
    rules["score"]          = rules["confidence"] * rules["lift"] * np.log1p(rules["support"])
    rules["antecedent_len"] = rules["antecedents"].apply(len)
    rules = rules.drop_duplicates(subset=["antecedents", "consequents"])
    rules = rules.sort_values(["score", "lift", "antecedent_len"], ascending=[False, False, True])
    rules_after = int(len(rules))
    
    # ── Keep as frozenset for internal logic (Hashable) ──────────────────
    rules["antecedents"] = rules["antecedents"].apply(lambda x: frozenset(map(str, x)))
    rules["consequents"] = rules["consequents"].apply(lambda x: frozenset(map(str, x)))
    
    rules = rules.drop(columns=["antecedent_len"])

    if return_meta:
        return rules, {
            "rules_before_filtering": rules_before,
            "rules_after_filtering":  int(len(rules)),
        }
    return rules


def format_itemset(itemset: Set[str], names: Dict[str, str] = None) -> str:
    if names:
        return " + ".join(sorted([names.get(str(x), str(x)) for x in itemset]))
    return " + ".join(sorted([str(x) for x in itemset]))


def build_rules_table(rules: pd.DataFrame, key2name: Dict[str, str] = None) -> pd.DataFrame:
    if rules.empty:
        return pd.DataFrame(columns=["antecedents", "consequents", "confidence_pct", "lift"])
    return pd.DataFrame({
        "antecedents":    rules["antecedents"].apply(lambda x: format_itemset(x, key2name)),
        "consequents":    rules["consequents"].apply(lambda x: format_itemset(x, key2name)),
        "confidence_pct": (rules["confidence"] * 100).round(2),
        "lift":           rules["lift"].round(3),
        "support_pct":    (rules["support"] * 100).round(2),
    })


def save_rules_json(rules: pd.DataFrame, group_map: Dict[str, str], stats: Dict = None, key2name: Dict = None):
    """Persistent storage for rules, group mapping, stats, and names."""
    import json
    os.makedirs("data", exist_ok=True)
    
    # ── Save Rules ──
    rule_output = []
    for _, row in rules.iterrows():
        rule_output.append({
            "antecedent": list(row['antecedents']),
            "consequent": list(row['consequents']),
            "confidence":  float(row['confidence']),
            "lift":        float(row['lift']),
            "support":     float(row['support'])
        })
    with open("data/rules.json", "w") as f:
        json.dump(rule_output, f)

    # ── Save Group Map ──
    with open("data/group_map.json", "w") as f:
        json.dump(group_map, f)

    # ── Save Stats ──
    if stats:
        with open("data/stats.json", "w") as f:
            json.dump(stats, f)
            
    # ── Save Key2Name ──
    if key2name:
        with open("data/key2name.json", "w") as f:
            json.dump(key2name, f)
    
    logger.info(f"✅ Persistence: Saved rules, groups, stats, and {len(key2name) if key2name else 0} name mappings.")

def load_rules_json() -> List[Dict]:
    """Load cached rules from disk with strict type casting."""
    import json
    path = "data/rules.json"
    if not os.path.exists(path):
        return []
    with open(path, "r") as f:
        data = json.load(f)
    # Convert lists back to frozensets for fast matching
    rules = []
    for r in data:
        rules.append({
            "antecedents": frozenset(str(x) for x in r["antecedent"]),
            "consequents": frozenset(str(x) for x in r["consequent"]),
            "confidence":  float(r["confidence"]),
            "lift":        float(r["lift"]),
            "support":     float(r.get("support", 0))
        })
    return rules

def get_recommendations(cart_ids: List[str], rules: List[Dict], product_group_map: Dict[str, str], ignore_same_group: bool = False) -> List[Dict]:
    """
    Partial Match Engine: score = (overlap / total_antecedents) * confidence * lift
    Group Filtering is applied ONLY at scoring time.
    """
    cart_set = set([str(x).strip() for x in cart_ids if x is not None])
    results = {}

    # Safe group collection for filtering
    cart_groups = set()
    for item in cart_set:
        g = product_group_map.get(item)
        if g is not None:
            cart_groups.add(str(g))

    for rule in rules:
        antecedent = rule['antecedents']
        # 🚨 PARTIAL MATCH: Any overlap > 0 triggers the rule
        overlap = len(antecedent & cart_set)
        if overlap == 0:
            continue

        match_score = overlap / len(antecedent)

        for item in rule['consequents']:
            item_str = str(item)
            if item_str in cart_set:
                continue

            # 🚨 SAFE GROUP FILTER (Edge Case Protected)
            if ignore_same_group:
                item_group = product_group_map.get(item_str)
                if item_group is not None and str(item_group) in cart_groups:
                    continue

            # Scoring: match_score * confidence * lift
            score = match_score * rule['confidence'] * rule['lift']
            
            if item_str not in results or results[item_str] < score:
                results[item_str] = score

    sorted_items = sorted(results.items(), key=lambda x: x[1], reverse=True)
    return [{"item": k, "score": v} for k, v in sorted_items[:10]]


def get_top_selling_products(df: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["product_key", "product_name", "txn_count"])
    result = (
        df.groupby("product_key")["transaction_id"]
        .nunique()
        .reset_index(name="txn_count")
        .sort_values("txn_count", ascending=False)
        .head(top_n)
    )
    # Attach display name
    key2name = build_key_to_name_map(df)
    result["product_name"] = result["product_key"].map(key2name).fillna(result["product_key"])
    return result


def _match_weight(overlap: int, antecedent_size: int, partial_weight: float) -> float:
    if overlap <= 0 or antecedent_size <= 0:
        return 0.0
    return overlap / antecedent_size


def recommend_items_scored(
    cart_keys: List[str],
    rules: pd.DataFrame,
    top_n: int = 10,
    partial_weight: float = 0.5,
    score_threshold: float = 0.01,
) -> pd.DataFrame:
    """
    Score-based recommendations using product_key for all matching.
    cart_keys must already be normalized product_keys (not display names).
    """
    # Normalize cart keys to strings (clean integers, no .0)
    cart_keys = [str(int(float(x))) if str(x).replace('.','',1).isdigit() else str(x) for x in cart_keys if x is not None]
    cart_set = set(cart_keys)
    logger.info(f"Normalized cart_set (first 3): {list(cart_set)[:3]}")

    if not cart_set:
        return pd.DataFrame(columns=["product_key", "score", "confidence", "lift", "support", "reason"])

    scores:             Dict[str, float] = {}
    best_confidence:    Dict[str, float] = {}
    best_lift:          Dict[str, float] = {}
    best_support:       Dict[str, float] = {}
    rule_counts:        Dict[str, int]   = {}
    reasons:            Dict[str, str]   = {}
    best_rule_strength: Dict[str, float] = {}
    popularity = POPULARITY_MAP  # noqa — reads module global at call time, always current

    match_count = 0
    for row in rules.itertuples():
        # EXACT subset logic as requested
        # antecedent must be fully present in cart
        antecedent = set(row.antecedents)
        if not antecedent.issubset(cart_set):
            continue

        match_count += 1
        # Calculate base score for ranking
        score = float(row.confidence) * float(row.lift) * float(np.log1p(row.support))

        for product_key in row.consequents:
            pk_str = str(product_key).strip()
            if pk_str in cart_set:
                continue

            score_boosted = score * (1 + np.log1p(popularity.get(pk_str, 1)))
            scores[pk_str]     = scores.get(pk_str, 0.0) + score_boosted
            rule_counts[pk_str] = rule_counts.get(pk_str, 0) + 1
            if score_boosted > best_rule_strength.get(pk_str, 0.0):
                best_confidence[pk_str]    = float(row.confidence)
                best_lift[pk_str]          = float(row.lift)
                best_support[pk_str]       = float(row.support)
                best_rule_strength[pk_str] = score_boosted
                reasons[pk_str] = f"Reason: Based on your cart items"

    logger.info(f"DEBUG: TOTAL RULES  : {len(rules)}")
    logger.info(f"DEBUG: MATCHED RULES: {match_count}")

    if not scores:
        logger.info("recommend_items_scored: no matches found")
        return pd.DataFrame(columns=["product_key", "score", "confidence", "lift", "support", "reason"])

    recs = pd.DataFrame([
        {
            "product_key": pk,
            "score":       scores[pk],
            "confidence":  best_confidence.get(pk, 0.0),
            "lift":        best_lift.get(pk, 0.0),
            "support":     best_support.get(pk, 0.0),
            "rule_count":  rule_counts.get(pk, 0),
            "reason":      reasons.get(pk, ""),
        }
        for pk in scores
    ])
    if not recs.empty:
        recs = recs[recs["score"] > recs["score"].quantile(0.2)]
    recs = recs.sort_values(["score", "confidence", "lift"], ascending=[False, False, False]).head(top_n)
    if not recs.empty:
        multi_mask = recs["rule_count"] > 1
        recs.loc[multi_mask, "reason"] = "Based on multiple purchase patterns"
        recs.loc[multi_mask, ["confidence", "lift", "support"]] = np.nan

    logger.info(f"Recommendations generated: {len(recs)}")
    return recs


def run_pipeline(
    df: pd.DataFrame,
    min_product_freq: int | None = None,
    min_basket_size: int = 2,
    max_basket_size: int | None = None,
    top_n_rules: int = 300,
    config_path: str = "config.json",
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, Dict, List[str], pd.DataFrame, float, Dict[str, str], Dict[str, str]]:
    logger.info("===== MBA PIPELINE START =====")
    t0 = time.time()
    logger.info("🚀 Phase 1: Data Acquisition & Preprocessing Initialization...")

    top_n_rules = 999_999  # keep all rules — no cap

    total_transactions = df["transaction_id"].nunique() if not df.empty else 0
    # Count raw unique product_keys (not names) for accurate stats
    total_products_raw = df["product_key"].nunique() if not df.empty and "product_key" in df.columns else (
        df["product_name"].nunique() if not df.empty else 0
    )

    logger.info(f"Total transactions     : {total_transactions}")
    logger.info(f"Raw product keys       : {total_products_raw}")

    dynamic_min_product_freq = (
        max(10, int(0.0003 * total_transactions)) if min_product_freq is None else min_product_freq
    )

    logger.info("⏳ Step 2/4: Starting Data Preprocessing & Cleaning...")
    df_clean = preprocess_data(
        df,
        min_product_freq=dynamic_min_product_freq,
        min_basket_size=min_basket_size,
        max_basket_size=max_basket_size,
    )
    logger.info("✅ Step 2/4 Completed: Data cleaned and filtered.")

    # 🚨 Step 3: Save and build Product Group Map immediately after cleaning
    product_group_map = df_clean.set_index("product_key")["product_group_id"].to_dict()
    product_group_map = {str(k): (str(v) if v is not None else None) for k, v in product_group_map.items()}
    os.makedirs("data", exist_ok=True)
    with open("data/group_map.json", "w") as f:
        import json
        json.dump(product_group_map, f)
    logger.info(f"💾 Step 2.5: Persistent Group Map Saved ({len(product_group_map)} items).")

    global POPULARITY_MAP
    POPULARITY_MAP = df_clean["product_key"].value_counts().to_dict() if not df_clean.empty else {}

    total_products_after     = df_clean["product_key"].nunique() if not df_clean.empty else 0
    total_transactions_after = df_clean["transaction_id"].nunique() if not df_clean.empty else 0

    logger.info(f"Products after preproc : {total_products_after}")

    thresholds = auto_tune_thresholds(df_clean, config_path=config_path)

    # ── First pass ────────────────────────────────────────────────────────────
    logger.info("⏳ Step 3/4: Starting Frequent Itemset Mining (FP-Growth)...")
    freq_itemsets, fp_meta = run_fpgrowth(
        df_clean,
        min_support=float(thresholds["min_support"]),
        max_len=int(thresholds["max_len"]),
        use_prefilter=True,
        prefilter_factor=0.5,
        return_meta=True,
    )
    rules, rules_meta = generate_rules(
        freq_itemsets,
        min_confidence_init=float(thresholds["min_confidence_init"]),
        min_lift=float(thresholds["min_lift"]),
        confidence_quantile=float(thresholds["confidence_quantile"]),
        max_antecedent_len=int(thresholds["max_antecedent_len"]),
        top_n=top_n_rules,
        return_meta=True,
    )

    logger.info(f"Final rules count      : {len(rules)}")

    key2name       = build_key_to_name_map(df_clean)
    rules_table    = build_rules_table(rules, key2name)
    products_after = sorted(df_clean["product_key"].unique().tolist()) if not df_clean.empty else []
    top_selling    = get_top_selling_products(df_clean, top_n=10)

    basket_sizes       = df_clean.groupby("transaction_id")["product_key"].nunique()
    avg_basket_size    = float(basket_sizes.mean())   if len(basket_sizes) else 0.0
    median_basket_size = float(basket_sizes.median()) if len(basket_sizes) else 0.0

    vc_top = df_clean["product_key"].value_counts().head(10).reset_index()
    if "txn_count" not in vc_top.columns:
        vc_top = vc_top.rename(columns={vc_top.columns[1]: "txn_count"})
    top_product_freq = (
        vc_top.assign(product_name=lambda d: d["product_key"].map(key2name).fillna(d["product_key"]))
        .to_dict("records")
        if not df_clean.empty else []
    )

    stats = {
        "total_transactions":            total_transactions,
        "total_products_raw":            total_products_raw,
        "total_products_after":          total_products_after,
        "total_transactions_after":      total_transactions_after,
        "min_product_freq_used":         int(dynamic_min_product_freq),
        "products_filtered_out":         int(total_products_raw - total_products_after),
        "frequent_itemsets_count":       int(len(freq_itemsets)) if freq_itemsets is not None else 0,
        "total_rules":                   len(rules),
        "min_support":                   float(thresholds["min_support"]),
        "support_count_threshold":       int(np.ceil(float(thresholds["min_support"]) * total_transactions)) if total_transactions > 0 else 0,
        "min_confidence_init":           float(thresholds["min_confidence_init"]),
        "min_lift":                      float(thresholds["min_lift"]),
        "confidence_quantile":           float(rules_meta.get("confidence_quantile_used", thresholds["confidence_quantile"])),
        "max_len":                       int(thresholds["max_len"]),
        "max_antecedent_len":            int(thresholds["max_antecedent_len"]),
        "avg_basket_size":               avg_basket_size,
        "median_basket_size":            median_basket_size,
        "product_frequency_distribution_top10": top_product_freq,
        "rules_before_filtering":        int(rules_meta.get("rules_before_filtering", 0)),
        "rules_after_filtering":         int(rules_meta.get("rules_after_filtering", len(rules))),
        "prefilter_items_removed_count": int(fp_meta.get("prefilter_items_removed_count", 0)),
        "prefilter_factor_used":         float(fp_meta.get("prefilter_factor_used", 0.0)),
        "final_min_support":             float(thresholds["min_support"]),
        "rules_generated":               len(rules),
        "key2name_size":                 len(key2name),
    }

    elapsed = time.time() - t0
    logger.info(f"Pipeline completed in  : {elapsed:.2f} sec")
    logger.info("===== MBA PIPELINE END =====")

    return freq_itemsets, rules, rules_table, stats, products_after, top_selling, elapsed, key2name, product_group_map
