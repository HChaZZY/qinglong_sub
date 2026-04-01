"""ServerChan³ 通知器 - 通过 Server酱3 推送通知"""

import logging
import os
from typing import List
from urllib.parse import quote

import requests

from rss_framework.models import FeedItem
from rss_framework.notifiers.base import BaseNotifier

logger = logging.getLogger(__name__)


class ServerChanNotifier(BaseNotifier):
    """ServerChan³ (Server酱3) 通知器

    通过 Server酱3 的 HTTP 接口推送通知。
    需要在青龙环境变量中配置:
      - SC_UID: Server酱 UID
      - SC_KEY: Server酱 SendKey
    """

    name = "serverchan"

    def __init__(self):
        self._uid = ""
        self._sendkey = ""
        self._title = "RSS订阅更新"

    def configure(self, config: dict) -> None:
        self._title = config.get("title", self._title)

    def notify(self, items: List[FeedItem]) -> bool:
        if not items:
            return True

        self._uid = os.environ.get("SC_UID", "")
        self._sendkey = os.environ.get("SC_KEY", "")

        if not self._uid or not self._sendkey:
            logger.error(
                "ServerChan³ 配置不完整，请设置环境变量 SC_UID 和 SC_KEY"
            )
            return False

        lines = [f"共 {len(items)} 条新更新\n"]
        for item in items:
            lines.append(f"**【{item.source_name}】{item.title}**")
            lines.append(f"链接: {item.link}")
            if item.published:
                lines.append(f"时间: {item.published.strftime('%Y-%m-%d %H:%M')}")
            lines.append("")

        content = "\n".join(lines)
        title = quote(self._title, safe="")
        desp = quote(content, safe="")

        url = (
            f"https://{self._uid}.push.ft07.com/send/"
            f"{self._sendkey}.send"
            f"?title={title}&desp={desp}&tags=Qinglong"
        )

        try:
            resp = requests.get(url, timeout=10)
            resp.raise_for_status()
            logger.info("ServerChan³ 通知推送成功")
            return True
        except requests.RequestException as e:
            logger.error("ServerChan³ 通知推送失败: %s", e)
            return False
