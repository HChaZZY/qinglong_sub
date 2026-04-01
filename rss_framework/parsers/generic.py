"""通用RSS/Atom解析器 - 基于feedparser"""

import logging
from datetime import datetime, timezone
from typing import List

import feedparser

from rss_framework.models import FeedItem, FeedSource
from rss_framework.parsers.base import BaseParser
from rss_framework.storage import StateStore

logger = logging.getLogger(__name__)


class GenericParser(BaseParser):
    """通用RSS/Atom订阅解析器

    支持标准的RSS 2.0、RSS 1.0、Atom格式。
    适用于大多数标准RSS源，无需额外配置。
    """

    name = "generic"

    def parse(self, source: FeedSource) -> List[FeedItem]:
        logger.info("正在解析: %s (%s)", source.name, source.url)
        feed = feedparser.parse(source.url)

        if feed.bozo and not feed.entries:
            logger.error("解析失败 [%s]: %s", source.name, feed.bozo_exception)
            return []

        items: List[FeedItem] = []
        for entry in feed.entries:
            link = entry.get("link", "")
            guid = entry.get("id", "")
            item_id = StateStore.make_item_id(link, guid)

            published = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                try:
                    published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                except (TypeError, ValueError):
                    pass

            items.append(FeedItem(
                id=item_id,
                title=entry.get("title", "无标题"),
                link=link,
                published=published,
                summary=entry.get("summary", ""),
                author=entry.get("author", ""),
                source_name=source.name,
            ))

        logger.info("[%s] 共解析到 %d 条", source.name, len(items))
        return items
