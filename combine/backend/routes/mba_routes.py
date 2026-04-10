"""
MBA routes — recommendation, status, config, rerun endpoints.
"""
import functools
import json
import logging
import os
import threading

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from mba_service.cache import clear_cache
from mba_service.pipeline import engine, load_engine_background
from mba_service.service import MBAService

logger = logging.getLogger(__name__)
mba_bp = Blueprint("mba", __name__)
mba_service = MBAService(engine)

# config.json lives in mba_service/ (same directory as this routes file's parent)
_MBA_CFG = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "mba_service", "config.json")
)


def admin_required(func):
    """Must be applied INSIDE @login_required (listed after it in decorator stack)."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or getattr(current_user, "role", "") != "admin":
            return jsonify({"error": "Forbidden"}), 403
        return func(*args, **kwargs)
    return wrapper


@mba_bp.route("/recommend", methods=["POST"])
@login_required
def recommend_api():
    data = request.get_json(silent=True) or {}
    cart_ids = [str(x) for x in data.get("cart_ids", []) if x is not None]
    ignore_same_group = bool(data.get("ignore_same_group", False))
    if not cart_ids:
        return jsonify([])
    if len(cart_ids) > 20:
        return jsonify({"error": "cart_ids exceeds max of 20"}), 400
    results = mba_service.get_recommendations(cart_ids, ignore_same_group)
    logger.info(f"[route/recommend] cart={cart_ids} isg={ignore_same_group} → {len(results)} results | engine={engine.status} rules={len(engine.rules)}")
    return jsonify(results)


@mba_bp.route("/mba/status", methods=["GET"])
def mba_status():
    return jsonify(engine.to_status_dict())


@mba_bp.route("/mba/stats", methods=["GET"])
@login_required
def mba_stats():
    stats = engine.stats or {}
    ignore_same_group = request.args.get("ignore_same_group", "false").lower() == "true"

    top_rules = []

    if engine.rules_table is not None and not engine.rules_table.empty:
        if ignore_same_group and engine.rules and engine.group_map:
            import sys
            mba_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "mba_service"))
            if mba_dir not in sys.path:
                sys.path.insert(0, mba_dir)
            try:
                import pandas as pd
                import fast_mba  # type: ignore
                group_map = engine.group_map
                filtered = []
                for r in engine.rules:
                    ant_groups = {group_map.get(str(x)) for x in r["antecedents"] if group_map.get(str(x)) is not None}
                    cons_groups = {group_map.get(str(x)) for x in r["consequents"] if group_map.get(str(x)) is not None}
                    if ant_groups.intersection(cons_groups):
                        continue
                    filtered.append(r)
                if filtered:
                    temp_df = pd.DataFrame(filtered)
                    filtered_table = fast_mba.build_rules_table(temp_df, engine.key2name)
                    top_rules = filtered_table.to_dict("records")
            except Exception as e:
                logger.error(f"ignore_same_group filter failed: {e}")
                top_rules = engine.rules_table.to_dict("records")
        else:
            top_rules = engine.rules_table.to_dict("records")

    return jsonify({
        "status": engine.status,
        "transactions": stats.get("total_transactions", 0),
        "products": stats.get("total_products_raw", 0),
        "rules": len(top_rules),
        "avg_basket": round(stats.get("avg_basket_size", 0), 2),
        "top_rules": top_rules,  # all rules — no cap
    })


@mba_bp.route("/mba/products", methods=["GET"])
@login_required
def mba_products():
    return jsonify(engine.key2name or {})


@mba_bp.route("/mba/config", methods=["GET"])
@login_required
@admin_required
def get_mba_config():
    try:
        with open(_MBA_CFG) as f:
            cfg = json.load(f)
        mba = cfg.get("mba", {})
        ext = cfg.get("extraction", {})
        return jsonify({
            "min_support": mba.get("min_support", 0.005),
            "min_confidence": mba.get("min_confidence", 0.2),
            "min_lift": mba.get("min_lift", 1.2),
            "max_itemset_len": mba.get("max_itemset_len", 3),
            "top_rules": mba.get("top_rules", 300),
            "min_basket_size": ext.get("min_basket_size", 2),
            "min_product_freq": mba.get("min_product_freq", 20),
            "date_from": ext.get("date_from", ""),
            "date_to": ext.get("date_to", ""),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@mba_bp.route("/mba/config", methods=["POST"])
@login_required
@admin_required
def save_mba_config():
    data = request.get_json(silent=True) or {}
    try:
        with open(_MBA_CFG) as f:
            cfg = json.load(f)
        cfg.setdefault("mba", {})
        cfg.setdefault("extraction", {})
        for key, cast in [
            ("min_support", float), ("min_confidence", float), ("min_lift", float),
            ("max_itemset_len", int), ("top_rules", int), ("min_product_freq", int),
        ]:
            if key in data:
                cfg["mba"][key] = cast(data[key])
        if "min_basket_size" in data:
            cfg["extraction"]["min_basket_size"] = int(data["min_basket_size"])
        if "date_from" in data:
            cfg["extraction"]["date_from"] = str(data["date_from"]).strip()
        if "date_to" in data:
            cfg["extraction"]["date_to"] = str(data["date_to"]).strip()
        with open(_MBA_CFG, "w") as f:
            json.dump(cfg, f, indent=2)
        return jsonify({"status": "saved"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@mba_bp.route("/mba/rerun", methods=["POST"])
@login_required
@admin_required
def mba_rerun():
    if engine.status == "loading":
        return jsonify({"error": "Already running"}), 409
    clear_cache()
    t = threading.Thread(target=load_engine_background, kwargs={"force_rebuild": True}, daemon=True)
    t.start()
    return jsonify({"status": "started"})


@mba_bp.route("/mba/logs", methods=["GET"])
@login_required
def mba_logs():
    """Return current pipeline log buffer as JSON."""
    return jsonify(list(engine.logs))


@mba_bp.route("/mba/db-check", methods=["GET"])
@login_required
@admin_required
def mba_db_check():
    """Quick DB connectivity check — shows what data is available."""
    import sqlalchemy as sa
    from sqlalchemy import text
    db_url = os.environ.get("PRODUCTS_DATABASE_URL", "mysql+pymysql://root:@localhost/cloudbbtl_novx")
    try:
        eng = sa.create_engine(db_url, pool_pre_ping=True)
        with eng.connect() as conn:
            total = conn.execute(text("SELECT COUNT(*) FROM transactions")).scalar()
            statuses = conn.execute(text(
                "SELECT status, COUNT(*) cnt FROM transactions GROUP BY status ORDER BY cnt DESC LIMIT 5"
            )).fetchall()
            dates = conn.execute(text(
                "SELECT MIN(transaction_date), MAX(transaction_date) FROM transactions"
            )).fetchone()
            tsl = conn.execute(text("SELECT COUNT(*) FROM transaction_sell_lines")).scalar()
        return jsonify({
            "db": db_url.split("@")[-1],
            "transactions_total": total,
            "statuses": [{"status": r[0], "count": r[1]} for r in statuses],
            "date_min": str(dates[0]),
            "date_max": str(dates[1]),
            "sell_lines_total": tsl,
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500
