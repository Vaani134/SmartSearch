"""
MBAEngine — single class holding all engine state.
Replaces the old global dict pattern.
"""
from collections import deque
from datetime import datetime


class MBAEngine:
    def __init__(self):
        self.rules = []           # list[dict] with frozenset antecedents/consequents
        self.rules_by_item = {}   # index: item -> [rules]
        self.group_map = {}       # product_id -> group_id
        self.key2name = {}        # product_key -> display name
        self.rules_table = None   # DataFrame for dashboard display
        self.stats = {}           # pipeline stats
        self.status = "idle"
        self.last_run = None
        self.error = None
        # Rolling log buffer — last 200 messages
        self.logs: deque = deque(maxlen=200)

    def log(self, message: str, level: str = "info"):
        """Append a timestamped log entry visible to the frontend."""
        entry = {
            "ts": datetime.utcnow().strftime("%H:%M:%S"),
            "level": level,
            "msg": message,
        }
        self.logs.append(entry)

    def set_loading(self):
        self.status = "loading"
        self.logs.clear()
        self.log("Pipeline started", "info")

    def set_ready(self):
        self.status = "ready"
        self.last_run = datetime.utcnow().isoformat()
        self.error = None
        self.log("Engine ready ✓", "success")

    def set_error(self, err):
        self.status = "error"
        self.error = str(err)
        self.log(f"Error: {err}", "error")

    def to_status_dict(self):
        return {
            "status": self.status,
            "rules": len(self.rules),
            "last_run": self.last_run,
            "error": self.error,
        }
