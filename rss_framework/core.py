"""核心调度引擎 - 协调解析器、通知器和状态存储"""

import datetime
import importlib
import json
import logging
import os
import pkgutil
from typing import List

from rss_framework.models import FeedItem, FeedSource
from rss_framework.parsers.base import get_parser
from rss_framework.notifiers.base import get_notifier, BaseNotifier
from rss_framework.storage import StateStore

logger = logging.getLogger(__name__)


def _auto_discover():
    """自动导入所有内置解析器和通知器，触发子类注册"""
    import rss_framework.parsers as parsers_pkg
    import rss_framework.notifiers as notifiers_pkg

    for pkg in (parsers_pkg, notifiers_pkg):
        for importer, modname, ispkg in pkgutil.iter_modules(pkg.__path__):
            if modname.startswith("_"):
                continue
            importlib.import_module(f"{pkg.__name__}.{modname}")


def _load_user_plugins(plugin_dir: str | None = None):
    """加载用户自定义插件（解析器/通知器）

    青龙面板中，将自定义 .py 文件放到 plugins/ 目录即可。
    """
    if plugin_dir is None:
        plugin_dir = os.path.join(os.path.dirname(__file__), "..", "plugins")
    plugin_dir = os.path.abspath(plugin_dir)

    if not os.path.isdir(plugin_dir):
        return

    import importlib.util

    for filename in sorted(os.listdir(plugin_dir)):
        if not filename.endswith(".py") or filename.startswith("_"):
            continue
        filepath = os.path.join(plugin_dir, filename)
        module_name = f"rss_plugin_{filename[:-3]}"
        try:
            spec = importlib.util.spec_from_file_location(module_name, filepath)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            logger.info("已加载插件: %s", filename)
        except Exception as e:
            logger.error("加载插件 %s 失败: %s", filename, e)


class RSSManager:
    """RSS订阅管理器 - 框架核心"""

    def __init__(self, config_path: str | None = None, state_path: str | None = None):
        _auto_discover()
        _load_user_plugins()

        self._config = self._load_config(config_path)
        self._store = StateStore(db_path=state_path)
        self._sources = self._build_sources()
        self._notifiers = self._build_notifiers()

    def _load_config(self, config_path: str | None) -> dict:
        """加载配置文件，支持环境变量覆盖"""
        if config_path is None:
            # 优先从环境变量读取配置路径
            config_path = os.environ.get(
                "RSS_CONFIG_PATH",
                os.path.join(os.path.dirname(__file__), "..", "config.json"),
            )
        config_path = os.path.abspath(config_path)

        if not os.path.exists(config_path):
            logger.warning("配置文件不存在: %s，使用空配置", config_path)
            return {"sources": [], "notifiers": []}

        with open(config_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)

        logger.info("已加载配置: %s", config_path)
        return cfg

    def _build_sources(self) -> List[FeedSource]:
        sources = []
        for s in self._config.get("sources", []):
            src = FeedSource(
                name=s["name"],
                url=s["url"],
                parser=s.get("parser", "generic"),
                enabled=s.get("enabled", True),
                extra=s.get("extra", {}),
            )
            if src.enabled:
                sources.append(src)
        logger.info("已加载 %d 个订阅源", len(sources))
        return sources

    def _build_notifiers(self) -> List[BaseNotifier]:
        notifiers = []
        for n in self._config.get("notifiers", []):
            name = n["name"]
            try:
                notifier = get_notifier(name)
                notifier.configure(n.get("config", {}))
                notifiers.append(notifier)
            except ValueError as e:
                logger.error("通知器配置错误: %s", e)
        if not notifiers:
            logger.warning("未配置任何通知器，默认使用 console")
            from rss_framework.notifiers.console import ConsoleNotifier
            notifiers.append(ConsoleNotifier())
        return notifiers

    def check_updates(self) -> List[FeedItem]:
        """检查所有订阅源，返回新条目"""
        all_new: List[FeedItem] = []

        for source in self._sources:
            try:
                parser = get_parser(source.parser)
                items = parser.parse(source)
            except Exception as e:
                logger.error("解析 [%s] 出错: %s", source.name, e)
                continue

            new_items = [i for i in items if not self._store.is_seen(i.id)]
            if new_items:
                logger.info("[%s] 发现 %d 条新内容", source.name, len(new_items))
                all_new.extend(new_items)

        return all_new

    def push_notifications(self, items: List[FeedItem]) -> None:
        """通过所有已配置的通知器推送"""
        if not items:
            logger.info("没有新内容，无需推送")
            return

        for notifier in self._notifiers:
            try:
                success = notifier.notify(items)
                if success:
                    logger.info("通知器 [%s] 推送成功", notifier.name)
                else:
                    logger.warning("通知器 [%s] 推送失败", notifier.name)
            except Exception as e:
                logger.error("通知器 [%s] 异常: %s", notifier.name, e)

    def mark_pushed(self, items: List[FeedItem]) -> None:
        """标记条目为已推送并持久化"""
        for item in items:
            self._store.mark_seen(item.id)
        self._store.save()
        logger.info("已标记 %d 条为已推送", len(items))

    def _in_dnd(self) -> bool:
        """检查当前时间是否处于免打扰区间"""
        dnd_list = self._config.get("dnd", [])
        if not dnd_list:
            return False
        # 兼容单个对象或列表
        if isinstance(dnd_list, dict):
            dnd_list = [dnd_list]

        now = datetime.datetime.now().time().replace(second=0, microsecond=0)
        for dnd in dnd_list:
            start_str = dnd.get("start", "")
            end_str = dnd.get("end", "")
            if not start_str or not end_str:
                continue
            try:
                start = datetime.time.fromisoformat(start_str)
                end = datetime.time.fromisoformat(end_str)
            except ValueError:
                logger.warning("免打扰时间格式错误（应为 HH:MM）: %s - %s", start_str, end_str)
                continue
            if start <= end:
                # 同一天内区间，如 09:00-12:00
                if start <= now <= end:
                    return True
            else:
                # 跨午夜区间，如 23:00-08:00
                if now >= start or now <= end:
                    return True
        return False

    def run(self) -> None:
        """完整执行一次：检查 → 推送 → 标记"""
        logger.info("===== RSS订阅检查开始 =====")
        if self._in_dnd():
            logger.info("当前处于免打扰区间，跳过本次采集与推送（积压消息待区间结束后统一推送）")
            logger.info("===== RSS订阅检查完成 =====")
            return
        new_items = self.check_updates()
        if new_items:
            self.push_notifications(new_items)
            self.mark_pushed(new_items)
        else:
            logger.info("本次无新内容")
        logger.info("===== RSS订阅检查完成 =====")
