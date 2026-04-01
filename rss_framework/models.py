"""数据模型定义"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class FeedItem:
    """单条RSS条目"""
    id: str                           # 唯一标识（guid/link的hash）
    title: str                        # 标题
    link: str                         # 链接
    published: Optional[datetime] = None  # 发布时间
    summary: str = ""                 # 摘要
    author: str = ""                  # 作者
    source_name: str = ""             # 来源名称
    extra: dict = field(default_factory=dict)  # 扩展字段，供自定义解析器使用


@dataclass
class FeedSource:
    """订阅源配置"""
    name: str                         # 源名称
    url: str                          # 订阅地址
    parser: str = "generic"           # 使用的解析器名称
    enabled: bool = True              # 是否启用
    extra: dict = field(default_factory=dict)  # 传递给解析器的额外参数
