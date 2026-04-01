"""青龙面板内置通知器 - 调用青龙的 sendNotify 模块"""

import importlib
import logging
from typing import List

from rss_framework.models import FeedItem
from rss_framework.notifiers.base import BaseNotifier

logger = logging.getLogger(__name__)


class QingLongNotifier(BaseNotifier):
    """青龙面板内置通知

    利用青龙面板自带的 notify.py（sendNotify）模块推送。
    支持青龙面板所有已配置的通知渠道（Server酱、Bark、Telegram等）。
    需要在青龙面板中正确配置通知环境变量。
    """

    name = "qinglong"

    def __init__(self):
        self._send = None
        self._title = "RSS订阅更新"

    def configure(self, config: dict) -> None:
        self._title = config.get("title", self._title)

    def _load_send_notify(self):
        """动态加载青龙的 sendNotify"""
        if self._send is not None:
            return
        try:
            notify_module = importlib.import_module("sendNotify")
            self._send = notify_module.send
            logger.info("已加载青龙 sendNotify 模块")
        except ImportError:
            # 兼容新版青龙 notify
            try:
                notify_module = importlib.import_module("notify")
                self._send = notify_module.send
                logger.info("已加载青龙 notify 模块")
            except ImportError:
                logger.error(
                    "未找到青龙通知模块(sendNotify/notify)，"
                    "请确认在青龙环境运行或已正确安装"
                )
                self._send = None

    def notify(self, items: List[FeedItem]) -> bool:
        if not items:
            return True

        self._load_send_notify()
        if self._send is None:
            logger.error("通知模块不可用，跳过推送")
            return False

        lines = [f"共 {len(items)} 条新更新\n"]
        for item in items:
            lines.append(f"【{item.source_name}】{item.title}")
            lines.append(f"  {item.link}")
            if item.published:
                lines.append(f"  {item.published.strftime('%Y-%m-%d %H:%M')}")
            lines.append("")

        content = "\n".join(lines)

        try:
            self._send(self._title, content)
            logger.info("青龙通知推送成功")
            return True
        except Exception as e:
            logger.error("青龙通知推送失败: %s", e)
            return False
