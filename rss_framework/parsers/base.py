"""解析器基类 - 所有自定义解析器须继承此类"""

from abc import ABC, abstractmethod
from typing import List

from rss_framework.models import FeedItem, FeedSource


class BaseParser(ABC):
    """RSS解析器抽象基类

    自定义解析器只需继承此类并实现 parse() 方法。
    框架会自动发现并注册所有 BaseParser 的子类。
    """

    # 解析器名称，用于在配置中引用；子类必须覆盖
    name: str = ""

    @abstractmethod
    def parse(self, source: FeedSource) -> List[FeedItem]:
        """解析订阅源，返回条目列表

        Args:
            source: 订阅源配置，包含url和额外参数

        Returns:
            解析出的条目列表
        """
        ...

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls.name:
            _registry[cls.name] = cls


# 解析器注册表
_registry: dict[str, type["BaseParser"]] = {}


def get_parser(name: str) -> BaseParser:
    """根据名称获取解析器实例"""
    if name not in _registry:
        raise ValueError(
            f"未知解析器: {name!r}，可用: {list(_registry.keys())}"
        )
    return _registry[name]()


def list_parsers() -> list[str]:
    """列出所有已注册的解析器名称"""
    return list(_registry.keys())
