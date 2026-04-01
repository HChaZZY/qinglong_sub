"""Statuspage 事件历史 RSS 解析器

适用于基于 Atlassian Statuspage 的服务状态页面

会将 HTML description 中的多条时间线更新解析为结构化数据，
并在 extra 字段中保存完整的事件更新列表。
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

# 匹配 description 中每一条更新块:
# <p><small>Mon DD, HH:MM TZ</small><br><strong>Status</strong> - Message</p>
_UPDATE_RE = re.compile(
    r"<p>\s*<small>\s*"
    r"(\w{3})\s+"                              # 月份缩写
    r"<var[^>]*>(\s*\d{1,2})</var>"            # 日期
    r",\s*<var[^>]*>(\d{1,2}:\d{2})</var>"     # 时间
    r"\s*(\w+)"                                # 时区
    r"\s*</small>\s*<br>\s*"
    r"<strong>(\w+)</strong>"                   # 状态
    r"\s*-\s*(.*?)"                            # 消息（可能含 <br /> 等）
    r"\s*</p>",
    re.DOTALL,
)

_MONTHS = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4,
    "May": 5, "Jun": 6, "Jul": 7, "Aug": 8,
    "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}

_STATUS_ZH = {
    "Investigating": "调查中",
    "Identified": "已定位",
    "Monitoring": "监控中",
    "Update": "更新",
    "Resolved": "已解决",
}


def _strip_html(text: str) -> str:
    """移除 HTML 标签，保留纯文本"""
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    return unescape(text).strip()


def _parse_updates(description_html: str) -> list[dict]:
    """从 HTML description 中提取时间线更新列表"""
    updates = []
    for m in _UPDATE_RE.finditer(unescape(description_html)):
        mon_str, day_str, time_str, tz, status, message = m.groups()
        updates.append({
            "date": f"{mon_str} {day_str.strip()}, {time_str} {tz}",
            "status": status,
            "status_zh": _STATUS_ZH.get(status, status),
            "message": _strip_html(message),
        })
    return updates


def _build_summary(title: str, updates: list[dict]) -> str:
    """构建可读的事件摘要文本"""
    lines = [title, ""]
    for u in updates:
        lines.append(f"[{u['date']}] {u['status_zh']}({u['status']})")
        if u["message"]:
            lines.append(f"  {u['message']}")
    return "\n".join(lines)


class StatuspageParser(BaseParser):
    """Statuspage 事件历史解析器

    专为 Atlassian Statuspage 的 history.rss 设计，
    可解析 DeepSeek、GitHub 等服务的状态页面。

    extra 参数:
      - include_resolved_only: bool, 仅保留已解决的事件 (默认 False)

    FeedItem.extra 输出:
      - updates: list[dict], 事件时间线更新列表
      - latest_status: str, 最新状态 (Resolved/Investigating/...)
    """

    name = "statuspage"

    def parse(self, source: FeedSource) -> List[FeedItem]:
        logger.info("正在解析 Statuspage: %s (%s)", source.name, source.url)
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

            # 解析发布时间
            published = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                try:
                    published = datetime(
                        *entry.published_parsed[:6], tzinfo=timezone.utc
                    )
                except (TypeError, ValueError):
                    pass

            # 解析 description 中的更新时间线
            raw_desc = entry.get("summary", "") or entry.get("description", "")
            updates = _parse_updates(raw_desc)

            # 最新状态取第一条（时间最近的在前）
            latest_status = updates[0]["status"] if updates else ""

            if include_resolved_only and latest_status != "Resolved":
                continue

            summary = _build_summary(title, updates)

            items.append(
                FeedItem(
                    id=item_id,
                    title=title,
                    link=link,
                    published=published,
                    summary=summary,
                    author="",
                    source_name=source.name,
                    extra={
                        "updates": updates,
                        "latest_status": latest_status,
                    },
                )
            )

        logger.info("[%s] 共解析到 %d 条事件", source.name, len(items))
        return items
