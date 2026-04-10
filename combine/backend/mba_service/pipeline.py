"""
Background pipeline runner.
fast_mba.py, config.json and data/ all live in this same directory (mba_service/).
Uses PRODUCTS_DATABASE_URL from .env — same DB connection as the search service.
"""
import importlib
import json
import logging
import os
import sys
import time

import pandas as pd
import sqlalchemy

from .cache import clear_cache
from .engine import build_rule_index
from .loader import (
    DATA_DIR,
    cache_is_valid,
    load_group_map_from_disk,
    load_key2name_from_disk,
    load_rules_from_disk,
    load_stats_from_disk,
)
from .model import MBAEngine

logger = logging.getLogger(__name__)

engine = MBAEngine()

# mba_service/ directory — fast_mba.py and config.json live here
MBA_SERVICE_DIR = os.path.dirname(os.path.abspath(__file__))


def _get_db_url() -> str:
    return (
        os.environ.get("PRODUCTS_DATABASE_URL")
        or "mysql+pymysql://root:@localhost/cloudbbtl_novx"
    )


def _get_mba_config() -> dict:
    cfg_path = os.path.join(MBA_SERVICE_DIR, "config.json")
    try:
        with open(cfg_path) as f:
            return json.load(f)
    except Exception:
        return {}


