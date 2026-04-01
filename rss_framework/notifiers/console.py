"""控制台通知器 - 直接打印到标准输出，便于调试"""

import logging
from typing import List

from rss_framework.models import FeedItem
from rss_framework.notifiers.base import BaseNotifier

logger = logging.getLogger(__name__)


class ConsoleNotifier(BaseNotifier):
    """控制台输出通知器

    将新条目信息打印到控制台，适用于调试和测试。
    在青龙面板中，控制台输出会记录到任务日志。
    """

    name = "console"

    def notify(self, items: List[FeedItem]) -> bool:
        if not items:
            return True

        print(f"\n{'='*50}")
        print(f"📢 收到 {len(items)} 条新更新")
        print(f"{'='*50}")

        for item in items:
            print(f"\n📌 [{item.source_name}] {item.title}")
            print(f"   🔗 {item.link}")
            if item.published:
                print(f"   🕐 {item.published.strftime('%Y-%m-%d %H:%M')}")
            if item.author:
                print(f"   ✍️  {item.author}")

        print(f"\n{'='*50}\n")
        return True
