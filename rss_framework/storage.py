"""状态持久化 - 记录已推送的条目，避免重复推送"""

import hashlib
import json
import logging
import os
import time
from typing import Set

logger = logging.getLogger(__name__)

# 青龙面板数据目录，优先使用环境变量
_QL_DATA_DIR = os.environ.get("QL_DATA_DIR", "/ql/data")
_DEFAULT_DB_DIR = os.path.join(_QL_DATA_DIR, "scripts", "multi-sub")


class StateStore:
    """基于JSON文件的状态存储"""

    def __init__(self, db_path: str | None = None, max_age_days: int = 30):
        if db_path is None:
            os.makedirs(_DEFAULT_DB_DIR, exist_ok=True)
            db_path = os.path.join(_DEFAULT_DB_DIR, "state.json")
        self._path = db_path
        self._max_age = max_age_days * 86400
        self._data: dict = self._load()

    def _load(self) -> dict:
        if os.path.exists(self._path):
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError) as e:
                logger.warning("状态文件读取失败，将重新初始化: %s", e)
        return {"seen": {}}

    def save(self) -> None:
        self._cleanup()
        tmp_path = self._path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self._path)

    def is_seen(self, item_id: str) -> bool:
        return item_id in self._data["seen"]

    def mark_seen(self, item_id: str) -> None:
        self._data["seen"][item_id] = int(time.time())

    def get_seen_ids(self) -> Set[str]:
        return set(self._data["seen"].keys())

    def _cleanup(self) -> None:
        """清理过期记录"""
        cutoff = int(time.time()) - self._max_age
        self._data["seen"] = {
            k: v for k, v in self._data["seen"].items() if v > cutoff
        }

    @staticmethod
    def make_item_id(link: str, guid: str = "") -> str:
        """生成条目唯一ID"""
        raw = guid if guid else link
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