def _load_transactions(date_from: str = "", date_to: str = "") -> pd.DataFrame:
    db_url = _get_db_url()
    engine.log(f"DB: {db_url.split('@')[-1]}", "info")

    sa_engine = sqlalchemy.create_engine(db_url, pool_pre_ping=True)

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
        GROUP BY t.id, p.id, p.product_group_id, COALESCE(pg.name, p.name)
        ORDER BY t.id, p.id
    """
    try:
        df = pd.read_sql(sql, sa_engine)
        if df.empty:
            return df
        df["transaction_id"] = df["transaction_id"].astype(str)
        df["product_key"] = pd.to_numeric(df["product_key"], errors="coerce").dropna().astype(int).astype(str)
        df["product_id"] = pd.to_numeric(df["product_id"], errors="coerce").dropna().astype(int).astype(str)
        df["product_name"] = df["product_name"].astype(str)
        return df
    except Exception as e:
        engine.log(f"SQL error: {e}", "error")
        raise


def _run_diagnostics(date_from: str, date_to: str):
    try:
        sa_engine = sqlalchemy.create_engine(_get_db_url(), pool_pre_ping=True)
        with sa_engine.connect() as conn:
            from sqlalchemy import text
            total = conn.execute(text("SELECT COUNT(*) FROM transactions")).scalar()
            engine.log(f"  transactions total: {total:,}", "info")
            statuses = conn.execute(text(
                "SELECT status, COUNT(*) cnt FROM transactions GROUP BY status ORDER BY cnt DESC LIMIT 5"
            )).fetchall()
            for row in statuses:
                engine.log(f"  status='{row[0]}' → {row[1]:,} rows", "info")
            dates = conn.execute(text(
                "SELECT MIN(transaction_date), MAX(transaction_date) FROM transactions"
            )).fetchone()
            engine.log(f"  date range: {dates[0]} → {dates[1]}", "info")
            engine.log(f"  filter: date_from='{date_from}' date_to='{date_to or 'none'}'", "info")
            tsl = conn.execute(text("SELECT COUNT(*) FROM transaction_sell_lines")).scalar()
            engine.log(f"  transaction_sell_lines: {tsl:,}", "info")
    except Exception as e:
        engine.log(f"  Diagnostic error: {e}", "error")


def _import_fast_mba():
    """Import fast_mba from mba_service/ directory."""
    if MBA_SERVICE_DIR not in sys.path:
        sys.path.insert(0, MBA_SERVICE_DIR)
    import fast_mba  # type: ignore
    importlib.reload(fast_mba)
    return fast_mba


def _run_full_pipeline():
    cfg = _get_mba_config()
    ext = cfg.get("extraction", {})
    mba = cfg.get("mba", {})
    date_from = ext.get("date_from", "").strip()
    date_to = ext.get("date_to", "").strip()
    min_product_freq = int(mba.get("min_product_freq", 15))
    min_basket_size = int(ext.get("min_basket_size", 2))

    engine.log("Step 1/4 — Loading transactions from DB...", "info")
    engine.log(f"  date_from='{date_from}' date_to='{date_to or 'no limit'}'", "info")

    df = _load_transactions(date_from, date_to)

    if df.empty:
        engine.log("0 rows returned — running diagnostics...", "warning")
        _run_diagnostics(date_from, date_to)
    else:
        engine.log(f"Step 1/4 — {len(df):,} rows, {df['transaction_id'].nunique():,} transactions ✓", "success")

    engine.log("Step 2/4 — Preprocessing data...", "info")

    fast_mba = _import_fast_mba()

    # fast_mba.save_rules_json writes to "data/" relative to CWD
    # so we chdir to mba_service/ where data/ now lives
    original_cwd = os.getcwd()
    os.chdir(MBA_SERVICE_DIR)
    try:
        freq_itemsets, raw_rules_df, rules_table, stats, _, _, _, key2name, group_map = \
            fast_mba.run_pipeline(df, min_product_freq=min_product_freq, min_basket_size=min_basket_size)

        txns = stats.get("total_transactions_after", stats.get("total_transactions", 0))
        prods = stats.get("total_products_after", stats.get("total_products_raw", 0))
        engine.log(f"Step 2/4 — {txns:,} transactions, {prods:,} products ✓", "success")

        fi_count = len(freq_itemsets) if freq_itemsets is not None and not freq_itemsets.empty else 0
        engine.log(f"Step 3/4 — FP-Growth: {fi_count:,} frequent itemsets ✓", "success")

        rule_count = len(raw_rules_df) if raw_rules_df is not None and not raw_rules_df.empty else 0
        engine.log(f"Step 4/4 — {rule_count:,} rules generated ✓", "success")

        engine.log("Saving to disk...", "info")
        fast_mba.save_rules_json(raw_rules_df, group_map, stats, key2name)
        engine.log(f"Saved {rule_count:,} rules, {len(group_map):,} groups, {len(key2name):,} names ✓", "success")
    finally:
        os.chdir(original_cwd)

    logger.info(f"MBA pipeline done — {rule_count} rules")
    return rules_table


def load_engine_background(force_rebuild: bool = False):
    max_retries = 3
    attempt = 0

    while attempt < max_retries:
        try:
            engine.set_loading()
            clear_cache()
            rules_table = None

            if not force_rebuild and cache_is_valid():
                engine.log("Cache found — loading from disk...", "info")
            else:
                engine.log("Starting full pipeline...", "info")
                rules_table = _run_full_pipeline()

            engine.log("Loading into engine memory...", "info")
            rules = load_rules_from_disk()
            group_map = load_group_map_from_disk()
            key2name = load_key2name_from_disk()
            stats = load_stats_from_disk()

            if rules_table is None and rules:
                engine.log("Rebuilding display table...", "info")
                fast_mba = _import_fast_mba()
                temp_df = pd.DataFrame([
                    {"antecedents": r["antecedents"], "consequents": r["consequents"],
                     "confidence": r["confidence"], "lift": r["lift"], "support": r["support"]}
                    for r in rules
                ])
                rules_table = fast_mba.build_rules_table(temp_df, key2name)

            engine.rules = rules
            engine.rules_by_item = build_rule_index(rules)
            engine.group_map = group_map
            engine.key2name = key2name
            engine.stats = stats
            engine.rules_table = rules_table
            engine.log(f"Loaded {len(rules):,} rules ✓", "success")
            engine.set_ready()
            logger.info(f"MBA engine ready: {len(rules)} rules")
            return

        except Exception as e:
            attempt += 1
            engine.set_error(e)
            logger.error(f"MBA load failed (attempt {attempt}/{max_retries}): {e}")
            if attempt < max_retries:
                engine.log(f"Retrying in 5s... ({attempt}/{max_retries})", "warning")
                time.sleep(5)

    engine.log("All retries exhausted", "error")
    logger.error("MBA engine failed after all retries")
