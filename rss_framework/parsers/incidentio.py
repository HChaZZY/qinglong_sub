"""incident.io 状态页 RSS 解析器

适用于使用 incident.io 构建的服务状态页面（如 Tavily）。

description 格式：
  <b>Status: Complete</b><br/><br/>消息文本<br/><br/>
  <b>Affected components</b><ul><li>组件名 (状态)</li>...</ul>
"""

import logging
import re
from datetime import datetime, timezone
from html import unescape
from typing import List

import feedparser

from rss_framework.models import FeedItem, FeedSource
from rss_framework.parsers.base import BaseParser
from rss_framework.storage import StateStore

logger = logging.getLogger(__name__)

_STATUS_RE = re.compile(r"<b>Status:\s*([^<]+)</b>", re.IGNORECASE)
_COMPONENTS_RE = re.compile(
    r"<b>Affected components</b>\s*<ul>(.*?)</ul>", re.DOTALL | re.IGNORECASE
)
_LI_RE = re.compile(r"<li>(.*?)</li>", re.DOTALL)

_STATUS_ZH = {
    "investigating": "调查中",
    "identified": "已定位",
    "monitoring": "监控中",
    "resolved": "已解决",
    "complete": "已完成",
    "in progress": "进行中",
    "scheduled": "已计划",
}


def _strip_html(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    return unescape(text).strip()


def _parse_description(html: str) -> dict:
    """从 description HTML 中提取状态、消息和受影响组件"""
    html = unescape(html)

    # 提取状态
    status = ""
    m = _STATUS_RE.search(html)
    if m:
        status = m.group(1).strip()

    # 提取受影响组件
    components = []
    cm = _COMPONENTS_RE.search(html)
    if cm:
        for li in _LI_RE.finditer(cm.group(1)):
            components.append(_strip_html(li.group(1)))
        # 移除组件块，避免混入消息文本
        html = html[: cm.start()] + html[cm.end() :]

    # 提取正文消息（去掉 Status 行后的纯文本）
    plain = _strip_html(html)
    # 移除 "Status: XXX" 开头行
    lines = [l for l in plain.splitlines() if not re.match(r"Status:\s*\S", l, re.IGNORECASE)]
    message = "\n".join(l for l in lines if l.strip())

    return {"status": status, "message": message, "components": components}


def _build_summary(title: str, info: dict) -> str:
    status = info["status"]
    status_zh = _STATUS_ZH.get(status.lower(), status)
    lines = [f"{title}", f"状态: {status_zh}({status})"]
    if info["message"]:
        lines.append(info["message"])
    if info["components"]:
        lines.append("受影响组件:")
        for c in info["components"]:
            lines.append(f"  - {c}")
    return "\n".join(lines)


class IncidentIOParser(BaseParser):
    """incident.io 状态页解析器

    适用于基于 incident.io 的状态页面（如 Tavily Status）。

    extra 参数:
      - include_resolved_only: bool, 仅保留已完成/已解决的事件 (默认 False)

    FeedItem.extra 输出:
      - status: str, 当前状态
      - components: list[str], 受影响组件列表
    """

    name = "incidentio"

    def parse(self, source: FeedSource) -> List[FeedItem]:
        logger.info("正在解析 incident.io: %s (%s)", source.name, source.url)
        feed = feedparser.parse(source.url)

        if feed.bozo and not feed.entries:
            logger.error("解析失败 [%s]: %s", source.name, feed.bozo_exception)
            return []

        include_resolved_only = source.extra.get("include_resolved_only", False)
        items: List[FeedItem] = []

        for entry in feed.entries:
            link = entry.get("link", "")
            guid = entry.get("id", "")
            item_id = StateStore.make_item_id(link, guid)
            title = entry.get("title", "无标题")

            published = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                try:
                    published = datetime(
                        *entry.published_parsed[:6], tzinfo=timezone.utc
                    )
                except (TypeError, ValueError):
                    pass

            raw_desc = entry.get("summary", "") or entry.get("description", "")
            info = _parse_description(raw_desc)

            if include_resolved_only:
                if info["status"].lower() not in ("resolved", "complete"):
                    continue

            items.append(
                FeedItem(
                    id=item_id,
                    title=title,
                    link=link,
                    published=published,
                    summary=_build_summary(title, info),
                    author="",
                    source_name=source.name,
                    extra={
                        "status": info["status"],
                        "components": info["components"],
                    },
                )
            )

        logger.info("[%s] 共解析到 %d 条事件", source.name, len(items))
        return items
